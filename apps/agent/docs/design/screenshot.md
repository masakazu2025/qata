# スクリーンショットを撮る

`GET /screenshot` の受け付けから、別のスレッドの撮る処理、画面の状態の見分け、Pillow までのつなぎ方。

仕様書：docs/spec/agent/functions/screenshot.md
関わる契約：contracts/qata-agent/openapi.yaml、contracts/schemas/problem.schema.json

> 画面の状態の見分け方は [screen-state.md](screen-state.md)、OS の呼び出しは [OS との境目の対応表](../os-boundary.md) にある。

## やり取り（シーケンス図）

番号：`SHOT-SEQ-01`（撮れる）、`SHOT-SEQ-02`（撮る前から撮れない状態）、`SHOT-SEQ-03`（撮る処理が失敗する）、`SHOT-SEQ-04`（撮る間に撮れない状態になる）、`SHOT-SEQ-05`（撮る処理が待つ時間の上限までに終わらない）、`SHOT-SEQ-06`（上限を過ぎた撮る処理が残っている）

撮る処理は、呼ばれるたびに新しいスレッドで始め、受け付けた側は待つ時間の上限（10 秒）まで待つ。待つ時間と、上限を過ぎた撮る処理が残っているかは、待つ処理（runner.py の `TimedRunner`）が受け持つ（下の SHOT-WAIT）。そうした理由は [ADR 0007](../adr/0007-capture-timeout.md)。

```mermaid
sequenceDiagram
    participant C as 呼ぶ側（同じ端末）
    participant A as エンドポイント（api/screenshot.py）
    participant R as 待つ処理（runner.py）
    participant S as 撮る処理（windows/screenshot.py、別のスレッド）
    participant W as 画面の状態（session.py）
    participant P as Pillow

    C->>A: GET /screenshot
    A->>A: 相手がループバックか（違えば 403）
    A->>R: run()
    alt SHOT-SEQ-06 上限を過ぎた撮る処理が残っている
        R-->>A: ScreenshotError（前の撮る処理がまだ終わっていない）
        A-->>C: 503 problem（screenshot_failed）。撮らない
    else 残っていない
        R->>S: 新しいスレッドで capture_png()
        alt SHOT-SEQ-05 上限までに終わらない
            R->>R: 上限まで待ち、撮る処理を「残っている」に数える
            R-->>A: ScreenshotError（上限のうちに終わらなかった）
            A-->>C: 503 problem（screenshot_failed）
            Note over S: 撮る処理は止められないので回り続ける。終わったら「残っている」から外し、結果は捨てる
        else 上限のうちに終わる
            S->>W: screen_state()（撮る前）
            alt SHOT-SEQ-02 撮る前から撮れない状態
                W-->>S: LOCKED / DISCONNECTED / LOGGED_OFF
                S-->>R: ScreenshotError（状態ごとの理由）
                R-->>A: そのまま渡す
                A-->>C: 503 problem（screenshot_failed）
            else 撮れる状態
                W-->>S: AVAILABLE
                S->>P: ImageGrab.grab(all_screens=True)
                alt SHOT-SEQ-03 撮る処理が失敗する
                    P--xS: 例外
                    S->>W: screen_state()（調べ直す）
                    W-->>S: 状態
                    S-->>R: ScreenshotError（撮れない状態ならその理由、撮れる状態なら例外の文）
                    R-->>A: そのまま渡す
                    A-->>C: 503 problem（screenshot_failed）
                else 撮れた
                    P-->>S: 画像
                    S->>W: screen_state()（撮ったあと）
                    alt SHOT-SEQ-01 撮れる
                        W-->>S: AVAILABLE
                        S->>S: PNG にする
                        S-->>R: PNG のバイト列
                        R-->>A: そのまま渡す
                        A-->>C: 200 image/png
                    else SHOT-SEQ-04 撮る間に撮れない状態になる
                        W-->>S: LOCKED など
                        S-->>R: ScreenshotError（状態ごとの理由）
                        R-->>A: そのまま渡す
                        A-->>C: 503 problem（screenshot_failed）
                    end
                end
            end
        end
    end
```

`screen_state()` が例外を投げたときは、ログに警告を残して撮れる状態（AVAILABLE）として扱う（SHOT-COMB-06）。

## 撮る処理の分かれ道（デシジョンテーブル）

