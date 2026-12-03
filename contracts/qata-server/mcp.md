# qata-server の MCP のインターフェース

Claude Code などの MCP クライアントから、qata-server のツール（MCP の tool）を使うための取り決め。qata-web のための REST のインターフェースは [openapi.yaml](openapi.yaml) にある。

## つなぎ方

* 方式：MCP の Streamable HTTP

* 場所：`http://127.0.0.1:8100/mcp`。`127.0.0.1` だけで待ち受け、同じ端末からだけ受ける。ポートの既定は `8100` で、起動のときに変えられる

* 認証：なし（同じ端末からだけ受けるため）

* 接続元が同じ端末（ループバックのアドレス）でないときは、MCP に入る前に HTTP で断る。形は Problem Details（[../schemas/problem.schema.json](../schemas/problem.schema.json)）で、`code` は `client_not_allowed`、HTTP は `403`

* ブラウザを通した、ほかのサイトからの呼び出しと DNS リバインディングは、次で断る。確かめる順は、`POST` の `Content-Type` → `Host` → `Origin`
  * `Host` が `127.0.0.1`・`localhost`・`[::1]`（ポートは問わない）でなければ `421`（本文は `Invalid Host header`）
  * `Origin` があり、`http://127.0.0.1`・`http://localhost`・`http://[::1]`（ポートは問わない）のどれでもなければ `403`（本文は `Invalid Origin header`）
  * `POST` の `Content-Type` が `application/json` でなければ `400`（本文は `Invalid Content-Type header`）。ツールは呼ばない
  * `OPTIONS` は `405`（JSON-RPC のエラー）で、CORS の許可を付けない

* 手順の再生中は qata-server 全体で一つで、REST のインターフェース（[openapi.yaml](openapi.yaml)）の再生も再生中に入る。REST で再生している間は、`procedure_running` の二行目は、REST で再生している手順の名前になる

## ツール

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

* 手順の再生中は、qata-agent を呼ばずに `procedure_running` で断る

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

操作を並べて名前を付けた手順を、qata-server に保存して持ち、名前で再生する。手順の形は [../schemas/procedure.schema.json](../schemas/procedure.schema.json) だけを正とし、ここには写さない。中に書ける操作は `take_screenshot`・`press_key`・`tap_screen`・`wait`・`call_procedure` で、操作の名前と引数は、同じ名前のツールがあるものは、参照を書けるところ（下の「パラメータと渡す値」）を除いてそのツールと同じ。`wait`（引数は `milliseconds`、1〜60000 の整数）は、同じ名前のツールのない手順の中だけの操作で、qata-agent を呼ばずに、少なくとも決めた時間だけ待ってから次の操作に進む。`call_procedure`（引数は `name`、呼ぶ手順の名前と、省ける `values`、渡す値）は、同じ名前のツールのない手順の中だけの操作で、保存したほかの手順を名前で呼び、再生中の断り（`procedure_running`）を通らない。手順の再生中は、テストする端末を操作するツール（`take_screenshot`・`press_key`・`tap_screen`）とほかの `run_procedure` を断り、手順を保存するツール（`create_procedure`・`list_procedures`・`get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`）は断らない。どのツールも、失敗したときは `isError` を `true` にし、一行目にエラーの `code`、二行目から説明にする。引数がおかしいときは、保存も再生もせずに `invalid_arguments` で断る。手順の中の操作の誤りは、説明に何番目の操作かを入れる。

#### パラメータと渡す値

* パラメータ：手順は、欄 `parameters`（省いてよい。書くときは 1〜20 個）で、呼ばれるときに受け取る値の名前と種類（`string`・`integer`）を決められる。一つの手順の中で同じ名前を二つ書かない。どの操作からも参照しないパラメータを書いてもよい
* 参照：`{"parameter": <パラメータの名前>}`。引数の値の丸ごと一つの代わりに書く。書けるのは、`press_key` の `key`（`string` のパラメータ）・`tap_screen` の `x` と `y`（`integer`）・`wait` の `milliseconds`（`integer`）・`call_procedure` の `values` の値（呼ばれる手順のそのパラメータと同じ種類）だけ。参照できるのは、その操作を書いた手順のパラメータだけ
* 渡す値：`run_procedure` と `call_procedure` の `values` は、パラメータの名前をキーにした object。`run_procedure` の値は文字（0〜500 文字）か整数。`call_procedure` の値は、それに加えて呼ぶ側の手順のパラメータの参照
* 合っている：呼ぶ手順のパラメータのすべてに値があり（足りない値がない）、呼ぶ手順のパラメータにない名前の値がなく（余る値がない）、値の種類がパラメータの種類と同じ（参照なら、参照するパラメータの種類が同じ）。`values` を省くのは `{}` と同じ。既定の値はない
* 渡した値と、置き換えた後の値は、エラーの説明に出さない。出すのはパラメータの名前だけ

