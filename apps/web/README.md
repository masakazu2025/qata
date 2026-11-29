# qata-web

qata のアプリの一つ。テストケースの確認・管理、実行、結果の閲覧。

qata の全体はルートの [README.md](../../README.md) に、決まりは [CLAUDE.md](CLAUDE.md) にある。

## アーキテクチャ

qata-server の REST を呼ぶ SPA。画面を作る server は持たない。

| 部品                | 使うもの                                                                                  |
| ------------------- | ----------------------------------------------------------------------------------------- |
| 土台                | React＋Vite＋TypeScript（SPA）                                                            |
| 見た目              | Tailwind CSS＋shadcn/ui                                                                   |
| server とのやり取り | openapi-typescript＋openapi-fetch＋TanStack Query（型は qata-server の OpenAPI から作る） |
| 画面の切り替え      | TanStack Router（`src/routes` にファイルで置く。パスも検索条件も型で守る）                |

- shadcn/ui の `init` は、まだ回していない。最初の画面を作るときに回す
- TypeScript は 5.9。7.0 が出ているが、typescript-eslint は 6.0 まで、openapi-typescript は 5 までにしか対応していないため

## 開発

Node 24 と npm を使う。

```
npm ci
npm run dev           # 画面を立ち上げる
npm run check         # 型チェック・lint・format・テストをまとめて回す
npm run e2e           # Playwright（初めは npx playwright install でブラウザを入れる）
```

| 道具                    | 役割                                                                                                               |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------ |
| tsc                     | 型チェック                                                                                                         |
| ESLint                  | lint。typescript-eslint の型を使う規則、React Hooks、TanStack の Query と Router の規則。警告が1つでもあれば落とす |
| Prettier                | format                                                                                                             |
| Vitest＋Testing Library | 部品と画面のテスト。テストがまだ1本もないあいだも通す                                                              |
| Playwright              | ブラウザで画面を通しで動かすテスト                                                                                 |

ESLint の設定（`eslint.config.js`）には、リポジトリのコーディングの決まり（`.claude/skills/worker-flow/coding-rules.md`）を入れている。

- typescript-eslint の `strictTypeChecked` と `naming-convention`（変数・関数は camelCase、型・部品は PascalCase、真偽は `is`・`has` で始める。欄の名前と、分けて受けた名前は契約に合わせるので外す。ただし真偽は外れないので、分けるときに `{ is_done: isDone }` と付け直す）
- 部品のファイルの名前は `PascalCase.tsx`（`src/routes`・`src/components/ui`・`src/main.tsx` は外す）
- 関数の行数・複雑さ・引数の数。数は `.github/rule-limits.json` の `code` を読んで使う
- import の向き（`.claude/skills/worker-flow/app-structure.md`）。今は、`src/routes` をほかから import しないことだけ。フォルダを足すときに決まりも足す
- 機械で作るファイル（`src/routeTree.gen.ts`・`src/api/*.gen.ts`）は lint も format もしない

確認は、`npm run check` に加えて、リポジトリの根で次を回す。import の向きは `npm run lint` が確かめる。

```
python -I .github/scripts/check_code_size.py web --strict   # ファイルの行数
node .github/scripts/check-pr-diff.mjs                       # PR の差分の大きさ
```

CI（GitHub Actions）は ubuntu-latest で `npm run check` と同じものを回す。Playwright は、テストができてから CI に足す。

画面の定義を作るプラグイン（TanStack Router）は、テストのときは動かさない。画面の定義（`src/routeTree.gen.ts`）は `dev` と `build` のときに作られる。

VS Code で開くと、入れるとよい拡張機能（ESLint・Prettier・Tailwind CSS・Vitest・Playwright）が表示される。保存すると Prettier で整形され、ESLint で直せるものは直る。

## ライセンス

[Apache-2.0](../../LICENSE)
