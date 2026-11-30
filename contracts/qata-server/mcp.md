# qata-server の MCP の口

Claude Code などの MCP クライアントから、qata-server の道具（MCP の tool）を使うための取り決め。

## つなぎ方

* 方式：MCP の Streamable HTTP

* 場所：`http://127.0.0.1:8100/mcp`。`127.0.0.1` だけで待ち受け、同じ端末からだけ受ける。ポートの既定は `8100` で、起動のときに変えられる

* 認証：なし（同じ端末からだけ受けるため）

* 相手が同じ端末（ループバックのアドレス）でないときは、MCP に入る前に HTTP で断る。形は Problem Details（[../schemas/problem.schema.json](../schemas/problem.schema.json)）で、`code` は `client_not_allowed`、HTTP は `403`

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

### `press_key`

テストする端末で、名前で指したキーを一つ押して、すぐ離す。qata-server が qata-agent の `POST /key-press`（[../qata-agent/openapi.yaml](../qata-agent/openapi.yaml)）を呼んで押す。キーは、そのときキーボードのフォーカスがあるところに届く。

* 説明（クライアントに見せる `description`）：「テストする端末で、名前で指したキーを一つ押す」という意味のことと、キーの名前の書き方（W3C の `KeyboardEvent.code` の値。`KeyA`・`Digit1`・`Enter`・`F5` など）を書く

* 引数：`key`（必須）。`inputSchema` は次のとおり。`key` の受け付ける名前の一覧は、[../schemas/key-name.schema.json](../schemas/key-name.schema.json) だけを正とし、ここには写さない。qata-server は、その `enum` を `inputSchema` に入れて出す

  ```json
  {
    "type": "object",
    "properties": { "key": { "type": "string", "enum": ["<key-name.schema.json の enum>"] } },
    "required": ["key"],
    "additionalProperties": false
  }
  ```

* 押せたとき：`isError` は `false`。`content` に文字を一つ入れる。文字は「キー <名前> を押した」

* 押せなかったとき：`take_screenshot` と同じく、`isError` を `true` にし、一行目にエラーの `code`、二行目から説明にする。引数がおかしいときは、qata-agent を呼ばずに `invalid_arguments` で断る

### `tap_screen`

テストする端末で、座標で指した画面の位置を一つタップする（触れて、すぐ離す）。qata-server が qata-agent の `POST /tap`（[../qata-agent/openapi.yaml](../qata-agent/openapi.yaml)）を呼んでタップする。

* 説明（クライアントに見せる `description`）：「テストする端末で、座標で指した画面の位置を一つタップする」という意味のことと、座標の基準（`take_screenshot` の画像の画素で、左上が `(0, 0)`、`x` は右・`y` は下）を書く

* 引数：`x`・`y`（どちらも必須）。`inputSchema` は [../schemas/screen-position.schema.json](../schemas/screen-position.schema.json) と同じで、ここには写さない（`x`・`y` は 0 以上の整数、ほかの引数は受け付けない）

* タップできたとき：`isError` は `false`。`content` に文字を一つ入れる。文字は「位置 (<x>, <y>) をタップした」

* タップできなかったとき：`take_screenshot` と同じく、`isError` を `true` にし、一行目にエラーの `code`、二行目から説明にする。引数がおかしいときは、qata-agent を呼ばずに `invalid_arguments` で断る

## エラーの code

| `code` | どんなとき |
| --- | --- |
| `agent_unreachable` | qata-agent につながらない（起動していない、場所の設定が違うなど） |
| `agent_timeout` | qata-agent につながったが、待つ時間の上限までに応答がない |
| `screenshot_failed` | qata-agent が `screenshot_failed` を返した（ロック中・ログオフ中、デスクトップのないセッションなど）。qata-agent の `detail` を説明に入れる |
| `input_failed` | qata-agent が `input_failed` を返した（`press_key`・`tap_screen` で、ロック中・ログオフ中など）。qata-agent の `detail` を説明に入れる |
| `position_out_of_screen` | `tap_screen` で、qata-agent が `position_out_of_screen` を返した（位置が画面の外）。qata-agent の `detail`（受け付ける範囲。モニターのない所のときは、そのことも）を説明に入れる |
| `agent_error` | qata-agent が `screenshot_failed` 以外のエラーを返した、応答が PNG でない、など qata-agent の応答がおかしい。`press_key` では、qata-agent が `input_failed` 以外のエラーを返した、応答の形が契約と違う、など。`tap_screen` では、qata-agent が `input_failed`・`position_out_of_screen` 以外のエラーを返した、応答の形が契約と違う、など |
| `invalid_arguments` | 道具に、受け付けない引数を渡した |
| `internal_error` | ほかのどれでもない、予期しないエラー。中の様子が漏れないよう、説明は付けない |

ここにないエラーを足すときは、担当が仮に決めて PR の説明に書き、リードが契約に足す。
