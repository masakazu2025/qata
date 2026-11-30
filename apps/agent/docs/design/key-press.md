# キーを一つ押すエンドポイント

`POST /key-press` が呼ばれたら、本文の `key` で指したキーを一つ押して、すぐ離す。押す前に画面の状態を見て、押した入力が狙ったウィンドウに届かない状態なら、押さずに `input_failed` を返す。

関わる要件：0004（requirements/0004-key-press/qata-agent.md）
関わる契約：contracts/qata-agent/openapi.yaml（`pressKey`）、contracts/schemas/key-name.schema.json、contracts/schemas/problem.schema.json

> エラーの一覧は [errors.md](errors.md)（ERR-CAUSE-16〜29）、画面の状態の見分け方は [screen-state.md](screen-state.md) にある。待つ時間の上限は、スクリーンショットと同じ `TimedRunner` で回す（[screenshot.md](screenshot.md) の SHOT-WAIT、[ADR 0011](../adr/0011-sync-and-async.md)）。

## やり取り（シーケンス図）

番号：`KEY-SEQ-01`（押せた）、`KEY-SEQ-02`（本文の誤り）、`KEY-SEQ-03`（押せない状態）、`KEY-SEQ-04`（Windows が入力を受け付けない）、`KEY-SEQ-05`（押す処理が上限までに終わらない）、`KEY-SEQ-06`（上限を過ぎた押す処理が残っている）

```mermaid
sequenceDiagram
    participant C as 呼ぶ側（同じ端末）
    participant A as エンドポイント（api/input.py）
    participant R as 待つ処理（runner.py の TimedRunner）
    participant K as 押す処理（windows/input.py、別のスレッド）
    participant W as 画面の状態（session.py）
    participant S as Windows（SendInput）

    C->>A: POST /key-press {"key": "KeyA"}
    A->>A: 相手がループバックか（違えば 403。KEY-ROUTE-04）
    A->>A: 本文を確かめる（KEY-BODY）
    alt KEY-SEQ-02 本文の誤り
        A-->>C: 400 problem（invalid_request）。押さない
    else 本文が正しい
        A->>R: run(押す処理)
        alt KEY-SEQ-06 上限を過ぎた押す処理が残っている
            R-->>A: InputError（前の押す処理がまだ終わっていない）
            A-->>C: 503 problem（input_failed）。押さない
        else 残っていない
            R->>K: 新しいスレッドで press_key("KeyA")
            alt KEY-SEQ-05 上限までに終わらない
                R-->>A: InputError（上限のうちに終わらなかった）
                A-->>C: 503 problem（input_failed）
                Note over K: 押す処理は止められないので回り続ける。あとで押されることがある
            else 上限のうちに終わる
                K->>W: screen_state()
                alt KEY-SEQ-03 押せない状態
                    W-->>K: LOCKED / DISCONNECTED / LOGGED_OFF
                    K-->>A: InputError（状態ごとの理由）
                    A-->>C: 503 problem（input_failed）。押さない
                else 押せる状態
                    W-->>K: AVAILABLE
                    K->>S: SendInput（押す・離すの 2 件）
                    alt KEY-SEQ-01 押せた
                        S-->>K: 2
                        K-->>A: 終わり
                        A-->>C: 200 {"key": "KeyA"}
                    else KEY-SEQ-04 受け付けない
                        S-->>K: 0 か 1
                        K-->>A: InputError（受け付けた数）
                        A-->>C: 503 problem（input_failed）
                    end
                end
            end
        end
    end
```

## パスの振り分け（条件の組み合わせの表）

相手の確かめは、パスより先に行う。ほかのパスは [screenshot.md](screenshot.md) の SHOT-ROUTE のまま。

| 番号 | 相手 | パス | メソッド | 結果 |
| --- | --- | --- | --- | --- |
| KEY-ROUTE-01 | ループバック | `/key-press`（問い合わせの文字列は見ない） | `POST` | 本文を確かめて押す（KEY-BODY・KEY-COMB） |
| KEY-ROUTE-02 | ループバック | `/key-press` | `POST` 以外（`GET`・`HEAD` も） | `405` `method_not_allowed`、`Allow: POST`（ERR-CAUSE-04）。押さない |
| KEY-ROUTE-03 | ループバック | `/key-press/`（末尾に `/`） | どれでも | `404` `not_found`（ERR-CAUSE-03）。送り直さない。押さない |
| KEY-ROUTE-04 | ループバックでない、または分からない | `/key-press` | どれでも | `403` `client_not_allowed`（ERR-CAUSE-01・02）。本文を読まず、押さない |

