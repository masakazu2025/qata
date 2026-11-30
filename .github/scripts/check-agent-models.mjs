// 担当の定義（.claude/agents/*.md）の frontmatter に `model:` があり、値が決めたものかを確かめる。
// 分け方と理由は .claude/lead/rules-upkeep.md の「担当のモデル」にある。
// 使い方：node .github/scripts/check-agent-models.mjs（リポジトリの根で回す）
import { readdirSync, readFileSync } from "node:fs";

const ALLOWED = ["opus", "sonnet"];
const DIR = ".claude/agents";
const bad = [];

for (const n of readdirSync(DIR).filter((f) => f.endsWith(".md"))) {
  const text = readFileSync(`${DIR}/${n}`, "utf8").replace(/\r\n/g, "\n");
  const head = text.match(/^---\n([\s\S]*?)\n---\n/);
  const model = head?.[1].match(/^model:\s*(\S+)\s*$/m)?.[1];
  if (!model) bad.push(`${DIR}/${n}：model がない`);
  else if (!ALLOWED.includes(model)) bad.push(`${DIR}/${n}：model が ${model}（${ALLOWED.join(" か ")} にする）`);
}

if (bad.length) {
  console.log(bad.join("\n"));
  process.exit(1);
}
console.log("担当の定義の model：みな決めた値");
