# Windows で分かったこと

作り直しの前の qata-agent（タグ `archive/before-rebuild-2026-12-05` の `apps/agent`）から、Windows の API・ライブラリ・コマンドの事実、はまったところ、確かめ方だけを抜き出したもの。作りの決め（エンドポイントの形・層の分け方・エラーの形など）は入れていない。作り直しの設計では、事実として使い、扱いは決め直す。

## 確かめの度合い

| 印 | 意味 |
| --- | --- |
| 実機（自動） | Windows で動くテストが本物の API を呼んで確かめた |
| 実機（手動） | 人が実機で確かめる手順がある（下の「確かめる手順」） |
| 文書 | Microsoft などのドキュメントを読んだだけ |
| 未確認 | ドキュメントにもなく、確かめていない |

「CI」は GitHub Actions の windows-latest（モニター1枚・拡大率 100%）。実機（自動）は、特に書かなければ CI で確かめた。

## キーの入力：SendInput

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-sendinput)

* 戻り値は受け付けた入力の数。押す・離すの 2 件を一回の呼び出しで送れる。通常のデスクトップでは 2（実機（自動））
* ほかのスレッドが入力をブロックしていると 0（文書）
* 1 件だけ受け付ける（押したままになる）ことが起こりうる。起こる条件は不明（未確認）。離す入力の送り直しが要る
* 前面が管理者権限のウィンドウ（UIPI）だと届かないが、戻り値でも GetLastError でも分からない（文書）
* すでに押されているキーがあると、そのまま組み合わさる。キーボードの状態は戻らない（文書）
* `cbSize` が INPUT の大きさと違うと失敗する（文書）。INPUT の大きさは、いちばん大きい MOUSEINPUT で決まるので、共用体には MOUSEINPUT・KEYBDINPUT・HARDWAREINPUT の三つを並べる。大きさは 64 ビットで 40、32 ビットで 28（実機（自動））
* ロック中・UAC の確認画面（安全なデスクトップ）では 0 を返すと考えられる（未確認）
* 低レベルのキーボードフックが応答しないと、戻りが遅れる（未確認）
* ctypes では `WinDLL("user32", use_last_error=True)` にし、呼ぶ前に `set_last_error(0)`、後で `get_last_error()` を読む。ctypes の引数の誤りは例外になる

### スキャンコードで送る場合

* `KEYEVENTF_SCANCODE`（0x0008）を付け、`wVk` は 0、`wScan` にスキャンコード（セット 1）。離すときは `KEYEVENTF_KEYUP`（0x0002）
* E0 の付くキーには `KEYEVENTF_EXTENDEDKEY`（0x0001）が要る：矢印・`Insert`・`Delete`・`Home`・`End`・`PageUp`・`PageDown`・テンキーの `Enter` と `/`
* スキャンコードはキーボード上の位置を指すので、配列で入る文字が変わる。仮想キーコードで送ると、英字の位置が配列で変わる（例：フランス語の配列では、英語配列の A の位置は Q）
* NumLock が切れていると、テンキーの数字は移動のキーになる

これからの送り方（仮想キーコード）の決めは [2026-12-05-key-by-character.md](2026-12-05-key-by-character.md) にある。

## タッチの入力：InitializeTouchInjection と InjectTouchInput

[InitializeTouchInjection](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-initializetouchinjection)・[InjectTouchInput](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-injecttouchinput)

* `InitializeTouchInjection(1, TOUCH_FEEDBACK_NONE=3)` で、指 1 本・跡を出さない形になる（実機（自動）で TRUE）。跡を出さないと、直後のスクリーンショットに丸などが写らない。アプリや部品が自分で出す反応の表示には効かないことがある（文書）
* 指の数が 0 や 256 超なら FALSE（文書）
* タップは、`pointerType` = `PT_TOUCH`（2）、`pointerId` = 0 で、触れる入力の印が `DOWN | INRANGE | INCONTACT`（0x00010006）、離す入力の印が `UP`（0x00040000）。位置は `ptPixelLocation`。`touchMask` は 0、送る先のウィンドウは指定しなくてよい
* `POINTER_TOUCH_INFO` の大きさは 64 ビットで 144、32 ビットで 136（実機（自動））
* 失敗は 0 と GetLastError（文書）。呼び出しの間隔が 0.1 ミリ秒より短いと `ERROR_NOT_READY`（21）になることがある（文書）
* 離す入力が失敗すると、触れたままになりうるので送り直しが要る
* 接触の座標はデスクトップの中でなければならない（文書）
* 送っている間に解像度や向きが変わる（`WM_DISPLAYCHANGE`）と、触れている接触は取り消される（文書）
* 前面が管理者権限のウィンドウ（UIPI）だと、成功が返って届かないと考えられる（未確認）
* タッチに対応しないウィンドウには、Windows がマウスの左ボタンの入力に直して届ける見込み（未確認）
* 通常のデスクトップで狙った位置に届くことは、人が実機で確かめる（自動のテストは初期化まで。タップすると前面のウィンドウに働きかけるため）

