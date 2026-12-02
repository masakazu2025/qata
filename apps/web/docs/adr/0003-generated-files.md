# 0003 機械で作る型とルートの一覧はコミットし、型が契約と合うことをテストで確かめる

- 状態：決めた（仮）
- 日付：2026-12-02

## 背景

型は `contracts/qata-server/openapi.yaml` から openapi-typescript で作る。ルートの一覧（`src/routeTree.gen.ts`）は TanStack Router のプラグインが `dev` と `build` で作る。CI は `build` を回さずに型チェックとテストをする。

## 決めたこと

- `src/api/schema.gen.ts` と `src/routeTree.gen.ts` をコミットする
- 型は `npm run gen:api` で作る。手で直さない
- `tests/api/schema.test.ts` が、今の契約から作り直したものと同じかを確かめる

## 理由

- コミットしないと、CI と、取り出した直後の型チェックの前に、作る手順が要る
- コミットした型が契約から離れると、契約を正にできない。契約が変わると CI はすべてのアプリを回すので、テストで落ちて気づける

## 影響

- 契約を変える PR は、同じ PR で `npm run gen:api` の結果も入れる
