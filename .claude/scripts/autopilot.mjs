// 人がいない間に、steps.md のステップを一つずつ、仕事のセッションで回し続ける。
// 人が始める合図：node .claude/scripts/autopilot.mjs --background [--sleep-when-done] [--max-runs 3] [--last-step N] [--bundle 2] [--idea ideas/0001-legacy-app-testing]
//   --background：自分を切り離して起動し直し、すぐ返る（窓口の Bash のツールの時間切れで切られないため）
// 試すとき：--dry-run（セッションを立てずに、次に回すステップと止まり方を出す）。claude の代わりは QATA_CLAUDE_CMD（lib/claude-session.mjs）
//
// * Claude のセッションではなく、この node のスクリプトが回す。利用の上限でも止まらずに待てるため
// * 一度に一つのセッションだけ立てる。ステップは前のステップの上に乗るので、並べても速くならない
// * 上限は lib/claude-session.mjs が見分けて、戻る時刻まで待って続ける。長く待つときは、起こすタイマーが使えればスリープして待つ
// * 進められなくなったら、人への報告を local/autopilot/ に書き、--sleep-when-done なら、人が使っていないのを確かめてスリープする
// 決まりは .claude/lead/unattended.md にある。数の決めはこのファイルの定数だけに置く。
import { execFileSync, spawn } from "node:child_process";
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { findRecord, removeSession, ROOT, runSession, waitUntil } from "./lib/claude-session.mjs";
import { summarizeUsage, usageTable } from "./lib/usage.mjs";
import { idleSeconds, keepAwake, personUsing, scheduleWake, sleepNow, unscheduleWake, wakeTimersAllowed } from "./lib/power.mjs";

const args = process.argv.slice(2);
const flag = (k) => args.includes(k);
const opt = (k, d) => {
  const i = args.indexOf(k);
  return i >= 0 ? args[i + 1] : d;
};
const IDEA = opt("--idea", "ideas/0001-legacy-app-testing");
const MAX_RUNS = Number(opt("--max-runs", "3")); // 立てる（続ける）セッションの数の上限
const LAST_STEP = Number(opt("--last-step", "Infinity")); // この番号より後のステップは始めない
if (LAST_STEP !== Infinity && !(Number.isInteger(LAST_STEP) && LAST_STEP > 0)) {
  console.error(`--last-step には正の整数を渡す（受け取った値：${opt("--last-step")}）`);
  process.exit(1);
}
const BUNDLE = Number(opt("--bundle", "1")); // 続けて並ぶ同じカテゴリのステップを、これだけ一つの仕事のセッション（要件一つ）にまとめる
if (!(Number.isInteger(BUNDLE) && BUNDLE > 0)) {
  console.error(`--bundle には正の整数を渡す（受け取った値：${opt("--bundle")}）`);
  process.exit(1);
}
const SLEEP_WHEN_DONE = flag("--sleep-when-done");
const DRY = flag("--dry-run");
const IDLE_MIN = 15; // 人が触ってからこれだけ経っていなければ、スリープしない
const SLEEP_WAIT_MIN = 20; // 上限でこれより長く待つときだけ、スリープして待つ
const MAX_SAME_STEP_FAILS = 2; // この回のうちに、同じステップがこれだけ続けて終わらなかったら止める

const DIR = join(ROOT, "local", "autopilot");
mkdirSync(DIR, { recursive: true });
const LOG = join(DIR, "autopilot.log");

if (flag("--background")) {
  const rest = args.filter((a) => a !== "--background");
  // 経過は log() が LOG に書くので、出力は捨てる
  const child = spawn(process.execPath, [fileURLToPath(import.meta.url), ...rest], { detached: true, stdio: "ignore", windowsHide: true, cwd: ROOT });
  child.unref();
  console.log(`切り離して始めた（pid ${child.pid}）。経過：${LOG}`);
  process.exit(0);
}

// 仕事のセッションと、その中の担当に「人がいない間」と知らせる（対話できるデスクトップの画面が要るテストを外して回すため。スキル worker-flow）
process.env.QATA_UNATTENDED = "1";

const log = (msg) => {
  const line = `${new Date().toISOString()} ${msg}`;
  console.error(line);
  appendFileSync(LOG, line + "\n");
};
// 回をまたいで持ち越すのは、済んだステップと、PR を一本終えたセッションの名前（続けずに新しく立てる。1 PR 1 セッション、.claude/lead/sessions.md）。
// 止めた流れは人の判断の issue から、失敗の数はこの回だけで数える
const STATE = join(DIR, "state.json");
const saved = existsSync(STATE) ? JSON.parse(readFileSync(STATE, "utf8")) : {};
const state = { done: saved.done ?? [], finished: saved.finished ?? [] };
const saveState = () => writeFileSync(STATE, JSON.stringify(state, null, 2) + "\n");
const fails = {};
const blockedThisRun = {}; // ステップの番号 → 理由

