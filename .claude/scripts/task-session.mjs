// 窓口のセッションが、仕事一つのために新しいセッション（仕事のセッション）を立てる。
// 使い方：
//   node .claude/scripts/task-session.mjs --name <名前> --prompt-file <頼むことのファイル>
//   node .claude/scripts/task-session.mjs --resume <名前かセッションの ID> --prompt-file <答えのファイル>
//   node .claude/scripts/task-session.mjs --remove <名前>
// セッションごとに worktree（.claude/worktrees/task-<名前>/）を作ってそこで起動する。同時に何本立ててもぶつからないため。
// 経過は local/sessions/<名前>.jsonl に、名前・ID・worktree の対応は local/sessions/<名前>.json に書き、
// 標準出力には ID と最後の返答だけを出す。決まりは .claude/lead/sessions.md にある。
import { execFileSync, spawn } from "node:child_process";
import { createWriteStream, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

// リポジトリの根（このファイルの二つ上）。ドライブ名は大文字にして起動する（vitest と worktree のため）
const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..").replace(/^[a-z]:/, (d) => d.toUpperCase());
const SESSIONS = join(ROOT, "local", "sessions");
mkdirSync(SESSIONS, { recursive: true });

const args = process.argv.slice(2);
const opt = (k) => {
  const i = args.indexOf(k);
  return i >= 0 ? args[i + 1] : undefined;
};
const fail = (msg, code = 2) => {
  console.error(msg);
  process.exit(code);
};
const git = (...a) => execFileSync("git", ["-C", ROOT, ...a], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });

const recordPath = (name) => join(SESSIONS, `${name}.json`);
const readRecord = (name) => JSON.parse(readFileSync(recordPath(name), "utf8"));
const writeRecord = (rec) => writeFileSync(recordPath(rec.name), JSON.stringify(rec, null, 2) + "\n");
const alive = (pid) => {
  if (!pid) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
};
// 名前か ID から、記録を引く
const findRecord = (key) => {
  if (existsSync(recordPath(key))) return readRecord(key);
  for (const f of readdirSync(SESSIONS).filter((f) => f.endsWith(".json"))) {
    const rec = JSON.parse(readFileSync(join(SESSIONS, f), "utf8"));
    if (rec.sessionId === key) return rec;
  }
  return undefined;
};

// --remove：worktree を消す（変更が残っていれば git が断る）
const removeName = opt("--remove");
if (removeName) {
  const rec = findRecord(removeName) ?? fail(`記録がない：${removeName}`);
  if (alive(rec.pid)) fail(`まだ動いている（pid ${rec.pid}）`);
  if (rec.worktree === ROOT) fail("本体の作業フォルダは消さない（worktree を分ける前のセッション）");
  if (existsSync(rec.worktree)) git("worktree", "remove", rec.worktree);
  writeRecord({ ...rec, removed: new Date().toISOString(), pid: undefined });
  console.log(`消した：${rec.worktree}`);
  process.exit(0);
}

const name = opt("--name");
const resumeKey = opt("--resume");
const promptFile = opt("--prompt-file");
if (!promptFile || (!name && !resumeKey)) fail("--prompt-file と、--name か --resume のどちらかが要る（消すときは --remove）");
if (name && !/^[a-z0-9][a-z0-9-]*$/.test(name)) fail("名前は英小文字・数字・- だけにする");

