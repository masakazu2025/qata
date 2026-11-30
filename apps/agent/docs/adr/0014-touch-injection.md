# 0014 タップの送り方：InjectTouchInput で送り、画像の位置は仮想画面の左上を足して直す

* 状態：決めた（位置の書き方と基準は仮。人の判断の issue #70）
* 日付：2026-12-01

## 背景

要件 0005 で、`GET /screenshot` の画像の画素の位置を一つタップする。Windows のタッチの入力として送り、マウスの入力に替えない。送る API、跡を残さないやり方、画像の位置から Windows の座標への直し方は、作業者に任された。

## 決めたこと

* タッチの入力は `InjectTouchInput` で送る。タップのたびに `InitializeTouchInjection` を指 1 本・`TOUCH_FEEDBACK_NONE` で呼び、触れる入力（`DOWN`・`INRANGE`・`INCONTACT`）と離す入力（`UP`）を、間を置かずに続けて送る
* タップする処理のスレッドを、その間だけモニターごとの拡大率を意識した状態（`SetThreadDpiAwarenessContext` の `PER_MONITOR_AWARE`）にし、仮想画面とモニターの四角を、拡大率で縮めない画素で読む。Windows の座標は「仮想画面の左上 ＋ 画像の位置」にする
* 画面の形は呼ばれるたびに読む。範囲の外とモニターの間の隙間は `position_out_of_screen` にする

## 理由

* `SendInput` のマウスの入力で送ると、テスト対象のアプリがタッチで受けたときと違う入力になる。`InjectTouchInput` は、人の指と同じタッチの入力として届き、タッチに対応していない古いアプリには、Windows がマウスの左ボタンに直して届ける
* `TOUCH_FEEDBACK_NONE` にすると、触れた位置の丸などの跡が出ず、次の `take_screenshot` の画像を乱さない
* 撮る処理の Pillow（`ImageGrab.grab(all_screens=True)`）も、撮る間だけ同じ状態にして、仮想画面の左上から撮る。同じ状態で読めば、拡大率がモニターごとに違っても、プライマリモニターより左や上にモニターがあっても、画像の上の位置と Windows の座標がそろう
* `InitializeTouchInjection` をタップのたびに呼ぶのは、タップする処理が呼び出しごとに新しいスレッドで回るので、前の初期化の状態を持ち越さないため

## 影響

* 位置の書き方と基準が案 1 のほかに決まったら、`windows/screen.py` の `Screen.to_windows` とテストを直す
* 前面のウィンドウが管理者の権限で動いているとき（UIPI）は、`InjectTouchInput` が成功を返すので見分けられない（キーと同じ制限）
* 対話できるデスクトップの画面でタップが届くか・カーソルがどこに残るかは、人がいる間に確かめる（受け入れ条件の 7〜11）
