# MCP のインターフェース

qata-server は MCP（Model Context Protocol）のサーバーで、ツールを一つ出す。厳密な定義は契約にある：[mcp.md](../../../contracts/qata-server/mcp.md)。

## つなぎ方

* トランスポートは Streamable HTTP。場所は `http://127.0.0.1:8100/mcp`（ポートは起動の引数で変えられる）
* 認証はない
* 直接送るとき（`Invoke-WebRequest` や curl）は、ヘッダー `Content-Type: application/json` と `Accept: application/json, text/event-stream` を付ける。`initialize` の応答に `Mcp-Session-Id` があれば、以後の要求に付ける

| ツール | 内容 | 仕様書 |
| --- | --- | --- |
| `call_agent` | qata-agent の機能を一つ、1 回実行して結果を返す | [リンク](call.md) |

`/mcp` 以外のパスは、MCP のサーバーの既定の応答（404）を返す。REST のエンドポイントはない。

## ツール `call_agent`

置き換えの形：

```json
{
  "function": "<機能の名前>",
  "arguments": {
    "<引数名>": "<値>"
  }
}
```

| 引数 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| `function` | string | ○ | 実行する機能の名前。qata-agent の `POST /call` の `function` にそのまま渡す |
| `arguments` | object | | 機能の引数。省くと `{}` と同じ。形は機能ごとで、qata-agent の `POST /call` の `arguments` にそのまま渡す |

結果は、成功なら機能の結果の `content`、失敗なら `isError` が `true` の文。変え方は [機能の呼び出し](call.md) にある。

## エラー

失敗は `isError` が `true` で、文（`TextContent`）の一行目が `code`、二行目から説明。

qata-server が自分で返す `code`：

| `code` | 意味 |
| --- | --- |
| `agent_unreachable` | qata-agent につながらない（動いていない・場所が違う・つないだあとで切れた） |
| `agent_timeout` | qata-agent の応答を 60 秒待っても返らない |
| `agent_bad_response` | qata-agent の応答が契約の形に合わない |
| `internal_error` | 予期しない例外 |

ツールの引数の形の誤りは、`code` を持たない文で返る（例外処理を参照）。qata-agent が返した `code`（`unknown_function`・`screen_unavailable` など）は、そのまま通す。意味は [qata-agent の API](../agent/api.md) と各機能のページにある。

## 例外処理

`call_agent` を呼んだときに、上から順に確かめる。最初に当たった行だけを返す。このあとの、qata-agent を呼んでからの失敗は、[機能の呼び出しの例外処理](call.md#例外処理)にある。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| `Origin` のヘッダーがあり、ループバック（`127.0.0.1`・`localhost`・`[::1]`。`http` か `https`。ポートは任意）でない | HTTP の 403 で断る。MCP の要求として扱わない | なし（本文は `origin_not_allowed`） | `Origin` のない要求は断らない。`Origin` が複数あるときは、一つでもループバックでなければ断る。ブラウザを通した、ほかのサイトからの呼び出しを断るため |
| `function` がない・文字でない、`arguments` が object でない（`null` を含む） | qata-agent を呼ばず、`isError` で返す | なし | MCP のライブラリが、ツールの引数を検証して断る。文は `Error executing tool call_agent:` で始まり、`code` の行はない。上の三つ以外の欄は、断らずに無視する |

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| `Host` のヘッダーは確かめない（`Origin` だけ確かめる） | 要件 0014 の「決まったこと」（`Origin` を確かめる）。[ADR 0002](../../../apps/server/docs/adr/0002-origin-guard.md) | なし | 待ち受けは `127.0.0.1` だけ |
| ツールの引数の誤りは、`code` のない文で返る（`invalid_arguments` ではない） | [ADR 0001](../../../apps/server/docs/adr/0001-mcp-library-and-http-client.md) | `isError` が `true` で `code` の行がなければ、引数の形の誤りと読む | |
| `arguments` に、JSON を入れた文字（`"{\"a\":1}"`）を渡すと、JSON として読んで object として受ける（`"s"` のように JSON として読めない文字は断る） | [ADR 0001](../../../apps/server/docs/adr/0001-mcp-library-and-http-client.md) | `arguments` には object をそのまま渡す | クライアントの誤りが成功として返りうる |
| `function`・`arguments` 以外の欄を付けても、断らずに無視する | [ADR 0001](../../../apps/server/docs/adr/0001-mcp-library-and-http-client.md) | なし | 綴りを誤った欄（`argument` など）は黙って無視され、`arguments` を省いたのと同じになる |
