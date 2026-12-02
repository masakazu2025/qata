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
* 手順の再生中は、qata-agent を呼ばずに `procedure_running` で断る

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

* 押せなかったとき：`take_screenshot` と同じく、`isError` を `true` にし、一行目にエラーの `code`、二行目から説明にする。引数がおかしいときは、qata-agent を呼ばずに `invalid_arguments` で断る。手順の再生中は、qata-agent を呼ばずに `procedure_running` で断る（引数の確かめが先）

### `tap_screen`

テストする端末で、座標で指した画面の位置を一つタップする（触れて、すぐ離す）。qata-server が qata-agent の `POST /tap`（[../qata-agent/openapi.yaml](../qata-agent/openapi.yaml)）を呼んでタップする。

* 説明（クライアントに見せる `description`）：「テストする端末で、座標で指した画面の位置を一つタップする」という意味のことと、座標の基準（`take_screenshot` の画像の画素で、左上が `(0, 0)`、`x` は右・`y` は下）を書く

* 引数：`x`・`y`（どちらも必須）。`inputSchema` は [../schemas/screen-position.schema.json](../schemas/screen-position.schema.json) と同じで、ここには写さない（`x`・`y` は 0 以上の整数、ほかの引数は受け付けない）

* タップできたとき：`isError` は `false`。`content` に文字を一つ入れる。文字は「位置 (<x>, <y>) をタップした」

* タップできなかったとき：`take_screenshot` と同じく、`isError` を `true` にし、一行目にエラーの `code`、二行目から説明にする。引数がおかしいときは、qata-agent を呼ばずに `invalid_arguments` で断る。手順の再生中は、qata-agent を呼ばずに `procedure_running` で断る（引数の確かめが先）

### 手順のツール

操作を並べて名前を付けた手順を、qata-server に保存して持ち、名前で再生する。手順の形は [../schemas/procedure.schema.json](../schemas/procedure.schema.json) だけを正とし、ここには写さない。中に書ける操作は `take_screenshot`・`press_key`・`tap_screen`・`wait` で、操作の名前と引数は、同じ名前のツールがあるものはそのツールと同じ。`wait`（引数は `milliseconds`、1〜60000 の整数）は、同じ名前のツールのない手順の中だけの操作で、qata-agent を呼ばずに、少なくとも決めた時間だけ待ってから次の操作に進む。手順の再生中は、テストする端末を操作するツール（`take_screenshot`・`press_key`・`tap_screen`）とほかの `run_procedure` を断り、手順を保存するツール（`create_procedure`・`list_procedures`・`get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`）は断らない。どのツールも、失敗したときは `isError` を `true` にし、一行目にエラーの `code`、二行目から説明にする。引数がおかしいときは、保存も再生もせずに `invalid_arguments` で断る。手順の中の操作の誤りは、説明に何番目の操作かを入れる。

#### `create_procedure`

* 説明：「名前を付けた操作の並び（手順）を qata-server に保存する」という意味のことと、書ける操作の名前と引数を書く
* 引数：`inputSchema` は `procedure.schema.json` と同じ。qata-server は `$ref` を開いて一つの形にして出す（キーの名前の `enum` も入れる）
* 保存できたとき：`isError` は `false`。文字を一つ入れる。文字は「手順 <名前> を保存した（操作 <個数> 個）」
* 同じ名前の手順がもうあるとき：`procedure_already_exists`。今ある手順は変えない

#### `list_procedures`

* 説明：「保存した手順を一覧する」
* 引数：なし。`inputSchema` は `take_screenshot` と同じ
* 返すもの：`isError` は `false`。文字を一つ入れる。中身は JSON の `{"procedures": [{"name": <名前>, "description": <説明。ないときは空の文字>, "operation_count": <操作の個数>}, ...]}`。並びは名前の Unicode のコードポイントの順。一つもないときは `{"procedures": []}`

#### `get_procedure`

* 説明：「名前で指した手順の中身を返す」
* 引数：`name`（必須）。`inputSchema` は `{"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"], "additionalProperties": false}`
* 返すもの：`isError` は `false`。文字を一つ入れ、中身は `procedure.schema.json` の形の JSON（保存したときの `name`・`description`・`operations`。`description` を省いて保存したものは、`description` を出さない）
* ないとき：`procedure_not_found`

#### `update_procedure`

* 説明：「名前で指した手順の説明と操作の並びを、渡したもので置き換える。名前は変えない（名前は `rename_procedure` で直す）」
* 引数：`inputSchema` は `procedure.schema.json` と同じ。`name` で直す手順を指す
* 直せたとき：`isError` は `false`。文字は「手順 <名前> を直した（操作 <個数> 個）」。`description` を省くと、説明のない手順になる（今の説明は残さない）
* ないとき：`procedure_not_found`

#### `rename_procedure`