#### 保存と確かめ

操作の個数（1〜100 個）と、`create_procedure`・`update_procedure`・`run_procedure` の文字「（操作 <個数> 個）」・`list_procedures` の `operation_count` は、その手順に書いた操作の個数で、`call_procedure` も一つと数え、呼ばれる手順の中の操作は数えない。

`create_procedure` と `update_procedure` は、形と操作の引数の確かめ（`invalid_arguments`。パラメータの形の誤りは何番目のパラメータか、参照の誤り（書けない場所・その手順のパラメータにない・`press_key`・`tap_screen`・`wait` で種類が合わない）は何番目の操作かと参照したパラメータの名前を、説明に入れる）、続けて `create_procedure` の `procedure_already_exists`・`update_procedure` の `procedure_not_found` の後に、次を上から順に確かめる。どれかに当たれば保存せず、今ある手順も変えない。最初に当たったものだけを返す。同じ確かめでいくつも当たるときは、操作の番号の小さいものを言う。

| 確かめること | 当たったときの `code` | 説明に入れるもの |
| --- | --- | --- |
| `call_procedure` の `name` の手順がある | `procedure_not_found` | 何番目の操作か、呼ぼうとした名前 |
| 呼び出しが循環しない（自分を呼ぶものも。`create_procedure` で保存する自分の名前を呼ぶのも） | `procedure_call_cycle` | 何番目の操作か、循環する手順の名前の並び |
| 呼び出しを展開しても大きすぎない：入れ子の深さが 5 段まで（保存する手順、再生するときは再生する手順を 1 段目とする）、かつ、呼び出しをすべて展開したときに実行する操作（`call_procedure` を除く。同じ手順を何度も呼べば、その回数分）が 1000 個まで | `procedure_too_large` | 超えた手順の名前と、深さか個数のどちらを超えたか（手順全体で当たるので、操作の番号は言わない） |
| `call_procedure` の `values` が、呼ぶ手順のパラメータと合っている | `procedure_values_mismatch` | 何番目の操作か、呼ぶ手順の名前、合わないパラメータの名前と、足りない・余る・種類が違うのどれか |

`update_procedure` では、直す手順を呼んでいる手順（呼び出しをたどって届くものすべて）も、直した後の中身で大きすぎないかを見る。超えるなら、直す手順を保存しない。確かめと保存の間に、ほかの `create_procedure`・`update_procedure`・`delete_procedure` が入って、循環・大きすぎる手順・ない手順への呼び出しができることはない。呼ぶ手順のパラメータも、確かめてから保存するまでの間に変わらない。保存先は MCP と REST のインターフェース（[openapi.yaml](openapi.yaml)）で一つを分け合い、REST の作る・直す・名前を直す・消すも、確かめと保存の間に入らない。

呼ばれる手順の `parameters` を `update_procedure` で直して、呼んでいる手順の `values` と合わなくなっても、断らずに保存する（再生を始める前の確かめで見つける）。

#### `create_procedure`

* 説明：「名前を付けた操作の並び（手順）を qata-server に保存する」という意味のことと、書ける操作の名前と引数（参照を書けるところを除いて、同じ名前のツールと同じ）を書く
* 引数：`inputSchema` は `procedure.schema.json` と同じ。qata-server は `$ref` を開いて一つの形にして出す（キーの名前の `enum` も入れる）
* 保存できたとき：`isError` は `false`。文字を一つ入れる。文字は「手順 <名前> を保存した（操作 <個数> 個）」。個数は、その手順に書いた操作の個数（`call_procedure` も一つと数え、呼ばれる手順の中は数えない）
* 同じ名前の手順がもうあるとき：`procedure_already_exists`。今ある手順は変えない

