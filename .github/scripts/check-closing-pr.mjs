// 要件の issue を閉じる PR（説明に `Closes #N` があるもの）に、振り返り（「決まりの見直し」の節があるもの）と、
// 製品ドキュメントの変更（DOCS_FROZEN の間は求めない）がそろっているかを確かめる（.claude/lead/README.md の「一回りの流れ」）。
// 使い方：PR_BODY に PR の説明、CHANGED に PR で変わったファイルの一覧（改行で区切る）を入れて回す。
import { existsSync, readFileSync } from "node:fs";

const body = process.env.PR_BODY ?? "";
const branch = process.env.PR_BRANCH ?? "";
const changed = (process.env.CHANGED ?? "").split("\n").map((s) => s.trim()).filter(Boolean);

// 要件を閉じる PR は、製品ドキュメントの作業者のブランチ（docs/<要件の issue の番号>-<短い名前>）から出る。
// 人の判断の issue などを決まりの PR で閉じるときは確かめない
// 製品ドキュメントを止めている間（docs/README.md）は、リードの retro/<番号>- のブランチから出し、docs/ の変更は求めない
const DOCS_FROZEN = false;
const closingBranch = DOCS_FROZEN ? /^(docs|retro)\/\d+-/ : /^docs\/\d+-/;
if (!closingBranch.test(branch) || !/\b(Closes|Close|Closed|Fixes|Fix|Fixed|Resolves|Resolve|Resolved) #\d+/i.test(body)) {
  console.log("要件の issue を閉じる PR（docs/<番号>- か retro/<番号>- のブランチで Closes のあるもの）ではないので、確かめない");
  process.exit(0);
}

const problems = [];
if (!DOCS_FROZEN && !changed.some((p) => p.startsWith("docs/"))) {
  problems.push("要件の issue を閉じる PR には、製品ドキュメント（docs/）の変更を入れる（製品ドキュメントの作業者 qata-docs）");
}
const retros = changed.filter((p) => /^retrospectives\/\d{4}-[^/]+\.md$/.test(p) && existsSync(p));
if (retros.length === 0) {
  problems.push("要件の issue を閉じる PR には、振り返り（retrospectives/<要件の番号>-<短い名前>.md）を入れる（リードが同じブランチに足す）");
}
for (const p of retros) {
  if (!/^##\s+決まりの見直し\s*$/m.test(readFileSync(p, "utf8"))) {
    problems.push(`振り返りに「## 決まりの見直し」の節を置く（決まりのレビュアーの指摘をどう片づけたか）：${p}`);
  }
}
if (problems.length) {
  console.error("要件の issue を閉じる PR に、足りないものがある:");
  for (const p of problems) console.error(`- ${p}`);
  process.exit(1);
}
console.log(`${DOCS_FROZEN ? "" : "製品ドキュメントの変更と、"}振り返りの「決まりの見直し」の節がある：${retros.join("、")}`);
