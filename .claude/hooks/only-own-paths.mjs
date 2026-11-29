// 担当の Agent が、受け持つフォルダの外を直さないようにするフック（PreToolUse）。
// 使い方：node only-own-paths.mjs <フォルダ>...   例：node only-own-paths.mjs ideas/ requirements/
// 直そうとしたファイルが、渡したフォルダのどれの下にもなければ、終了コード 2 で止める。
// アプリの作業者は only-own-app.mjs を使う。

import { readFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";

const prefixes = process.argv.slice(2).map((p) => (p.endsWith("/") ? p : `${p}/`));
const input = JSON.parse(readFileSync(0, "utf8"));
const target = input.tool_input?.file_path ?? input.tool_input?.notebook_path;

if (prefixes.length === 0 || !target) {
  process.exit(0);
}

// 担当は worktree で動くので、作業場所の根（cwd）からの位置で確かめる
const root = input.cwd ?? process.cwd();
const absolute = path.resolve(root, target);
const relative = path.relative(root, absolute).split(path.sep).join("/");

if (prefixes.some((p) => relative.startsWith(p))) {
  process.exit(0);
}

// 一時フォルダ（下書きなどの使い捨てのファイル）は、リポジトリの外なので許す
const temp = path.relative(os.tmpdir(), absolute);
if (temp !== "" && !temp.startsWith("..") && !path.isAbsolute(temp)) {
  process.exit(0);
}

console.error(
  `この担当が直せるのは ${prefixes.join("・")} の中だけです（直そうとしたもの：${relative}）。` +
    "ほかを直したいときは、直さずに、リードへの報告にまとめてください。",
);
process.exit(2);
