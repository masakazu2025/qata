# OS との境目の対応表

qata-agent が呼ぶ Windows API・ライブラリごとに、起こりうる状況と、そのとき OS が返すもの、qata-agent の扱いを並べる。仕様書は [docs/spec/agent/](../../../docs/spec/agent/README.md)。

* 状況の出どころは、各 API の Microsoft のドキュメント（Return value・Remarks）と、呼ぶ側のコードの分かれ道
* 確認方法：「実機（自動）」は Windows で動くテスト（本物の API を呼ぶ）で確かめている。「実機（手動）」は人が実機で確かめた。「文書のみ」はドキュメントを読んだだけ。「未確認」はドキュメントにもなく、確かめていない
* 確認した環境：「CI」は GitHub Actions の windows-latest（モニター1枚・拡大率 100%）
* `detail` は応答の `detail` の文。コマンドは実行していないので、コマンドの節はない

## SendInput

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-sendinput)。呼ぶのは [windows/input.py](../src/qata_agent/windows/input.py)。キーはスキャンコードで、押す入力と離す入力の 2 件を一回で送る（[ADR 0013](adr/0013-key-scan-codes.md)）。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 通常のデスクトップ | 受け付けた数（2）を返す | 実機（自動） | CI | 成功 |
| ほかのスレッドが入力をブロックしている | 0 を返す | 文書のみ | — | `input_failed`。送り直さない |
| 押す入力だけ受け付けた | 1 を返す | 未確認（起こる条件が不明） | — | 離す入力を一度送り直し、`input_failed` |
| 送り直した離す入力も受け付けない、または送り直しが例外 | 0 を返す | 未確認 | — | ログに警告を出し、`input_failed`。キーが押されたままになる |
| 前面が管理者権限のウィンドウ（UIPI） | ブロックされる。戻り値でも GetLastError でも分からない | 文書のみ | — | 成功を返す |
| すでに押されているキーがある | キーボードの状態は戻さず、そのまま組み合わさる | 文書のみ | — | 何もしない（成功を返す） |
| `cbSize` が INPUT の大きさと違う | 失敗する | 文書のみ | — | 起きないよう、構造体の大きさをテストで確かめる。起きたら `input_failed` |
| ロック中・UAC の確認画面（安全なデスクトップ） | 0 を返すと考えられる | 未確認 | — | 送る前に[画面の状態](#wtsquerysessioninformationw)で止める。すり抜けて 0 なら `input_failed` |
| 低レベルのキーボードフックが応答しない | 戻りが遅れる | 未確認 | — | 5 秒で待つのをやめて `input_failed`。あとで入力されることがある |
| 呼び出しが例外（ctypes の引数の誤り・`OSError` など） | 例外 | — | — | `input_failed`（`detail` に例外の型と文） |

## InitializeTouchInjection

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-initializetouchinjection)。呼ぶのは [windows/touch.py](../src/qata_agent/windows/touch.py)。タップのたびに、指 1 本・`TOUCH_FEEDBACK_NONE` で呼ぶ（[ADR 0014](adr/0014-touch-injection.md)）。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功する | TRUE を返す | 実機（自動） | CI | 触れる入力に進む |
| 失敗する（指の数が 0 や 256 超など） | FALSE を返す | 文書のみ | — | `input_failed`。触れる入力を送らない |
| `TOUCH_FEEDBACK_NONE` でも、アプリや部品が自分で出す反応の表示 | 影響を受けないことがある | 文書のみ | — | 何もしない |
| 呼び出しが例外 | 例外 | — | — | `input_failed` |

## InjectTouchInput

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-injecttouchinput)。呼ぶのは [windows/touch.py](../src/qata_agent/windows/touch.py)。指 1 本の触れる入力と離す入力を、間を置かずに送る。送る形は、`pointerType` が `PT_TOUCH`、`pointerId` が 0、印は触れる入力が `DOWN`・`INRANGE`・`INCONTACT`、離す入力が `UP`。触れる範囲の大きさ・時刻・送る先のウィンドウは指定しない。マウスの入力には替えない。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 通常のデスクトップ | 非ゼロを返し、その位置に届く | 未確認（人が実機で確かめる） | — | 成功 |
| 失敗する | 0 を返し、GetLastError にコードが入る | 文書のみ | — | 触れる入力なら `input_failed`。離す入力は送らない |
| 離す入力が失敗する | 同上 | 文書のみ | — | 離す入力を一度送り直し、`input_failed`。送り直しが通ればタップは成立している |
| 送り直した離す入力も失敗する、または送り直しが例外 | 同上 | 未確認 | — | ログに警告を出し、`input_failed`。触れたままになることがある |
| 呼び出しの間隔が 0.1 ミリ秒より短い | `ERROR_NOT_READY` で失敗することがある。同じ入力の送り直しが要る | 文書のみ | — | 失敗と同じ扱い（離す入力は一度だけ、間を置かずに送り直す） |
| 接触の座標がデスクトップの外 | 座標はデスクトップの中でなければならない | 文書のみ | — | 送る前に範囲を確かめ、外なら `position_out_of_screen` |
| 送っている間に解像度や向きが変わる（`WM_DISPLAYCHANGE`） | 触れている接触が取り消される | 文書のみ | — | 失敗が返れば `input_failed` |
| 前面が管理者権限のウィンドウ（UIPI） | 成功が返り、届かないと考えられる（このドキュメントに記載はない） | 未確認 | — | 成功を返す |
| 同時に複数のタップを送る | 同じ接触の番号を使う | 未確認 | — | 直列化しない |
| タッチに対応しないウィンドウ | Windows がマウスの左ボタンの入力に直して届ける見込み | 未確認 | — | 何もしない |
| 呼び出しが例外 | 例外 | — | — | `input_failed`。離す入力で例外なら、送り直してから返す |

