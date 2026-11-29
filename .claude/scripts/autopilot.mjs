// 人がいない間に、steps.md のステップを一つずつ、仕事のセッションで回し続ける。
// 人が始める合図：node .claude/scripts/autopilot.mjs [--sleep-when-done] [--max-steps 3] [--idea ideas/0001-legacy-app-testing]
// 試すとき：--dry-run（セッションを立てずに、次に回すステップと止まり方を出す）。claude の代わりは QATA_CLAUDE_CMD（lib/claude-session.mjs）
//
// * Claude のセッションではなく、この node のスクリプトが回す。利用の上限でも止まらずに待てるため
// * 一度に一つのセッションだけ立てる。ステップは前の上に積むので、並べても速くならない
// * 上限は lib/claude-session.mjs が見分けて、戻る時刻まで待って続ける。長く待つときは、起こすタイマーが使えればスリープして待つ
// * 進められなくなったら、人への報告を local/autopilot/ に書き、--sleep-when-done なら、人が触っていないのを確かめてスリープする
// 決まりは .claude/lead/unattended.md にある。
import { execFileSync } from "node:child_process";
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { findRecord, ROOT, runSession, waitUntil } from "./lib/claude-session.mjs";
import { idleSeconds, keepAwake, locked, personUsing, scheduleWake, sleepNow, unscheduleWake, wakeTimersAllowed } from "./lib/power.mjs";

const args = process.argv.slice(2);
const flag = (k) => args.includes(k);
const opt = (k, d) => {
  const i = args.indexOf(k);
  return i >= 0 ? args[i + 1] : d;
};
const IDEA = opt("--idea", "ideas/0001-legacy-app-testing");
const MAX_STEPS = Number(opt("--max-steps", "3"));
const SLEEP_WHEN_DONE = flag("--sleep-when-done");
const DRY = flag("--dry-run");
const IDLE_MIN = Number(opt("--idle-minutes", "15")); // 人が触ってからこれだけ経っていなければ、スリープしない
const SLEEP_WAIT_MIN = 20; // 上限でこれより長く待つときだけ、スリープして待つ
const MAX_SAME_STEP_FAILS = 2;

// 仕事のセッションと、その中の担当に「人がいない間」と知らせる（本物の画面が要るテストを外して回すため。スキル worker-flow）
process.env.QATA_UNATTENDED = "1";

const DIR = join(ROOT, "local", "autopilot");
mkdirSync(DIR, { recursive: true });
const STATE = join(DIR, "state.json");
const LOG = join(DIR, "autopilot.log");
const log = (msg) => {
  const line = `${new Date().toISOString()} ${msg}`;
  console.error(line);
  appendFileSync(LOG, line + "\n");
};
const state = existsSync(STATE) ? JSON.parse(readFileSync(STATE, "utf8")) : { done: [], blocked: {}, fails: {} };
const saveState = () => writeFileSync(STATE, JSON.stringify(state, null, 2) + "\n");

const git = (...a) => execFileSync("git", ["-C", ROOT, ...a], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });

// main の steps.md の表を読む（本体の作業フォルダを checkout せずに、origin/main から）
function readSteps() {
  try {
    git("fetch", "--quiet", "origin", "main");
  } catch {
    log("origin から main を取れなかった。手元の origin/main を読む");
  }
  const text = git("show", `origin/main:${IDEA}/steps.md`);
  return text
    .split("\n")
    .filter((l) => /^\|\s*\d+\s*\|/.test(l))
    .map((l) => {
      const c = l.split("|").map((s) => s.trim());
      return { no: Number(c[1]), category: c[2], title: c[3], status: c[6] };
    });
}

function nextStep(steps) {
  return steps.find((s) => s.status !== "完了" && !state.done.includes(s.no) && !state.blocked[s.no]);
}

