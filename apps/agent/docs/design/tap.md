# 画面の位置を一つタップするエンドポイント

`POST /tap` が呼ばれたら、本文の `x`・`y` で指した画面の位置を一つタップする（触れて、すぐ離す）。Windows のタッチの入力として送る。位置は `GET /screenshot` の画像の画素の位置で、Windows の座標への直しは qata-agent がする。入力が狙ったウィンドウに届かない状態と、位置が画面の外のときは、タップせずにエラーを返す。

関わる要件：0005（requirements/0005-tap/qata-agent.md）
関わる契約：contracts/qata-agent/openapi.yaml（`tap`）、contracts/schemas/screen-position.schema.json、contracts/schemas/problem.schema.json

> エラーの一覧は [errors.md](errors.md)（ERR-CAUSE-30〜47）、画面の状態の見分け方は [screen-state.md](screen-state.md) にある。待つ時間の上限は、キーと同じ `TimedRunner` で回す（[key-press.md](key-press.md) の KEY-WAIT）。位置の書き方と基準は仮（人の判断の issue #70。案 1 で作った）。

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
    A->>A: 相手がループバックか（違えば 403。TAP-ROUTE-04）
    A->>A: 本文を確かめる（TAP-BODY）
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

## パスの振り分け（条件の組み合わせの表）

相手の確かめは、パスより先に行う。ほかのパスは [screenshot.md](screenshot.md) の SHOT-ROUTE と [key-press.md](key-press.md) の KEY-ROUTE のまま。

| 番号 | 相手 | パス | メソッド | 結果 |
| --- | --- | --- | --- | --- |
| TAP-ROUTE-01 | ループバック | `/tap`（問い合わせの文字列は見ない） | `POST` | 本文を確かめてタップする（TAP-BODY・TAP-COMB） |
| TAP-ROUTE-02 | ループバック | `/tap` | `POST` 以外（`GET`・`HEAD` も） | `405` `method_not_allowed`、`Allow: POST`（ERR-CAUSE-04）。タップしない |
| TAP-ROUTE-03 | ループバック | `/tap/`（末尾に `/`） | どれでも | `404` `not_found`（ERR-CAUSE-03）。送り直さない。タップしない |
| TAP-ROUTE-04 | ループバックでない、または分からない | `/tap` | どれでも | `403` `client_not_allowed`（ERR-CAUSE-01・02）。本文を読まず、タップしない |

## 本文の確かめ（条件の組み合わせの表）

上の行から順に見て、最初に当てはまった行で決まる。`Content-Type` は見ない（KEY-BODY-08 と同じ）。`detail` には、受け付けなかった値そのもの（本文・欄の名前・`x`・`y` の値）を載せない（ERR-SECRET-02）。

| 番号 | 本文 | 結果 |
| --- | --- | --- |
| TAP-BODY-01 | JSON として読めない（KEY-BODY-01 と同じ） | `400` `invalid_request`（ERR-CAUSE-30） |
| TAP-BODY-02 | JSON だが、オブジェクトでない | `400` `invalid_request`（ERR-CAUSE-31） |
| TAP-BODY-03 | `x`・`y` のほかの欄がある（`x`・`y` があってもなくても） | `400` `invalid_request`（ERR-CAUSE-32） |
| TAP-BODY-04 | `x` がない | `400` `invalid_request`（ERR-CAUSE-33） |
| TAP-BODY-05 | `y` がない（`x` はある） | `400` `invalid_request`（ERR-CAUSE-33） |
| TAP-BODY-06 | `x` が整数でない（`1.5`・`"10"`・`true`・`null`・配列・`NaN`・`Infinity`） | `400` `invalid_request`（ERR-CAUSE-34） |
| TAP-BODY-07 | `x` が負の数（`-1`・`-1.0`） | `400` `invalid_request`（ERR-CAUSE-35） |
| TAP-BODY-08 | `y` が整数でない（`x` は正しい） | `400` `invalid_request`（ERR-CAUSE-34） |
| TAP-BODY-09 | `y` が負の数（`x` は正しい） | `400` `invalid_request`（ERR-CAUSE-35） |
| TAP-BODY-10 | `x`・`y` が小数点の付いた整数の値（`10.0`・`1e2`） | 整数として受け付ける（JSON Schema の `integer` と同じ）。応答の本文では整数で返す |
| TAP-BODY-11 | `x`・`y` が 0 以上の整数 | 範囲を確かめてタップする（TAP-COMB）。大きさの上限は、ここでは見ない（TAP-POS） |