## 画面の形と拡大率（DPI）

[SetThreadDpiAwarenessContext](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-setthreaddpiawarenesscontext)・[GetSystemMetrics](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-getsystemmetrics)・[EnumDisplayMonitors](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-enumdisplaymonitors)

* `SetThreadDpiAwarenessContext(-3)`（`PER_MONITOR_AWARE`）を呼んだスレッドは、拡大率で縮めない画素で座標を読み書きする。戻り値は前の状態で、後で戻せる。指定が無効なら NULL で状態は変わらない（文書）。Windows 10 の 1607 より前には関数がない
* 仮想画面（全モニターを合わせた四角）は `GetSystemMetrics` の 76〜79（`SM_XVIRTUALSCREEN`・`SM_YVIRTUALSCREEN`・`SM_CXVIRTUALSCREEN`・`SM_CYVIRTUALSCREEN`）
* プライマリより左や上にモニターがあると、仮想画面の左上は負の座標になる。仮想画面を撮った画像の画素の位置に当たる Windows の座標は「仮想画面の左上 ＋ 画像の位置」
* 大きさの違うモニターを並べると、仮想画面の中にモニターのない隙間ができる。隙間かどうかは `EnumDisplayMonitors` の四角で見分ける
* 目に見えない擬似モニター（画面の中継用のドライバー）も列挙される（文書）
* `GetSystemMetrics` の失敗は 0 で、GetLastError は情報を持たない。左上の 0 は正しい値と区別できない（文書）
* ドキュメントは、`GetSystemMetrics` は DPI を考慮しないので使うべきでないとしている。上の状態のスレッドで読んだ幅と高さが、撮った画像の大きさと同じことは CI で確かめた。拡大率の違う複数モニターは未確認

## 画面を撮る：Pillow の ImageGrab.grab

