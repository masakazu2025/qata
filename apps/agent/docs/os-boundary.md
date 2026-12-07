# OS との境目の対応表

qata-agent が呼ぶ Windows API・ライブラリごとに、起こりうる状況と、そのとき OS が返すもの、qata-agent の扱いを並べる。事実の出どころは各 API のドキュメントと [notes/2026-12-05-windows-facts.md](../../../notes/2026-12-05-windows-facts.md)。

* 確認方法：「実機（自動）」は Windows で動くテストで確かめた。「実機（手動）」は人が実機で確かめる。「文書のみ」はドキュメントを読んだだけ。「未確認」はドキュメントにもなく、確かめていない
* 外から見える扱いは、仕様書（[スクリーンショット](../../../docs/spec/agent/functions/screenshot.md)・[API](../../../docs/spec/agent/api.md)）の例外処理か制約事項に同じ事象の行がある

## Pillow `ImageGrab.grab(all_screens=True)`

[ドキュメント](https://pillow.readthedocs.io/en/stable/reference/ImageGrab.html)。中は GDI の画面の転送。呼ぶのは `src/qata_agent/windows/screen.py`。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 通常のデスクトップ | 仮想画面の実際の画素の大きさの画像を返す | 実機（自動） | Windows 11 | PNG にして返す |
| 拡大率の違うモニターが混在する | 実際の画素の大きさ（Pillow が撮る間だけモニターごとの DPI を意識した状態にする） | 未確認 | — | そのまま返す（人が確かめる） |
| デスクトップのないセッションなど | `OSError` | 未確認 | — | `screenshot_failed` |
| UAC の確認画面（安全なデスクトップ）が出ている | 黒い画像を返すか `OSError` かは不明 | 未確認 | — | 成功を返しうる（黙って間違う。制約事項に書く）。`OSError` なら `screenshot_failed` |
| ロック中・撮る間にロックされた | 黒い画像を例外なしに返しうる | 実機（手動） | — | 成功として返す（黙って間違う。制約事項に書く）。撮る処理が例外のときだけ[画面の状態](#wtsquerysessioninformationw)を見て、使えなければ `screen_unavailable` |
| 呼び出しが返らない | 返らない。途中で止める手段がない | 未確認 | — | 待ち続ける（時間切れは後のステップ。制約事項に書く） |
| `SetWindowDisplayAffinity` でキャプチャを禁止したウィンドウ・全画面の DirectX・ハードウェアの重ね合わせ | その部分が黒い・古い内容になることがある | 文書のみ | — | 成功を返す（黙って間違う。制約事項に書く） |
| ほかの例外 | 例外 | 未確認 | — | `screenshot_failed` |

## WTSQuerySessionInformationW

[ドキュメント](https://learn.microsoft.com/windows/win32/api/wtsapi32/nf-wtsapi32-wtsquerysessioninformationw)。現在のセッションの `WTSSessionInfoEx` を読む。呼ぶのは `src/qata_agent/windows/session.py`。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 成功し、`Level` が 1 | ユーザー名・接続の状態・`SessionFlags` を読める | 実機（自動） | Windows 11 | 値を状態の見分けに使う |
| 成功したが `Level` が 1 でない | 値を読めない | 文書のみ | — | 値は `None`（使える側に倒す）。メモリは放し、警告でログに出す |
| 失敗する | FALSE を返す | 文書のみ | — | 値は `None`（使える側に倒す）。API の名前とエラーの番号を警告でログに出す |
| `SessionFlags` が不明（`WTS_SESSIONSTATE_UNKNOWN`） | ロックの値と取り違える・取りこぼす | 文書のみ | — | `SessionFlags` に加えてデスクトップの名前でも見る |
| Windows 7・Windows Server 2008 R2 の逆の値 | ロックしていないときにロックの値（0）が返る | 文書のみ | — | 防げない。状態を読んだときは毎回ロック中とみなして `screen_unavailable` にする。対応する Windows を仕様書に書く（Windows 8・Windows Server 2012 以降） |
| ctypes の呼び出しが例外 | 例外 | 未確認 | — | 使える側に倒し、警告をログに出す |

## OpenInputDesktop・GetThreadDesktop・GetUserObjectInformationW

[OpenInputDesktop](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-openinputdesktop)。入力を受けているデスクトップの名前と、このスレッドのデスクトップの名前を比べる。呼ぶのは `src/qata_agent/windows/session.py`。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 通常のデスクトップ | 開けて、名前がこのスレッドのものと同じ | 実機（自動） | Windows 11 | 使える |
| ロック中・UAC の確認画面 | 開けない、または名前が別（Winlogon） | 実機（手動） | — | 名前が別ならロック中。開けないだけではロック中としない |
| 対話でないウィンドウステーション・デスクトップの ACL | 開けない | 文書のみ | — | 名前は `None`（使える側に倒す）。エラーの番号をデバッグのログに出す |
| 名前を読めない | FALSE を返す | 文書のみ | — | 名前は `None`。警告でログに出す |

## bind（Winsock）

[ドキュメント](https://learn.microsoft.com/windows/win32/api/winsock/nf-winsock-bind)。呼ぶのは `src/qata_agent/__main__.py`。`SO_REUSEADDR` は付けず、`SO_EXCLUSIVEADDRUSE` を付ける。使われていないことは、`0.0.0.0` と `127.0.0.1` の両方に bind して確かめる（`0.0.0.0` の bind は確かめだけで、すぐ閉じる）。

| 状況 | 戻り値・振る舞い | 確認方法 | 確認した環境 | qata-agent の扱い |
| --- | --- | --- | --- | --- |
| 空いているポート | 成功 | 実機（自動） | Windows 11 | 待ち受けを始める |
| ほかのプロセスが同じアドレスで使っている | `WSAEADDRINUSE`（10048） | 実機（自動） | Windows 11 | 理由を一行出し、終了コード 1 で終わる |
| ほかのプロセスが `0.0.0.0` で待ち受けている・bind しているだけ（排他でない） | `127.0.0.1` への bind は通る。`0.0.0.0` への排他の bind は 10048 | 実機（自動） | Windows 11 | `0.0.0.0` の確かめで断り、理由を一行出し、終了コード 1 で終わる |
| ほかのプロセスが `0.0.0.0` を排他（`SO_EXCLUSIVEADDRUSE`）で使っている | `WSAEACCES`（10013） | 実機（自動） | Windows 11 | 理由を一行出し、終了コード 1 で終わる |
| 自分が排他で bind したあと、ほかのプロセスが同じアドレスを bind する | ほかのプロセスの bind が 10013 か 10048 で断られる | 実機（自動） | Windows 11 | 何もしない（断られるのは相手の側。制約事項に書く） |
| 自分が前に排他で待ち受けたポートに、受け付けた接続（TIME_WAIT を含む）が残っている | 排他の bind が、その接続がなくなるまで（既定で数分）10013 か 10048 で断られる（[Using SO_REUSEADDR and SO_EXCLUSIVEADDRUSE](https://learn.microsoft.com/windows/win32/winsock/using-so-reuseaddr-and-so-exclusiveaddruse)） | 文書のみ | — | ほかのプロセスが使っているときと同じ理由で、終了コード 1 で終わる。理由の文に「止めた直後なら、しばらく待つか、`--port` でほかのポートを選ぶ」を足す（制約事項に書く） |
| 権限で禁じられている | `WSAEACCES` | 文書のみ | — | 理由（使われているか権限）を一行出し、終了コード 1 で終わる |
| ほかのエラー | `OSError` | 未確認 | — | 理由を一行出し、終了コード 1 で終わる |