## 本文の確かめ（条件の組み合わせの表）

上の行から順に見て、最初に当てはまった行で決まる。`Content-Type` は見ない（KEY-BODY-08）。`detail` には、受け付けなかった値そのもの（本文・欄の名前・`key` の値）を載せない（ERR-SECRET-02）。

| 番号 | 本文 | 結果 |
| --- | --- | --- |
| KEY-BODY-01 | JSON として読めない（空、UTF-8 で読めない（UTF-16・UTF-32 も。頭の UTF-8 の BOM は外して読む）、文法の誤り、入れ子が深すぎる） | `400` `invalid_request`（ERR-CAUSE-16） |
| KEY-BODY-02 | JSON だが、オブジェクトでない（配列・文字列・数・`null` など） | `400` `invalid_request`（ERR-CAUSE-17） |
| KEY-BODY-03 | オブジェクトに `key` のほかの欄がある（`key` があってもなくても） | `400` `invalid_request`（ERR-CAUSE-18） |
| KEY-BODY-04 | `key` がない（空のオブジェクト） | `400` `invalid_request`（ERR-CAUSE-19） |
| KEY-BODY-05 | `key` が文字列でない（数・`null`・配列など） | `400` `invalid_request`（ERR-CAUSE-20） |
| KEY-BODY-06 | `key` が一覧（KEY-RANGE-01）にない（`Ctrl`・`keya`・空の文字列など。大文字と小文字は区別する） | `400` `invalid_request`（ERR-CAUSE-21） |
| KEY-BODY-07 | `key` が一覧にある | 押す（KEY-COMB） |
| KEY-BODY-08 | `Content-Type` が `application/json` でない・ない、で本文は KEY-BODY-07 | KEY-BODY-07 と同じく押す |

## 押す処理の分かれ道（条件の組み合わせの表）

「押せる」は `AVAILABLE`、「押せない」は `LOCKED`・`DISCONNECTED`・`LOGGED_OFF`（[screen-state.md](screen-state.md)。UAC の確認の画面は `LOCKED`）。押す処理は、押す入力と離す入力の 2 件を、一回の `SendInput` で送る。

| 番号 | 押す前の状態 | `SendInput` が受け付けた数 | 返すもの |
| --- | --- | --- | --- |
| KEY-COMB-01 | 押せない | 送らない | `503` `input_failed`。`detail` は状態の理由（ERR-CAUSE-22〜24） |
| KEY-COMB-02 | 押せる | 2 | `200` `{"key": "<名前>"}` |
| KEY-COMB-03 | 調べる処理が例外（「押せる」と同じ） | 2 | KEY-COMB-02 と同じく `200`。調べられなかったことはログに警告で残す（STATE-READ-07） |
| KEY-COMB-04 | 押せる | 0 | `503` `input_failed`（ERR-CAUSE-25） |
| KEY-COMB-05 | 押せる | 1（押す入力だけ受け付けた） | 離す入力をもう一度送り、受け付けられたら `503` `input_failed`（ERR-CAUSE-25） |
| KEY-COMB-06 | 押せる | 1 で、もう一度送った離す入力も受け付けない | `503` `input_failed`（ERR-CAUSE-25）。キーが押されたままのことがあると、ログに警告で残す |
| KEY-COMB-07 | Windows でない | 送らない | `503` `input_failed`（ERR-CAUSE-28） |
| KEY-COMB-08 | 押せる | 送る呼び出しが例外を投げた（ctypes の引数の誤り・`OSError` など） | `503` `input_failed`（ERR-CAUSE-29）。`detail` に例外の型と文を添える |
| KEY-COMB-09 | 押せる | 1 で、もう一度送った離す入力の呼び出しが例外を投げた | KEY-COMB-06 と同じ（`503` `input_failed`（ERR-CAUSE-25）と、押されたままのことがあるという警告） |