## 位置から Windows の座標へ（条件の組み合わせの表）

タップする処理のスレッドを、その間だけモニターごとの拡大率を意識した状態（`SetThreadDpiAwarenessContext` の `PER_MONITOR_AWARE`）にして、仮想画面の四角（`GetSystemMetrics` の `SM_XVIRTUALSCREEN` など）とモニターの四角（`EnumDisplayMonitors`）を、拡大率で縮めない画素で読む。撮る処理の Pillow と同じ状態なので、画像の `(0, 0)` は仮想画面の左上（`left`・`top`）に当たる。呼ばれるたびに読み、起動のときの値を使い回さない。幅は `W`、高さは `H`。

| 番号 | 位置 `(x, y)` | 結果 |
| --- | --- | --- |
| TAP-POS-01 | `x < W` かつ `y < H` で、どれかのモニターの四角に入る | Windows の座標 `(left + x, top + y)` に送る |
| TAP-POS-02 | `x ≥ W`（`y` はどれでも） | `400` `position_out_of_screen`（ERR-CAUSE-39）。`detail` に `W` と `H` |
| TAP-POS-03 | `x < W` で `y ≥ H` | TAP-POS-02 と同じ |
| TAP-POS-04 | `x < W` かつ `y < H` だが、どのモニターの四角にも入らない（大きさの違うモニターの間の隙間） | `400` `position_out_of_screen`（ERR-CAUSE-40）。`detail` に、その位置にモニターがないことと、`W` と `H` |
| TAP-POS-05 | プライマリモニターより左か上にモニターがある（`left`・`top` が負） | TAP-POS-01 と同じ式。`(0, 0)` は Windows の座標で負の位置になる |
| TAP-POS-06 | モニターごとに拡大率が違う | TAP-POS-01 と同じ式。どれも拡大率で縮めない画素で読むので、画像の上の位置と合う |
| TAP-POS-07 | 画面の形を読む呼び出しが失敗した（例外・幅や高さが 0） | `503` `input_failed`（ERR-CAUSE-47）。タップしない |
| TAP-POS-08 | 拡大率を意識した状態にできない（`SetThreadDpiAwarenessContext` が失敗を返した、または例外を投げた） | ログに警告を残し、今の状態のまま読んで送る（TAP-POS-01 の式）。拡大率が 100% でないモニターでは、位置がずれることがある |

## タップする処理の分かれ道（条件の組み合わせの表）

「タップできる」は `AVAILABLE`、「できない」は `LOCKED`・`DISCONNECTED`・`LOGGED_OFF`（[screen-state.md](screen-state.md)。UAC の確認の画面は `LOCKED`）。確かめる順は、状態 → Windows か → 画面の形と範囲（TAP-POS）→ 送る（TAP-SEND）。

