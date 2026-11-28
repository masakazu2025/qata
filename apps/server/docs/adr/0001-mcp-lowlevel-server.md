# 0001 MCP の口を、SDK の低い層の `Server` で、セッションなしに置く

* 状態：決めた
* 日付：2026-11-28

## 背景

契約（ルートの `contracts/qata-server/mcp.md`）は、道具 `take_screenshot` の `inputSchema` を `{"type": "object", "properties": {}, "additionalProperties": false}` と決め、撮れなかったときは `isError` にして、一行目に `code`、二行目から説明を書くと決めている。`internal_error` には説明を付けない。

MCP の SDK（`mcp` 2.x）には、関数から道具を作る `MCPServer`（もとの FastMCP）と、低い層の `Server` がある。

## 決めたこと

* `MCPServer` ではなく、低い層の `mcp.server.Server` を使い、`tools/list` と `tools/call` を自分で書く（`src/qata_server/mcp_server.py`）

* Streamable HTTP の口は、`Server.streamable_http_app()` が作る `/mcp` の道を、FastAPI のアプリに足して置く。SDK のセッションの管理は、FastAPI の lifespan で動かす

* セッションを持たない形（`stateless_http=True`）にし、応答は SSE でなく JSON（`json_response=True`）で返す

## 理由

* `MCPServer` は、関数の引数から `inputSchema` を作るので、`additionalProperties: false` が付かず、`title` などが足される。契約どおりの形にするには、作られたものを中から書き換えることになる

* `MCPServer` は、道具の中で予期しない例外が起きると、その文をそのまま結果に入れる。契約の「`internal_error` には説明を付けない」に合わせるには、どのみち道具の中で全部の例外を受けることになる。それなら結果も自分で作るほうが、契約との対応が一か所で読める

* 道具は一回呼んで一回返すだけで、通知も途中経過もない。セッションを持たないほうが、qata-server を起動し直したときに Claude Code 側のセッションが切れる心配がなく、動きも単純になる

## 影響

* 道具を足すときは、`list_tools` と `call_tool` に手で足す。道具が増えて手間になったら、`MCPServer` に移すかを考え直す

* 途中経過を送る道具（長い実行など）を足すときは、セッションと SSE が要るかを見直す