押す処理が上限までに終わらないときと、上限を過ぎた押す処理が残っているときは、下の KEY-WAIT。

## 待つ時間の上限（状態遷移表）

押す処理は、撮る処理と同じ `TimedRunner` で回す。状態と出来事は [screenshot.md](screenshot.md) の SHOT-WAIT と同じで、数は押す処理だけで数える（撮る処理の数とは分ける）。違うところだけを並べる。

| 番号 | 出来事 ＼ 状態 | 結果 |
| --- | --- | --- |
| KEY-WAIT-01 | 押す処理が上限（KEY-RANGE-02）を過ぎても終わらない（空き・残りあり） | `503` `input_failed`（ERR-CAUSE-26）。押す処理を数えて、残りありへ。`detail` に、あとで押されることがあると書く |
| KEY-WAIT-02 | `POST /key-press` が来る（残りあり） | 本文を確かめたあと、押さずに、すぐ `503` `input_failed`（ERR-CAUSE-27）。本文の誤りは、残りありでも `400` |
| KEY-WAIT-03 | 上限を過ぎた押す処理が終わる（残りあり） | 数を一つ減らし、終わったことをログに警告で残す（「上限を過ぎた押す処理が終わった（キーを押した。結果は捨てた）」など） |
| KEY-WAIT-04 | `POST /key-press` が来る（撮る処理だけが残りあり） | 押す（KEY-COMB）。撮る処理が詰まっていても、押す処理は止めない |

## 値の範囲（値の範囲の表）

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| KEY-RANGE-01 | キーの名前（`key`） | 契約の `key-name.schema.json` の `enum` と同じ 91 個。コードには送る値への変換表（`windows/keys.py`）だけを持ち、その名前の組が `enum` と同じかをテストで確かめる | `KeyA`・`ArrowRight`・`F24` など、大文字と小文字をそのまま | `400` `invalid_request`（KEY-BODY-06） |
| KEY-RANGE-02 | 押す処理を待つ時間 | 押し始めてから 5 秒まで（起動のときに変えられない）。qata-server が qata-agent を待つ時間（15 秒）より短くする | 5 秒のうちに終われば、その結果を返す | 待つのをやめて `503` `input_failed`（KEY-WAIT-01） |
| KEY-RANGE-03 | 押してから離すまで | 間を置かない。押す入力と離す入力を、一回の `SendInput` で続けて送る | — | なし |
| KEY-RANGE-04 | 要求の本文の大きさ | 上限を置かない（同じ端末からだけ受ける） | — | なし |

## 名前から送る値（条件の組み合わせの表）

キーは、Windows のスキャンコード（キーボードの上の位置の番号）で送る（`KEYEVENTF_SCANCODE`）。名前と同じく位置で指すので、受け取る側には、その位置のキーを本物のキーボードで押したときと同じ入力が届く。E0 の付くキーには、拡張キーの印（`KEYEVENTF_EXTENDEDKEY`）を付ける。

