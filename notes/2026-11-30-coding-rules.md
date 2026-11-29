# 指示：コーディングの決まりに、今のコードと設定を合わせる（2026-11-30）

要件の外の仕事。38 段を人がいない間に回し続けても崩れないように、コーディングの決まりを足した。三つのアプリの作業者に、自分のアプリの設定と今のコードを、それに合わせてもらう。ステップ 1 の要件に入る前に片づける。

## 読むもの

* [coding-rules.md](../.claude/skills/worker-flow/coding-rules.md)（命名・lint と型・大きさ・エラー・ログ・DB の移行・PR の大きさ）
* [app-structure.md](../.claude/skills/worker-flow/app-structure.md) の「import の向き」「設計の型」と、自分のアプリの節
* 数は [.github/rule-limits.json](../.github/rule-limits.json) の `code`

## 三つのアプリに共通して頼むこと

1. **lint と型**：coding-rules.md の「lint と型」のとおりに設定する。今のコードが新しい規則で落ちるところは、この PR の中で直す。振る舞いは変えない（テストの期待を変えない）。場所ごとに外すものは、理由のコメントを添える
2. **import の向き**：app-structure.md の「import の向き」を、今あるフォルダの分だけ設定にする（まだないフォルダの決まりは、作る PR で足す）。回すコマンドを `README.md` の確認に足す
3. **大きさ**：`python -I .github/scripts/check_code_size.py <アプリ> --strict` が通るまで、今のファイルと関数を分ける。分け方は app-structure.md に合わせる。テストは同じ形の並びをパラメータでまとめる。`size-exempt` で外すのは、分けられない理由があるときだけ
4. **エラーとログ**：エラーを契約のコードに変える表が一か所か確かめ、二か所以上なら一か所に寄せる。ログは coding-rules.md の「ログ」の形にそろえる（`log.py` を置き、今あるログをそこへ寄せ、口で文脈を入れる。今ある文脈は操作の名前くらいでよい）
5. **ADR**：app-structure.md の「設計の型」のうち、今のコードでもう使っている型（エラーの扱い・組み立て・同期と非同期）を、そのアプリでどう当てはめているかを ADR に書く。まだ使っていない型は、初めて使う要件で書く
6. **名前**：今ある名前で coding-rules.md の「命名」から外れているものは、この PR では直さない（触るときに直す）。lint の `N` で落ちるものだけ直し、契約に響くものは直さずに報告に書く

* `.github/` は直さない（リードの受け持ち）。CI の手順に足すもの（import の向きのコマンドなど）は、報告の「止まった理由」に一行で書く。リードがマージの前に、CI の手順と `code.enforce` を同じ PR に足す
* ブランチは `<アプリ>/coding-rules`。PR の説明は、`Refs` の代わりに一行 `指示：notes/2026-11-30-coding-rules.md` を書き、ほかの節はスキル worker-flow のとおり（設計の図や表・要件の段への提案は、なければ「なし」）

## アプリごと

* **qata-server**：`agent.py` は、app-structure.md の「移すとき」でステップ 1 に置いていた `agent/` への移しを、この PR で先にしてよい（大きさの上限を超えているため）。移すだけのコミットを先に置く。`tests/test_agent.py`・`tests/test_app.py` も、ソースと同じ分け方に分ける。非同期の処理には `ASYNC` の規則が掛かる
* **qata-agent**：Windows の API（ctypes・pywinauto など）は、まだ `windows/` がないので、今 import しているファイルだけを ruff の `TID251` の外しに置く（ステップ 1 で `windows/` に移すときに狭める）。`subprocess` の `shell=True` は `S` で落とす（外さない）
* **qata-web**：コードはまだ土台だけ。設定（typescript-eslint の `strictTypeChecked`・`naming-convention`・部品のファイルの名前・`complexity`・`max-lines-per-function`・`max-params`・import の制限）を入れる。数は eslint の設定が `.github/rule-limits.json` を読んで使い、写さない。機械で作るファイル（`src/routeTree.gen.ts`、`src/api/*.gen.ts`）は外す