function promptFor(step) {
  const blocked = Object.entries(state.blocked).map(([n, r]) => `${n}（${r}）`).join("、") || "なし";
  return readFileSync(join(ROOT, ".claude", "lead", "autopilot-prompt.md"), "utf8")
    .replaceAll("{{idea}}", IDEA)
    .replaceAll("{{step}}", String(step.no))
    .replaceAll("{{title}}", step.title)
    .replaceAll("{{blocked}}", blocked)
    .replaceAll("{{root}}", ROOT);
}

function parseReply(text = "") {
  const status = text.match(/状態[：:]\s*(.+)/)?.[1] ?? "";
  const num = (re) => Number(text.match(re)?.[1] ?? 0);
  return {
    status: status.startsWith("終わった") ? "done" : status.startsWith("人に聞く") ? "blocked" : "stopped",
    line: status.trim().slice(0, 120),
    provisional: num(/仮決め\s*(\d+)\s*件/),
    limits: num(/制限事項\s*(\d+)\s*件/),
  };
}

// 上限で待つ。長く待つときは、起こすタイマーが使え、人が触っていなければ、スリープして待つ
let stopAwake = () => {};
async function onLimitWait(until) {
  const longWait = until - Date.now() > SLEEP_WAIT_MIN * 60_000;
  const wake = wakeTimersAllowed();
  if (SLEEP_WHEN_DONE && longWait && wake.allowed && !personUsing(IDLE_MIN)) {
    log(`上限で ${new Date(until).toLocaleString()} まで待つ。起こすタスクを置いてスリープする`);
    scheduleWake(until - 60_000);
    stopAwake();
    sleepNow();
    await waitUntil(until);
    unscheduleWake();
    stopAwake = keepAwake();
    return;
  }
  if (SLEEP_WHEN_DONE && longWait && !wake.allowed) log("起こすタイマーが使えない（電源の設定「スリープ解除タイマーの許可」が「有効」でない）ので、起きたまま待つ");
  await waitUntil(until);
}

function openDecisions() {
  try {
    const list = JSON.parse(execFileSync("gh", ["issue", "list", "--label", "人の判断", "--state", "open", "--json", "number,title,labels"], { cwd: ROOT, encoding: "utf8" }));
    const has = (i, n) => i.labels.some((l) => l.name === n);
    return { urgent: list.filter((i) => has(i, "急ぎ")), normal: list.filter((i) => !has(i, "急ぎ")) };
  } catch {
    return { urgent: [], normal: [], unknown: true };
  }
}

function writeReport(runs, reason) {
  const d = openDecisions();
  const sum = (k) => runs.reduce((a, r) => a + (r[k] ?? 0), 0);
  const wake = wakeTimersAllowed();
  const lines = [
    `# 人がいない間の回し方の報告（${new Date().toLocaleString()}）`,
    "",
    `止まった理由：${reason}`,
    "",
    "## 回したステップ",
    "",
    "| ステップ | 結果 | 状態の行 | 上限で待った回数 |",
    "| --- | --- | --- | --- |",
    ...runs.map((r) => `| ${r.step} | ${r.kind} | ${r.line ?? r.detail ?? ""} | ${r.limitRetries ?? 0} |`),
    "",
    "## 人の判断（開いている issue）",
    "",
    d.unknown ? "gh で読めなかった" : `急ぎ ${d.urgent.length} 件・ふつう ${d.normal.length} 件`,
    ...[...d.urgent, ...d.normal].map((i) => `* #${i.number} ${i.title}`),
    "",
    "## 積んだもの（このとき回した分）",
    "",
    `仮決め ${sum("provisional")} 件・制限事項 ${sum("limits")} 件。人が戻ってから回す確かめは local/pending-checks.md`,
    "",
    "## PC の設定",
    "",
    wake.allowed ? "スリープ解除タイマーは使える" : `スリープ解除タイマーが「有効」でない（AC の値 ${wake.ac}）。上限で長く待つときもスリープしなかった`,
    "",
  ];
  const file = join(DIR, `report-${new Date().toISOString().replace(/[:.]/g, "-")}.md`);
  writeFileSync(file, lines.join("\n"));
  return file;
}

