// 決まり・設計の図や表・契約・製品ドキュメントの行数が、上限を超えていないかを確かめる。
// 上限は .github/rule-limits.json にだけ書く（決まりの文には数を写さない）。
// 使い方：node .github/scripts/check-rule-size.mjs（リポジトリの根で回す）
import { readdirSync, readFileSync, statSync } from "node:fs";

const { limits } = JSON.parse(readFileSync(".github/rule-limits.json", "utf8"));

// glob の形：`*` はフォルダ名かファイル名の一部、`**/` は何段のフォルダでも（0 段も）
const toRegExp = (glob) => {
  let re = "";
  for (let i = 0; i < glob.length; i++) {
    if (glob.startsWith("**/", i)) {
      re += "(?:.*/)?";
      i += 2;
    } else if (glob[i] === "*") re += "[^/]*";
    else re += glob[i].replace(/[.+?^${}()|[\]\\]/, "\\$&");
  }
  return new RegExp(`^${re}$`);
};

const SKIP = new Set([".git", "node_modules", "local", ".venv", "worktrees"]);
function walk(dir, out = []) {
  for (const n of readdirSync(dir)) {
    if (SKIP.has(n)) continue;
    const p = dir === "." ? n : `${dir}/${n}`;
    if (statSync(p).isDirectory()) walk(p, out);
    else if (n.endsWith(".md")) out.push(p);
  }
  return out;
}
const lines = (p) => {
  const s = readFileSync(p, "utf8");
  return s === "" ? 0 : s.replace(/\n$/, "").split("\n").length;
};

const files = walk(".");
let failed = false;
for (const { glob, max, why } of limits) {
  const re = toRegExp(glob);
  for (const f of files.filter((f) => re.test(f))) {
    const n = lines(f);
    if (n > max) failed = true;
    console.log(`${String(n).padStart(4)} / ${max}  ${f}${n > max ? `  超えた（${why}）` : ""}`);
  }
}
if (failed) {
  console.error(
    "行数の上限を超えたファイルがある。持ち主が、分ける・スキルに逃がす・消すを先に考える。" +
      "リードは決まりのレビュアー（qata-rules-reviewer）に見せる（.claude/lead/rules-upkeep.md）",
  );
  process.exit(1);
}
console.log("みな上限の内に収まっている（.github/rule-limits.json）");
