# 契約

アプリの間の受け渡しの取り決め。各アプリは、ここを正として実装する。

```
contracts/
├── schemas/            アプリ共通のデータの形（JSON Schema）
└── <アプリ>/
    └── openapi.yaml    そのアプリの HTTP の口（OpenAPI 3.1）
```

## 形式

* HTTP の口は OpenAPI 3.1 で書く。データの形は JSON Schema（2020-12）で書き、OpenAPI から `$ref` で指す

* エラーは、RFC 9457 の Problem Details に、qata のエラーコード（`code`）を足した形で返す（[schemas/problem.schema.json](schemas/problem.schema.json)）。どの `code` を返すかは各アプリの担当が仮に決め、PR の説明に一覧で書く

### アプリ共通の code

どのアプリも、次の場合はこの `code` と HTTP のステータスで返す。アプリごとの `code` は、これと重ならない名前にする。

| `code` | HTTP | どんなとき |
| --- | --- | --- |
| `not_found` | 404 | ないパスを呼んだ |
| `method_not_allowed` | 405 | あるパスを、受け付けないメソッドで呼んだ |
| `internal_error` | 500 | ほかのどれでもない、予期しないエラー。中の様子が漏れないよう、`detail` は付けない |

## 受け取り方

* 各アプリは、この `contracts/` を写さずに直接読む。契約を変えると、同じ PR でアプリも契約に合わせる

* `contracts/` が変わったときは、すべてのアプリの CI を回す

* qata-agent には、モノレポにする前の写し（`apps/agent/contracts/`）が残っている。直接読むように直すまでは、写しの仕組みのまま使う

## 変え方

[README.md](../README.md) の「質問のしかた」に従う。
