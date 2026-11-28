# qata-server の MCP の口

Claude Code などの MCP クライアントから、qata-server の道具（MCP の tool）を使うための取り決め。

## つなぎ方

* 方式：MCP の Streamable HTTP

* 場所：`http://127.0.0.1:8100/mcp`。`127.0.0.1` だけで待ち受け、同じ端末からだけ受ける。ポートの既定は `8100` で、起動のときに変えられる

* 認証：なし（同じ端末からだけ受けるため）

## 道具

### `take_screenshot`

テストする端末の画面を撮って返す。qata-server が qata-agent の `GET /screenshot`（[../qata-agent/openapi.yaml](../qata-agent/openapi.yaml)）を呼んで撮る。

* 説明（クライアントに見せる `description`）：「テストする端末の、全モニターを一枚に撮ったスクリーンショットを返す」という意味のことを書く

* 引数：なし。`inputSchema` は次のとおり

  ```json
  { "type": "object", "properties": {}, "additionalProperties": false }
  ```

* 撮れたとき：結果の `content` に、画像を一つだけ入れる

  ```json
  { "type": "image", "mimeType": "image/png", "data": "<PNG を base64 にしたもの>" }
  ```

* 撮れなかったとき：結果の `isError` を `true` にし、`content` に文字を一つ入れる。文字は、一行目にエラーの `code`、二行目から人が読める説明にする

  ```json
  { "type": "text", "text": "agent_unreachable\nqata-agent（http://127.0.0.1:8000）につながらない" }
  ```

## エラーの code

| `code` | どんなとき |
| --- | --- |
| `agent_unreachable` | qata-agent につながらない（起動していない、場所の設定が違うなど） |
| `screenshot_failed` | qata-agent が `screenshot_failed` を返した（ロック中・ログオフ中、デスクトップのないセッションなど）。qata-agent の `detail` を説明に入れる |
| `internal_error` | ほかのどれでもない、予期しないエラー。中の様子が漏れないよう、説明は付けない |

qata-agent がこれ以外のエラーを返したときに、どの `code` にするかは担当が仮に決め、PR の説明に書く。