let rec;
if (resumeKey) {
  rec = findRecord(resumeKey);
  // worktree を分ける前（2026-11-29 まで）に本体の作業フォルダで立てたセッションは、記録がないので本体で続ける
  if (!rec && /^[0-9a-f-]{36}$/.test(resumeKey)) rec = { name: resumeKey, worktree: ROOT, sessionId: resumeKey, legacy: true };
  if (!rec?.sessionId) fail(`続ける記録がない：${resumeKey}（local/sessions/<名前>.json）`);
  if (rec.removed || !existsSync(rec.worktree)) fail(`worktree がもうない：${rec.worktree}`);
  if (alive(rec.pid)) fail(`同じセッションがまだ動いている（pid ${rec.pid}）。終わってから続ける`);
} else {
  if (existsSync(recordPath(name))) fail(`同じ名前の記録がある：${recordPath(name)}。別の名前にする`);
  const worktree = join(ROOT, ".claude", "worktrees", `task-${name}`);
  try {
    git("fetch", "--quiet", "origin", "main");
  } catch {
    console.error("origin から main を取れなかった。手元の origin/main から切る");
  }
  git("worktree", "add", "--detach", worktree, "origin/main");
  rec = { name, worktree, created: new Date().toISOString() };
  writeRecord(rec);
}

// 足す決まり：仕事のセッションの決まり、リードの決まり、このセッションの場所
const lead = join(ROOT, ".claude", "lead");
const systemPrompt = [
  readFileSync(join(lead, "task-session.md"), "utf8"),
  readFileSync(join(lead, "README.md"), "utf8"),
  `# このセッションの場所\n\n* 本体の作業フォルダ：${ROOT}\n* このセッションの worktree：${rec.worktree}\n* 名前：${rec.name}\n`,
].join("\n\n");
const systemFile = join(SESSIONS, `${rec.name}.system.md`);
writeFileSync(systemFile, systemPrompt);

const cliArgs = [
  "-p",
  "--output-format", "stream-json",
  "--verbose",
  "--permission-mode", "auto",
  "--append-system-prompt-file", systemFile,
];
if (resumeKey) cliArgs.push("--resume", rec.sessionId);
else cliArgs.push("--name", name);

const logName = rec.name;
const log = createWriteStream(join(SESSIONS, `${logName}.jsonl`), { flags: "a" });

const child = spawn("claude", cliArgs, { cwd: rec.worktree, stdio: ["pipe", "pipe", "inherit"] });
writeRecord({ ...rec, pid: child.pid });
child.stdin.end(readFileSync(promptFile, "utf8"));

let buf = "";
// 最後の返答のあとに、num_turns が 0 で result が空の result 行が出ることがある（--resume のときなど）。
// そのため、result が空でない result 行の最後を返答とし、空のものは別に覚えておく
let result;
let lastEmpty;
child.stdout.on("data", (chunk) => {
  log.write(chunk);
  buf += chunk;
  let nl;
  while ((nl = buf.indexOf("\n")) >= 0) {
    const line = buf.slice(0, nl);
    buf = buf.slice(nl + 1);
    try {
      const ev = JSON.parse(line);
      if (ev.type === "result") {
        if (typeof ev.result === "string" && ev.result.trim() !== "") result = ev;
        else lastEmpty = ev;
      }
    } catch {}
  }
});

child.on("close", (code) => {
  log.end();
  const sessionId = result?.session_id ?? lastEmpty?.session_id ?? rec.sessionId;
  writeRecord({ ...rec, sessionId, pid: undefined });
  if (!result && lastEmpty) {
    console.error(`中身のある返答がなく、空の result だけが返った（終了コード ${code}）。ログ：local/sessions/${logName}.jsonl`);
    console.log(`name: ${rec.name}  session_id: ${lastEmpty.session_id}`);
    console.log(`cost_usd: ${lastEmpty.total_cost_usd ?? "?"}  turns: ${lastEmpty.num_turns ?? "?"}  is_error: ${lastEmpty.is_error}`);
    console.log("----");
    console.log("（空の返答）");
    process.exit(1);
  }
  if (!result) fail(`結果が返らなかった（終了コード ${code}）。ログ：local/sessions/${logName}.jsonl`, 1);
  console.log(`name: ${rec.name}  session_id: ${result.session_id}`);
  console.log(`cost_usd: ${result.total_cost_usd ?? "?"}  turns: ${result.num_turns ?? "?"}  is_error: ${result.is_error}`);
  console.log("----");
  console.log(result.result ?? "");
  if (result.is_error) process.exit(1);
});
