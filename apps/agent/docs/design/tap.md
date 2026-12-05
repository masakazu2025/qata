# 画面の位置を一つタップする

`POST /tap` の受け付けから、別のスレッドのタップする処理、画面の状態の見分け、画面の形の読み取り、`InjectTouchInput` までのつなぎ方。

仕様書：docs/spec/agent/functions/tap.md
関わる契約：contracts/qata-agent/openapi.yaml（`tap`）、contracts/schemas/screen-position.schema.json、contracts/schemas/problem.schema.json

> 画面の状態の見分け方は [screen-state.md](screen-state.md)、OS の呼び出しは [OS との境目の対応表](../os-boundary.md) にある。待つ時間の上限は、キーと同じ `TimedRunner` で回す（[key-press.md](key-press.md) の KEY-WAIT）。位置の書き方と基準は仮（人の判断の issue #70。案 1 で作った）。

## やり取り（シーケンス図）

番号：`TAP-SEQ-01`（タップできた）、`TAP-SEQ-02`（本文の誤り）、`TAP-SEQ-03`（タップできない状態）、`TAP-SEQ-04`（位置が画面の外）、`TAP-SEQ-05`（Windows がタッチの入力を受け付けない）、`TAP-SEQ-06`（上限までに終わらない）、`TAP-SEQ-07`（上限を過ぎたタップする処理が残っている）

```mermaid
sequenceDiagram
    participant C as 呼ぶ側（同じ端末）
    participant A as エンドポイント（api/tap.py）
    participant R as 待つ処理（runner.py の TimedRunner）
    participant T as タップする処理（windows/touch.py、別のスレッド）
    participant W as 画面の状態（session.py）
    participant G as 画面の形（windows/screen.py）
    participant S as Windows（InjectTouchInput）

    C->>A: POST /tap {"x": 120, "y": 45}
    A->>A: 相手がループバックか（違えば 403）
    A->>A: 本文を確かめる
    alt TAP-SEQ-02 本文の誤り
        A-->>C: 400 problem（invalid_request）。タップしない
    else 本文が正しい
        A->>R: run(タップする処理)
        alt TAP-SEQ-07 上限を過ぎたタップする処理が残っている
            R-->>A: InputError
            A-->>C: 503 problem（input_failed）。タップしない
        else 残っていない
            R->>T: 新しいスレッドで tap(120, 45)
            alt TAP-SEQ-06 上限までに終わらない
                R-->>A: InputError（上限のうちに終わらなかった）
                A-->>C: 503 problem（input_failed）
                Note over T: 止められないので回り続ける。あとでタップされることがある
            else 上限のうちに終わる
                T->>W: screen_state()
                alt TAP-SEQ-03 タップできない状態
                    W-->>T: LOCKED / DISCONNECTED / LOGGED_OFF
                    T-->>A: InputError（状態ごとの理由）
                    A-->>C: 503 problem（input_failed）。タップしない
                else タップできる状態
                    T->>G: 仮想画面とモニターの四角を読む（拡大率で縮めない画素）
                    alt TAP-SEQ-04 画面の外
                        T-->>A: PositionOutOfScreenError（受け付ける範囲）
                        A-->>C: 400 problem（position_out_of_screen）。タップしない
                    else 画面の中
                        T->>S: InitializeTouchInjection、触れる入力、離す入力
                        alt TAP-SEQ-01 タップできた
                            S-->>T: どれも受け付けた
                            A-->>C: 200 {"x": 120, "y": 45}
                        else TAP-SEQ-05 受け付けない
                            S-->>T: FALSE（エラーの番号）
                            A-->>C: 503 problem（input_failed）
                        end
                    end
                end
            end
        end
    end
```

## 画面の形の読み取り（デシジョンテーブル）

タップする処理のスレッドを、その間だけモニターごとの拡大率を意識した状態（`SetThreadDpiAwarenessContext` の `PER_MONITOR_AWARE`）にして、仮想画面の四角（`GetSystemMetrics` の `SM_XVIRTUALSCREEN` など）とモニターの四角（`EnumDisplayMonitors`）を、拡大率で縮めない画素で読む。撮る処理の Pillow と同じ状態なので、画像の `(0, 0)` は仮想画面の左上（`left`・`top`）に当たる。呼ばれるたびに読み、起動のときの値を使い回さない。幅は `W`、高さは `H`。

| 番号 | 拡大率を意識した状態にする | 画面の形の読み取り | 結果 |
| --- | --- | --- | --- |
| TAP-POS-07 | 成功・失敗のどちらでも | 失敗（例外・幅や高さが 0・モニターが 0 枚） | `503` `input_failed`。タップしない |
| TAP-POS-08 | 失敗（NULL か例外） | 成功 | ログに警告を残し、今の状態のまま読んだ値で次の表へ |
| TAP-POS-09 | 成功 | 成功 | 読んだ値で次の表へ |

