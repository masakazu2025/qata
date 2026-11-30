# 0011 同期・非同期：口も中身も async def で書く

* 状態：決めた
* 日付：2026-11-30

## 背景

設計の型（`.claude/skills/worker-flow/app-structure.md` の「設計の型」）で、qata-server は非同期（`async def`）、qata-agent は同期と決まった。qata-server は、一つのツールの呼び出しの中で qata-agent を待つ。これから手順の再生（ステップ 3）で、待つ相手が増える。

## 決めたこと

* MCP のツール・HTTP の口・中身（`agent/`）は `async def` で書き、uvicorn の一つのイベントループで回す
* qata-agent は `httpx.AsyncClient` で呼ぶ。httpx の待つ時間は一回の読み書きごとなので、一回の呼び出し全体の上限は `anyio.fail_after` で置く（[0003](0003-agent-timeout.md)）
* 待つ処理は anyio の関数で書く（`anyio.fail_after`・`anyio.sleep` など）。イベントループを止める同期の処理（`time.sleep`、同期の HTTP、重いファイルの読み書き）は、`async def` の中に置かない。どうしても要るときは `anyio.to_thread.run_sync` で別のスレッドに出す。ruff の `ASYNC` の規則で確かめる
* 起動の設定（`__main__.parse_args`）と、値の確かめ（`agent/url.normalize_agent_url`）・応答の見分け（`agent/response.extract_screenshot`）のような I/O のない関数は、`def` のままにする
* テストは pytest の anyio のマーカー（`pytestmark = pytest.mark.anyio`、`anyio_backend` は `asyncio`）で回す

## 理由

* qata-agent を待つ間に、ほかの呼び出し（別のツールや、ステップ 9 からの REST）を止めないため
* MCP の SDK と FastAPI がどちらも非同期で、同期の関数を混ぜると、スレッドに出すか止めるかを毎回選ぶことになる。I/O のあるところをすべて非同期にそろえると、その選び直しがいらない

## 影響

* DB（ステップ 3）は SQLAlchemy の非同期の口（`AsyncSession`）で書く。SQLite の非同期の口を選ぶのは、そのときの PR
