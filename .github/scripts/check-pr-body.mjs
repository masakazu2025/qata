// 作業者の PR の説明に決まった節があるかと、ブランチの名前を確かめる。
// 使い方：PR_BODY に PR の説明、PR_BRANCH にブランチの名前を入れて、node .github/scripts/check-pr-body.mjs を回す。
// 作業者のブランチ（agent/・server/・web/ で始まる）の PR だけに掛ける。
// 要件の外の仕事（決まりに合わせる直しなど）は、ブランチを <アプリ>/<短い名前>（数字で始めない）にし、
// `Refs #<番号>` の代わりに `指示：notes/<ファイル>.md` を書く。
import { existsSync } from "node:fs";

const body = process.env.PR_BODY ?? "";
const branch = process.env.PR_BRANCH ?? "";
const problems = [];

const forRequirement = /^(agent|server|web)\/\d+-[a-z0-9-]+$/.test(branch);
const outsideRequirement = /^(agent|server|web)\/[a-z][a-z0-9-]*$/.test(branch);
if (branch && !forRequirement && !outsideRequirement) {
  problems.push(
    `ブランチの名前を「<アプリ>/<要件の issue の番号>-<短い名前>」（要件の外の仕事なら「<アプリ>/<短い名前>」）にする（今：${branch}）`,
  );
}

if (outsideRequirement) {
  const m = body.match(/^指示：(notes\/\S+\.md)\s*$/m);
  if (!m) problems.push("要件の外の仕事は、指示のファイルを `指示：notes/<ファイル>.md` で書く");
  else if (!existsSync(m[1])) problems.push(`指示のファイルがない（${m[1]}）`);
} else if (!/\bRefs #\d+/.test(body)) {
  problems.push("要件の issue を `Refs #<番号>` で書く");
}
if (/\b(Closes|Close|Closed|Fixes|Fix|Fixed|Resolves|Resolve|Resolved) #\d+/i.test(body)) {
  problems.push("`Closes` などは書かない（一つの要件に PR が何本も付くので、要件の issue はリードが閉じる）");
}

const SECTIONS = ["受け持った範囲", "仕様書", "設計の図や表", "実装中に気づいたこと", "要件の段への提案", "動かし方", "足した ADR"];
for (const s of SECTIONS) {
  if (!new RegExp(`^##\\s+${s}\\s*$`, "m").test(body)) problems.push(`節「## ${s}」を置く（書くことがなければ「なし」）`);
}

// リンクは GitHub の URL で書く（相対パスは PR のページから開けない）
const relative = [...body.matchAll(/\]\(([^)\s]+)\)/g)].map((m) => m[1]).filter((t) => !/^(https?:|#|mailto:)/.test(t));
if (relative.length) problems.push(`リンクを相対パスで書かず、GitHub の URL にする（${relative.slice(0, 3).join("、")}）`);

if (problems.length) {
  console.error("PR の説明に足りないものがある:");
  for (const p of problems) console.error(`- ${p}`);
  process.exit(1);
}
console.log("PR の説明に、決まった節がそろっている");
