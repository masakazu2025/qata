# 契約

アプリの間の受け渡しの取り決め。各アプリは、ここを正として実装する。

```
contracts/
├── schemas/            アプリ共通のデータの形（JSON Schema）
└── <アプリ>/
    ├── openapi.yaml    そのアプリの HTTP のインターフェース（OpenAPI 3.1）
    └── mcp.md          そのアプリの MCP のインターフェースとツール（MCP を持つアプリだけ）
```

## 形式

* 名前（ツール・欄・エラーのコード・REST のパス）は、[コーディングの決まり](../.claude/skills/worker-flow/coding-rules.md)の「命名」に従う

* HTTP のインターフェースは OpenAPI 3.1 で書く。データの形は JSON Schema（2020-12）で書き、OpenAPI から `$ref` で指す

* MCP のインターフェースは、つなぎ方・ツールの名前・引数（JSON Schema）・結果の形を Markdown で書く。MCP のツールのエラーは、結果の `isError` を `true` にし、文字の一行目に `code` を書く

* HTTP のエラーは、RFC 9457 の Problem Details に、qata のエラーコード（`code`）を足した形で返す（[schemas/problem.schema.json](schemas/problem.schema.json)）。どの `code` を返すかは各アプリの担当が仮に決め、PR の説明に一覧で書く

### アプリ共通の決まり

* エラーの文（`detail`・ツールの結果の説明）とログに、秘密を出さない。URL のユーザー名・パスワード、問い合わせの文字列（`?` から後ろ）、設定に入った値などは、伏せるか外す

### アプリ共通の code

どのアプリも、HTTP のインターフェース（MCP の中を除く）で次の場合は、この `code` と HTTP のステータスで返す。MCP の中は、MCP の決まりに従う。アプリごとの `code` は、これと重ならない名前にする。

| `code` | HTTP | どんなとき |
| --- | --- | --- |
| `not_found` | 404 | ないパスを呼んだ |
| `method_not_allowed` | 405 | あるパスを、受け付けないメソッドで呼んだ |
| `internal_error` | 500 | ほかのどれでもない、予期しないエラー。中の様子が漏れないよう、`detail` は付けない |

## 受け取り方

* 各アプリは、この `contracts/` を写さずに直接読む。契約を変えると、同じ PR でアプリも契約に合わせる

* `contracts/` が変わったときは、すべてのアプリの CI を回す

## 変え方

[README.md](../README.md) の「質問のしかた」に従う。
