# API

qata-agent の HTTP API。待ち受けるのは `http://127.0.0.1:8000`（ポートは[起動時に変更できる](operation.md)）。

| エンドポイント | 内容 | 仕様書 |
| --- | --- | --- |
| `GET /screenshot` | スクリーンショットを撮る | [リンク](functions/screenshot.md) |
| `POST /key-press` | キーを 1 回押して離す | [リンク](functions/press-key.md) |
| `POST /tap` | 画面の 1 点をタップする | [リンク](functions/tap.md) |

このほかに、ブラウザで API を試すためのページ（`/docs`・`/redoc`・`/openapi.json`・`/docs/oauth2-redirect`、`GET` と `HEAD`）がある。API の定義（契約）には含まれず、形は変わることがある。

## 呼び出し方

リクエストは次の形。本文があるのは `POST` のエンドポイントだけ。

```
<メソッド> /<エンドポイント>
```

```json
{
  "<引数名>": "<値>"
}
```

| 項目 | 扱い |
| --- | --- |
| 本文 | JSON のオブジェクト。UTF-8（先頭の BOM は外して読む）。大きさの上限はない |
| `Content-Type` | 確認しない。どの値でも、なくても、本文を JSON として読む |
| 同じ名前のフィールドの重複 | 後に書いた値を使う |
| クエリ文字列 | 読まない |

成功は `200`。本文は、スクリーンショットが `image/png`、キー入力とタップが JSON（受け付けた引数をそのまま返す）。応答は圧縮しない（`Accept-Encoding` を送っても `Content-Encoding` は付かない）。

## エラー

エラーは `application/problem+json`（RFC 9457 に `code` を追加した形）で返る。`code` で判別する。形は [problem.schema.json](../../../contracts/schemas/problem.schema.json)。

```json
{
  "type": "about:blank",
  "title": "Input failed",
  "status": 503,
  "detail": "キーを押せなかった: 画面がロックされている（ロック画面・サインイン画面などが出ている）",
  "code": "input_failed"
}
```

| `code` | HTTP | `title` | `detail` | 意味 |
| --- | --- | --- | --- | --- |
| `invalid_request` | 400 | `Invalid request` | あり | リクエストの本文が不正 |
| `position_out_of_screen` | 400 | `Position out of screen` | あり | タップの位置が画面の外 |
| `client_not_allowed` | 403 | `Client not allowed` | あり | 別の端末から呼んだ |
| `not_found` | 404 | `Not found` | なし | 存在しないパス |
| `method_not_allowed` | 405 | `Method not allowed` | なし | 受け付けないメソッド |
| `internal_error` | 500 | `Internal error` | なし | 予期しないエラー |
| `screenshot_failed` | 503 | `Screenshot failed` | あり | スクリーンショットを撮れなかった |
| `input_failed` | 503 | `Input failed` | あり | キー入力・タップを実行できなかった |

`detail` は人が読むための文で、受け付けなかった値と、本文のフィールド名は載せない。

## 例外処理

機能を実行する前に、上から順に確認する。当たった時点で、操作はしない。本文を確認するのは `POST` のエンドポイントだけ。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| 接続元がループバックのアドレスでない、または分からない | 拒否する。本文は読まない | `client_not_allowed` | `detail` は「同じ端末（127.0.0.1）からだけ受ける」 |
| 存在しないパスを呼んだ | 拒否する | `not_found` | 末尾に `/` を付けた `/screenshot/`・`/key-press/`・`/tap/`・`/docs/` も。リダイレクトしない |
| 受け付けないメソッドで呼んだ | 拒否する | `method_not_allowed` | `Allow` ヘッダーに受け付けるメソッドが入る。`HEAD /screenshot` も当たる |
| 本文が JSON として読めない（空、UTF-8 でない、文法の誤り、入れ子が深すぎる） | 拒否する | `invalid_request` | |
| 本文が JSON のオブジェクトでない | 拒否する | `invalid_request` | |
| 本文に、そのエンドポイントの引数でないフィールドがある | 拒否する | `invalid_request` | |
| 本文の引数が不正（不足、型、値） | 拒否する | `invalid_request` | 条件は各機能のページ。誤りが重なっていても、`detail` に書くのは最初の一つだけ |

次は、どの時点でも起きる。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| 予期しないエラー | 内部の情報を返さない | `internal_error` | スタックトレースは[ログ](operation.md#ログ)にだけ出る。`404`・`405` 以外の HTTP のエラーが内部で起きた場合も、これになる |

機能を実行してからの失敗は、各機能のページにある。

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| 前の呼び出しが終わっていなくても、次を受け付ける。キー入力・タップ・スクリーンショットは並行して実行され、順序は決まらない | [要件 0004 の対象外](../../../requirements/0004-key-press/qata-agent.md) | 応答を受けてから次を呼ぶ | タップを同時に呼ぶと、互いの入力が混ざって失敗することがある（未確認） |
| 本文の大きさに上限がなく、全部をメモリに読んでから確認する。大きな本文を送ると、その分だけ qata-agent のメモリを使う | [ADR 0015](../../../apps/agent/docs/adr/0015-no-body-size-limit.md) | 大きな本文を送らない | |
| IPv6 のループバック（`::1`）では待ち受けない。`localhost` で呼ぶと、クライアントによっては接続に失敗するか、遅くなる | [ADR 0003](../../../apps/agent/docs/adr/0003-loopback-only.md) | `127.0.0.1` で呼ぶ | |

厳密な定義は契約にある：[openapi.yaml](../../../contracts/qata-agent/openapi.yaml)。
