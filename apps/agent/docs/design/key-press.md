# キーを一つ押す

`POST /key-press` の受け付けから、別のスレッドの押す処理、画面の状態の見分け、`SendInput` までのつなぎ方。押す前に画面の状態を見て、届かない状態なら押さない。

仕様書：docs/spec/agent/functions/press-key.md
関わる契約：contracts/qata-agent/openapi.yaml（`pressKey`）、contracts/schemas/key-name.schema.json、contracts/schemas/problem.schema.json

> 画面の状態の見分け方は [screen-state.md](screen-state.md)、OS の呼び出しは [OS との境目の対応表](../os-boundary.md) にある。待つ時間の上限は、スクリーンショットと同じ `TimedRunner` で回す（[screenshot.md](screenshot.md) の SHOT-WAIT、[ADR 0011](../adr/0011-sync-and-async.md)）。

## やり取り（シーケンス図）

図には、流れと、どこで分かれるかだけを書く。分かれた先の結果は、図の中の注が指す表にある。

正常の流れ（`KEY-SEQ-01`）：

```mermaid
sequenceDiagram
    participant C as 呼ぶ側（同じ端末）
    participant A as エンドポイント（api/input.py）
    participant R as 待つ処理（runner.py の TimedRunner）
    participant K as 押す処理（windows/input.py、別のスレッド）
    participant W as 画面の状態（session.py）
    participant S as Windows（SendInput）

    C->>A: POST /key-press {"key": "KeyA"}
    A->>A: 相手がループバックか（違えば 403）
    A->>A: 本文を確かめる（誤りは 400。仕様書の API の例外処理）
    A->>R: run(押す処理)
    Note over R: 分かれ道：上限を過ぎた押す処理が残っているか（KEY-WAIT）
    R->>K: 新しいスレッドで press_key("KeyA")
    Note over R,K: 分かれ道：上限のうちに終わるか（KEY-WAIT）
    K->>W: screen_state()
    W-->>K: AVAILABLE
    Note over K,W: 分かれ道：押す前の状態（STATE-COMB、KEY-COMB）
    K->>S: SendInput（押す・離すの 2 件）
    S-->>K: 2
    Note over K,S: 分かれ道：Windows か、受け付けた数、例外（KEY-COMB）
    K-->>R: 終わり
    R-->>A: そのまま渡す
    A-->>C: 200 {"key": "KeyA"}
```

上限を過ぎる流れ（`KEY-SEQ-05`）：

```mermaid
sequenceDiagram
    participant C as 呼ぶ側（同じ端末）
    participant A as エンドポイント（api/input.py）
    participant R as 待つ処理（runner.py の TimedRunner）
    participant K as 押す処理（windows/input.py、別のスレッド）

    C->>A: POST /key-press {"key": "KeyA"}
    A->>R: run(押す処理)
    R->>K: 新しいスレッドで press_key("KeyA")
    R-->>A: InputError（上限のうちに終わらなかった）
    A-->>C: 503 problem（input_failed）
    Note over K: 押す処理は止められないので回り続ける。あとで押されることがある
    K-->>R: あとで終わる
    Note over R,K: 「残っている」から外し、結果は捨てる（KEY-WAIT）
```

## 押す処理の分かれ道（デシジョンテーブル）

「押せる」は `AVAILABLE`、「押せない」は `LOCKED`・`DISCONNECTED`・`LOGGED_OFF`（[screen-state.md](screen-state.md)。UAC の確認の画面は `LOCKED`）。押す処理は、押す入力と離す入力の 2 件を、一回の `SendInput` で送る。

| 番号 | 押す前の状態 | `SendInput` が受け付けた数 | 返すもの |
| --- | --- | --- | --- |
| KEY-COMB-01 | 押せない | 送らない | `503` `input_failed`。`detail` は状態の理由 |
| KEY-COMB-02 | 押せる | 2 | `200` `{"key": "<名前>"}` |
| KEY-COMB-03 | 調べる処理が例外（「押せる」と同じ） | 2 | KEY-COMB-02 と同じく `200`。調べられなかったことはログに警告で残す |
| KEY-COMB-04 | 押せる | 0 | `503` `input_failed` |
| KEY-COMB-05 | 押せる | 1（押す入力だけ受け付けた） | 離す入力をもう一度送り、受け付けられたら `503` `input_failed` |
| KEY-COMB-06 | 押せる | 1 で、もう一度送った離す入力も受け付けない | `503` `input_failed`。キーが押されたままのことがあると、ログに警告で残す |
| KEY-COMB-07 | Windows でない | 送らない | `503` `input_failed` |
| KEY-COMB-08 | 押せる | 送る呼び出しが例外を投げた（ctypes の引数の誤り・`OSError` など） | `503` `input_failed`。`detail` に例外の型と文を添える |
| KEY-COMB-09 | 押せる | 1 で、もう一度送った離す入力の呼び出しが例外を投げた | KEY-COMB-06 と同じ（`503` `input_failed`と、押されたままのことがあるという警告） |

押す処理が上限までに終わらないときと、上限を過ぎた押す処理が残っているときは、下の KEY-WAIT。

## 待つ時間の上限（状態遷移表）

押す処理は、撮る処理と同じ `TimedRunner` で回す。状態と出来事は [screenshot.md](screenshot.md) の SHOT-WAIT と同じで、数は押す処理だけで数える（撮る処理の数とは分ける）。違うところだけを並べる。

| 番号 | 出来事 ＼ 状態 | 結果 |
| --- | --- | --- |
| KEY-WAIT-01 | 押す処理が上限（5 秒）を過ぎても終わらない（空き・残りあり） | `503` `input_failed`。押す処理を数えて、残りありへ。`detail` に、あとで押されることがあると書く |
| KEY-WAIT-02 | `POST /key-press` が来る（残りあり） | 本文を確かめたあと、押さずに、すぐ `503` `input_failed`。本文の誤りは、残りありでも `400` |
| KEY-WAIT-03 | 上限を過ぎた押す処理が終わる（残りあり） | 数を一つ減らし、終わったことをログに警告で残す（「上限を過ぎた押す処理が終わった（キーを押した。結果は捨てた）」など） |
| KEY-WAIT-04 | `POST /key-press` が来る（撮る処理だけが残りあり） | 押す（KEY-COMB）。撮る処理が詰まっていても、押す処理は止めない |

## 未決

なし