async function sleepWhenIdle() {
  // 人が触っている間はスリープしない。触らなくなるまで待つ
  while (personUsing(IDLE_MIN)) {
    log(`人が ${IDLE_MIN} 分以内に PC を触っているので、スリープを待つ`);
    await new Promise((r) => setTimeout(r, 5 * 60_000));
  }
  log("スリープする");
  stopAwake();
  sleepNow();
}

// ---- 回す ----
const runs = [];
let reason = "";
if (!DRY) stopAwake = keepAwake();
log(`始めた：${IDEA}、最大 ${MAX_STEPS} 段${SLEEP_WHEN_DONE ? "、終わったらスリープ" : ""}${DRY ? "（試し）" : ""}`);
while (true) {
  if (runs.length >= MAX_STEPS) {
    reason = `決めた段数（${MAX_STEPS}）を回した`;
    break;
  }
  const steps = readSteps();
  const step = nextStep(steps);
  if (!step) {
    reason = Object.keys(state.blocked).length ? `残りのステップは、人の判断待ちで止めた流れの外にない（止めた：${Object.keys(state.blocked).join("、")}）` : "ステップを回し終えた";
    break;
  }
  const name = `step-${step.no}`;
  const rec = findRecord(name);
  const resumeKey = rec?.sessionId && !rec.removed ? name : undefined;
  log(`ステップ ${step.no}（${step.title}）を${resumeKey ? "続ける" : "始める"}`);
  if (DRY) {
    runs.push({ step: step.no, kind: "dry-run", line: resumeKey ? "続けるはず" : "始めるはず" });
    state.done.push(step.no); // 試しでは、次のステップを見るために済んだことにする（state は書かない）
    continue;
  }

  let out;
  try {
    out = await runSession({ name: resumeKey ? undefined : name, resumeKey, prompt: promptFor(step), onLimitWait, log });
  } catch (e) {
    out = { kind: "error", detail: e.message };
  }
  const parsed = out.kind === "ok" ? parseReply(out.result) : { status: "stopped" };
  const run = { step: step.no, ...out, ...parsed };
  delete run.result;
  runs.push(run);
  log(`ステップ ${step.no}：${out.kind} ${parsed.line ?? out.detail ?? ""}`);

  if (out.kind === "limit") {
    reason = `利用の上限から戻れなかった（${out.detail ?? "?"}）`;
    break;
  }
  if (parsed.status === "done") {
    state.done.push(step.no);
    delete state.fails[step.no];
  } else if (parsed.status === "blocked") {
    state.blocked[step.no] = parsed.line || "人の判断";
  } else {
    state.fails[step.no] = (state.fails[step.no] ?? 0) + 1;
    if (state.fails[step.no] >= MAX_SAME_STEP_FAILS) {
      saveState();
      reason = `ステップ ${step.no} が ${MAX_SAME_STEP_FAILS} 回続けて終わらなかった（${out.detail ?? parsed.line ?? "?"}）`;
      break;
    }
  }
  saveState();
}

if (DRY) {
  for (const r of runs) console.log(`ステップ ${r.step}：${r.line}`);
  console.log(`止まる理由：${reason}`);
  const w = wakeTimersAllowed();
  console.log(`スリープ解除タイマー：${w.allowed ? "使える" : `使えない（AC の値 ${w.ac}）`}。人が触ってから：${idleSeconds()} 秒、ロック：${locked()}、人が使っているとみなすか：${personUsing(IDLE_MIN)}`);
  process.exit(0);
}
const report = writeReport(runs, reason);
log(`止めた：${reason}。報告：${report}`);
console.log(report);
if (SLEEP_WHEN_DONE) await sleepWhenIdle();
stopAwake();
