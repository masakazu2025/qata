# 実機で確かめる手順

対話できるデスクトップの画面がある Windows の端末で、人が確かめる。自動のテスト（`real_screen` のマーカー）では確かめられないもの。確かめたら、PR の説明か要件の確認に結果を書く。

起動：`uv run qata-agent`。呼ぶ：`curl.exe -s -X POST http://127.0.0.1:8101/call -H "Content-Type: application/json" -d "{\"function\":\"take_screenshot\"}"`。

| 確かめること | 手順 | 期待 |
| --- | --- | --- |
| ロック中 | Win+L でロックし、同じ端末で、ロックの前に仕掛けた遅延（例：`timeout /t 10` のあとに curl）で呼ぶ | 撮れれば黒い画像が成功で返る。撮る処理が例外なら `screenshot_failed` |
| UAC の確認画面 | 確認画面を出したまま呼ぶ | 黒い画像が成功か `screenshot_failed` か、どちらかを記録する |
| キャプチャを禁止したウィンドウ | `SetWindowDisplayAffinity` で禁止したウィンドウを前に出して呼ぶ | その部分が黒い画像が成功で返る |
| 全画面の DirectX | 全画面の DirectX のアプリを出して呼ぶ | 黒い・古い内容かを記録する |
| マウスのカーソル | カーソルを画面の中央に置いて呼ぶ | カーソルが写るかを記録する |
| 拡大率の違うモニターの混在 | 拡大率の違うモニターをつないで呼ぶ | 画像の大きさが、仮想画面の実際の画素の大きさ |
| 画像のファイルが残らない | 呼ぶ前後で、作業フォルダ・`%TEMP%` のファイルの一覧を比べる | 増えない |
| キーが入る（`press_key`） | 前提：IME をオフ、CapsLock をオフ。メモ帳に空の文書を開く。PowerShell で `Start-Sleep 5; Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8101/call -ContentType application/json -Body '{"function":"press_key","arguments":{"key":"A"}}'` を実行し、5 秒以内にメモ帳を前に出す。続けて `take_screenshot` を呼んで画像を開く | 応答の `result` が `null`。メモ帳に `a` が一文字入り、画像に写る |
| 拡張キー（`press_key`） | メモ帳に数文字を入れる。上と同じ形（先に待ち、メモ帳を前に出す）で `LEFT`、続けて `A` を送る | カーソルが一つ左に動き、`a` がその位置に入る |
| 同時押し（`press_keys`） | 前提：IME をオフ、CapsLock をオフ。メモ帳に数文字を入れる。PowerShell で `Start-Sleep 5; Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8101/call -ContentType application/json -Body '{"function":"press_keys","arguments":{"keys":["CONTROL","A"]}}'` を実行し、5 秒以内にメモ帳を前に出す。続けて同じ待ちの形で `press_key` の `A` を送り、`take_screenshot` を呼んで画像を開く | `press_keys` の応答の `result` が `null`。全選択された文字が `a` 一文字に置き換わり、画像に写る |
| 押す順と拡張キー（`press_keys`） | メモ帳に数文字を入れる。同じ待ちの形で `["SHIFT","LEFT"]` を送る | 直前の一文字が選ばれる（`LEFT` に拡張キーの印が付き、`SHIFT` と合わさって届く） |
| キーが押されたままにならない（`press_keys`） | 同時押しのあと、同じ待ちの形で `press_key` の `A` を送る（Ctrl が残っていれば、`a` ではなく全選択になる） | `a` が入り、Ctrl が残っていない |
| ロック中・UAC の確認画面（`press_key`・`press_keys`） | 画面をロックする前に仕掛けた遅延で `press_key` を呼ぶ。UAC の確認画面を出したまま呼ぶ | 成功（`null`）か `key_input_failed` かを記録する。効かなくても成功が返りうる |
| 権限の高いウィンドウ（`press_key`・`press_keys`） | 管理者権限で開いたメモ帳を前に出して `A` を送る | 成功が返っても文字が入らないかを記録する |
| デスクトップのないセッション | サービスなど、デスクトップのないセッションから起動して呼ぶ | `screenshot_failed`。ログに元の例外が出る |
| デスクトップのないセッション（`press_key`・`press_keys`） | サービスなど、デスクトップのないセッションから起動して `press_key` を呼ぶ | `key_input_failed` か、効かない成功（`null`）かを記録する |
| IME・CapsLock（`press_key`・`press_keys`） | IME をオンにして `A` を送る。CapsLock をオンにして `A` を送る | 成功（`null`）が返り、「あ」などの変換前の文字・大文字が入るかを記録する |
| ユーザーの切り替え・リモートデスクトップの切断（`press_key`・`press_keys`） | 切り替え・切断の前に仕掛けた遅延で `press_key` を呼ぶ | `key_input_failed` か、効かない成功かを記録する |
