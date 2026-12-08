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
| ロック中・UAC の確認画面（`press_key`） | 画面をロックする前に仕掛けた遅延で `press_key` を呼ぶ。UAC の確認画面を出したまま呼ぶ | 成功（`null`）か `key_input_failed` かを記録する。効かなくても成功が返りうる |
| 権限の高いウィンドウ（`press_key`） | 管理者権限で開いたメモ帳を前に出して `A` を送る | 成功が返っても文字が入らないかを記録する |
| デスクトップのないセッション | サービスなど、デスクトップのないセッションから起動して呼ぶ | `screenshot_failed`。ログに元の例外が出る |
| デスクトップのないセッション（`press_key`） | サービスなど、デスクトップのないセッションから起動して `press_key` を呼ぶ | `key_input_failed` か、効かない成功（`null`）かを記録する |
| IME・CapsLock（`press_key`） | IME をオンにして `A` を送る。CapsLock をオンにして `A` を送る | 成功（`null`）が返り、「あ」などの変換前の文字・大文字が入るかを記録する |
| ユーザーの切り替え・リモートデスクトップの切断（`press_key`） | 切り替え・切断の前に仕掛けた遅延で `press_key` を呼ぶ | `key_input_failed` か、効かない成功かを記録する |
| 画像の位置が押される（`tap_point`） | メモ帳を開き、`take_screenshot` で画像を開いて、メモ帳のメニュー（ファイルなど）の画素の位置を読む。`Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8101/call -ContentType application/json -Body '{"function":"tap_point","arguments":{"x":<読んだ x>,"y":<読んだ y>}}'` を実行し、続けて `take_screenshot` を呼ぶ | 応答の `result` が `null`。次の画像で、押したメニューが開いている |
| 拡大率・モニターの並び（`tap_point`） | 拡大率が 100% でないモニターと、プライマリより左か上のモニターで、上と同じことをする | 画像で見た位置が押される（ずれない） |
| 跡が出ない（`tap_point`） | 押した直後に `take_screenshot` を呼ぶ | 押した位置に丸などの跡が写らない |
| 画面の外（`tap_point`） | 画像の幅・高さ以上の `x` か `y`、モニターの間の隙間の位置を送る | `position_out_of_screen`（400）。何も押されない |
| ロック中・UAC の確認画面（`tap_point`） | 画面をロックする前に仕掛けた遅延で `tap_point` を呼ぶ。UAC の確認画面を出したまま呼ぶ | 成功（`null`）か `touch_input_failed` かを記録する。効かなくても成功が返りうる |
| 書き込み中のファイルを読める（`read_file`） | テスト対象のアプリ（なければ `Add-Content` を繰り返す PowerShell）にログを書き続けさせ、そのログの絶対パスで `read_file` を呼ぶ | 応答の `result` にそこまでの中身が入る。呼んだあとも、アプリのログの書き込みが失敗しない |
| 読んでいる間も書ける・名前を変えられる（`read_file`） | 数 MB の書き込み中のファイルを `read_file` で呼びながら、別の窓でそのファイルに追記する・別名にする | 追記・名前の変更が失敗しない |
| 排他で開かれたファイル（`read_file`） | `[IO.File]::Open(<path>,"Open","ReadWrite","None")` で開いたままにして呼ぶ | 待たずに `file_access_denied`（403） |
| 長いパス（`read_file`） | 260 文字を超えるパスのファイルを作り、その絶対パスで呼ぶ | 中身が返る |
| アプリが開いているファイルへの書き込み（`write_file`） | テスト対象のアプリが設定ファイルを開いている状態（削除を許す共有・許さない共有の両方）で、そのファイルへ書く | 許す共有なら置き換わる。許さない共有なら `file_access_denied`（403）で元の中身のまま、一時ファイルが残らない。アプリが新しい中身を読めるかを記録する |
| 書きかけが見えない（`write_file`） | 数 MB を書きながら、別の窓でそのファイルを繰り返し読む | 元の中身か新しい中身だけが読め、空や途中の中身は見えない |
| アクセス権・属性（`write_file`） | 隠しの属性と、独自のアクセス権（`icacls`）を付けたファイルへ書き、`attrib` と `icacls` で書く前と比べる | 属性とアクセス権が同じ |
| Program Files など（`write_file`） | 管理者でないユーザーで動かした qata-agent から `C:\Program Files\...` へ書く | `file_access_denied`（403） |
| アプリが読む（`write_file`） | `cp932`・BOM 付き `utf-8`・`utf-16` で設定ファイルを書き、テスト対象のアプリに読ませる | アプリが文字を正しく読む。BOM の有無・CRLF が書いたとおりに保たれる |
| 日本語の出力（`run_command`） | 日本語の Windows で `reg query HKCU\Software\NoSuchKey`・`ipconfig /all` を `run_command` で呼ぶ | `stderr`・`stdout` の日本語が文字化けせず、`exit_code` が 1・0。コマンドプロンプトで見た出力と合う |
| 終了コードの大きな値（`run_command`） | 異常終了するプログラム（アクセス違反で落ちるテスト用の exe など）を呼ぶ | `exit_code` が `3221225477` などの符号なしの値で、成功の応答 |
| ウィンドウが出ない（`run_command`） | GUI のプログラム（`notepad` など）を、上限で止まるまで呼ぶ | 呼んでいる間、画面に新しいウィンドウが出ない。`command_timed_out` で返り、`notepad` が残らない |
| `PATH` と引用（`run_command`） | `PATH` にある名前（`reg`）と、空白を含むフォルダの exe の絶対パス、空白・`"` を含む引数で呼ぶ | 起動でき、引数が崩れずに届く |
| 作業フォルダ（`run_command`） | `cwd` に存在しないフォルダと、UNC のパスを渡して `cmd /c cd` を呼ぶ | ないフォルダは `directory_not_found`。UNC は応答するか・`cmd` が警告するかを記録する |
| 探す順（`run_command`） | qata-agent の作業フォルダに `reg.exe` の名前の別の実行ファイルを置き、`argv[0]` を `reg` で呼ぶ。続けて `.bat` を `argv[0]` にして呼ぶ | 作業フォルダの実行ファイルが先に動く。`.bat` は `invalid_arguments`（400） |
