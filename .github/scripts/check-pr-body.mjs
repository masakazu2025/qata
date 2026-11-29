// 作業者の PR の説明に決まった節があるかと、ブランチの名前を確かめる。
// 使い方：PR_BODY に PR の説明、PR_BRANCH にブランチの名前を入れて、node .github/scripts/check-pr-body.mjs を回す。
// 作業者のブランチ（agent/・server/・web/ で始まる）の PR だけに掛ける。

const body = process.env.PR_BODY ?? "";
const branch = process.env.PR_BRANCH ?? "";
const problems = [];

if (branch && !/^(agent|server|web)\/\d+-[a-z0-9-]+$/.test(branch)) {
  problems.push(`ブランチの名前を「<アプリ>/<要件の issue の番号>-<短い名前>」にする（今：${branch}）`);
}

if (!/\bRefs #\d+/.test(body)) problems.push("要件の issue を `Refs #<番号>` で書く");
if (/\b(Closes|Close|Closed|Fixes|Fix|Fixed|Resolves|Resolve|Resolved) #\d+/i.test(body)) {
  problems.push("`Closes` などは書かない（一つの要件に PR が何本も付くので、要件の issue はリードが閉じる）");
}

const SECTIONS = ["受け持った範囲", "設計の図や表", "要件の段への提案", "動かし方", "足した ADR"];
for (const s of SECTIONS) {
  if (!new RegExp(`^##\\s+${s}\\s*$`, "m").test(body)) problems.push(`節「## ${s}」を置く（書くことがなければ「なし」）`);
}

if (problems.length) {
  console.error("PR の説明に足りないものがある:");
  for (const p of problems) console.error(`- ${p}`);
  process.exit(1);
}
console.log("PR の説明に、決まった節がそろっている");
