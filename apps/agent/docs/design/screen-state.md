# 画面の状態の見分け

撮る前と撮ったあと、キーを押す前、タップする前に、このプロセスのセッションとデスクトップを Windows に問い合わせ、操作できる状態かを見分ける。

仕様書：docs/spec/agent/functions/screenshot.md、docs/spec/agent/functions/press-key.md、docs/spec/agent/functions/tap.md
関わる契約：contracts/qata-agent/openapi.yaml

> 見分け方の理由は [ADR 0005](../adr/0005-locked-screen.md)。読む値と読めないときは [OS との境目の対応表](../os-boundary.md#wtsquerysessioninformationw) にある。読めなかった値は `None` にする。

## セッションの値（デシジョンテーブル）

上の行から順に見て、最初に当てはまった行で決まる。「—」は、その条件を見ないこと。

| 番号 | ユーザー名 | 接続の状態 | `SessionFlags` | 状態 |
| --- | --- | --- | --- | --- |
| STATE-COMB-01 | 空 | — | — | `LOGGED_OFF`（ログオフしている） |
| STATE-COMB-02 | 空でない、または `None` | `WTSActive` でない（`None` は除く） | — | `DISCONNECTED`（このセッションが画面に出ていない） |
| STATE-COMB-03 | 同上 | `WTSActive`、または `None` | `WTS_SESSIONSTATE_LOCK` | `LOCKED`（画面がロックされている） |

## デスクトップの名前（デシジョンテーブル）

上の表のどの行にも当てはまらないとき（`SessionFlags` がアンロック・不明・`None`）に見る。

| 番号 | 入力のデスクトップ | このプロセスのデスクトップ | 状態 |
| --- | --- | --- | --- |
| STATE-COMB-04 | 読めて、このプロセスのものと名前が違う | 読めた | `LOCKED` |
| STATE-COMB-05 | 読めて、このプロセスのものと名前が同じ | 読めた | `AVAILABLE`（操作できる） |
| STATE-COMB-06 | `None` | 読めた | `AVAILABLE` |
| STATE-COMB-07 | 読めた | `None` | `AVAILABLE` |
| STATE-COMB-08 | `None` | `None` | `AVAILABLE`（セッションの値も読めないときを含む） |

調べる処理そのものが例外を投げたときと、Windows でないときは、`AVAILABLE` として扱う。

## 未決

なし
