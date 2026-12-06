# 0001 MCP のライブラリと、qata-agent を呼ぶ HTTP のクライアント

## 状況

MCP のサーバー（Streamable HTTP）と、qata-agent の `POST /call` を呼ぶ HTTP のクライアントを選ぶ。

## 決めたこと

* MCP は公式の `mcp`（2.x）の `MCPServer` を使い、ツール `call_agent` を `@server.tool` で登録する。ASGI のアプリは `streamable_http_app()` が返す Starlette を uvicorn で動かす
* ツールの引数の検証は、ライブラリに任せる（`function: str`、`arguments: dict`。省くと `{}`、`null` は断る）。JSON を入れた文字は、ライブラリが JSON として読み直して object として受ける（型を変えても残る）。ライブラリが断るときは、ツールのコードを呼ばず、`isError` の文（`Error executing tool call_agent: ...`）で返る。要件が許す「ライブラリのエラーのまま」の側をとる。qata-agent は呼ばれない。`code` の行は付かない。宣言した以外の欄は、ライブラリが無視する
* HTTP のクライアントは `httpx`（`AsyncClient`）。一回の呼び出しごとにクライアントを作って閉じる（接続を持ち続けない。呼ぶ先は同じ端末の一つだけ）
* 待つ時間は `asyncio.timeout` で全体 60 秒。`httpx` の timeout は、つなぐ 10 秒だけにする（読む時間は全体の 60 秒に任せ、二つが競らないように）

## 結果

ツールの引数の形の誤りでは、`invalid_arguments` の `code` が返らない。仕様書の制約事項に書く。ライブラリを替えるときは、この検証の振る舞いが変わる。
