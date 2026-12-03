# 0009 エラーの扱い：中身は QataError を投げ、口で契約の code と形に変える

* 状態：決めた
* 日付：2026-11-30

## 背景

設計の型（`.claude/skills/worker-flow/app-structure.md` の「設計の型」）で、エラーは「中身は例外、口で契約のコードに変える」と決まった。変える表はアプリに一か所（qata-server は `errors.py`）にする。qata-server では、ツールの結果のエラー（MCP）と、HTTP の口のエラー（Problem）の二つの形があり、これまで `mcp_server.py`・`app.py`・`app.py` の中の相手の確かめに、code と title がばらばらに書いてあった。

## 決めたこと

* 基底の例外は `errors.py` の `QataError` 一つにし、`code`（`Code`）と、人が読める説明（`message`）を持たせる。中身（今は `agent/`）は、失敗をこれで投げる。中身は MCP の結果の形も HTTP の状態も知らない
* `errors.py` に置くもの：`Code`（契約の code の一覧。ツールの結果のものと、HTTP の口のアプリ共通のもの）、`to_code`（例外 → code と説明。`QataError` でない例外は `internal_error` で、説明を付けない）、`ROUTING_PROBLEMS`（FastAPI の 404・405 → code と title）、`CLIENT_NOT_ALLOWED`（相手の確かめで断るときの状態・code・title）
* `errors.py` は I/O も口の形も import しない（import-linter で確かめる）
* 口は、`errors.py` の表で code を決め、形だけを作る
  * MCP のツール：`mcp_server.error_result` が `to_code` を呼び、一行目に code、二行目から説明の `isError` の結果にする。引数の誤りも `QataError(invalid_arguments)` を投げて同じ道を通す
  * HTTP の口：`app.common_http_problem` が `ROUTING_PROBLEMS` で、`loopback.LoopbackOnly` が `CLIENT_NOT_ALLOWED` で Problem を作る
* ないツールの名前は、ツールの結果ではなく MCP のプロトコルのエラー（SDK の `MCPError`）のままにする（[0002](0002-error-codes.md)）
* qata-agent の Problem を読んで `QataError` にするのは `agent/response.py`。これは相手の契約を読むところで、qata-server の code に変える表ではない（`screenshot_failed` だけをそのまま通し、ほかは `agent_error`）
* 予期しない例外のスタックは、口（`error_result`）で一回だけログに出す（[logging.md](../design/logging.md) の LOG-EVENT-04）

## 理由

* code を一か所に集めると、ツールや REST のパスが増えても、同じ失敗が同じ code になる。ステップを進めると口が MCP と REST の二つになるので、どちらの口からも同じ表を引けるようにした
* `errors.py` を I/O なしにしておくと、中身（`agent/`、これから足す機能のフォルダ）から import しても、口や外の部品に引きずられない

## 影響

* REST のインターフェース（ステップ 9）を足すときは、`to_code` を呼んで Problem を作る処理を `rest/` に置き、表は `errors.py` のまま使う
* 契約に code が足されたら、`Code` に足す（`tests/test_contract.py` が、契約の code がすべて `Code` にあることを確かめる）
