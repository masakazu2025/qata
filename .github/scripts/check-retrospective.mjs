// 要件の issue を閉じる PR（説明に `Closes #N` があるもの）に、振り返りがあり、「決まりの見直し」の節があるかを確かめる。
// 決まりは .claude/lead/rules-upkeep.md の「見直しのタイミング」にある。
// 使い方：PR_BODY に PR の説明、CHANGED に PR で変わったファイルの一覧（改行で区切る）を入れて回す。
import { existsSync, readFileSync } from "node:fs";

const body = process.env.PR_BODY ?? "";
const changed = (process.env.CHANGED ?? "").split("\n").map((s) => s.trim()).filter(Boolean);

if (!/\b(Closes|Close|Closed|Fixes|Fix|Fixed|Resolves|Resolve|Resolved) #\d+/i.test(body)) {
  console.log("要件の issue を閉じる PR ではないので、振り返りは確かめない");
  process.exit(0);
}

const retros = changed.filter((p) => /^retrospectives\/\d{4}-[^/]+\.md$/.test(p) && existsSync(p));
if (retros.length === 0) {
  console.error("要件の issue を閉じる PR には、振り返り（retrospectives/<要件の番号>-<短い名前>.md）を入れる");
  process.exit(1);
}
const missing = retros.filter((p) => !/^##\s+決まりの見直し\s*$/m.test(readFileSync(p, "utf8")));
if (missing.length) {
  console.error(`振り返りに「## 決まりの見直し」の節を置く（.claude/lead/rules-upkeep.md の「見直すこと」の 1〜3）：${missing.join("、")}`);
  process.exit(1);
}
console.log(`振り返りに「決まりの見直し」の節がある：${retros.join("、")}`);
