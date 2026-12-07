# キー入力（press_key・press_keys）

機能 `press_key`（キーを一つ）と `press_keys`（同時押し）が、キーの名前を Windows の仮想キーコードにして、`SendInput` を一度だけ呼び、押す・離すの出来事を送る。`press_key` は二つ、`press_keys` は `keys` の個数 k に対して 2k 個（並びの順に押し、逆の順に離す）。画面の状態（ロック中など）と、入るウィンドウは、どの時点でも見ない。キーの名前の検証は、ディスパッチャー（`CALL-RULE-06`）が機能の前に済ませる。

仕様書：docs/spec/agent/functions/key.md、docs/spec/agent/functions/keys.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`press_key` は `KEY-SEQ-01`（送れる）、`KEY-SEQ-02`（入らない）、`KEY-SEQ-03`（押すだけ入る）。`press_keys` は `KEY-SEQ-04`（送れる）、`KEY-SEQ-05`（入らない）、`KEY-SEQ-06`（途中まで入る）。欠番の番号は使い回さない。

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

`press_keys`（キーボードは `press_all`）：

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant K as press_keys
    participant W as キーボード（windows/）

    D->>K: 検証済みの keys
    alt KEY-SEQ-04 送れる
        K->>W: keys を押す順に押し、逆の順に離す
        W-->>K: 2k 個とも入った
        K-->>D: null
    else KEY-SEQ-05 入らない
        K->>W: keys を押す順に押し、逆の順に離す
        W-->>K: 例外（一つも入らない）
        K-->>D: key_input_failed
    else KEY-SEQ-06 途中まで入る
        K->>W: keys を押す順に押し、逆の順に離す
        W->>W: 押したままのキーを逆の順に離す出来事を一度だけ送る
        W-->>K: 例外
        K-->>D: key_input_failed
    end
```

## 送る結果（デシジョンテーブル）

条件は `SendInput` が返した、入った出来事の数（`press_key` は二つ、`press_keys` は 2k 個を送る）。

| 番号 | 入った数 | 結果 |
| --- | --- | --- |
| KEY-COMB-01 | 2 | `null` を返す（効いたかは見ない） |
| KEY-COMB-02 | 0 | `key_input_failed`（理由は見分けない） |
| KEY-COMB-03 | 1 | 離すを一度だけ送り直し、`key_input_failed` |
| KEY-COMB-04 | 2k（`press_keys`） | `null` を返す（効いたかは見ない） |
| KEY-COMB-05 | 0（`press_keys`） | `key_input_failed`（理由は見分けない） |
| KEY-COMB-06 | 1 から 2k − 1（`press_keys`） | 押したままのキー（離すが入っていないもの）を逆の順に、離すだけ一度送り、`key_input_failed` |

## キーの名前から送る値（デシジョンテーブル）

| 番号 | 条件：キーの種類 | 送る値 |
| --- | --- | --- |
| KEY-MAP-01 | 拡張キー（矢印・`INSERT`・`DELETE`・`HOME`・`END`・`PRIOR`・`NEXT`・`RCONTROL`・`RMENU`・`LWIN`・`RWIN`・`APPS`・`NUMLOCK`・`DIVIDE`・`SNAPSHOT`） | 仮想キーコードと `KEYEVENTF_EXTENDEDKEY` |
| KEY-MAP-02 | それ以外 | 仮想キーコードだけ（スキャンコードは付けない） |

| KEY-MAP-03 | `press_keys` の並び（`keys`） | 並びの順に押す出来事、続けて逆の順に離す出来事。キーごとに KEY-MAP-01・KEY-MAP-02 の値 |

離す出来事は、どれも押す出来事に `KEYEVENTF_KEYUP` を足す。

## 未決

なし
