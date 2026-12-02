# 0004 shadcn/ui は radix の部品を四つだけ入れ、フォントは入れない

- 状態：決めた（仮）
- 日付：2026-12-02

## 背景

README のとおり、最初の画面を作るときに shadcn/ui の `init` を回す（`shadcn@4.23.0`、`--base radix --preset nova`）。画面は、qata-server から配るファイルだけで動く必要がある。

## 決めたこと

- 部品は `button`・`input`・`label`・`alert-dialog` だけ。再生の前の確かめは `alert-dialog`（ブラウザの `confirm` は使わない）
- `init` が足すフォント（Geist）・アイコン・暗い配色・グラフの色は外し、端末のフォントを使う。色の変数は、使う部品の分だけ `src/index.css` に置く
- `shadcn` のパッケージは依存に入れない。部品が使う書き分け（`data-open`・`data-closed`）だけを `src/index.css` に写す。`tw-animate-css` は、ビルドのときだけ使うので `devDependencies` に置く
- 部品がクラス名をまとめるのに使う `cn` は、shadcn の `cn` パッケージ（`clsx` と `tailwind-merge` の代わり）を `dependencies` に入れ、部品から直接 import する。`src/lib/utils.ts` は置かない
- `components.json` は残し、部品を足すときは `npx shadcn add` を使う。`utils` の指す先（`@/lib/utils`）は、そのコマンドの初めの値のままで、今はファイルがない

## 理由

- ブラウザの `confirm` は、文の段落もボタンの文面も決められず、初めのフォーカスが「始める」側になる。部品のダイアログは、初めのフォーカスが「取りやめる」で、キーボードと読み上げに対応している
- 画面は日本語で、入るフォントに日本語の字がない。読み込むファイルが増えるだけになる
- `shadcn` のパッケージは部品を作るツールで、依存に入れると数百のパッケージが付く。要るのは書き分け二つだけ
- `cn` は、今の shadcn/ui が作る部品がそのまま import する。置き換えると、部品を足すたびに直すことになる

## 影響

- `shadcn add` が `src/lib/utils.ts` を作り直したら、使うかを見て消してよい（今の部品は `cn` を直接 import する）
- 足した部品がほかの書き分けを使うときは、`src/index.css` に写す。写し忘れると、その見た目だけが効かない