#### `list_procedures`

* 説明：「保存した手順を一覧する」
* 引数：なし。`inputSchema` は `take_screenshot` と同じ
* 返すもの：`isError` は `false`。文字を一つ入れる。`operation_count` は、その手順に書いた操作の個数（`call_procedure` も一つと数え、呼ばれる手順の中は数えない）。中身は JSON の `{"procedures": [{"name": <名前>, "description": <説明。ないときは空の文字>, "operation_count": <操作の個数>}, ...]}`。並びは名前の Unicode のコードポイントの順。一つもないときは `{"procedures": []}`

#### `get_procedure`

* 説明：「名前で指した手順の中身を返す」
* 引数：`name`（必須）。`inputSchema` は `{"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"], "additionalProperties": false}`
* 返すもの：`isError` は `false`。文字を一つ入れ、中身は `procedure.schema.json` の形の JSON（保存したときの `name`・`description`・`operations`。`description` を省いて保存したものは、`description` を出さない）。`parameters` と参照も保存したとおりに返し、値に置き換えない（`parameters` を省いて保存したものは、`parameters` を出さない）。`call_procedure` の `name` は、呼ばれる手順の今の名前で返す（呼ばれる手順の名前を `rename_procedure` で直しても、呼び出しは切れない）
* ないとき：`procedure_not_found`

#### `update_procedure`

* 説明：「名前で指した手順の説明と操作の並びを、渡したもので置き換える。名前は変えない（名前は `rename_procedure` で直す）」
* 引数：`inputSchema` は `procedure.schema.json` と同じ。`name` で直す手順を指す
* 直せたとき：`isError` は `false`。文字は「手順 <名前> を直した（操作 <個数> 個）」（個数は、その手順に書いた操作の個数）。`description` を省くと、説明のない手順になる（今の説明は残さない）
* ないとき：`procedure_not_found`
* `call_procedure` の `name`・循環・大きさ：「手順のツール」の節の確かめのとおり（`procedure_not_found`・`procedure_call_cycle`・`procedure_too_large`・`procedure_values_mismatch`）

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
* ほかの手順から呼ばれているとき：`procedure_in_use`。消さない。説明に、直接呼んでいる手順の名前を、名前の Unicode のコードポイントの順で書く。再生中かどうかと関係なく同じ

#### `run_procedure`

