// 窓口のセッションが、仕事一つのために新しいセッション（仕事のセッション）を立てる。
// 使い方：
//   node .claude/scripts/task-session.mjs --name <名前> --prompt-file <頼むことのファイル>
//   node .claude/scripts/task-session.mjs --resume <セッションの ID> --prompt-file <答えのファイル>
// 経過は local/sessions/<名前か ID>.jsonl に書き出し、標準出力には ID と最後の返答だけを出す。
import { spawn } from "node:child_process";
import { createWriteStream, mkdirSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

// リポジトリの根（このファイルの二つ上）。ドライブ名は大文字にして起動する（vitest と worktree のため）
const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..").replace(/^[a-z]:/, (d) => d.toUpperCase());

const args = process.argv.slice(2);
const opt = (k) => {
  const i = args.indexOf(k);
  return i >= 0 ? args[i + 1] : undefined;
};
const name = opt("--name");
const resume = opt("--resume");
const promptFile = opt("--prompt-file");
if (!promptFile || (!name && !resume)) {
  console.error("--prompt-file と、--name か --resume のどちらかが要る");
  process.exit(2);
}

const cliArgs = [
  "-p",
  "--output-format", "stream-json",
  "--verbose",
  "--permission-mode", "auto",
  "--append-system-prompt-file", join(ROOT, ".claude", "task-session.md"),
];
if (resume) cliArgs.push("--resume", resume);
else cliArgs.push("--name", name);

const logDir = join(ROOT, "local", "sessions");
mkdirSync(logDir, { recursive: true });
const log = createWriteStream(join(logDir, `${name ?? resume}.jsonl`), { flags: "a" });

const child = spawn("claude", cliArgs, { cwd: ROOT, stdio: ["pipe", "pipe", "inherit"] });
child.stdin.end(readFileSync(promptFile, "utf8"));

let buf = "";
let result;
child.stdout.on("data", (chunk) => {
  log.write(chunk);
  buf += chunk;
  let nl;
  while ((nl = buf.indexOf("\n")) >= 0) {
    const line = buf.slice(0, nl);
    buf = buf.slice(nl + 1);
    try {
      const ev = JSON.parse(line);
      if (ev.type === "result") result = ev;
    } catch {}
  }
});

child.on("close", (code) => {
  log.end();
  if (!result) {
    console.error(`結果が返らなかった（終了コード ${code}）。ログ：local/sessions/${name ?? resume}.jsonl`);
    process.exit(1);
  }
  console.log(`session_id: ${result.session_id}`);
  console.log(`cost_usd: ${result.total_cost_usd ?? "?"}  turns: ${result.num_turns ?? "?"}  is_error: ${result.is_error}`);
  console.log("----");
  console.log(result.result ?? "");
  if (result.is_error) process.exit(1);
});