| 番号 | タップする前の状態 | 送るところ | 返すもの |
| --- | --- | --- | --- |
| TAP-COMB-01 | できない | 送らない（範囲も見ない） | `503` `input_failed`。`detail` は状態の理由（ERR-CAUSE-36〜38） |
| TAP-COMB-02 | できる | 初期化・触れる・離すのどれも受け付けた | `200` `{"x": <x>, "y": <y>}` |
| TAP-COMB-03 | 調べる処理が例外（「できる」と同じ） | TAP-COMB-02 と同じ | `200`。調べられなかったことはログに警告で残す（STATE-READ-07） |
| TAP-COMB-04 | できる | 範囲の外（TAP-POS-02〜04） | `400` `position_out_of_screen`。送らない |
| TAP-COMB-05 | できる | `InitializeTouchInjection` が FALSE | `503` `input_failed`（ERR-CAUSE-42）。触れる入力を送らない |
| TAP-COMB-06 | できる | 触れる入力が FALSE | `503` `input_failed`（ERR-CAUSE-41）。離す入力は送らない |
| TAP-COMB-07 | できる | 触れる入力を受け付け、離す入力が FALSE | 離す入力をもう一度送り、受け付けられたら `503` `input_failed`（ERR-CAUSE-41） |
| TAP-COMB-08 | できる | TAP-COMB-07 で、もう一度送った離す入力も FALSE か例外 | `503` `input_failed`（ERR-CAUSE-41）。触れたままのことがあると、ログに警告で残す |
| TAP-COMB-09 | Windows でない | 送らない | `503` `input_failed`（ERR-CAUSE-45） |
| TAP-COMB-10 | できる | 送る呼び出し（初期化・触れる）が例外を投げた | `503` `input_failed`（ERR-CAUSE-46）。`detail` に例外の型と文 |
| TAP-COMB-11 | できる | 触れる入力を受け付け、離す入力の呼び出しが例外を投げた | 離す入力をもう一度送ったうえで（TAP-COMB-07・08 と同じ。送り直しも通らなければ警告）、`503` `input_failed`（ERR-CAUSE-46）。`detail` に例外の型と文 |

## 待つ時間の上限（状態遷移表）

タップする処理は、キーと同じ `TimedRunner` で回す。状態と出来事は [screenshot.md](screenshot.md) の SHOT-WAIT と同じで、数はタップする処理だけで数える（撮る処理・押す処理とは分ける）。

| 番号 | 出来事 ＼ 状態 | 結果 |
| --- | --- | --- |
| TAP-WAIT-01 | タップする処理が上限（TAP-RANGE-02）を過ぎても終わらない（空き・残りあり） | `503` `input_failed`（ERR-CAUSE-43）。数えて、残りありへ。`detail` に、あとでタップされることがあると書く |
| TAP-WAIT-02 | `POST /tap` が来る（残りあり） | 本文を確かめたあと、タップせずに、すぐ `503` `input_failed`（ERR-CAUSE-44）。本文の誤りは、残りありでも `400` |
| TAP-WAIT-03 | 上限を過ぎたタップする処理が終わる（残りあり） | 数を一つ減らし、終わったことをログに警告で残す |
| TAP-WAIT-04 | `POST /tap` が来る（押す処理か撮る処理だけが残りあり） | タップする（TAP-COMB）。ほかの操作が詰まっていても止めない |

## 値の範囲（値の範囲の表）

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| TAP-RANGE-01 | 位置（`x`・`y`） | `0 ≤ x < W`、`0 ≤ y < H`（呼ばれたときの仮想画面の画素の幅と高さ。`GET /screenshot` の画像の大きさと同じ） | `(0, 0)` と `(W - 1, H - 1)` は受け付け、`x = W`・`y = H` は外 | 負は `400` `invalid_request`（TAP-BODY-07・09）、上は `400` `position_out_of_screen`（TAP-POS-02・03） |
| TAP-RANGE-02 | タップする処理を待つ時間 | 始めてから 5 秒まで（起動のときに変えられない。キーと同じ値）。qata-server が待つ 15 秒より短い | 5 秒のうちに終われば、その結果を返す | `503` `input_failed`（TAP-WAIT-01） |
| TAP-RANGE-03 | 触れてから離すまで | 間を置かない。触れる入力のすぐあとに離す入力を送る（長押し・ダブルタップと受け取られない） | — | なし |
| TAP-RANGE-04 | 触れる範囲 | 一点。触れる範囲の大きさ（`rcContact`）は送らない（`TOUCH_MASK_NONE`） | — | なし |
| TAP-RANGE-05 | 要求の本文の大きさ | 上限を置かない（同じ端末からだけ受ける） | — | なし |

