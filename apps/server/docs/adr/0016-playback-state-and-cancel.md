# 0016 再生中かどうかは Playback に持ち、取り消しは run_procedure の POST を ASGI で見る

* 状態：決めた（仮）
* 日付：2026-12-02

## 背景

要件 0007 で、再生中は `take_screenshot`・`press_key`・`tap_screen`・`run_procedure` を断る。呼ぶ側が切れた・取り消したときは再生を止める。[ADR 0015](0015-backend-for-tools.md) の `Backend` と、[ADR 0001](0001-mcp-lowlevel-server.md) の「セッションを持たない形」が関わる。

## 決めたこと

* 再生中かどうかは `procedures/playback.py` の `Playback` が持つ（qata-server に一つ）。`ProcedureService` が作り、`Backend` は `procedures.playback` を同じものとして見る。`Backend` の三つの関数（`get_screenshot`・`press_key`・`tap`）が、引数を確かめたあとに `ensure_idle()` で断る。ツールの関数の形と登録の表は変えない
* 再生は `ProcedureService` が持つ生の `AgentClient` を使うので、`Backend` を通らず、自分では断られない
* 見ることと再生中にすることの間に `await` を置かない。一つのイベントループなので、ロックは要らない。`begin()` は `with` で、どう終わっても解く
* 待つ時計は `operations/wait.py` の `Clock`。`ProcedureService` が受け、テストで差し替える
* qata-agent を呼ぶ操作は `CancelScope(shield=True)` で包み、取り消されても途中で切らない。操作の後に `checkpoint_if_cancelled` で止まる
* 取り消しは `mcp/cancel.py` の ASGI ミドルウェア。セッションなしの形では、SDK は切断も `notifications/cancelled` もツールに伝えないことを、作りながら確かめた。そこで `run_procedure` を呼ぶ POST だけ、本文を読んで番号を覚え、切断（`http.disconnect`）か、同じ番号の取り消しの通知が来たらその POST の処理を取り消す。取り消しは SDK の中を通って再生の `CancelledError` になる

## 理由

* セッションを持つ形に変えると、起動し直しのたびに Claude Code 側のセッションが切れる心配が戻る（ADR 0001 の理由）。影響が大きいので、変えずに ASGI で補う
* 番号だけで当てるので、別のクライアントが同じ番号の取り消しを送ると止まる（制限事項。[playback.md](../design/playback.md) の PLAY-CAUSE-03）

## 影響

* 何台かの端末・クライアントを足すとき（ステップ 40・41）は、再生中かどうかを端末ごとにし、取り消しの当て方を決め直す
