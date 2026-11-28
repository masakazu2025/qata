# 契約

アプリの間の受け渡しの取り決め。各リポジトリは、ここを正として実装する。

```
contracts/
├── schemas/            アプリ共通のデータの形（JSON Schema）
└── <アプリ>/
    └── openapi.yaml    そのアプリの HTTP の口（OpenAPI 3.1）
```

## 形式

* HTTP の口は OpenAPI 3.1 で書く。データの形は JSON Schema（2020-12）で書き、OpenAPI から `$ref` で指す

* エラーは、RFC 9457 の Problem Details に、qata のエラーコード（`code`）を足した形で返す（[schemas/problem.schema.json](schemas/problem.schema.json)）。どの `code` を返すかは各アプリが仮に決め、納品のときに一覧で報告する

## 受け取り方

* 各リポジトリは、この `contracts/` の写しを自分の `contracts/` に置く。写しは手で直さない

* どの版を写したかを、qata のコミットで記録する

* CI で、写しが記録した版の qata と同じかを確かめる

* 契約を新しくするときは、写し直して PR で入れる

* 写し直しと確かめの仕組みは、各リポジトリが作る

## 変え方

[README.md](../README.md) の「質問のしかた」に従う。
