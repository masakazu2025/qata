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
| `screenshot_failed` | 503 | 画面を撮れなかった。画面がロックされている、UAC の確認の画面が出ている、ログオフしている、ユーザーの切り替えやリモートデスクトップの切断でこのセッションが画面に出ていない、デスクトップのないセッションで動いている、など。どれかは `detail` で分かる |
| `client_not_allowed` | 403 | 相手が同じ端末でない |
| `not_found` | 404 | ないパスを呼んだ（アプリ共通） |
| `method_not_allowed` | 405 | あるパスを、受け付けないメソッドで呼んだ（アプリ共通） |
| `internal_error` | 500 | ほかのどれでもない、予期しないエラー。`detail` は付けない（アプリ共通） |

### 制限事項

* ほかの端末からは呼べない

* 撮れるのは全モニターをまとめた画面だけ。一つのウィンドウや、一部の範囲だけを撮ることはできない

* 撮った画像は保存しない

* デスクトップのないセッション（サービスとして動かしたときなど）では撮れない

* 画面がロックされているとき、UAC の確認の画面が出ているとき、ログオフしているとき、このセッションが画面に出ていないときは撮れない。黒い画像は返さず、`screenshot_failed` を返す

* リモートデスクトップでつないでいるとき、つないだ側で窓を最小化している間は、正しく撮れない。qata-agent からは見分けられないので、黒い画像が `200` で返るか、`screenshot_failed` になる。テストを自動で回すときは、窓を最小化しない

* qata-agent の設計の図や表は [apps/agent/docs/design/](../../apps/agent/docs/design/)、qata-server の設計の図や表は [apps/server/docs/design/](../../apps/server/docs/design/) にある

## qata-server

Claude Code などの MCP クライアントに、テストする端末を操作・確認するための道具（MCP の tool）を出す。道具が呼ばれると、qata-agent を呼んで結果を返す。

### 受け付ける相手

MCP の口は、Streamable HTTP で `http://127.0.0.1:8100/mcp` に置く。同じ端末（`127.0.0.1`）からの呼び出しだけを受け、ほかの端末からのものは `403`（`code` は `client_not_allowed`）で断る。ポートは既定で `8100` で、起動のときに変えられる。認証はない。

### qata-agent の場所

qata-server が呼ぶ qata-agent の場所（URL）は、既定で `http://127.0.0.1:8000` で、起動のときに変えられる。qata-agent を待つのは 15 秒まで。

### 道具

| 道具 | 引数 | 返すもの |
| --- | --- | --- |
| `take_screenshot` | なし | テストする端末の、全モニターを一枚に撮ったスクリーンショット（MCP の画像、`image/png`） |

受け渡しの形は [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md) にある。

### エラー

道具が失敗したときは、結果を `isError` にし、文字の一行目にエラーの `code`、二行目から説明を書いて返す。

| `code` | どんなとき |
| --- | --- |
| `agent_unreachable` | qata-agent につながらない（起動していない、場所の設定が違うなど） |
| `agent_timeout` | qata-agent が 15 秒のうちに応答しない |
| `screenshot_failed` | qata-agent が画面を撮れなかった（ロック中・ログオフ中など）。qata-agent の説明が入る |
| `agent_error` | qata-agent の応答が使えない（ほかのエラーを返した、PNG でない、64 MB より大きいなど） |
| `invalid_arguments` | 道具に、受け付けない引数を渡した |
| `internal_error` | ほかのどれでもない、予期しないエラー。説明は付けない |

### 制限事項

* qata-server と qata-agent は、同じ端末で動かす。qata-agent がほかの端末から呼べないため

* つなげる qata-agent は一台だけ

* 撮った画像は保存しない

* 道具は、スクリーンショットを撮るものだけ
