# 0010 組み立て：create_app の一か所で組み立て、差し替えるものは引数で渡す

* 状態：決めた
* 日付：2026-11-30

## 背景

app-structure.md の「設計の型」で、組み立ては「FastAPI の `Depends` と、起動のところ（`app.py`）で一度に組み立てる。DI のライブラリは入れない」と決まった。qata-agent で今それをどう当てはめているかを残す。

## 決めたこと

* 組み立てるのは `app.py` の `create_app` だけにする。撮る処理（`capture`）と待つ時間の上限（`capture_timeout`）を引数で受け、`CaptureRunner` を作り、口（ループバックの確かめ・エラーの受け・`/screenshot`）を差し込む

* 起動（`__main__.py`）は `create_app()` を既定の値で呼び、ログの設定（`log.config()`）と一緒に uvicorn に渡すだけにする

* テストは、本物の画面を使わない撮る処理を `create_app` の引数で渡す。差し替えるものは撮る処理の一つだけなので、Protocol は作らず、`Callable[[], bytes]` で受ける（先回りの抽象化をしない）

* `/screenshot` の口は、`create_app` の中で作った `CaptureRunner` を、口を足す関数（`add_screenshot_route`）の引数で受ける。今は口が一つなので `Depends` は使わない。テストが数を見るために、`app.state.runner` にも置く

## 理由

* 組み立てを一か所にすると、テストと起動で、同じ組み立て方のまま中身だけを替えられる

* 口が一つのうちに `Depends` を入れても、受け渡しが一段増えるだけで、差し替えやすさは変わらない

## 影響

* `api/<操作>.py` に口を分けるとき（ステップ 1）に、口が `CaptureRunner` などを受ける形を `Depends`（`request.app.state` から引く）にする。そのとき、組み立ては今のまま `create_app` の一か所に置く
  * 追記（2026-11-30）：要件 0004 で `api/` に分けた。`create_app` がパスごとに使うもの（`/screenshot` なら撮る処理と `TimedRunner`）を組み立てて `app.state` に置き、パスの関数は `Depends` でそれを引く。テストは今までどおり `create_app` の引数で差し替える。パスの足し方は [0012](0012-operation-registry.md)
