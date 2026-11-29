# 0009 エラーの扱い：中身は例外、口で契約のコードに変える

* 状態：決めた
* 日付：2026-11-30

## 背景

app-structure.md の「設計の型」で、エラーの扱いは「中身は例外を投げ、口で契約のコードに変える」と決まった（coding-rules.md の「エラー」）。変える表はアプリに一か所だけにし、qata-agent では `problem.py` に置く。

今までは、`ScreenshotError` を `screenshot_failed` にするのも、フレームワークの `404`・`405` を `not_found`・`method_not_allowed` にする表（`_STATUS_CODES`）も、`app.py` の口の中に書いていた。code ごとのステータスと title（`KINDS`）は `problem.py` にあり、表が二か所に分かれていた。

## 決めたこと

* 基底の例外 `AgentError` を `problem.py` に置き、契約の `code` をクラスの値として持たせる。中身の例外はその子にする（今は `screenshot.py` の `ScreenshotError`、`code` は `screenshot_failed`）。例外の文は、そのまま `detail` になる。基底の `code` は `internal_error` で、`code` を決めていない例外は、中の様子を出さないよう `detail` を付けない

* `problem.py` だけが、例外と HTTP の形をつなぐ：`Code`（契約の code）・`AgentError`・`KINDS`（code ごとのステータスと title）・`code_for_status`（フレームワークのステータスを code に）・`problem_response`・`error_response`

* `app.py` の口は、例外の種類ごとに一つずつ受けて、`problem.py` を呼ぶだけにする
  * `AgentError`：警告のログ（`operation` と `code` を添える）を出して、`error_response` で返す
  * フレームワークの HTTP のエラー：`code_for_status` で code にする
  * そのほかの例外：`internal_error`。`detail` は付けない。スタックは uvicorn が一回だけ出す

* 中身は HTTP のステータスを知らない。新しい失敗のしかたを足すときは、`AgentError` の子を足し、契約にない code なら `Code` と `KINDS` に足す（[contracts/README.md](../../../../contracts/README.md) の手順で、PR の説明に書く）

* 握りつぶさない。捕まえて決めた値に倒すときは、ログに残してから倒す（今は `screenshot.ensure_visible` が、画面の状態を調べられないときに警告を出して撮る側に倒す。[screen-state.md](../design/screen-state.md) の STATE-READ-07）

## 理由

* 例外の種類ごとに口で `if` を書くと、操作が増えるたびに口が育つ。code を例外に持たせれば、口は `AgentError` を一つ受けるだけで済む

* 基底の例外を、別のファイルにせず `problem.py` に置いた。app-structure.md の qata-agent の形では、エラーの形と変える表を `problem.py` の一か所にしているため。中身から `problem.py` を import すると `fastapi.responses` も読まれるが、中身が使うのは `AgentError` と `Code` だけで、HTTP の形には触れない

## 影響

* `windows/` と `api/` を作るとき（ステップ 1）も、例外は `AgentError` の子にし、口は `api/` の中で同じように受ける。受ける口は `app.py` の一か所のまま
