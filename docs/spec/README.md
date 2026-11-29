# 仕様書

外部に公開する製品の仕様。

## qata-agent

Windows の端末の上で動き、その端末の画面を撮って返す。

### 接続元

同じ端末（`127.0.0.1`）からの呼び出しだけを受ける。ポートは既定で `8000` で、起動のときに変えられる。

### スクリーンショットを撮る

`GET /screenshot` で、その端末の全モニターを一枚に撮ったスクリーンショットを、PNG（`image/png`）で返す。モニターが2枚以上あるときは、全部のモニターが一枚に写る。応答は圧縮しない。

撮る処理は 10 秒まで待つ。10 秒のうちに終わらないときは、`screenshot_failed` を返す。Windows の撮る処理は途中で止められないので、終わらなかった処理が残っている間は、新しく撮らずにすぐ `screenshot_failed` を返す。残った処理がいつまでも終わらないときは、qata-agent を起動し直す。

末尾に `/` を付けた `/screenshot/` は、送り直さずに `404` を返す。

受け渡しの形は [contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml) にある。

### エラー

エラーは、RFC 9457 の Problem Details に `code` を足した形（`application/problem+json`）で返す。形は [contracts/schemas/problem.schema.json](../../contracts/schemas/problem.schema.json) にある。

| `code` | HTTP | どんなとき |
| --- | --- | --- |
| `screenshot_failed` | 503 | 画面を撮れなかった。撮る処理が 10 秒のうちに終わらなかった、画面がロックされている、UAC の確認の画面が出ている、ログオフしている、ユーザーの切り替えやリモートデスクトップの切断でこのセッションが画面に出ていない、デスクトップのないセッションで動いている、など。どれかは `detail` で分かる |
| `client_not_allowed` | 403 | 接続元が同じ端末でない |
| `not_found` | 404 | ないパスを呼んだ（アプリ共通） |
| `method_not_allowed` | 405 | あるパスを、受け付けないメソッドで呼んだ（アプリ共通） |
| `internal_error` | 500 | ほかのどれでもない、予期しないエラー。`detail` は付けない（アプリ共通） |

### 制限事項

* ほかの端末からは呼べない

* 撮れるのは全モニターをまとめた画面だけ。一つのウィンドウや、一部の範囲だけを撮ることはできない

* 撮った画像は保存しない

* 撮る処理が終わらないまま残ると、qata-agent を起動し直すまで `screenshot_failed` を返し続ける

* デスクトップのないセッション（サービスとして動かしたときなど）では撮れない

* 画面がロックされているとき、UAC の確認の画面が出ているとき、ログオフしているとき、このセッションが画面に出ていないときは撮れない。黒い画像は返さず、`screenshot_failed` を返す

* リモートデスクトップでつないでいるとき、つないだ側でウィンドウを最小化している間は、正しく撮れない。qata-agent からは見分けられないので、黒い画像が `200` で返るか、`screenshot_failed` になる。テストを自動で実行するときは、ウィンドウを最小化しない

* qata-agent の設計の図や表は [apps/agent/docs/design/](../../apps/agent/docs/design/)、qata-server の設計の図や表は [apps/server/docs/design/](../../apps/server/docs/design/) にある

## qata-server

Claude Code などの MCP クライアントに、テスト対象の端末を操作・確認するためのツール（MCP の tool）を出す。ツールが呼ばれると、qata-agent を呼んで結果を返す。

### エンドポイントと接続元

MCP のエンドポイントは、Streamable HTTP で `http://127.0.0.1:8100/mcp` に置く。同じ端末（`127.0.0.1`）からの呼び出しだけを受け、ほかの端末からのものは `403`（`code` は `client_not_allowed`）で断る。ポートは既定で `8100` で、起動のときに変えられる。認証はない。

`/mcp` のほかのパスは置かない。ないパスは `404`（`not_found`）、受け付けないメソッドは `405`（`method_not_allowed`）を、Problem Details で返す（アプリ共通）。`/mcp/` のように末尾に `/` を付けても送り直さず、`404` を返す。

### qata-agent の場所

qata-server が呼ぶ qata-agent の場所（URL）は、既定で `http://127.0.0.1:8000` で、起動のときに変えられる。qata-agent を待つのは 15 秒まで。qata-agent の応答は、圧縮しない形で受ける。

場所には、ユーザー名・パスワード（`…@`）、`?`、`#` を付けられない。付いていたり、URL として正しくなかったりすると、起動のときに止まる。そのときのエラーの文には、秘密が出ないよう、入れた URL を載せず、何が誤りかだけを書く。

### ツール

| ツール | 引数 | 返すもの |
| --- | --- | --- |
| `take_screenshot` | なし | テスト対象の端末の、全モニターを一枚に撮ったスクリーンショット（MCP の画像、`image/png`） |

受け渡しの形は [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md) にある。

### エラー

ツールが失敗したときは、結果を `isError` にし、文字の一行目にエラーの `code`、二行目から説明を書いて返す。

| `code` | どんなとき |
| --- | --- |
| `agent_unreachable` | qata-agent につながらない（起動していない、場所の設定が違うなど） |
| `agent_timeout` | qata-agent が 15 秒のうちに応答しない |
| `screenshot_failed` | qata-agent が画面を撮れなかった（ロック中・ログオフ中など）。qata-agent の説明が入る |
| `agent_error` | qata-agent の応答が使えない（ほかのエラーを返した、PNG でない、64 MB より大きい、圧縮されているなど） |
| `invalid_arguments` | ツールに、受け付けない引数を渡した |
| `internal_error` | ほかのどれでもない、予期しないエラー。説明は付けない |

### 制限事項

* qata-server と qata-agent は、同じ端末で動かす。qata-agent がほかの端末から呼べないため

* つなげる qata-agent は一台だけ

* 撮った画像は保存しない

* ツールは、スクリーンショットを撮るものだけ
