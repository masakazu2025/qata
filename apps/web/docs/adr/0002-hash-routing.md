# 0002 画面の場所は TanStack Router の hash history で表し、画面ごとにファイルを分けない

- 状態：決めた（仮）
- 日付：2026-12-02

## 背景

要件 0010 で、画面の中の場所は URL の `#` の後ろで表すと決まった（qata-server は画面のファイルにあるパスだけを配る）。手順の名前には、空白・`#`・`?`・`%`・日本語が入る。

## 決めたこと

- `createHashHistory` を使い、`#/`（一覧）と `#/procedures/$name`（中身）にする。ファイルは `src/routes/index.tsx` と `src/routes/procedures/$name.tsx`
- 名前のエンコードは TanStack Router のパスの引数に任せる（`encodeURIComponent` の形。読むときは元の名前に戻る）。自分で変換を足さない
- REST のパスの名前は、openapi-fetch のパスの引数に任せる（`encodeURIComponent`）
- 名前が `.`・`..` の手順は、リンクにせず、URL を手で入れても API を呼ばない
- ルーターの `autoCodeSplitting` は使わず、画面のファイルは一つにまとめる

## 理由

- 空白・記号・日本語の名前が往復で変わらないことは、テスト（`APP-URL-02`・`APP-URL-03`）で、実際のブラウザでも確かめた
- `.`・`..` は、`fetch` が URL のパスを読み替えて、別のパス（`/api/procedures/` など）を呼んでしまう
- 画面ごとにファイルを分けると、qata-server が止まった後に画面を移るとき、次の画面のファイルを読めず、「qata-server につながりません」を出せない。画面は小さいので、分ける得がない

## 影響

- 画面が増えて重くなったら、分けるかを決め直す