## 位置の判定（デシジョンテーブル）

| 番号 | `x < W` | `y < H` | どれかのモニターの四角に入る | 結果 |
| --- | --- | --- | --- | --- |
| TAP-POS-01 | はい | はい | はい | Windows の座標 `(left + x, top + y)` に送る |
| TAP-POS-02 | いいえ | どちらでも | 見ない | `400` `position_out_of_screen`。`detail` に `W` と `H` |
| TAP-POS-03 | はい | いいえ | 見ない | TAP-POS-02 と同じ |
| TAP-POS-04 | はい | はい | いいえ（大きさの違うモニターの間の隙間） | `400` `position_out_of_screen`。`detail` に、その位置にモニターがないことと、`W` と `H` |
| TAP-POS-05 | はい | はい | はい（`left`・`top` が負：プライマリより左か上にモニターがある） | TAP-POS-01 と同じ式。`(0, 0)` は Windows の座標で負の位置になる |
| TAP-POS-06 | はい | はい | はい（モニターごとに拡大率が違う） | TAP-POS-01 と同じ式。どれも拡大率で縮めない画素で読むので、画像の上の位置と合う |

## タップする処理の分かれ道（デシジョンテーブル）

「タップできる」は `AVAILABLE`、「できない」は `LOCKED`・`DISCONNECTED`・`LOGGED_OFF`（[screen-state.md](screen-state.md)。UAC の確認の画面は `LOCKED`）。確かめる順は、状態 → Windows か → 画面の形の読み取りと位置の判定（上の二つの表）→ 送る。

| 番号 | タップする前の状態 | 送るところ | 返すもの |
| --- | --- | --- | --- |
| TAP-COMB-01 | できない | 送らない（範囲も見ない） | `503` `input_failed`。`detail` は状態の理由 |
| TAP-COMB-02 | できる | 初期化・触れる・離すのどれも受け付けた | `200` `{"x": <x>, "y": <y>}` |
| TAP-COMB-03 | 調べる処理が例外（「できる」と同じ） | TAP-COMB-02 と同じ | `200`。調べられなかったことはログに警告で残す |
| TAP-COMB-04 | できる | 範囲の外（TAP-POS-02〜04） | `400` `position_out_of_screen`。送らない |
| TAP-COMB-05 | できる | `InitializeTouchInjection` が FALSE | `503` `input_failed`。触れる入力を送らない |
| TAP-COMB-06 | できる | 触れる入力が FALSE | `503` `input_failed`。離す入力は送らない |
| TAP-COMB-07 | できる | 触れる入力を受け付け、離す入力が FALSE | 離す入力をもう一度送り、受け付けられたら `503` `input_failed` |
| TAP-COMB-08 | できる | TAP-COMB-07 で、もう一度送った離す入力も FALSE か例外 | `503` `input_failed`。触れたままのことがあると、ログに警告で残す |
| TAP-COMB-09 | Windows でない | 送らない | `503` `input_failed` |
| TAP-COMB-10 | できる | 送る呼び出し（初期化・触れる）が例外を投げた | `503` `input_failed`。`detail` に例外の型と文 |
| TAP-COMB-11 | できる | 触れる入力を受け付け、離す入力の呼び出しが例外を投げた | 離す入力をもう一度送ったうえで（TAP-COMB-07・08 と同じ。送り直しも通らなければ警告）、`503` `input_failed`。`detail` に例外の型と文 |

## 待つ時間の上限（状態遷移表）

タップする処理は、キーと同じ `TimedRunner` で回す。状態と出来事は [screenshot.md](screenshot.md) の SHOT-WAIT と同じで、数はタップする処理だけで数える（撮る処理・押す処理とは分ける）。

| 番号 | 出来事 ＼ 状態 | 結果 |
| --- | --- | --- |
| TAP-WAIT-01 | タップする処理が上限（5 秒）を過ぎても終わらない（空き・残りあり） | `503` `input_failed`。数えて、残りありへ。`detail` に、あとでタップされることがあると書く |
| TAP-WAIT-02 | `POST /tap` が来る（残りあり） | 本文を確かめたあと、タップせずに、すぐ `503` `input_failed`。本文の誤りは、残りありでも `400` |
| TAP-WAIT-03 | 上限を過ぎたタップする処理が終わる（残りあり） | 数を一つ減らし、終わったことをログに警告で残す |
| TAP-WAIT-04 | `POST /tap` が来る（押す処理か撮る処理だけが残りあり） | タップする（TAP-COMB）。ほかの操作が詰まっていても止めない |

## 未決

なし