「撮れる」は `AVAILABLE`、「撮れない」は `LOCKED`・`DISCONNECTED`・`LOGGED_OFF` のどれか（[screen-state.md](screen-state.md)）。

調べる処理（`screen_state()`）が例外を投げたときは、撮る前・撮ったあと・失敗したあとの調べ直しのどの列でも、「撮れる」と同じに扱う。調べられなかったことはログに警告で残す。たとえば撮る前は例外で撮ったあとはロックなら SHOT-COMB-03、撮る処理が例外で調べ直しも例外なら SHOT-COMB-04 になる。SHOT-COMB-06 は、その例として、どの回も例外のときを挙げたもの。

| 番号 | 撮る前の状態 | 撮る処理（`ImageGrab.grab`） | 撮ったあと（失敗したときは調べ直し）の状態 | 返すもの |
| --- | --- | --- | --- | --- |
| SHOT-COMB-01 | 撮れない | 呼ばない | 調べない | `503` `screenshot_failed`。`detail` は撮る前の状態の理由 |
| SHOT-COMB-02 | 撮れる | 撮れた | 撮れる | `200` PNG（全モニターを一枚に） |
| SHOT-COMB-03 | 撮れる | 撮れた | 撮れない | `503` `screenshot_failed`。`detail` は撮ったあとの状態の理由。撮れた画像は返さない |
| SHOT-COMB-04 | 撮れる | 例外 | 撮れる | `503` `screenshot_failed`。`detail` は `画面を撮れなかった: <例外の文>` |
| SHOT-COMB-05 | 撮れる | 例外 | 撮れない | `503` `screenshot_failed`。`detail` は調べ直したときの状態の理由 |
| SHOT-COMB-06 | 調べる処理が例外（「撮れる」と同じ） | 撮れた | 調べる処理が例外（「撮れる」と同じ） | SHOT-COMB-02 と同じく `200` PNG。調べられなかったことはログに警告で残す |
| SHOT-COMB-07 | 撮れる | 撮れた | 撮れる、ただし PNG にする処理が例外 | `500` `internal_error` |

`detail` の文は仕様書の例外処理にある。

## 待つ時間の上限と、残っている撮る処理（状態遷移表）

撮る処理（Pillow の `ImageGrab.grab` など）は、途中で止める手段がない。上限（10 秒）を過ぎても終わらない撮る処理は、スレッドを持ったまま回り続ける。そういう撮る処理が残っている間に呼ばれても、新しく撮り始めず、すぐに返す。返らない呼び出しが積み重なって、あとの呼び出しが返らなくなることを防ぐため。

状態は、qata-agent のプロセスに一つ。

* 空き：上限を過ぎても終わっていない撮る処理が、一つもない
* 残りあり：上限を過ぎても終わっていない撮る処理が、一つ以上ある（数を数える）

| 出来事 ＼ 状態 | 空き | 残りあり |
| --- | --- | --- |
| `GET /screenshot` が来る | SHOT-WAIT-01：撮る処理を新しいスレッドで始め、上限まで待つ。空きのまま | SHOT-WAIT-02：撮らずに、すぐ `503` `screenshot_failed`。残りありのまま |
| 撮る処理が上限のうちに終わる | SHOT-WAIT-03：結果を返す（SHOT-COMB）。空きのまま | SHOT-WAIT-04：結果を返す（残りありになる前に始めた呼び出し）。残りありのまま |
| 撮る処理が上限を過ぎても終わらない | SHOT-WAIT-05：`503` `screenshot_failed`。その撮る処理を数えて、残りありへ | SHOT-WAIT-06：同じく `503`。数を一つ増やし、残りありのまま |
| 上限を過ぎた撮る処理が終わる | SHOT-WAIT-07：起きない（空きでは、上限を過ぎた撮る処理がない） | SHOT-WAIT-08：数を一つ減らす。ゼロになれば空きへ（次の呼び出しで撮れる）、まだあれば残りありのまま。結果（画像や例外）は捨て、終わったことをログに警告で残す。例外で終わったときは、例外の型と文を添える |

* 上限を過ぎたちょうどそのときに撮る処理が終わっていたら、数えずに、その結果を返す（空きのまま）
* 上限を過ぎていない撮る処理は数えない。同時に何本も呼ばれたときは、それぞれを別のスレッドで同時に撮る（数の上限は置かない）

## 未決

なし
