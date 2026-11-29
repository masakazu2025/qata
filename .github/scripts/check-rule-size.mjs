// 決まりのファイルと設計の図や表の行数が、上限を超えていないかを確かめる。
// 上限とその理由は .claude/lead/rules-upkeep.md の「行数の目安」にある。上限を変えるときは、両方を直す。
// 使い方：node .github/scripts/check-rule-size.mjs（リポジトリの根で回す）
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const LIMITS = [
  { label: "ルートの CLAUDE.md", max: 60, files: () => ["CLAUDE.md"] },
  { label: "apps/*/CLAUDE.md", max: 30, files: () => inDirs("apps", (d) => [join(d, "CLAUDE.md")]) },
  { label: ".claude/agents/*.md", max: 120, files: () => mdIn(".claude/agents") },
  { label: ".claude/skills/*/SKILL.md", max: 200, files: () => inDirs(".claude/skills", (d) => [join(d, "SKILL.md")]) },
  { label: ".claude/lead/*.md", max: 200, files: () => mdIn(".claude/lead") },
  { label: "apps/*/docs/design/*.md", max: 400, files: () => inDirs("apps", (d) => mdIn(join(d, "docs", "design"))) },
];

function inDirs(root, pick) {
  if (!existsSync(root)) return [];
  return readdirSync(root)
    .map((n) => join(root, n))
    .filter((p) => statSync(p).isDirectory())
    .flatMap(pick);
}
function mdIn(dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir)
    .filter((n) => n.endsWith(".md"))
    .map((n) => join(dir, n));
}
const lines = (p) => {
  const s = readFileSync(p, "utf8");
  return s === "" ? 0 : s.replace(/\n$/, "").split("\n").length;
};

let failed = false;
for (const { label, max, files } of LIMITS) {
  for (const f of files().filter((p) => existsSync(p))) {
    const n = lines(f);
    const mark = n > max ? "超えた" : "";
    if (n > max) failed = true;
    console.log(`${String(n).padStart(4)} / ${max}  ${f.split("\\").join("/")}  ${mark}`);
  }
}
if (failed) {
  console.error("行数の上限を超えたファイルがある。分ける・スキルに逃がす・消すを先に考える（.claude/lead/rules-upkeep.md）");
  process.exit(1);
}
console.log(`みな上限の内に収まっている（${LIMITS.map((l) => l.label).join("、")}）`);
