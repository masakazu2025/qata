# 0011 同期と非同期：中身は同期、待つ時間の上限が要る口だけ非同期

* 状態：決めた
* 日付：2026-11-30

## 背景

app-structure.md の「設計の型」で、qata-agent は同期（`def`。FastAPI がスレッドで回す）と決まった。ただし `/screenshot` の口は、0003 で非同期（`async def`）にしている（[0007](0007-capture-timeout.md)）。今のコードでの当てはめ方と、型から外れている理由を残す。

## 決めたこと

* 中身（`screenshot.py`・`session.py`、ステップ 1 からの `windows/`）は同期の `def` で書く。Windows の API も Pillow も同期で、途中で止める口がないため

* 口は、待つ時間の上限が要らなければ同期の `def` にし、FastAPI にスレッドで回させる（型のとおり）

* 待つ時間の上限が要る口は、`async def` にし、中身を `runner.py` の `CaptureRunner` で回す。`CaptureRunner` は、呼ばれるたびに専用のスレッドで中身を始め、`asyncio.wait_for` で上限まで待つ。今は `/screenshot` だけがこれに当たる

* ミドルウェアとエラーの受けは `async def` にする（Starlette の形）。中で待つ処理は呼ばない

* 専用のスレッドには、呼んだ口のログの文脈（`contextvars`）を写して渡す（仕様書の [ログ](../../../../docs/spec/agent/operation.md#ログ)）

## 理由

* 止められない中身を、FastAPI のスレッドの溜まり（anyio の 40 本）で回すと、返らない中身が溜まりを埋め、ほかの口まで止まる（[0007](0007-capture-timeout.md)）。上限を置くには、溜まりの外のスレッドで回して、待つのをやめるしかない

* 上限の要らない口まで非同期にすると、中身を呼ぶたびにスレッドへ出す書き方が要り、書き違えると待ち受けのループが止まる。型のとおり同期にしておけば、FastAPI が溜まりで回す

## 影響

* ステップ 1 で操作（キーなど）を足すとき、返らないおそれのある Windows の API を呼ぶなら、その口も `CaptureRunner` と同じ形で回す。そのとき `CaptureRunner` を撮る処理に限らない名前と置き場所にするかを、その要件で決める
  * 追記（2026-11-30）：要件 0004 で、`CaptureRunner` を `TimedRunner`（置き場所は `runner.py` のまま）にした。回す処理は `run` の引数で、エラーとログの文（`Wording`）は作るときに、操作ごとに渡す。`TimedRunner` は操作ごとに一つ作り、上限を過ぎた処理の数も操作ごとに数える。`POST /key-press` も同じ形で回す