## SetThreadDpiAwarenessContext

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-setthreaddpiawarenesscontext)。呼ぶのは [windows/screen.py](../src/qata_agent/windows/screen.py)。タップする間だけ、モニターごとの拡大率を意識した状態にして、あとで戻す。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功する | 前の状態を返す | 実機（自動） | CI | 画面を読み、送り終えたら前の状態に戻す |
| 指定が無効 | NULL を返し、状態は変わらない | 文書のみ | — | ログに警告を出して続ける。戻さない |
| 呼び出しが例外 | 例外 | — | — | NULL と同じ扱い |
| Windows 10 バージョン 1607 より前 | 関数がない | 文書のみ | — | 起動できない |

## GetSystemMetrics

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-getsystemmetrics)。呼ぶのは [windows/screen.py](../src/qata_agent/windows/screen.py)。仮想画面の左上・幅・高さを読む。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功する | 値を返す | 実機（自動） | CI | 画像の `(0, 0)` を仮想画面の左上として使う |
| 失敗する | 0 を返す。GetLastError は情報を持たない | 文書のみ | — | 幅か高さが 0 なら `input_failed`。左上の 0 は正しい値と区別できないので、そのまま使う |
| モニターごとの拡大率を意識したスレッドから呼ぶ | ドキュメントは、この API は DPI を考慮しないので使うべきでないとしている | 未確認（撮った画像の大きさと同じことは、実機（自動）の CI で確かめている。拡大率の違う複数モニターは未確認） | CI | そのまま使う |

## EnumDisplayMonitors

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-enumdisplaymonitors)。呼ぶのは [windows/screen.py](../src/qata_agent/windows/screen.py)。モニターごとの四角を集め、隙間を見分ける。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功する | 非ゼロを返し、モニターごとにコールバックを呼ぶ | 実機（自動） | CI | 四角を集める |
| 失敗する | 0 を返す | 文書のみ | — | `input_failed` |
| 1 枚も列挙されない | コールバックが呼ばれない | 未確認 | — | `input_failed` |
| 目に見えない擬似モニター（画面の中継用のドライバー） | これも列挙される | 文書のみ | — | モニターとして数える（隙間が受け付けられうる） |

## Pillow の ImageGrab.grab

