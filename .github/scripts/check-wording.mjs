// 用語集（general）の「避ける言い方」の表にある言い方が、書いたものに出ていないかを知らせる。
// 決まりはスキル wording（.claude/skills/wording/SKILL.md）。知らせるだけで、落とさない。
// 見ないところ：アイディアの README の `## 人の言葉` の節（人の言葉をそのまま写す場所）、
// 「避ける言い方」の表そのもの、「」と `` で囲んだところ（言い方そのものを話すとき）、``` で囲んだコードの塊。
// 表の言い方は部分一致で探すので、一文字の言い方は前後を付けた形で表に書く（例：`MCP の口`）。
// 使い方（リポジトリの根で回す）：
//   node .github/scripts/check-wording.mjs          PR で足した行（BASE_REF との差分）と PR の説明（PR_BODY）
//   node .github/scripts/check-wording.mjs --all    git に入っている .md の全部
import { execFileSync } from "node:child_process";
import { appendFileSync, existsSync, readFileSync } from "node:fs";

const GLOSSARY = "docs/glossary/general.md";
const TABLE_HEADING = /^##\s+避ける言い方/;
const HUMAN_HEADING = /^##\s+人の言葉/;

// 「避ける言い方」の表：一列目の `` で囲んだものが探す言い方、二列目が使う言葉
function readRules() {
  if (!existsSync(GLOSSARY)) return [];
  const rules = [];
  let inTable = false;
  for (const line of readFileSync(GLOSSARY, "utf8").split("\n")) {
    if (/^#{1,2}\s/.test(line)) inTable = TABLE_HEADING.test(line);
    if (!inTable || !line.startsWith("|")) continue;
    const cells = line.split("|").slice(1, -1).map((c) => c.trim());
    if (cells.length < 2) continue;
    for (const [, phrase] of cells[0].matchAll(/`([^`]+)`/g)) rules.push({ phrase, use: cells[1] });
  }
  return rules;
}

// 行ごとに、見ない節（人の言葉・避ける言い方の表）の中かどうか
function skippedLines(text) {
  let skip = false;
  let fence = false;
  return text.split("\n").map((line) => {
    if (/^\s*```/.test(line)) { fence = !fence; return true; }
    if (fence) return true;
    if (/^#{1,2}\s/.test(line)) skip = HUMAN_HEADING.test(line) || TABLE_HEADING.test(line);
    return skip;
  });
}

// 「」と `` の中を消してから探す
const strip = (line) => line.replace(/`[^`]*`/g, "").replace(/「[^」]*」/g, "");

const rules = readRules();
const found = [];
function scan(where, text, onlyLines) {
  const skip = skippedLines(text);
  text.split("\n").forEach((line, i) => {
    if (skip[i] || (onlyLines && !onlyLines.has(i + 1))) return;
    const body = strip(line);
    for (const { phrase, use } of rules) if (body.includes(phrase)) found.push({ where, line: i + 1, phrase, use });
  });
}

const git = (...args) => execFileSync("git", args, { encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
const mdFiles = (list) => list.split("\n").filter((f) => f.endsWith(".md") && existsSync(f));

if (rules.length === 0) {
  console.log(`${GLOSSARY} に「避ける言い方」の表がないので、確かめない`);
} else if (process.argv.includes("--all")) {
  for (const f of mdFiles(git("-c", "core.quotepath=off", "ls-files"))) scan(f, readFileSync(f, "utf8"));
} else {
  const base = process.env.BASE_REF ? `origin/${process.env.BASE_REF}` : "origin/main";
  // 足した行の番号を、ファイルごとに集める
  const added = new Map();
  let file = null;
  for (const line of git("-c", "core.quotepath=off", "diff", "-U0", "--no-color", `${base}...HEAD`, "--", "*.md").split("\n")) {
    const f = line.match(/^\+\+\+ b\/(.+)$/);
    if (f) { file = f[1]; added.set(file, new Set()); continue; }
    const h = line.match(/^@@ -\S+ \+(\d+)(?:,(\d+))? @@/);
    if (h && file) {
      const start = Number(h[1]);
      const count = h[2] === undefined ? 1 : Number(h[2]);
      for (let n = start; n < start + count; n++) added.get(file).add(n);
    }
  }
  for (const [f, lines] of added) if (existsSync(f) && lines.size) scan(f, readFileSync(f, "utf8"), lines);
  if (process.env.PR_BODY) scan("PR の説明", process.env.PR_BODY.replace(/\r/g, ""));
}

const inCI = process.env.GITHUB_ACTIONS === "true";
for (const { where, line, phrase, use } of found) {
  const msg = `「${phrase}」は避ける言い方。使う言葉：${use}（スキル wording）`;
  if (inCI && where !== "PR の説明") console.log(`::warning file=${where},line=${line}::${msg}`);
  else console.log(`${inCI ? "::warning::" : ""}${where}:${line} ${msg}`);
}
console.log(`避ける言い方：${found.length} 件（知らせるだけで、落とさない）`);
if (inCI && process.env.GITHUB_STEP_SUMMARY) {
  appendFileSync(process.env.GITHUB_STEP_SUMMARY, `避ける言い方：${found.length} 件（スキル wording。知らせるだけで、落とさない）\n`);
}
