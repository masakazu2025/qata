# 0010 組み立て：起動のところで一度に組み、口には型で渡す

* 状態：決めた
* 日付：2026-11-30

## 背景

設計の型（`.claude/skills/worker-flow/app-structure.md` の「設計の型」）で、組み立ては「FastAPI の `Depends` と、起動のところ（`app.py`）で一度に組み立てる。DI のライブラリは入れない」と決まった。qata-server の今の外とのやり取りは、qata-agent を呼ぶ `AgentClient` だけ。

## 決めたこと

* `__main__.main` が設定（引数と環境変数）を読み、ログを `log.setup()` で整え、中身の `AgentClient` を一つ作って `create_app` に渡す
* `app.create_app(source)` が、受け取った中身を口に差し込む。MCP のインターフェース（`create_mcp_server(source)`）を作り、相手の確かめ（`LoopbackOnly`）を付け、HTTP のエラーの置き換えを登録する。`app.py` は組み立てるだけで、振る舞いを持たない
* 口は中身を型（`mcp_server.ScreenshotSource` の Protocol）で受け、`AgentClient` を import しない。テストはモック（`FakeSource`、httpx の `MockTransport` を渡した `AgentClient`）を同じ口から渡す
* MCP のインターフェースは FastAPI のパスでないので、`Depends` は使わず、`create_mcp_server` の引数で渡す（ツールの関数は閉じた変数で中身を持つ）。`Depends` は REST のパス（ステップ 9）から使う
* DI のライブラリ・汎用の入れ物は入れない

## 理由

* 組み立てを一か所に置くと、どの中身がどの口につながっているかを `create_app` だけで読める。外とのやり取りが増えても（DB はステップ 3）、`__main__` で作って `create_app` に渡す一本の道のままにできる
* 口が型で受けると、本物の qata-agent を立てずに口を確かめられる

## 影響

* DB（ステップ 3）を足すときは、エンジンとセッションを `__main__` か `create_app` の lifespan で作り、REST のパスへは `Depends` で、MCP のツールへは引数で渡す。そのときにこの記録へ追記するか、置き換える
