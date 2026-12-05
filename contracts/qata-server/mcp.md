# qata-server の MCP のインターフェース

MCP のクライアント（Claude Code など）から、qata-server のツールを使うための取り決め。qata-server のインターフェースは MCP だけで、REST のエンドポイントは置かない。

qata-server は、ツール `call_agent` を受けると、設定で決めた一つの qata-agent の `POST /call`（[../qata-agent/openapi.yaml](../qata-agent/openapi.yaml)）に、機能の名前と引数をそのまま渡し、応答を MCP の結果に変えて返す。

## つなぎ方

* 方式：MCP の Streamable HTTP
* 場所：`http://127.0.0.1:8100/mcp`。`127.0.0.1` だけで待ち受け、同じ端末からだけ受ける。既定のポートは `8100` で、起動の引数で変えられる。パスは `/mcp` で変えない
* 認証：なし（同じ端末からだけ受けるため）
* `POST` の応答は、JSON（`Content-Type: application/json`）で返す。SSE（`text/event-stream`）では返さない
* 呼ぶ先の qata-agent：既定は `http://127.0.0.1:8101`（qata-agent の既定の待ち受け）。起動の引数で、qata-agent の URL を一つ決める

### クライアントが付けるヘッダーと送る順

MCP のクライアント（MCP Inspector・Claude Code）は、次を自分で行う。`Invoke-WebRequest` や curl で直接送るときは、次のとおりに送る。

1. `POST /mcp` に、JSON-RPC の `initialize` を送る。ヘッダーは次の二つを付ける
   * `Content-Type: application/json`
   * `Accept: application/json, text/event-stream`（MCP の仕様で、二つとも並べる。片方だけだと断られる）
2. `initialize` の応答のヘッダーに `Mcp-Session-Id` があれば、その値を、以後のすべての要求のヘッダー `Mcp-Session-Id` にそのまま付ける。qata-server がセッションを持つか（ヘッダーを返すか）は、qata-server の仕様書に書く
3. 以後の要求には、ヘッダー `MCP-Protocol-Version` に、`initialize` の応答の `result.protocolVersion` の値を付ける
4. JSON-RPC の通知 `notifications/initialized` を送る（応答は 202 で、本文はない）
5. `tools/list`・`tools/call` を送る。ヘッダーは 1 の二つと、2・3 のもの

### 出どころの確かめ

MCP の Streamable HTTP の仕様のとおり、ヘッダー `Origin` を確かめる。

* `Origin` があり、`http://127.0.0.1`・`http://localhost`・`http://[::1]`（ポートは問わない）のどれでもなければ、MCP に入る前に断る。状態コードは `403`、本文は文字（`text/plain`）で `Invalid Origin header`。ツールは呼ばない
* `Origin` がない要求と、上のどれかの `Origin` の要求は、断らない
* MCP のライブラリが、ヘッダー `Host` も確かめる作りなら、それを外さない（`127.0.0.1`・`localhost`・`[::1]` の `Host` は通す）。確かめるかと、断るときの状態コードは、qata-server の仕様書に書く

## ツール

ツールは `call_agent` 一つ。機能ごとのツールは作らない（[要件 0014](../../requirements/0014-agent-call-screenshot/README.md) で人が決めた）。

### `call_agent`

テストする端末の qata-agent で、機能を一つ実行して、結果を返す。

* 説明（クライアントに見せる `description`）：次の中身を書く。文面は qata-server の作業者が決める
  * テストする端末（Windows）の qata-agent で、機能を一つ実行して結果を返すこと
  * `function` に機能の名前、`arguments` に引数を渡すこと
  * 呼べる機能と、機能ごとの引数と結果。この版では次の一つ
    * `take_screenshot`：端末の画面（すべてのモニターを一枚にしたもの）を撮って、PNG の画像で返す。引数はない（`arguments` は省くか `{}`）
  * 機能を足したら、ここと `description` に足す。機能の名前・引数・結果の正は、qata-agent の契約（[../qata-agent/openapi.yaml](../qata-agent/openapi.yaml) の「機能」）