* 説明：「名前で指した手順の名前を直す。中身は変えない」
* 引数：`name`・`new_name`（どちらも必須）。`inputSchema` は `{"type": "object", "properties": {"name": {"type": "string"}, "new_name": <procedure.schema.json の name と同じ形>}, "required": ["name", "new_name"], "additionalProperties": false}`
* 直せたとき：`isError` は `false`。文字は「手順 <名前> の名前を <新しい名前> に直した」。`new_name` が `name` と同じときは、何も変えずに同じ文字を返す
* ないとき：`procedure_not_found`
* `new_name` の手順がもうあるとき：`procedure_already_exists`。どちらの手順も変えない

#### `delete_procedure`

* 説明：「名前で指した手順を消す」
* 引数：`get_procedure` と同じ
* 消せたとき：`isError` は `false`。文字は「手順 <名前> を消した」
* ないとき：`procedure_not_found`

#### `run_procedure`

* 説明：「名前で指した手順を再生する。中の操作を先頭から順に実行し、失敗したらそこで止める」という意味のことと、途中で止まったときはそれまでの操作は実行済みで元に戻さないことを書く
* 引数：`get_procedure` と同じ
* 再生の振る舞い：始めに手順を一度だけ読み、再生の途中で直されたり消されたりしても、読んだ中身で最後まで流す。始める前に、すべての操作の引数を今の決まりで確かめ直し、受け付けない操作があれば一つも実行せずに止める。操作は、同じ名前のツールを呼んだときと同じ振る舞いで実行する。失敗したらそこで止め、次の操作は実行しない。呼び直しもしない
* 最後まで実行できたとき：`isError` は `false`。`content` の先頭に文字「手順 <名前> を再生した（操作 <個数> 個）」。その後ろに、手順の中の `take_screenshot` で撮った画像を、撮った順に一つずつ入れる（形は `take_screenshot` と同じ `image/png`）
* 再生中に呼んだとき：`procedure_running`。引数の確かめの後、手順を読む前に見るので、ない名前でも `procedure_running` になる。二行目に、再生中の手順の名前を書く
* 再生の振る舞い（足し）：`wait` に来たら、決めた時間だけ待ってから次の操作に進む。待っている間も再生中。呼ぶ側が切れたり取り消したりしたら、次の操作に進まずに止める
* ないとき：`procedure_not_found`
* 途中で止まったとき：`procedure_step_failed`。`content` は文字一つだけで、画像は入れない。文字は次の形

  ```
  procedure_step_failed
  手順 <名前> の <番号> 番目の操作（<操作の名前>）で止まった：<元の code>
  <元の説明（あれば）>
  ```

  `<番号>` は 1 から数える。`<元の code>` は、その操作を同じ名前のツールで呼んだときに返る `code`。始める前の確かめで止まったときは `invalid_arguments` で、操作は一つも実行していない

## エラーの code

| `code` | どんなとき |
| --- | --- |
| `agent_unreachable` | qata-agent につながらない（起動していない、場所の設定が違うなど） |
| `agent_timeout` | qata-agent につながったが、待つ時間の上限までに応答がない |
| `screenshot_failed` | qata-agent が `screenshot_failed` を返した（ロック中・ログオフ中、デスクトップのないセッションなど）。qata-agent の `detail` を説明に入れる |
| `input_failed` | qata-agent が `input_failed` を返した（`press_key`・`tap_screen` で、ロック中・ログオフ中など）。qata-agent の `detail` を説明に入れる |
| `position_out_of_screen` | `tap_screen` で、qata-agent が `position_out_of_screen` を返した（位置が画面の外）。qata-agent の `detail`（受け付ける範囲。モニターのない所のときは、そのことも）を説明に入れる |
| `agent_error` | qata-agent が `screenshot_failed` 以外のエラーを返した、応答が PNG でない、など qata-agent の応答がおかしい。`press_key` では、qata-agent が `input_failed` 以外のエラーを返した、応答の形が契約と違う、など。`tap_screen` では、qata-agent が `input_failed`・`position_out_of_screen` 以外のエラーを返した、応答の形が契約と違う、など |
| `procedure_not_found` | `get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`・`run_procedure` で、その名前の手順がない |
| `procedure_already_exists` | `create_procedure` で、同じ名前の手順がもうある。`rename_procedure` で、`new_name` の手順がもうある |
| `procedure_running` | 手順の再生中に、`take_screenshot`・`press_key`・`tap_screen`・`run_procedure` を呼んだ。何もせずに断る。二行目に、再生中の手順の名前を書く（文字は `procedure_running` の次の行に「手順 <名前> を再生している。再生が終わってから呼び直す」） |
| `procedure_step_failed` | `run_procedure` で、中の操作が失敗して止まった。二行目に、何番目のどの操作で、どの `code` で止まったかを書く |
| `invalid_arguments` | 道具に、受け付けない引数を渡した。手順のツールでは、`procedure.schema.json` の形に合わないとき（手順の中の操作の誤りは、何番目の操作かを説明に書く） |
| `internal_error` | ほかのどれでもない、予期しないエラー。中の様子が漏れないよう、説明は付けない |

ここにないエラーを足すときは、担当が仮に決めて PR の説明に書き、リードが契約に足す。