* 説明：「名前で指した手順を再生する。中の操作を先頭から順に実行し、失敗したらそこで止める」という意味のことと、途中で止まったときはそれまでの操作は実行済みで元に戻さないことと、パラメータのある手順は `values` で値を渡すことを書く
* 引数：`name`（必須）と `values`（省いてよい）。`inputSchema` は `{"type": "object", "properties": {"name": {"type": "string"}, "values": {"type": "object", "propertyNames": <procedure.schema.json の $defs.parameterName と同じ形>, "additionalProperties": {"oneOf": [{"type": "string", "maxLength": 500}, {"type": "integer"}]}}}, "required": ["name"], "additionalProperties": false}`
* 確かめる順：引数の形（`invalid_arguments`）→ 再生中か（`procedure_running`）→ 手順があるか（`procedure_not_found`）→ `values` が再生する手順のパラメータと合うか（`procedure_values_mismatch`。説明に、合わないパラメータの名前と、足りない・余る・種類が違うのどれか。操作は一つも実行せず、再生中にもしない）→ 始める前の確かめ（`procedure_step_failed`）→ 再生
* 値の置き換え：始める前の確かめは、すべての参照を渡す値に置き換えた後の操作で行う。呼ばれる手順の中の参照は、その呼び出しの `values` の値（呼ぶ側の参照なら、呼ぶ側が受け取った値）に置き換える。置き換えた後の引数が操作の決まりに合わないときの元の `code` は `invalid_arguments`。`call_procedure` の `values` が呼ばれる手順のパラメータと合わないときは `procedure_values_mismatch`（その呼び出しの、ない・循環・深さの確かめの後に見て、道筋の最後の一段はその `call_procedure`）。置き換えた後の操作は、書いたとおりの値を書いた操作と同じに実行する。渡す値は再生の始めに一度だけ決まる
* 再生の振る舞い：始めに手順を一度だけ読み、再生の途中で直されたり消されたりしても、読んだ中身で最後まで流す。始める前に、すべての操作の引数を今の決まりで確かめ直し、受け付けない操作があれば一つも実行せずに止める。操作は、同じ名前のツールを呼んだときと同じ振る舞いで実行する。失敗したらそこで止め、次の操作は実行しない。呼び直しもしない
* 最後まで実行できたとき：`isError` は `false`。`content` の先頭に文字「手順 <名前> を再生した（操作 <個数> 個）」。その後ろに、手順の中の `take_screenshot` で撮った画像を、撮った順に一つずつ入れる（形は `take_screenshot` と同じ `image/png`）
* 再生中に呼んだとき：`procedure_running`。引数の確かめの後、手順を読む前に見るので、ない名前でも `procedure_running` になる。二行目に、再生中の手順の名前を書く
* 再生の振る舞い（`call_procedure`）：始めに、呼び出しをたどって届く手順もすべて一度だけ読み、再生の途中で直されたり名前を直されたりしても、読んだ中身と名前で最後まで流す。始める前の確かめは、呼ばれる手順の中の操作にも広げ、操作の引数・呼ぶ手順がある・循環しない・大きすぎない、を確かめる。`call_procedure` に来たら、呼ばれる手順の操作を先頭から順に実行し、終わったら呼ぶ側の次の操作に進む。呼ばれる手順の中で撮った画像も、撮った順に結果に入れる。文字「手順 <名前> を再生した（操作 <個数> 個）」の名前と個数は、`run_procedure` で指した手順のもの。呼ばれる手順を再生している間も再生中で、`procedure_running` の二行目の名前は、`run_procedure` で指した手順の名前
* 再生の振る舞い（足し）：`wait` に来たら、決めた時間だけ待ってから次の操作に進む。待っている間も再生中。呼ぶ側が切れたり取り消したりしたら、次の操作に進まずに止める
* ないとき：`procedure_not_found`
* 途中で止まったとき：`procedure_step_failed`。`content` は文字一つだけで、画像は入れない。文字は次の形

  ```
  procedure_step_failed
  手順 <名前> の <番号> 番目の操作（<操作の名前>）で止まった：<元の code>
  <元の説明（あれば）>
  ```

  `<番号>` は 1 から数える。`<元の code>` は、その操作を同じ名前のツールで呼んだときに返る `code`。始める前の確かめで止まったときは、`invalid_arguments`・`procedure_not_found`・`procedure_call_cycle`・`procedure_too_large`・`procedure_values_mismatch` のどれかで、操作は一つも実行していない
  * 呼び出しをたどった先で止まったときの二行目は、`run_procedure` で指した手順から止まった操作までの道筋で、一段ごとに「手順 <名前> の <番号> 番目の操作（<操作の名前>）」を書き、` → ` でつなぎ、最後に「で止まった：<元の code>」を付ける。番号は手順ごとに 1 から数え、名前は再生を始めたときに読んだ名前。呼び出しのない手順で止まったときは一段だけで、上の形と同じ。始める前の確かめで止まったときも、当たった操作（再生したときに実行する順で一番先のもの）までの道筋を書く

### 位置の表のツール

利用者が作った位置の表を、qata-server に読み込み、構成ごとに版をつけて持ち、引く。ファイルの形は [../schemas/position-table.schema.json](../schemas/position-table.schema.json) だけを正とし、ここには写さない。どのツールもテストする端末を操作しないので、手順の再生中でも `procedure_running` で断らない。失敗したときは `isError` を `true` にし、一行目にエラーの `code`、二行目から説明にする。ファイルの場所とファイルの中身（名前・位置・キーの値）は、エラーの説明とログに出さない。

