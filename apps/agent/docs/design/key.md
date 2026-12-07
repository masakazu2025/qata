# キー入力（press_key）

機能 `press_key` が、キーの名前を Windows の仮想キーコードにして、`SendInput` を一度だけ呼び、押す・離すの二つの出来事を送る。画面の状態（ロック中など）と、入るウィンドウは、どの時点でも見ない。キーの名前の検証は、ディスパッチャー（`CALL-RULE-06`）が機能の前に済ませる。

仕様書：docs/spec/agent/functions/key.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`KEY-SEQ-01`（送れる）、`KEY-SEQ-02`（入らない）、`KEY-SEQ-03`（押すだけ入る）。欠番の番号は使い回さない。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant K as press_key
    participant W as キーボード（windows/）

    D->>K: 検証済みの key
    alt KEY-SEQ-01 送れる
        K->>W: key を押して離す
        W-->>K: 二つとも入った
        K-->>D: null
    else KEY-SEQ-02 入らない
        K->>W: key を押して離す
        W-->>K: 例外（一つも入らない）
        K-->>D: key_input_failed
    else KEY-SEQ-03 押すだけ入る
        K->>W: key を押して離す
        W->>W: 離すを一度だけ送り直す
        W-->>K: 例外
        K-->>D: key_input_failed
    end
```

## 送る結果（デシジョンテーブル）

条件は `SendInput` が返した、入った出来事の数（送るのは二つ）。

| 番号 | 入った数 | 結果 |
| --- | --- | --- |
| KEY-COMB-01 | 2 | `null` を返す（効いたかは見ない） |
| KEY-COMB-02 | 0 | `key_input_failed`（理由は見分けない） |
| KEY-COMB-03 | 1 | 離すを一度だけ送り直し、`key_input_failed` |

## キーの名前から送る値（デシジョンテーブル）

| 番号 | 条件：キーの種類 | 送る値 |
| --- | --- | --- |
| KEY-MAP-01 | 拡張キー（矢印・`INSERT`・`DELETE`・`HOME`・`END`・`PRIOR`・`NEXT`・`RCONTROL`・`RMENU`・`LWIN`・`RWIN`・`APPS`・`NUMLOCK`・`DIVIDE`・`SNAPSHOT`） | 仮想キーコードと `KEYEVENTF_EXTENDEDKEY` |
| KEY-MAP-02 | それ以外 | 仮想キーコードだけ（スキャンコードは付けない） |

離す出来事は、どちらも押す出来事に `KEYEVENTF_KEYUP` を足す。

## 未決

なし