## 送る形（決まりの表）

| 番号 | 決まり |
| --- | --- |
| TAP-SEND-01 | タッチの入力は `InjectTouchInput` で送る。`POINTER_TOUCH_INFO` の `pointerType` は `PT_TOUCH`、指は 1 本（`pointerId` は 0）。触れる入力は `DOWN`・`INRANGE`・`INCONTACT`、離す入力は `UP` の印 |
| TAP-SEND-02 | 送る前に、タップのたびに `InitializeTouchInjection` を指 1 本・`TOUCH_FEEDBACK_NONE` で呼ぶ。タッチの跡（触れた位置の丸など）を画面に出さない |
| TAP-SEND-03 | マウスの入力（`SendInput` の `MOUSEINPUT`）に替えて送らない。古い GUI のアプリには、Windows がタッチをマウスの左ボタンの押し離しに直して届ける |
| TAP-SEND-04 | 送る先のウィンドウは選ばない（`hwndTarget` は空）。その位置に表示されているものに届く |

## 要件の段への提案

* TAP-BODY-10：`10.0` のような小数点の付いた整数の値は、整数として受け付けた。契約の JSON Schema（2020-12）の `integer` が、小数部が 0 の数を整数とみなすため。`true`・`false` は整数でないとした
* TAP-BODY-03〜09：本文の誤りが重なったときは、上の行の誤りだけを `detail` に書く（0004 と同じ）
* TAP-POS-02〜04：`position_out_of_screen` の `detail` は「位置が画面の外: 受け付ける範囲は 0 ≤ x < <幅>、0 ≤ y < <高さ>（画像の幅と高さ）」にした。隙間のときは、その前に「その位置にモニターがない」と書く。受けた `x`・`y` は載せない
* TAP-POS-08：拡大率を意識した状態にできないときは、止めずに警告を残して送る。拡大率が 100% のモニターでは位置がずれないため
* TAP-POS-07：画面の形を読めないときは、タップせずに `input_failed` にした（読めないまま送ると、狙いと違う位置に触れることがあるため）
* TAP-RANGE-02・TAP-WAIT：タップする処理の上限はキーと同じ 5 秒にし、上限を過ぎた処理はキーと別に数える。起動の設定（`create_app` の引数）は、キーとタップで一つの値を共有する
* TAP-COMB-07：触れる入力を受け付けて離す入力を受け付けないときは、キー（KEY-COMB-05）と同じく、離す入力を送り直したうえで `input_failed` にした
* TAP-SEND-03：古い GUI のアプリには、Windows がタッチを、マウスの左ボタンのクリックに直して届ける（タッチに対応していないウィンドウでは、Windows がそうする）。対話できるデスクトップの画面での確かめは、人が戻ってから（受け入れ条件の 7・8）
* マウスのカーソル：Windows はタッチをマウスの入力に直すときに、カーソルをタップした位置へ動かし、タッチの間は隠す見込み。そうなら、タップのあと、カーソルはタップした位置に残る（マウスを動かすと出てくる）。対話できるデスクトップの画面での確かめは、人が戻ってから
* 制限事項：前面のウィンドウが管理者の権限で動いていると、Windows はそのウィンドウに入力を届けない（UIPI）。`InjectTouchInput` はそのときも成功を返すので、見分けられず `200` が返る（キーと同じ）
* 制限事項：状態を見てから送るまでの間にロックされると、見分けられない（キーと同じ）。その間はふつう数ミリ秒
* ログ：受けた位置を、タップする前とあとに `info` で出す（`operation=tap`）。整数の組だけなので、秘密にならない

## 未決

なし