[ドキュメント](https://pillow.readthedocs.io/en/stable/reference/ImageGrab.html)。呼ぶのは [windows/screenshot.py](../src/qata_agent/windows/screenshot.py)（`all_screens=True`。レイヤードウィンドウを含める指定はしない）。中は GDI の画面の転送。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 通常のデスクトップ | 仮想画面の実際の画素の大きさの画像 | 実機（自動） | CI | 撮った後にもう一度画面の状態を見て、PNG にして返す |
| モニターが複数、拡大率が違う | 全モニターが縮まずに一枚になる見込み | 未確認 | — | そのまま返す |
| デスクトップのないセッションなどで撮れない | `OSError` | 未確認 | — | 状態を確かめ直し、`screenshot_failed` |
| 撮る間にロックされる | 黒い画像が返りうる | 未確認 | — | 撮った後に状態を見て、撮れない状態なら画像を返さず `screenshot_failed` |
| 返らない | 呼び出しが戻らない | 未確認 | — | 10 秒で待つのをやめて `screenshot_failed`。終わるまで次は撮らない |
| キャプチャを禁止したウィンドウ（`SetWindowDisplayAffinity`） | その部分が黒くなるか写らない | 未確認 | — | 成功として返す |
| 全画面の DirectX・ハードウェアの重ね合わせ | 黒いか古い内容になりうる | 未確認 | — | 成功として返す |
| レイヤードウィンドウ | 含める指定をしないので、写らないことがある | 未確認 | — | 成功として返す |
| マウスのカーソル | 画像に含まれない見込み | 未確認 | — | 成功として返す |
| 画像を PNG にできない | 例外 | — | — | `internal_error` |

## WTSQuerySessionInformationW

[ドキュメント](https://learn.microsoft.com/windows/win32/api/wtsapi32/nf-wtsapi32-wtsquerysessioninformationw)・[WTSINFOEX_LEVEL1_W](https://learn.microsoft.com/windows/win32/api/wtsapi32/ns-wtsapi32-wtsinfoex_level1_w)。呼ぶのは [windows/session.py](../src/qata_agent/windows/session.py)、値から状態を決めるのは [session.py](../src/qata_agent/session.py)（[ADR 0005](adr/0005-locked-screen.md)）。現在のセッションの `WTSSessionInfoEx` を読む。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功する | 非ゼロと、情報の領域 | 実機（自動） | CI | ユーザー名・接続の状態・`SessionFlags` を使う |
| 失敗する（リモートデスクトップのサービスが動いていないときも） | 0 を返す | 文書のみ | — | 読めなかったとして、操作できる側にする |
| `Level` が 1 でない | — | 未確認 | — | 同上 |
| ユーザー名が空 | — | 未確認 | — | ログオフしているとして止める |
| 接続の状態が `WTSActive` でない（ユーザーの切り替え・切断） | — | 未確認 | — | 画面に出ていないとして止める |
| `SessionFlags` が `WTS_SESSIONSTATE_LOCK`（0） | ロックされている | 未確認 | — | ロック中として止める |
| `SessionFlags` が `WTS_SESSIONSTATE_UNKNOWN`（0xFFFFFFFF） | 状態が分からない | 文書のみ | — | デスクトップの名前の比較に回す |
| Windows 7・Server 2008 R2 で値が逆（既知の不具合） | ロックとロック解除が入れ替わる | 文書のみ | — | 動く対象の外（起動できない） |
| 調べる処理が例外 | 例外 | — | — | ログに警告を出し、操作できる側にする |

## WTSFreeMemory

[ドキュメント](https://learn.microsoft.com/windows/win32/api/wtsapi32/nf-wtsapi32-wtsfreememory)。呼ぶのは [windows/session.py](../src/qata_agent/windows/session.py)。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 問い合わせが成功して領域を受け取った | 戻り値はない | 実機（自動） | CI | 一度だけ放す（`Level` が 1 でないときも） |
| 問い合わせが失敗した | 領域がない | — | — | 呼ばない |

## OpenInputDesktop

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-openinputdesktop)。呼ぶのは [windows/session.py](../src/qata_agent/windows/session.py)（`DESKTOP_READOBJECTS`）。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功する | 入力を受けているデスクトップのハンドル | 実機（自動） | CI | 名前を読み、このスレッドのデスクトップと違えばロック中 |
| 失敗する（入力を受けられないウィンドウステーション、デスクトップの権限がないなど） | NULL を返す | 文書のみ | — | 比べられないので、`SessionFlags` がロックでなければ操作できる側にする |
| ロック中・UAC の確認画面 | 入力のデスクトップが別になる。開けるかは権限による | 未確認 | — | 開けて名前が違えばロック中。開けなければ同上 |
| 切断されたセッション | 接続を戻したときに有効になるデスクトップを返す | 文書のみ | — | 先に接続の状態で止める |

## CloseDesktop

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-closedesktop)。呼ぶのは [windows/session.py](../src/qata_agent/windows/session.py)。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功する | 非ゼロ | 実機（自動） | CI | 何もしない |
| 失敗する（スレッドが使っているハンドル、最初のデスクトップ） | 0 を返す | 文書のみ | — | 戻り値を見ず、読んだ名前を使う |

## GetThreadDesktop

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-getthreaddesktop)。呼ぶのは [windows/session.py](../src/qata_agent/windows/session.py)。スレッドの番号は GetCurrentThreadId（失敗の戻り値はない）で得る。返ったハンドルは閉じない。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功する | このスレッドのデスクトップのハンドル | 実機（自動） | CI | 名前を読む |
| 失敗する | NULL を返す | 文書のみ | — | デスクトップの名前では見分けない |

## GetUserObjectInformationW

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-getuserobjectinformationw)。呼ぶのは [windows/session.py](../src/qata_agent/windows/session.py)（`UOI_NAME`）。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功する | 非ゼロと名前 | 実機（自動） | CI | 名前を比べる |
| 失敗する（領域が足りないときも） | 0 を返す | 文書のみ | — | その側の名前は読めなかったとする |

## bind

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winsock/nf-winsock-bind)。Python の `socket` から呼ぶ。呼ぶのは [__main__.py](../src/qata_agent/__main__.py)（`127.0.0.1`。アドレスの再利用の指定はしない。[ADR 0008](adr/0008-own-listen-socket.md)）。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功する | 0 | 実機（自動） | CI | そのソケットを uvicorn に渡して待ち受ける |
| 同じアドレスとポートが使われている（`WSAEADDRINUSE`） | 失敗 | 実機（自動） | CI | 使われている旨の一行を出し、終了コード 1 |
| 権限で禁じられている（`WSAEACCES`。相手が独占を指定、予約された範囲など） | 失敗 | 文書のみ | — | OS の文を添えた一行を出し、終了コード 1 |
| ほかのエラー（ネットワークの不調、資源の不足など） | 失敗 | 文書のみ | — | 同上 |
| ほかのプロセスが `0.0.0.0` で同じポートを待ち受けている | 成功することがある | 未確認 | — | 起動する |