| 番号 | 名前 | 送る値 | 受け取る側で見分けられるか・状態で変わるか |
| --- | --- | --- | --- |
| KEY-SEND-01 | `KeyA`〜`KeyZ`、`Digit0`〜`Digit9` | 位置のスキャンコード（`KeyA` は `0x1E`、`Digit1` は `0x02` など）。拡張の印なし | 入る文字は、キーボードの配列と IME の状態で決まる（本物のキーボードと同じ。英語の配列でない端末では、`KeyA` の位置の文字が入る） |
| KEY-SEND-02 | `F1`〜`F12` | `0x3B`〜`0x44`、`0x57`・`0x58`。拡張の印なし | — |
| KEY-SEND-03 | `F13`〜`F24` | `0x64`〜`0x6E`、`0x76`（UI Events の表のとおり）。拡張の印なし | 受け取るアプリが F13 からを扱わないことが多い |
| KEY-SEND-04 | `Numpad0`〜`Numpad9`、`NumpadDecimal` | テンキーの位置のスキャンコード（`0x52`・`0x4F`〜`0x53` など）。拡張の印なし | 上の段の数字（KEY-SEND-01）とは別のキーとして届く。NumLock が切れていると、本物のキーボードと同じく移動のキー（`Numpad1` は End など）になる |
| KEY-SEND-05 | `NumpadAdd`・`NumpadSubtract`・`NumpadMultiply` | `0x4E`・`0x4A`・`0x37`。拡張の印なし | NumLock で変わらない |
| KEY-SEND-06 | `NumpadEnter`・`NumpadDivide` | `0x1C`・`0x35` に拡張の印 | `NumpadEnter` は `Enter` と同じ文字（改行）になる。見分けるのは、拡張の印を見るアプリだけ |
| KEY-SEND-07 | `Enter`・`Tab`・`Space`・`Backspace`・`Escape` | `0x1C`・`0x0F`・`0x39`・`0x0E`・`0x01`。拡張の印なし | — |
| KEY-SEND-08 | `Insert`・`Delete`・`Home`・`End`・`PageUp`・`PageDown`・矢印の四つ | テンキーと同じスキャンコードに拡張の印（`Insert` は E0 `0x52` など） | テンキーの同じ位置のキーとは別のキーとして届き、NumLock で変わらない |

## 要件の段への提案

* KEY-BODY-08：`Content-Type` は見ずに、本文を JSON として読む。`curl -d` など、`Content-Type` を付け忘れた呼び出しでも押せるようにした。`application/json` でないときに断る（`400` か `415`）かは、要件で決める
* KEY-BODY-03〜06：本文の誤りが重なったとき（ほかの欄があり、`key` もない、など）は、KEY-BODY の上の行の誤りだけを `detail` に書く
* KEY-RANGE-02・KEY-WAIT：押す処理の待つ時間の上限は 5 秒にした。`SendInput` は、ほかのアプリのキーボードのフック（低い段のフック）があると、その応答を待つことがある。Windows がフックを待つのは 1 本につき 1 秒ほどなので、ふだんは掛からない長さにした
* KEY-WAIT-01：上限を過ぎて待つのをやめたあとで、押す処理が終わり、キーが押されることがある。`detail` に「あとで押されることがある」と書いた。押す処理は止められないため
* KEY-WAIT-04：上限を過ぎた処理の数は、撮る処理と押す処理で別に数える。撮る処理が詰まっていても、キーは押せる
* KEY-SEND：キーはスキャンコードで送る。名前が位置で指す形（`KeyboardEvent.code`）なので、位置で送るのがそろう。そのため、英語の配列でない端末では、`KeyA` で入る文字が `a` でないことがあり、NumLock が切れていると `Numpad1` などは移動のキーになる（どちらも本物のキーボードと同じ）。仮想キーコードで送れば NumLock で変わらないが、英字の位置が配列で変わり、名前と合わなくなる
* KEY-SEND-06：`Enter` と `NumpadEnter` は同じ文字になり、拡張の印を見るアプリだけが見分けられる。テンキーの数字と上の段の数字は、別のキー（別の仮想キーコード）として届くので、キーを見るアプリは見分けられる。入る文字は同じ
* 制限事項：前面のウィンドウが管理者の権限で動いていると、Windows はそのウィンドウに入力を届けない（UIPI）。そのとき `SendInput` は受け付けた数を減らさないので、見分けられず、`200` が返る。押したあとに画面が変わったかは、呼ぶ側が `take_screenshot` で見る
* 制限事項：押す前に画面の状態を見てから `SendInput` を呼ぶまでの間にロックされると、見分けられない。その間はふつう数ミリ秒
* KEY-COMB-08：`SendInput` の呼び出しそのものが例外を投げたときは、`internal_error` でなく `input_failed` にした。押せなかったことは同じで、呼ぶ側がやり直せるかの見分けを `code` でそろえるため
* KEY-BODY-01：本文は UTF-8 だけを読む。頭の BOM は外して読む（Windows の PowerShell 5.1 は、UTF-8 で書くと BOM を付けるため）
* ログ：受けたキーの名前を、押す前と押したあとに `info` で出す（`operation=key_press`）。`invalid_request` も、ほかのエラーと同じく `warning` で出す

## 未決

なし
