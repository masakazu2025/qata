# qata-server の MCP のインターフェース

qata-server は仮の実装で、qata-agent を MCP のクライアント（Claude Code など）から動かして確かめるためのもの。あとで作り直すので、ここには動かすのに要る分だけを書く。

## つなぎ方

* MCP の Streamable HTTP。場所は `http://127.0.0.1:8100/mcp`（`127.0.0.1` だけで待ち受ける。ポートは起動の引数で変えられる）
* 認証はなし
* 呼ぶ先の qata-agent は一つで、既定は `http://127.0.0.1:8101`。起動の引数で変えられる
* 直接送るとき（`Invoke-WebRequest` や curl）は、ヘッダー `Content-Type: application/json` と `Accept: application/json, text/event-stream` を付ける。`initialize` の応答に `Mcp-Session-Id` があれば、以後の要求に付ける
* `Origin` があり、ループバック（`127.0.0.1`・`localhost`・`[::1]`）でなければ 403 で断る

## ツール `call_agent`

ツールはこれ一つ。qata-agent の `POST /call`（[../qata-agent/openapi.yaml](../qata-agent/openapi.yaml)）に、引数をそのまま渡す。

* 引数：`function`（機能の名前。必須）と `arguments`（object。省いてよい）
* `description`：呼べる機能とその引数を書く。この版では `take_screenshot`（引数なし）だけ
* 成功：qata-agent の `result` が画像なら MCP の画像に、それ以外は JSON の文字にする。配列なら要素ごとに同じようにする
* エラー：`isError` を `true` にし、文字の一行目に `code`、二行目から説明
  * qata-agent が Problem Details を返したら、その `code` と `detail` をそのまま使う
  * qata-agent につながらない：`agent_unreachable`。時間切れ：`agent_timeout`。応答の形がおかしい：`agent_bad_response`。引数の形の誤り：`invalid_arguments`（MCP のライブラリがツールのコードに渡す前に `inputSchema` で断るときは、ライブラリのエラーのまま。どちらかは仕様書に書く。`arguments` に JSON を入れた文字が来て、ライブラリが object として読み直すときは、その object として受ける）。予期しない例外：`internal_error`
