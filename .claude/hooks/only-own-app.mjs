// 担当の Agent が、自分のアプリのフォルダの外を直さないようにするフック（PreToolUse）。
// 使い方：node only-own-app.mjs <アプリの名前>   例：node only-own-app.mjs agent
// 直そうとしたファイルが apps/<アプリの名前>/ と、仕様書の docs/spec/<アプリの名前>/ の下になければ、終了コード 2 で止める。

import { readFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";

const app = process.argv[2];
const input = JSON.parse(readFileSync(0, "utf8"));
const target = input.tool_input?.file_path ?? input.tool_input?.notebook_path;

if (!app || !target) {
  process.exit(0);
}

// 担当は worktree で動くので、作業場所の根（cwd）からの位置で確かめる
const root = input.cwd ?? process.cwd();
const relative = path.relative(root, path.resolve(root, target)).split(path.sep).join("/");

if (relative.startsWith(`apps/${app}/`) || relative.startsWith(`docs/spec/${app}/`)) {
  process.exit(0);
}

// 一時フォルダ（動作確認の使い捨てのファイル）は、リポジトリの外なので許す
const absolute = path.resolve(root, target);
const temp = path.relative(os.tmpdir(), absolute);
if (temp !== "" && !temp.startsWith("..") && !path.isAbsolute(temp)) {
  process.exit(0);
}

console.error(
  `qata-${app} の担当が直せるのは apps/${app}/ と docs/spec/${app}/ の中だけです（直そうとしたもの：${relative}）。` +
    "要件・契約・ほかのアプリを直したいときは、直さずに、リードへの報告にまとめてください。",
);
process.exit(2);