const git = (...a) => execFileSync("git", ["-C", ROOT, ...a], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], windowsHide: true });

// main の steps.md の表を読む（本体の作業フォルダを checkout せずに、origin/main から）
function readSteps() {
  try {
    git("fetch", "--quiet", "origin", "main");
  } catch {
    log("origin から main を取れなかった。手元の origin/main を読む");
  }
  return git("show", `origin/main:${IDEA}/steps.md`)
    .split("\n")
    .filter((l) => /^\|\s*\d+\s*\|/.test(l))
    .map((l) => {
      const c = l.split("|").map((s) => s.trim());
      return { no: Number(c[1]), category: c[2], title: c[3], status: c[6] };
    });
}

// 開いている人の判断の issue。急ぎのものは、本文の「どこから」の節にあるステップの番号を、止めた流れとする
function openDecisions() {
  try {
    const list = JSON.parse(execFileSync("gh", ["issue", "list", "--label", "人の判断", "--state", "open", "--json", "number,title,labels,body"], { cwd: ROOT, encoding: "utf8", windowsHide: true }));
    const urgent = list.filter((i) => i.labels.some((l) => l.name === "急ぎ"));
    for (const i of urgent) {
      const from = (i.body.split(/^##\s*どこから\s*$/m)[1] ?? "").split(/^##\s/m)[0]; // 次の節の前まで
      i.steps = [...from.matchAll(/ステップ\s*(\d+)/g)].map((m) => Number(m[1]));
    }
    return { urgent, normal: list.filter((i) => !urgent.includes(i)) };
  } catch {
    return { urgent: [], normal: [], unknown: true };
  }
}

function blockedSteps(decisions) {
  const map = { ...blockedThisRun };
  for (const i of decisions.urgent) for (const n of i.steps) map[n] ??= `#${i.number}`;
  return map;
}

// 次に回すステップを、--bundle の数まで束ねて返す。束ねるのは、番号が続き、カテゴリが同じものだけ
// （カテゴリが変わる段の前には決まりの見直しがあるため。.claude/lead/rules-upkeep.md）
function nextGroup(steps, blocked) {
  const ok = (s) => s.status !== "完了" && !state.done.includes(s.no) && !blocked[s.no] && s.no <= LAST_STEP;
  const first = steps.find(ok);
  if (!first) return undefined;
  const group = [first];
  for (const s of steps.slice(steps.indexOf(first) + 1)) {
    const last = group[group.length - 1];
    if (group.length >= BUNDLE || !ok(s) || s.no !== last.no + 1 || s.category !== first.category) break;
    group.push(s);
  }
  return group;
}
const groupLabel = (group) => group.map((s) => s.no).join("・");

function promptFor(group, decisions) {
  const blocked = blockedSteps(decisions);
  const lines = Object.entries(blocked).map(([n, r]) => `ステップ ${n}（${r}）`);
  for (const i of decisions.urgent) if (!i.steps.length) lines.push(`#${i.number} ${i.title}（ステップの番号なし。中身を読んで、乗るかを見る）`);
  return readFileSync(join(ROOT, ".claude", "lead", "autopilot-prompt.md"), "utf8")
    .replaceAll("{{idea}}", IDEA)
    .replaceAll("{{steps}}", group.map((s) => `ステップ ${s.no}（${s.title}）`).join("と"))
    .replaceAll("{{blocked}}", lines.join("、") || "なし")
    .replaceAll("{{root}}", ROOT);
}

// 状態の行の言葉は .claude/lead/task-session.md の「最後の返答」と autopilot-prompt.md にそろえる
function parseReply(text = "") {
  const status = text.match(/状態[：:]\s*(.+)/)?.[1] ?? "";
  const num = (re) => Number(text.match(re)?.[1] ?? 0);
  return {
    status: status.startsWith("終わった")
      ? "done"
      : status.startsWith("PR を一本終えた")
        ? "next"
        : status.startsWith("人の確かめ待ち")
        ? "awaiting"
        : status.startsWith("人に聞く")
          ? "blocked"
          : "stopped",
    line: status.trim().slice(0, 120),
    provisional: num(/仮決め\s*(\d+)\s*件/),
    limits: num(/制限事項\s*(\d+)\s*件/),
  };
}

// 続けるセッションがあれば続け、なければ使っていない名前で立てる（sessionId のない記録や消した記録、PR を終えたセッションの名前は使わない）
function sessionFor(group) {
  const base = group.length === 1 ? `step-${group[0].no}` : `steps-${group.map((s) => s.no).join("-")}`;
  for (let k = 1; ; k++) {
    const name = k === 1 ? base : `${base}-${k}`;
    const rec = findRecord(name);
    if (!rec || rec.legacy) return { name };
    if (state.finished.includes(name)) continue;
    if (rec.sessionId && !rec.removed) return { resumeKey: name };
    // 一言も返らずに止まった記録は、worktree を片づけて次の名前にする（変更が残っていれば git が断るので、そのときは残す）
    if (!rec.removed && !DRY) {
      try {
        removeSession(name);
      } catch (e) {
        log(`${name} の worktree を消せなかった：${e.message}`);
      }
    }
  }
}

let stopAwake = () => {};
async function onLimitWait(until) {
  const longWait = until - Date.now() > SLEEP_WAIT_MIN * 60_000;
  const wake = wakeTimersAllowed();
  const usingNow = personUsing(IDLE_MIN);
  if (SLEEP_WHEN_DONE && longWait && wake.allowed && !usingNow.using) {
    log(`上限で ${new Date(until).toLocaleString()} まで待つ。起こすタスクを置いてスリープする`);
    scheduleWake(until - 60_000);
    stopAwake();
    sleepNow();
    stopAwake = keepAwake(); // 起きたらすぐ。タイマーで起きて入力がないと、Windows はすぐ寝直すため
    await waitUntil(until);
    unscheduleWake();
    return;
  }
  if (SLEEP_WHEN_DONE && longWait) log(`起きたまま待つ（${!wake.allowed ? "スリープ解除タイマーが「有効」でない" : usingNow.why}）`);
  await waitUntil(until);
}

function writeReport(runs, reason, decisions, sleepNote) {
  const sum = (k) => runs.reduce((a, r) => a + (r[k] ?? 0), 0);
  const wake = wakeTimersAllowed();
  const lines = [
    `# 人がいない間の回し方の報告（${new Date().toLocaleString()}）`,
    "",
    `止まった理由：${reason}`,
    "",
    "## 回したセッション",
    "",
    "| ステップ | セッション | 結果 | 状態の行 | 上限で待った回数 |",
    "| --- | --- | --- | --- | --- |",
    ...runs.map((r) => `| ${r.step} | ${r.name ?? ""} | ${r.kind} | ${r.line || r.detail || ""} | ${r.limitRetries ?? 0} |`),
    "",
    "## 人の判断（開いている issue）",
    "",
    decisions.unknown ? "gh で読めなかった" : `急ぎ ${decisions.urgent.length} 件・ふつう ${decisions.normal.length} 件`,
    ...[...decisions.urgent, ...decisions.normal].map((i) => `* #${i.number} ${i.title}`),
    "",
    "## バックログに入れたもの（この回の分）",
    "",
    `仮決め ${sum("provisional")} 件・制限事項 ${sum("limits")} 件。人が戻ってから回す確かめは ${join(ROOT, "local", "pending-checks.md")}`,
    "",
    "## 使用量（セッションごと、担当ごと。そのセッションを始めてからの合計で、前の回の分も入る）",
    "",
    ...[...new Set(runs.map((r) => r.name).filter(Boolean))].flatMap((name) => [`### ${name}`, "", usageTable(summarizeUsage(join(ROOT, "local", "sessions", `${name}.jsonl`))), ""]),
    "## PC の設定とスリープ",
    "",
    wake.allowed ? "* スリープ解除タイマーは使える" : `* スリープ解除タイマーが「有効」でない（AC の値 ${wake.ac}）。上限で長く待つときもスリープしない`,
    sleepNote ? `* ${sleepNote}` : "",
    "",
  ];
  const file = join(DIR, `report-${new Date().toISOString().replace(/[:.]/g, "-")}.md`);
  writeFileSync(file, lines.join("\n"));
  return file;
}

// ---- 回す ----
async function main() {
  const runs = [];
  let reason = "";
  log(`始めた：${IDEA}、最大 ${MAX_RUNS} セッション${Number.isFinite(LAST_STEP) ? `、ステップ ${LAST_STEP} まで` : ""}${BUNDLE > 1 ? `、${BUNDLE} ステップずつ束ねる` : ""}${SLEEP_WHEN_DONE ? "、終わったらスリープ" : ""}${DRY ? "（試し）" : ""}`);
  while (true) {
    if (runs.length >= MAX_RUNS) {
      reason = `決めたセッションの数（${MAX_RUNS}）を回した`;
      break;
    }
    const decisions = openDecisions();
    const blocked = blockedSteps(decisions);
    const group = nextGroup(readSteps(), blocked);
    if (!group) {
      const upTo = Number.isFinite(LAST_STEP) ? `ステップ ${LAST_STEP} まで` : "";
      reason = Object.keys(blocked).length ? `${upTo}残りのステップがない（止めた流れ：${Object.keys(blocked).join("、")}）` : `${upTo}${upTo ? "を" : "ステップを"}回し終えた`;
      break;
    }
    const target = sessionFor(group);
    const label = groupLabel(group);
    const key = group[0].no; // 失敗の数は、束の最初の番号で数える
    log(`ステップ ${label}（${group.map((s) => s.title).join(" ／ ")}）を ${target.name ?? target.resumeKey} で${target.resumeKey ? "続ける" : "始める"}`);
    if (DRY) {
      runs.push({ step: label, name: target.name ?? target.resumeKey, kind: "dry-run", line: target.resumeKey ? "続けるはず" : "始めるはず" });
      state.done.push(...group.map((s) => s.no)); // 試しでは、次のステップを見るために済んだことにする（state は書かない）
      continue;
    }

    let out;
    try {
      out = await runSession({ ...target, prompt: promptFor(group, decisions), onLimitWait, log });
    } catch (e) {
      out = { kind: "error", detail: e.message };
    }
    const parsed = out.kind === "ok" ? parseReply(out.result) : { status: "stopped" };
    const run = { step: label, ...out, ...parsed };
    delete run.result;
    runs.push(run);
    log(`ステップ ${label}：${out.kind} ${parsed.line || out.detail || ""}`);

    if (out.kind === "limit") {
      reason = `利用の上限から戻れなかった（${out.detail ?? "?"}）`;
      break;
    }
    const sessionName = target.name ?? target.resumeKey;
    if (["done", "next", "awaiting"].includes(parsed.status)) {
      // PR を一本扱い終えたセッションは、次から続けない（人の確かめの指摘は、窓口が --resume で渡す）
      state.finished.push(sessionName);
      saveState();
    }
    if (parsed.status === "done") {
      state.done.push(...group.map((s) => s.no));
      delete fails[key];
      saveState();
    } else if (parsed.status === "next") {
      delete fails[key]; // 同じステップを、次のループで新しいセッションで続ける
    } else if (parsed.status === "awaiting") {
      // 要件の PR と要件を閉じる PR は人が見てからマージする。次はその上に作るので、ここで止める
      reason = `ステップ ${label} の PR が、人の確かめ待ち（${parsed.line}）`;
      break;
    } else if (parsed.status === "blocked") {
      for (const s of group) blockedThisRun[s.no] = parsed.line || "人の判断";
    } else {
      fails[key] = (fails[key] ?? 0) + 1;
      if (fails[key] >= MAX_SAME_STEP_FAILS) {
        reason = `ステップ ${label} が ${MAX_SAME_STEP_FAILS} 回続けて終わらなかった（${out.detail || parsed.line || "?"}）`;
        break;
      }
    }
  }

  if (DRY) {
    for (const r of runs) console.log(`ステップ ${r.step}（${r.name}）：${r.line}`);
    console.log(`止まる理由：${reason}`);
    const w = wakeTimersAllowed();
    const u = personUsing(IDLE_MIN);
    console.log(`スリープ解除タイマー：${w.allowed ? "使える" : `使えない（AC の値 ${w.ac}）`}。人が使っているとみなすか：${u.using}（${u.why}、${idleSeconds()} 秒）`);
    return;
  }

  let sleepNote = "";
  const using = personUsing(IDLE_MIN);
  if (SLEEP_WHEN_DONE) {
    if (!using.using) sleepNote = `スリープした（${using.why}）`;
    else if (using.why === "触ってからの時間が読めない") sleepNote = "触ってからの時間が読めないので、スリープしなかった";
    else sleepNote = `報告を書いたときは人が使っていた（${using.why}）。触らなくなったらスリープする`;
  }
  const report = writeReport(runs, reason, openDecisions(), sleepNote);
  log(`止めた：${reason}。報告：${report}`);
  console.log(report);
  if (!SLEEP_WHEN_DONE) return;
  // 人が使っている（読めないときも含む）間はスリープしない。使わなくなるまで待つ
  for (let u = using; u.using; u = personUsing(IDLE_MIN)) {
    if (u.why === "触ってからの時間が読めない") {
      log("触ってからの時間が読めないので、スリープしない");
      return;
    }
    await new Promise((r) => setTimeout(r, 5 * 60_000));
  }
  log("スリープする");
  stopAwake();
  sleepNow();
}

if (!DRY) {
  unscheduleWake(); // 前の回が落ちて残した起こすタスクを消す
  stopAwake = keepAwake();
}
try {
  await main();
} catch (e) {
  log(`落ちた：${e.stack ?? e.message}`);
  process.exitCode = 1;
} finally {
  stopAwake();
  if (!DRY) unscheduleWake();
}