* 版：読み込むたびに、その構成で一番大きい番号の次（初めては 1）の版にする。構成ごとに別に数える。中身が前の版と同じでも新しい版にする。読み込めなかったときは、何も保存せず、番号も使わない。同時に読み込んでも番号は重ならず抜けない。書きかけの版は引けない。前の版は消さない
* 保存先：手順と同じ保存先（`--db-file`）。起動し直しても残り、読み込んだ後に元のファイルが変わっても、保存した版は変わらない

#### `import_position_table`

* 説明：「qata-server と同じ端末にある位置の表のファイル（JSON）を、場所を指して読み込み、構成の新しい版として保存する」という意味のことと、形は `position-table.schema.json` であること
* 引数：`path`（必須）。`inputSchema` は `{"type": "object", "properties": {"path": {"type": "string", "minLength": 1}}, "required": ["path"], "additionalProperties": false}`
* `path`：qata-server が動く端末の絶対の場所。絶対の場所とみなすのは、ドライブ文字と `:\` か `:/` で始まる場所だけ（区切りの `\` と `/` はまぜてよい）。ネットワークの場所（`\\` か `//` で始まる）、ドライブのない場所、`C:a.json` の形は `invalid_arguments` で断る
* 確かめる順：引数の形（`invalid_arguments`）→ ファイルを読めるか（`position_table_file_unreadable`）→ 形に合うか（`invalid_position_table`）→ 保存。最初に当たったものだけを返す
* 読み込めたとき：文字「位置の表 <構成> の版 <番号> を読み込んだ（画面の状態 <個数> 個、UI 要素 <個数> 個）」。UI 要素の個数は、すべての画面の状態の `elements` の数の和
* `invalid_position_table` の説明：どこが合わないか（何番目の画面の状態の、何番目の UI 要素か、どの欄か。JSON として読めないときは何行目か）と、どの決まりに外れたか。同じ名前が二つあるときは、二つ目が何番目か。番号は 1 から数える

#### `list_position_tables`

* 説明：「読み込んだ位置の表を、構成ごとに版の一覧で返す」
* 引数：なし。`inputSchema` は `take_screenshot` と同じ
* 返すもの：文字一つ。中身は JSON の `{"position_tables": [{"configuration": <構成>, "versions": [{"version": <番号>, "description": <説明。ないときは空の文字>, "screen_state_count": <個数>, "element_count": <個数>}, ...]}, ...]}`。構成は名前の Unicode のコードポイントの順、版は番号の小さい順。一つもないときは `{"position_tables": []}`

#### `look_up_position_table`

* 説明：「構成・画面の状態・UI 要素の名前で位置の表を引き、画面の位置とキーの名前を返す。版を省けば一番新しい版を引く」
* 引数：`configuration`・`screen_state`・`element`（必須）と `version`（省いてよい）。`inputSchema` は `{"type": "object", "properties": {"configuration": <名前の形>, "screen_state": <名前の形>, "element": <名前の形>, "version": {"type": "integer", "minimum": 1}}, "required": ["configuration", "screen_state", "element"], "additionalProperties": false}`。名前の形は `position-table.schema.json` の `$defs.name` と同じで、qata-server は `$ref` を開いて出す
* 確かめる順：引数の形（`invalid_arguments`）→ 構成と版があるか（`position_table_not_found`）→ 画面の状態があるか（`screen_state_not_found`）→ UI 要素があるか（`element_not_found`）。最初に当たったものだけを返す
* 引けたとき：文字一つ。中身は JSON の `{"configuration": <構成>, "version": <引いた版の番号>, "screen_state": <画面の状態>, "element": <UI 要素>, "position": {"x": <x>, "y": <y>}, "key": <キーの名前>}`。`position` と `key` は、位置の表に書いたものだけを出す（書いていないほうは欄ごと出さない）。`version` を省いたときも、引いた版の番号を出す
* 引けないときの説明：構成・版の番号（省いたときは一番新しい版の番号）・画面の状態・UI 要素の名前のうち、当たったところまで

## エラーの code

