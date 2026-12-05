# OS との境目の対応表

qata-agent が呼ぶ Windows API・ライブラリ・コマンドごとに、起こりうる状況と、そのとき OS が返すもの、qata-agent の扱いを並べる。置き場所は `apps/agent/docs/os-boundary.md`。**見本**：戻り値の中身は確かめておらず、形だけを示す。

* 状況の出どころは、各 API の Microsoft のドキュメント（Return value・Remarks）と、コマンドならスキル design-models の「コマンドの共通の状況」
* 確認方法：「実機（自動）」＝ Windows で動く結合テストで確かめている。「実機（手動）」＝ 人が実機で確かめた。「文書のみ」＝ ドキュメントを読んだだけ。「未確認」＝ ドキュメントにもなく、確かめていない
* 外から見える扱いは、spec の例外処理・制約事項に同じ事象の行がある

## キー入力・タップ

### SendInput（user32）

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-sendinput)。呼ぶのは [input.py](../../../../apps/agent/src/qata_agent/windows/input.py)。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 通常のデスクトップ | 送った数（2）を返す。入力が届く | 未確認 | — | 成功 |
| 別のスレッドが入力をブロックしている | 0 を返す | 文書のみ | — | `input_failed`。送り直さない |
| 押す入力だけ受け付けた | 1 を返す | 未確認（起こる条件が不明） | — | 離す入力を送り直し、`input_failed` |
| 送り直した離す入力も受け付けない | 0 を返す | 未確認 | — | ログに警告。キーが押されたままになる（[制約事項](../../spec-writing/examples/agent/functions/press-key.md#制約事項とリスク)） |
| 前面が管理者権限のウィンドウ（UIPI） | ドキュメントは「失敗するが、戻り値でも GetLastError でも分からない」。実際の戻り値は未確認 | 文書のみ | — | 成功を返す（[制約事項](../../spec-writing/examples/agent/functions/press-key.md#制約事項とリスク)） |
| ロック中・UAC の確認画面（セキュアデスクトップ） | 0 を返し、GetLastError が 5（ERROR_ACCESS_DENIED）と言われている | 未確認 | — | 送る前に[セッションの状態](#セッションの状態)で止める。すり抜けたら `input_failed` |
| 低レベルのキーボードフックが応答しない | 戻りが遅れる。上限は LowLevelHooksTimeout | 文書のみ | — | 5 秒で待つのをやめ、`input_failed`。あとで入力されることがある（[制約事項](../../spec-writing/examples/agent/functions/press-key.md#制約事項とリスク)） |
| 引数の型の誤り（ctypes） | 例外 | — | — | `input_failed` |

### SetThreadDpiAwarenessContext・GetSystemMetrics・EnumDisplayMonitors（user32）

呼ぶのは [screen.py](../../../../apps/agent/src/qata_agent/windows/screen.py)。タップの位置を Windows の座標に直すのに使う。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| `SetThreadDpiAwarenessContext` が失敗する | NULL を返す | 文書のみ | — | ログに警告して続ける。拡大率が違うモニターで位置がずれる |
| `GetSystemMetrics` が失敗する | 0 を返す | 文書のみ | — | エラーにする |
| `EnumDisplayMonitors` が失敗する | FALSE を返す | 文書のみ | — | エラーにする |
| モニターが 0 枚（ヘッドレス・RDP の切断直後など） | 列挙が 0 件 | 未確認 | — | エラーにする |
| 拡大率が違うモニターが混在する | 物理画素の座標を返す（DPI を意識した状態のとき） | 未確認 | — | 画像の位置と同じ座標になる前提で使う |

## スクリーンショット

### Pillow `ImageGrab.grab(all_screens=True)`（中は GDI の BitBlt）

呼ぶのは [screenshot.py](../../../../apps/agent/src/qata_agent/windows/screenshot.py)。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 通常のデスクトップ | 全モニターの画像を返す | 未確認 | — | 成功 |
| デスクトップのないセッション | `OSError` | 文書のみ（Pillow のソース） | — | `screenshot_failed` |
| 撮る間にロックされた | 黒い画像を返すことがある | 未確認 | — | 撮った後にもう一度セッションの状態を見て、ロックなら `screenshot_failed` |
| 画面キャプチャを禁止したウィンドウ（`SetWindowDisplayAffinity`） | その部分が黒い画像を返す | 文書のみ | — | **未定**。成功を返すので、黙って間違う |
| 全画面の DirectX・ハードウェアオーバーレイの動画 | 黒い・古い画像を返すことがある | 未確認 | — | **未定** |

## セッションの状態

キー入力・タップ・スクリーンショットの前に、画面が使える状態かを調べる。呼ぶのは [windows/session.py](../../../../apps/agent/src/qata_agent/windows/session.py)、値から状態を決めるのは [session.py](../../../../apps/agent/src/qata_agent/session.py)。理由は [ADR 0005](../../../../apps/agent/docs/adr/0005-locked-screen.md)。

### WTSQuerySessionInformationW（wtsapi32、`WTSSessionInfoEx`）

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 呼び出しが失敗する | FALSE を返す | 文書のみ | — | 値を読めなかったとして、使える側に倒す |
| `Level` が 1 でない | — | 文書のみ | — | 同上 |
| `UserName` が空 | — | 未確認 | — | ログオフ中として止める |
| `SessionState` が WTSActive でない（ユーザーの切り替え・RDP の切断） | — | 未確認 | — | 切断中として止める |
| `SessionFlags` が `WTS_SESSIONSTATE_LOCK`（0） | — | 未確認 | — | ロック中として止める |
| `SessionFlags` が `WTS_SESSIONSTATE_UNKNOWN`（0xFFFFFFFF） | — | 文書のみ | — | 次のデスクトップの比較に回す |
| Windows 7・Server 2008 R2 で、ロックとロック解除の値が逆に返る | — | 文書のみ（既知の不具合） | — | 対象外の OS なので扱わない |

### OpenInputDesktop・GetThreadDesktop・GetUserObjectInformationW（user32）

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 入力のデスクトップが自分のデスクトップと違う（Winlogon など） | 名前が違う | 未確認 | — | ロック中として止める |
| ロック中で、入力のデスクトップを開けない | NULL を返す | 未確認（コードのコメントに「開けない」とある） | — | 比べられないので、使える側に倒す。ロックの検出は `SessionFlags` だけに頼る |
| デスクトップの名前を読めない | FALSE を返す | 文書のみ | — | 同上 |
| 状態を調べる処理が例外を出す | 例外 | — | — | ログに警告して、そのまま送る・撮る |

## コマンド

今は製品のコードからコマンドを実行していない。足すときは、コマンドごとに節を作り、そのコマンドのドキュメントの終了コードと出力に加えて、スキル design-models の「コマンドの共通の状況」をすべて行にする。
