// PR の差分を確かめる（決まりは .claude/skills/worker-flow/coding-rules.md）。
// 使い方（リポジトリの根で）：BASE_REF=main node .github/scripts/check-pr-diff.mjs
//   手元では、origin/main を取り込んでから回す。BASE_REF を省くと main。
//
// * 差分の行数（足した行と消した行）が目安を超えたら知らせる。落とさない
// * マージした DB の移行（code.migrations）を、直したり消したりしていたら落とす
// 目安と場所は .github/rule-limits.json の code にだけ書く。
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

const { code } = JSON.parse(readFileSync(".github/rule-limits.json", "utf8"));
const base = `origin/${process.env.BASE_REF || "main"}`;
const git = (...args) => execFileSync("git", args, { encoding: "utf8" });

const toRegExp = (glob) => {
  let re = "";
  for (let i = 0; i < glob.length; i++) {
    if (glob.startsWith("**/", i)) {
      re += "(?:.*/)?";
      i += 2;
    } else if (glob.startsWith("**", i)) {
      re += ".*";
      i += 1;
    } else if (glob[i] === "*") re += "[^/]*";
    else re += glob[i].replace(/[.+?^${}()|[\]\\]/, "\\$&");
  }
  return new RegExp(`^${re}$`);
};
const skip = code.pr_diff_skip.map(toRegExp);

let total = 0;
for (const line of git("diff", "--numstat", `${base}...HEAD`).split("\n")) {
  const [added, deleted, file] = line.split("\t");
  if (!file || skip.some((re) => re.test(file))) continue;
  // バイナリは "-" になるので数えない
  total += (Number(added) || 0) + (Number(deleted) || 0);
}
const max = code.pr_diff_lines;
if (total > max) {
  console.log(
    `::warning::差分が ${total} 行で、目安の ${max} 行を超えた。分けられるなら分ける（coding-rules.md の「PR の大きさ」）`,
  );
} else {
  console.log(`差分は ${total} 行（目安 ${max} 行）`);
}

const migration = toRegExp(code.migrations);
const touched = git("diff", "--name-status", `${base}...HEAD`)
  .split("\n")
  .map((l) => l.split("\t"))
  .filter(([status, file]) => status && !status.startsWith("A") && migration.test(file));
if (touched.length) {
  console.error("マージした DB の移行は直さない。直すときは、新しい移行を足す:");
  for (const [status, file] of touched) console.error(`- ${status} ${file}`);
  process.exit(1);
}
