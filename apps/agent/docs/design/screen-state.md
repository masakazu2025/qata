# 画面の状態の見分け

撮る前と撮った後に、このプロセスのセッションとデスクトップを Windows に問い合わせ、撮れる状態かを見分ける。値を読むのは `windows/session.py`、値から状態を決める（`classify`）のは `windows/screen_state.py`（副作用なし）。

仕様書：docs/spec/agent/functions/screenshot.md
関わる契約：contracts/qata-agent/openapi.yaml

読む値と、読めないときは [OS との境目の対応表](../os-boundary.md) にある。読めなかった値は `None` にする。

## セッションの値（デシジョンテーブル）

上の行から順に見て、最初に当てはまった行で決まる。「—」は、その条件を見ないこと。

| 番号 | ユーザー名 | 接続の状態 | `SessionFlags` | 状態 |
| --- | --- | --- | --- | --- |
| STATE-COMB-01 | 空 | — | — | ログオフ中 |
| STATE-COMB-02 | 空でない、または `None` | `WTSActive` でない（`None` は除く） | — | 画面に出ていない |
| STATE-COMB-03 | 同上 | `WTSActive`、または `None` | `WTS_SESSIONSTATE_LOCK` | ロック中 |

## デスクトップの名前（デシジョンテーブル）

上の表のどの行にも当てはまらないとき（`SessionFlags` がロックでない・不明・`None`）に見る。

| 番号 | 入力のデスクトップ | このプロセスのデスクトップ | 状態 |
| --- | --- | --- | --- |
| STATE-COMB-04 | 読めて、このプロセスのものと名前が違う | 読めた | ロック中 |
| STATE-COMB-05 | 読めて、このプロセスのものと名前が同じ | 読めた | 使える |
| STATE-COMB-06 | `None` | 読めた | 使える |
| STATE-COMB-07 | 読めた | `None` | 使える |
| STATE-COMB-08 | `None` | `None` | 使える（セッションの値も読めないときを含む） |

調べる処理そのものが例外を投げたときと、Windows でないときは、使える側に倒す。

## 未決

なし
