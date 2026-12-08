// 設計の図や表の番号と、テストの対応を確かめる。
// 使い方：node .github/scripts/check-design-ids.mjs <アプリ>   例：node .github/scripts/check-design-ids.mjs agent
//
// * apps/<アプリ>/docs/design/*.md（README.md を除く）にある番号が、どれもテストから指されているか
// * テストが指している番号が、図や表にあるか
// 番号の形は <機能の略>-<図や表の略>-<二桁の連番>（例：SHOT-CAUSE-03）。スキル design-models を参照。
// 図や表がまだ一つもないアプリでは、何もせずに通す。

import { readdirSync, readFileSync, statSync, existsSync } from "node:fs";
import path from "node:path";

const app = process.argv[2];
if (!app) {
  console.error("使い方: node .github/scripts/check-design-ids.mjs <アプリ>");
  process.exit(2);
}

const appDir = path.join("apps", app);
const designDir = path.join(appDir, "docs", "design");
const ID = /\b[A-Z][A-Z0-9]*-[A-Z][A-Z0-9]*-\d{2}\b/g;
const TEST_DIRS = ["tests", "e2e", "src", "internal", "cmd"];
const TEST_FILE = /(^test_.*\.py$|_test\.py$|_test\.go$|\.test\.[cm]?[jt]sx?$|\.spec\.[cm]?[jt]sx?$)/;

function walk(dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap((name) => {
    if (name === "node_modules" || name === ".venv" || name.startsWith(".")) return [];
    const p = path.join(dir, name);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

const designFiles = walk(designDir).filter((f) => f.endsWith(".md") && path.basename(f) !== "README.md");
if (designFiles.length === 0) {
  console.log(`${app}: 設計の図や表がまだないので、確かめない`);
  process.exit(0);
}

const defined = new Map(); // 番号 → ファイル
for (const f of designFiles) {
  for (const id of readFileSync(f, "utf8").match(ID) ?? []) {
    if (!defined.has(id)) defined.set(id, f);
  }
}

const referenced = new Map(); // 番号 → テストのファイル
for (const d of TEST_DIRS) {
  for (const f of walk(path.join(appDir, d)).filter((f) => TEST_FILE.test(path.basename(f)))) {
    for (const id of readFileSync(f, "utf8").match(ID) ?? []) {
      if (!referenced.has(id)) referenced.set(id, f);
    }
  }
}

const unreferenced = [...defined.keys()].filter((id) => !referenced.has(id)).sort();
const undefinedIds = [...referenced.keys()].filter((id) => !defined.has(id)).sort();

for (const id of unreferenced) console.error(`テストから指されていない番号: ${id}（${defined.get(id)}）`);
for (const id of undefinedIds) console.error(`図や表にない番号を、テストが指している: ${id}（${referenced.get(id)}）`);

if (unreferenced.length || undefinedIds.length) process.exit(1);
console.log(`${app}: 図や表の番号 ${defined.size} 個が、すべてテストから指されている`);