[ドキュメント](https://pillow.readthedocs.io/en/stable/reference/ImageGrab.html)。中は GDI の画面の転送。

* `ImageGrab.grab(all_screens=True)` で、仮想画面の実際の画素の大きさの一枚になる（実機（自動））。Pillow は撮る間だけモニターごとの DPI を意識した状態にする。複数モニター・拡大率違いはローカルで確かめる
* デスクトップのないセッションなどでは `OSError`（未確認）
* ロック中や、撮る間のロックでは、黒い画像が例外なしに返りうる。黒いかどうかを画素で見ても、本当に黒い画面とは区別できない。ロック中かは、下の「画面の状態」の問い合わせで分かる
* 呼び出しが返らないことがありうる（未確認）。途中で止める手段はなく、Python のスレッドは外から止められない。上限を置くなら、別のスレッドで実行して待つのをやめる。返らない呼び出しを積み重ねない手当てが要る（FastAPI の同期の関数が使う anyio のスレッドプール（既定で 40 本）で実行すると、返らない呼び出しが溜まって、ほかも止まる）
* 次のものは黒くなる・古い内容になる・写らないことがある（未確認）：`SetWindowDisplayAffinity` でキャプチャを禁止したウィンドウ、全画面の DirectX・ハードウェアの重ね合わせ、レイヤードウィンドウ（含める指定をしない場合）、マウスのカーソル

## 画面の状態（ロック中・ログオフ中）の見分け方

[WTSQuerySessionInformationW](https://learn.microsoft.com/windows/win32/api/wtsapi32/nf-wtsapi32-wtsquerysessioninformationw)・[WTSINFOEX_LEVEL1_W](https://learn.microsoft.com/windows/win32/api/wtsapi32/ns-wtsapi32-wtsinfoex_level1_w)・[OpenInputDesktop](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-openinputdesktop)

現在のセッション（`0xFFFFFFFF`）の `WTSSessionInfoEx`（25）を読む。成功したら `WTSFreeMemory` で一度だけ放す（`Level` が 1 でないときも）。

| 状態 | 見分け方 |
| --- | --- |
| ログオフ中 | ユーザー名が空 |
| 画面に出ていない（ユーザーの切り替え・リモートデスクトップの切断） | 接続の状態が `WTSActive`（0）でない |
| ロック中 | `SessionFlags` が `WTS_SESSIONSTATE_LOCK`（0）。または、入力を受けているデスクトップの名前が、このスレッドのデスクトップと違う |

* `SessionFlags` だけでは取りこぼしがある。`SessionFlags` は Windows 7・Server 2008 R2 でロックと解除の値が逆（文書の既知の不具合）で、`WTS_SESSIONSTATE_UNKNOWN`（0xFFFFFFFF）もある
* デスクトップの名前は、`OpenInputDesktop(0, False, DESKTOP_READOBJECTS=0x0001)` と `GetThreadDesktop(GetCurrentThreadId())` のハンドルを、`GetUserObjectInformationW`（`UOI_NAME`=2）に渡して読む。`OpenInputDesktop` のハンドルは `CloseDesktop` で閉じ、`GetThreadDesktop` のハンドルは閉じない
* UAC の確認画面（安全なデスクトップ）が出ている間も、入力のデスクトップは別（Winlogon）になる
* `OpenInputDesktop` はロック中のほか、対話でないウィンドウステーション（タスクスケジューラー・サービス）や、デスクトップの ACL でも開けない。開けないことだけでロック中とすると誤る
* ログオフすると、そのセッションのプロセスはふつう終わる。ユーザー名が空になるのは、サインインしたユーザーのいないセッション（サービスのセッションなど）で起動したとき

## 待ち受けのソケット：bind

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winsock/nf-winsock-bind)

* 使われているポートは `WSAEADDRINUSE`（10048。Python の `errno.EADDRINUSE` の値とは違うので、両方を見る）（実機（自動））
* 権限で禁じられていると `WSAEACCES`（相手が独占を指定している、Windows が予約している範囲など）（文書）
* Windows では `SO_REUSEADDR` を付けると、ほかのプロセスが使っているポートにも bind できてしまうことがある。付けない
* ほかのプロセスが `0.0.0.0` で同じポートを待ち受けていても、`127.0.0.1` への bind が成功することがある（未確認）
* uvicorn に待ち受けを任せると、失敗は英語の行（`error while attempting to bind on address ...`）と終了コード 3 になる。自分の文を出すには、先にソケットを開いて `uvicorn.Server.run(sockets=[...])` に渡す。その場合 uvicorn は「Uvicorn running on ...」の行を出さない

## 開発と CI ではまったところ

* 日本語を含む出力は、Windows の既定の cp1252 では書き出せないことがある（CI の `lint-imports` で、契約の名前が日本語だと落ちた）。`PYTHONUTF8=1` を付ける。子プロセスの出力を読むなら `PYTHONIOENCODING=utf-8` も付ける
* 改行は `.gitattributes` で LF にそろえる。CRLF に変換されると format の確認が落ちる
* `ctypes.windll`・`wintypes` の型は、Windows でない環境の型チェックでは見えない。`if sys.platform == "win32":` の中に置く
* 対話できるデスクトップの画面が要るテスト（撮る・ロックしていないデスクトップを調べる・キーを送る・タッチの入力の初期化）には pytest のマーカーを付け、画面がロックされているときや人がいないときは外せるようにする
* 自動のテストで本物のキーを送るなら、ふつう何にも割り当てられていない `F24` を使う

## 確かめる手順（実機（手動））

### ロックした状態

1. qata-agent を起動する
2. 別の PowerShell で `Start-Sleep 15;` の後に撮る（または入力を送る）呼び出しを続けて打ち、結果をファイルに落として、15 秒以内に Win+L でロックする
3. サインインし直して、結果を見る。黒い画像や送れた扱いにならず、ロック中だと分かることを見る
4. キー入力で試すときは、サインインし直すときに、パスワードの欄に送ったキーが入っていないことも見る

Win+L の代わりに、スタートのメニューの「ユーザーの切り替え」でも試せる（「画面に出ていない」になる）。

### モニター 2 枚以上・拡大率違い

1. モニターを 2 枚以上つなぎ、どれかの拡大率を変える（例：100% と 150%）
2. 撮った PNG の大きさが、仮想画面の実際の画素の大きさと同じか確かめる（`SetThreadDpiAwarenessContext(-4)` を呼んだスレッドで `GetSystemMetrics(78)`・`(79)` を読んで比べる）
3. DPI を意識した状態で読んだ仮想画面の幅と高さが、撮った画像の大きさと同じか確かめる
4. 目でも見て、全部のモニターが縮まずに一枚に写っていればよい
