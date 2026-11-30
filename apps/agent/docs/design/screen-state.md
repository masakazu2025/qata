# 画面の状態の見分け

撮る前と撮ったあと、キーを押す前に、このプロセスのセッションとデスクトップを Windows に問い合わせ、いま画面を撮れる状態か（ロック中・ログオフ中などでないか）を見分ける。キーを押すときは、「撮れる」を「押した入力が届く」と読む（[key-press.md](key-press.md) の KEY-COMB）。

関わる要件：0002（requirements/0002-mcp-screenshot/qata-agent.md）、0003（requirements/0003-fixes-from-design/qata-agent.md）、0004（requirements/0004-key-press/qata-agent.md）
関わる契約：contracts/qata-agent/openapi.yaml（ロック中・ログオフ中も `screenshot_failed`）

> 0002 で作ったものを、あとから図や表に起こした。見分け方の理由は [ADR 0005](../adr/0005-locked-screen.md)。

## 読む値と、読めないとき（原因ごとの表）

`windows/session.py` の `read_session_info()` が Windows から読む値。読めなかった値は `None` にし、下の見分けで撮れる側に倒す。

| 番号 | 原因 | どこで起きるか | 値 | 結果 |
| --- | --- | --- | --- | --- |
| STATE-READ-01 | どれも読めた | — | ユーザー名・接続の状態・`SessionFlags`・入力のデスクトップ・このプロセスのデスクトップ | 読んだとおりに見分ける（STATE-COMB） |
| STATE-READ-02 | `WTSQuerySessionInformationW` が失敗を返した | セッションを問い合わせるとき | ユーザー名・接続の状態・`SessionFlags` が `None`。読んだ領域がないので `WTSFreeMemory` は呼ばない | 撮れる側に倒す |
| STATE-READ-03 | 返ってきた情報の `Level` が 1 でない | セッションを問い合わせたあと | 同上。読んだ領域は `WTSFreeMemory` で放す | 撮れる側に倒す |
| STATE-READ-04 | `OpenInputDesktop` が開けなかった（ロック中、対話でないウィンドウステーション、デスクトップの ACL など） | 入力のデスクトップを開くとき | 入力のデスクトップが `None` | `SessionFlags` がロックでなければ撮れる側に倒す |
| STATE-READ-05 | 入力のデスクトップは開けたが、名前を読めなかった（`GetUserObjectInformationW` が失敗） | 名前を読むとき | 入力のデスクトップが `None`。開いたデスクトップは `CloseDesktop` で閉じる | 同上 |
| STATE-READ-06 | このプロセスのデスクトップを読めなかった（`GetThreadDesktop` が失敗、または名前を読めない） | 名前を読むとき | このプロセスのデスクトップが `None` | デスクトップでは見分けない（STATE-COMB-07） |
| STATE-READ-07 | 調べる処理そのものが例外を投げた（ctypes の呼び出しの誤りなど） | どこでも | — | ログに警告を残し、撮れる状態として扱う（SHOT-COMB-06） |
| STATE-READ-08 | Windows でない | 調べる前 | — | 調べずに撮れる状態とする |

STATE-READ-02〜06 は、要件にも契約にもなく、Windows の API で問い合わせる作り方を選んだことで生まれた原因。読めなかった値は撮れる側に倒す（STATE-READ-02〜07）ことは、0001 から振る舞いを変えないため、0003 で決まった。読めない環境でロックされていると、黒い画像が `200` で返りうる。

## 状態の見分け（条件の組み合わせの表）

上の行から順に見て、最初に当てはまった行で決まる。「—」は、その条件を見ないこと。

| 番号 | ユーザー名 | 接続の状態 | `SessionFlags` | デスクトップ（入力 と このプロセス） | 状態 |
| --- | --- | --- | --- | --- | --- |
| STATE-COMB-01 | 空 | — | — | — | `LOGGED_OFF`（ログオフしている） |
| STATE-COMB-02 | 空でない、または `None` | `WTSActive` でない（`None` は除く） | — | — | `DISCONNECTED`（このセッションが画面に出ていない） |
| STATE-COMB-03 | 同上 | `WTSActive`、または `None` | `WTS_SESSIONSTATE_LOCK` | — | `LOCKED`（画面がロックされている） |
| STATE-COMB-04 | 同上 | 同上 | ロックでない（アンロック・不明・`None`） | どちらも読めて、名前が違う | `LOCKED` |
| STATE-COMB-05 | 同上 | 同上 | 同上 | どちらも読めて、名前が同じ | `AVAILABLE`（撮れる） |
| STATE-COMB-06 | 同上 | 同上 | 同上 | 入力のデスクトップが `None` | `AVAILABLE` |
| STATE-COMB-07 | 同上 | 同上 | 同上 | このプロセスのデスクトップが `None` | `AVAILABLE` |
| STATE-COMB-08 | `None` | `None` | `None` | どちらも `None` | `AVAILABLE`（何も読めない） |

* ユーザーの切り替えやリモートデスクトップの切断は STATE-COMB-02 になり、ロック中と同じく `screenshot_failed` を返す。これは 0002 の受け入れで人が決めた（issue #20 のコメント）
* UAC の確認の画面（安全なデスクトップ）が出ている間は STATE-COMB-04 になり、ロック中と同じく `screenshot_failed` を返す（`detail` は「画面がロックされている」）。これは 2026-11-29 に人が決めた
* 制限事項（見分けられない。正しく撮れない）：リモートデスクトップでつないだ側が、リモートデスクトップの窓を最小化しているとき。セッションは `WTSActive` のままで、デスクトップの名前も同じなので STATE-COMB-05（撮れる）になる。けれども最小化している間は画面が描かれないので、黒い画像が `200` で返るか、撮る処理が失敗して SHOT-COMB-04 になることがある。要件では扱わず、制限事項にすると 2026-11-29 に人が決めた。状態では見分けられず、0002 で画像の黒さでは見分けないと決めたこと（[ADR 0005](../adr/0005-locked-screen.md)）にもそろえる
* `SessionFlags` は Windows 7・Server 2008 R2 で値が逆になる既知の不具合がある。そのときもデスクトップの名前で STATE-COMB-04 になる
* デスクトップのないセッション（サービスなど）で動いていて、状態では見分けられなかったときは、撮る処理が失敗して SHOT-COMB-04 になる

## 要件の段への提案

なし

## 未決

なし
