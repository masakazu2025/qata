# qata-web

qata のアプリの一つ。テストケースの確認・管理、実行、結果の閲覧。今できるのは、保存した手順の一覧・中身の表示・再生と、手順を作る・直す・名前を直す・消す。

qata の全体はルートの [README.md](../../README.md) に、決まりは [CLAUDE.md](CLAUDE.md) にある。

## 使い方

qata-web は、ビルドした画面のファイルを qata-server が配る。起動するのは qata-agent と qata-server だけ。

1. 一度だけ（と、qata-web を更新したとき）、このフォルダで画面のファイル（`dist`）を作る

   ```
   npm ci
   npm run build
   ```

2. qata-agent と qata-server を起動する
3. ブラウザで `http://127.0.0.1:8100/`（qata-server のポートを `--port` で変えたときは、そのポート）を開く

手順を作る・直すときは、手順の JSON（[procedure.schema.json](../../contracts/schemas/procedure.schema.json) の形）を書いて保存する。書き方は、作る画面と直す画面の中で読める。

再生を始めると、この端末で手順の操作（キー・タップ）がそのまま送られる。キーは前面のウィンドウ（このブラウザのことがある）に届く。手順の初めに、テストするアプリのウィンドウをタップする操作を置くと、そのウィンドウが前面になる。

## エラー

画面に出すエラーは、原因ごとの表を正にする：[設計の図や表のエラーの一覧](docs/design/README.md#エラーの一覧)。

## アーキテクチャ

qata-server の REST を呼ぶ SPA。画面を作る server は持たない。

| 部品                | 使うもの                                                                                  |
| ------------------- | ----------------------------------------------------------------------------------------- |
| 土台                | React＋Vite＋TypeScript（SPA）                                                            |
| 見た目              | Tailwind CSS＋shadcn/ui                                                                   |
| server とのやり取り | openapi-typescript＋openapi-fetch＋TanStack Query（型は qata-server の OpenAPI から作る） |
| 画面の切り替え      | TanStack Router（`src/routes` にファイルで置く。パスも検索条件も型で守る）                |

- フォルダの分け方と状態の持ち方は [docs/adr/0001](docs/adr/0001-folders-and-state.md)、画面の中の場所（URL の `#` の後ろ）は [docs/adr/0002](docs/adr/0002-hash-routing.md)
- shadcn/ui の部品は `npx shadcn add <部品>` で足す（[docs/adr/0004](docs/adr/0004-ui-parts.md)）
- TypeScript は 5.9。7.0 が出ているが、typescript-eslint は 6.0 まで、openapi-typescript は 5 までにしか対応していないため
- 設計の図や表は [docs/design/](docs/design/README.md)、判断の理由は [docs/adr/](docs/adr/README.md)

## 開発

Node 24 以上と npm を使う。

```
npm ci
npm run dev           # 画面を立ち上げる（/api は qata-server に中継する）
npm run gen:api       # 契約（openapi.yaml）から型を作り直す
npm run build         # 画面のファイルを dist に作る
npm run check         # 型チェック・lint・format・テストをまとめて回す
npm run e2e           # Playwright（初めは npx playwright install chromium でブラウザを入れる）
```

`npm run dev` の中継先は `http://127.0.0.1:8100`。qata-server のポートが違うときは、環境変数 `QATA_SERVER_PORT` にポートの数字を入れる（[docs/adr/0005](docs/adr/0005-dev-proxy-and-tests.md)）。

`npm run e2e` は、ビルドしてから画面のファイルをポート `4180` で出し（`QATA_WEB_E2E_PORT` で変える）、`/api/` はモックする。qata-server は要らない。画面のないブラウザで動くので、対話できるデスクトップの画面は要らない。

| 道具                    | 役割                                                                                                               |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------ |
| tsc                     | 型チェック                                                                                                         |
| ESLint                  | lint。typescript-eslint の型を使う規則、React Hooks、TanStack の Query と Router の規則。警告が1つでもあれば落とす |
| Prettier                | format                                                                                                             |
| Vitest＋Testing Library | 部品と画面のテスト（qata-server はモック）                                                                         |
| Playwright              | ブラウザで画面を通しで動かすテスト                                                                                 |

ESLint の設定（`eslint.config.js`）には、リポジトリのコーディングの決まり（`.claude/skills/worker-flow/coding-rules.md`）を入れている。

- typescript-eslint の `strictTypeChecked` と `naming-convention`（変数・関数は camelCase、型・部品は PascalCase、真偽は `is`・`has` で始める。欄の名前と、分けて受けた名前は契約に合わせるので外す。ただし真偽は外れないので、分けるときに `{ is_done: isDone }` と付け直す。shadcn/ui の部品はそのコマンドが付ける名前に合わせて外す）
- 部品のファイルの名前は `PascalCase.tsx`（`src/routes`・`src/components/ui`・`src/main.tsx` は外す）
- 関数の行数・複雑さ・引数の数。数は `.github/rule-limits.json` の `code` を読んで使う
- import の向き（`.claude/skills/worker-flow/app-structure.md`）。`src/routes` はほかから import しない。`src/api` を使うのは `src/features` だけ。`src/components` は `src/features`・`src/api` を import しない
- 機械で作るファイル（`src/routeTree.gen.ts`・`src/api/*.gen.ts`）は lint も format もしない

確認は、`npm run check` に加えて、リポジトリの根で次を回す。import の向きは `npm run lint` が確かめる。

```
python -I .github/scripts/check_code_size.py web --strict   # ファイルの行数
node .github/scripts/check-pr-diff.mjs                       # PR の差分の大きさ
node .github/scripts/check-design-ids.mjs web                # 設計の番号とテストの対応
```

CI（GitHub Actions の [web.yml](../../.github/workflows/web.yml)）は ubuntu-latest で、`npm run check` と同じものに続けて、`npm run build` と `npm run e2e`（先に Chromium を入れる）を回す。

画面の定義を作るプラグイン（TanStack Router）は、テストのときは動かさない。画面の定義（`src/routeTree.gen.ts`）は `dev` と `build` のときに作られる。画面を足したら、作り直されたものもコミットする。

VS Code で開くと、入れるとよい拡張機能（ESLint・Prettier・Tailwind CSS・Vitest・Playwright）が表示される。保存すると Prettier で整形され、ESLint で直せるものは直る。

## ライセンス

[Apache-2.0](../../LICENSE)
