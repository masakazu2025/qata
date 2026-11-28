# 仕様書

外部に公開する製品の仕様。

## qata-agent

Windows の端末の上で動き、その端末の画面を撮って返す。

### 受け付ける相手

同じ端末（`127.0.0.1`）からの呼び出しだけを受ける。ポートは既定で `8000` で、起動のときに変えられる。

### スクリーンショットを撮る

`GET /screenshot` で、その端末の全モニターを一枚に撮ったスクリーンショットを、PNG（`image/png`）で返す。モニターが2枚以上あるときは、全部のモニターが一枚に写る。

受け渡しの形は [contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml) にある。

### エラー

エラーは、RFC 9457 の Problem Details に `code` を足した形（`application/problem+json`）で返す。形は [contracts/schemas/problem.schema.json](../../contracts/schemas/problem.schema.json) にある。

| `code` | HTTP | どんなとき |
| --- | --- | --- |
| `screenshot_failed` | 503 | 画面を撮れなかった（デスクトップのないセッションで動いているなど）。`detail` に理由が入る |
| `client_not_allowed` | 403 | 相手が同じ端末でない |
| `not_found` | 404 | ないパスを呼んだ（アプリ共通） |
| `method_not_allowed` | 405 | あるパスを、受け付けないメソッドで呼んだ（アプリ共通） |
| `internal_error` | 500 | ほかのどれでもない、予期しないエラー。`detail` は付けない（アプリ共通） |

### 制限事項

* ほかの端末からは呼べない

* 撮れるのは全モニターをまとめた画面だけ。一つのウィンドウや、一部の範囲だけを撮ることはできない

* 撮った画像は保存しない

* デスクトップのないセッション（サービスとして動かしたときなど）では撮れない

* 既知の不具合：画面がロックされているときや、ログオフしているときに、黒い画像が `200` で返ることがある