* 引数：qata-agent の `POST /call` の本文（`Call`）と同じ形。`inputSchema` は次のとおり

  ```json
  {
    "type": "object",
    "required": ["function"],
    "properties": {
      "function": { "type": "string", "description": "実行する機能の名前（take_screenshot など）" },
      "arguments": { "type": "object", "description": "機能に渡す引数。省いたら {}" }
    },
    "additionalProperties": false
  }
  ```

* qata-server は、`function` の値と `arguments` の中身を見ずに、そのまま qata-agent に渡す。`arguments` を省いた呼び出しは、qata-agent にも省いて渡す（どちらでも qata-agent は `{}` と同じに扱う）。機能があるか、引数がその機能に合うかは、qata-agent が決める
* ツールの引数が `inputSchema` に合わない（`function` がない・文字でない、`arguments` が object でない、ほかの欄がある）ときは、qata-agent を呼ばずに断る。断り方は、下の「エラー」の `invalid_arguments`。ただし、MCP のライブラリが、ツールのコードに渡す前に `inputSchema` で断る作りなら、ライブラリのエラー（JSON-RPC のエラーか、`isError` の結果）のままでよい。どちらになるかを qata-server の仕様書に書く

#### 成功の結果

qata-agent が 200 と `CallResult` を返したら、`result` の値を、次のとおり MCP の結果の `content` に変える。この版の qata-server は、`result` の中身を読まず、`Image` の形かどうかだけを見る（中身を読むのは MCP のクライアント）。後の要件で qata-server が中身を使う（保存など）ときは、そのときに契約に足す。

| `result` の値 | `content` |
| --- | --- |
| `Image` の形 | MCP の画像（`ImageContent`）一つ |
| 配列 | 要素ごとに、並びの順のまま変える。`Image` の形の要素は MCP の画像、ほかの要素は MCP の文字（`TextContent`。要素を JSON にした文字） |
| ほかの値（object・文字・数・真偽・`null`） | MCP の文字一つ。`result` の値を JSON にした文字 |

`Image` から MCP の画像への変え方：

```json
{ "type": "image", "mime_type": "image/png", "data": "<base64>" }
```

を、

```json
{ "type": "image", "mimeType": "image/png", "data": "<base64>" }
```

にする（`data` は変えずに写す）。結果の `isError` は付けないか `false`。

`take_screenshot` の結果は、MCP の画像一つになる。

#### エラー

結果の `isError` を `true` にし、`content` に MCP の文字を一つ入れる。文字の一行目に `code`、二行目から人が読める説明を書く（[../README.md](../README.md) の「形式」）。

```json
{ "type": "text", "text": "agent_unreachable\nqata-agent（http://127.0.0.1:8101）につながらない。qata-agent が動いているか、呼ぶ先の設定を確かめる" }
```

* qata-agent が Problem Details（[../schemas/problem.schema.json](../schemas/problem.schema.json)）を返したら、一行目は qata-agent の `code` をそのまま、二行目からは qata-agent の `detail`（ないときは `title`）にする。qata-agent の `code` の一覧は、qata-agent の契約にある
* qata-server が自分で返すエラーは、次のとおり

| `code` | どんなとき |
| --- | --- |
| `invalid_arguments` | ツールの引数が `inputSchema` に合わない。qata-agent を呼ばない |
| `agent_unreachable` | qata-agent につながらない（動いていない・呼ぶ先の設定が違う）。説明に、呼ぶ先の URL と、qata-agent が動いているか・呼ぶ先の設定を見るように書く |
| `agent_timeout` | qata-agent の応答が、待てる時間の上限までに返らない。待つのをやめるだけで、qata-agent の側の実行は止めない |
| `agent_bad_response` | qata-agent の応答が、契約の形に合わない（200 なのに `CallResult` の形でない、エラーの状態コードなのに Problem Details の形でない、JSON として読めない、など） |
| `internal_error` | 予期しない例外。中の様子（スタック・ファイルの場所）を結果に出さない |

* 説明とログに、呼ぶ先の URL のユーザー名・パスワードと、問い合わせの文字列（`?` から後ろ）を出さない