| `code` | どんなとき |
| --- | --- |
| `agent_unreachable` | qata-agent につながらない（起動していない、場所の設定が違うなど） |
| `agent_timeout` | qata-agent につながったが、待つ時間の上限までに応答がない |
| `screenshot_failed` | qata-agent が `screenshot_failed` を返した（ロック中・ログオフ中、デスクトップのないセッションなど）。qata-agent の `detail` を説明に入れる |
| `input_failed` | qata-agent が `input_failed` を返した（`press_key`・`tap_screen` で、ロック中・ログオフ中など）。qata-agent の `detail` を説明に入れる |
| `position_out_of_screen` | `tap_screen` で、qata-agent が `position_out_of_screen` を返した（位置が画面の外）。qata-agent の `detail`（受け付ける範囲。モニターのない所のときは、そのことも）を説明に入れる |
| `agent_error` | qata-agent が `screenshot_failed` 以外のエラーを返した、応答が PNG でない、など qata-agent の応答がおかしい。`press_key` では、qata-agent が `input_failed` 以外のエラーを返した、応答の形が契約と違う、など。`tap_screen` では、qata-agent が `input_failed`・`position_out_of_screen` 以外のエラーを返した、応答の形が契約と違う、など |
| `procedure_not_found` | `get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`・`run_procedure` で、その名前の手順がない。`create_procedure`・`update_procedure` で、`call_procedure` の `name` の手順がない（説明に、何番目の操作かと、呼ぼうとした名前を書く） |
| `procedure_already_exists` | `create_procedure` で、同じ名前の手順がもうある。`rename_procedure` で、`new_name` の手順がもうある |
| `procedure_call_cycle` | `create_procedure`・`update_procedure` で、呼び出しが循環する（自分を呼ぶものも）。説明に、何番目の操作かと、循環する手順の名前の並びを書く |
| `procedure_too_large` | `create_procedure`・`update_procedure` で、呼び出しを展開すると、入れ子の深さが 5 段を超える、または実行する操作（`call_procedure` を除く）が 1000 個を超える手順ができる。説明に、超えた手順の名前と、どちらを超えたかを書く |
| `procedure_in_use` | `delete_procedure` で、その手順がほかの手順から呼ばれている。消さない。説明に、直接呼んでいる手順の名前を書く |
| `procedure_values_mismatch` | `create_procedure`・`update_procedure` で、`call_procedure` の `values` が呼ぶ手順のパラメータと合わない（説明に、何番目の操作か・呼ぶ手順の名前・合わないパラメータの名前と、足りない・余る・種類が違うのどれか）。`run_procedure` で、`values` が再生する手順のパラメータと合わない（説明に、合わないパラメータの名前と、どれか）。渡した値は書かない |
| `procedure_running` | 手順の再生中に、`take_screenshot`・`press_key`・`tap_screen`・`run_procedure` を呼んだ。何もせずに断る。二行目に、再生中の手順の名前を書く（文字は `procedure_running` の次の行に「手順 <名前> を再生している。再生が終わってから呼び直す」） |
| `procedure_step_failed` | `run_procedure` で、中の操作が失敗して止まった。二行目に、何番目のどの操作で、どの `code` で止まったかを書く |
| `position_table_file_unreadable` | `import_position_table` で、ファイルがない・フォルダ・読む権限がない・10 MiB を超える・UTF-8 として読めない。説明に理由を書き、場所は書かない |
| `invalid_position_table` | `import_position_table` で、ファイルが JSON として読めない、位置の表の形に合わない、同じ名前の画面の状態や UI 要素が二つある。説明に、どこがどの決まりに外れたかを書く |
| `position_table_not_found` | `look_up_position_table` で、その構成の位置の表を読み込んでいない、または `version` の版がない |
| `screen_state_not_found` | `look_up_position_table` で、引く版に、その画面の状態がない |
| `element_not_found` | `look_up_position_table` で、その画面の状態に、その UI 要素がない（別の画面の状態にあっても） |
| `invalid_arguments` | ツールに、受け付けない引数を渡した。手順のツールでは、`procedure.schema.json` の形に合わないとき（手順の中の操作の誤りは、何番目の操作かを説明に書く）。パラメータの形の誤り（何番目のパラメータか）と、参照の誤り（何番目の操作か）も含む。位置の表のツールの引数の誤りも含む |
| `internal_error` | ほかのどれでもない、予期しないエラー。中の様子が漏れないよう、説明は付けない |

ここにないエラーを足すときは、担当が仮に決めて PR の説明に書き、リードが契約に足す。
