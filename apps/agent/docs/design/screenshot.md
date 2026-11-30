# スクリーンショットを撮る口

`GET /screenshot` が呼ばれたら、撮れる状態かを確かめてから全モニターを一枚に撮り、PNG で返す。撮れないときは `screenshot_failed` を返す。

関わる要件：0001（requirements/0001-screenshot/qata-agent.md）、0002（requirements/0002-mcp-screenshot/qata-agent.md）、0003（requirements/0003-fixes-from-design/qata-agent.md）
関わる契約：contracts/qata-agent/openapi.yaml、contracts/schemas/problem.schema.json

> 0001・0002 で作ったものを、あとから図や表に起こした。画面の状態の見分け方は [screen-state.md](screen-state.md)、エラーの一覧は [errors.md](errors.md) にある。

## やり取り（シーケンス図）

番号：`SHOT-SEQ-01`（撮れる）、`SHOT-SEQ-02`（撮る前から撮れない状態）、`SHOT-SEQ-03`（撮る処理が失敗する）、`SHOT-SEQ-04`（撮る間に撮れない状態になる）、`SHOT-SEQ-05`（撮る処理が待つ時間の上限までに終わらない）、`SHOT-SEQ-06`（上限を過ぎた撮る処理が残っている）

撮る処理は、呼ばれるたびに新しいスレッドで始め、口は待つ時間の上限（SHOT-RANGE-02）まで待つ。待つ時間と、上限を過ぎた撮る処理が残っているかは、待つ処理（runner.py の `TimedRunner`）が受け持つ（下の SHOT-WAIT）。そうした理由は [ADR 0007](../adr/0007-capture-timeout.md)。

```mermaid
sequenceDiagram
    participant C as 呼ぶ側（同じ端末）
    participant A as 口（api/screenshot.py）
    participant R as 待つ処理（runner.py）
    participant S as 撮る処理（windows/screenshot.py、別のスレッド）
    participant W as 画面の状態（session.py）
    participant P as Pillow

    C->>A: GET /screenshot
    A->>A: 相手がループバックか（違えば 403。SHOT-ROUTE-05）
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

`screen_state()` が例外を投げたときは、ログに警告を残して撮れる状態（AVAILABLE）として扱う（SHOT-COMB-06、STATE-READ-07）。

## 口の振り分け（条件の組み合わせの表）

相手・パス・メソッドの組み合わせで、どこに行くかが決まる。相手の確かめは、パスより先に行う。

| 番号 | 相手 | パス | メソッド | 結果 |
| --- | --- | --- | --- | --- |
| SHOT-ROUTE-01 | ループバック | `/screenshot`（問い合わせの文字列 `?...` が付いていても同じ。中身は見ない） | `GET` | 撮る（下の SHOT-COMB） |
| SHOT-ROUTE-02 | ループバック | `/screenshot` | `GET` 以外（`HEAD`・`OPTIONS` も） | `405` `method_not_allowed`、`Allow: GET`（ERR-CAUSE-04） |
| SHOT-ROUTE-03 | ループバック | `/docs`・`/redoc`・`/openapi.json`・`/docs/oauth2-redirect` | `GET`・`HEAD` | `200`。FastAPI が出す、画面から試すための口（契約の外） |
| SHOT-ROUTE-07 | ループバック | `/docs`・`/redoc`・`/openapi.json`・`/docs/oauth2-redirect` | `GET`・`HEAD` 以外 | `405` `method_not_allowed`、`Allow` は `GET` と `HEAD`（並びは決まらない）（ERR-CAUSE-04） |
| SHOT-ROUTE-04 | ループバック | 上のどれでもない（末尾に `/` を足したもの、`/screenshot/` や `/docs/` も） | どれでも | `404` `not_found`（ERR-CAUSE-03）。末尾の `/` を外して送り直すことはしない |
| SHOT-ROUTE-05 | ループバックでない、または分からない | どれでも | どれでも | `403` `client_not_allowed`。撮らない（ERR-CAUSE-01・02） |
| SHOT-ROUTE-06 | ループバック | `/screenshot/`（末尾に `/`） | `GET` | `404` `not_found`（ERR-CAUSE-03）。`307` で送り直さない（0003 で決めた。FastAPI の既定の送り直しを切る） |

契約の口（`getScreenshot`）と、アプリの口がそろっていることは、テストで契約を直接読んで確かめる（SHOT-ROUTE-01）。契約に口が足されても、アプリにまだない口ではテストを落とさない（[ADR 0006](../adr/0006-contract-test-direction.md)）。

## 撮る処理の分かれ道（条件の組み合わせの表）

「撮れる」は `AVAILABLE`、「撮れない」は `LOCKED`・`DISCONNECTED`・`LOGGED_OFF` のどれか（[screen-state.md](screen-state.md)）。

調べる処理（`screen_state()`）が例外を投げたときは、撮る前・撮ったあと・失敗したあとの調べ直しのどの列でも、「撮れる」と同じに扱う（STATE-READ-07）。調べられなかったことはログに警告で残す。たとえば撮る前は例外で撮ったあとはロックなら SHOT-COMB-03、撮る処理が例外で調べ直しも例外なら SHOT-COMB-04 になる。SHOT-COMB-06 は、その例として、どの回も例外のときを挙げたもの。

| 番号 | 撮る前の状態 | 撮る処理（`ImageGrab.grab`） | 撮ったあと（失敗したときは調べ直し）の状態 | 返すもの |
| --- | --- | --- | --- | --- |
| SHOT-COMB-01 | 撮れない | 呼ばない | 調べない | `503` `screenshot_failed`。`detail` は撮る前の状態の理由 |
| SHOT-COMB-02 | 撮れる | 撮れた | 撮れる | `200` PNG（全モニターを一枚に） |
| SHOT-COMB-03 | 撮れる | 撮れた | 撮れない | `503` `screenshot_failed`。`detail` は撮ったあとの状態の理由。撮れた画像は返さない |
| SHOT-COMB-04 | 撮れる | 例外 | 撮れる | `503` `screenshot_failed`。`detail` は `画面を撮れなかった: <例外の文>` |
| SHOT-COMB-05 | 撮れる | 例外 | 撮れない | `503` `screenshot_failed`。`detail` は調べ直したときの状態の理由 |
| SHOT-COMB-06 | 調べる処理が例外（「撮れる」と同じ） | 撮れた | 調べる処理が例外（「撮れる」と同じ） | SHOT-COMB-02 と同じく `200` PNG。調べられなかったことはログに警告で残す |
| SHOT-COMB-07 | 撮れる | 撮れた | 撮れる、ただし PNG にする処理が例外 | `500` `internal_error`（ERR-CAUSE-11） |

`detail` の文の形は [errors.md](errors.md) の ERR-CAUSE-05〜10 にある。

## 待つ時間の上限と、残っている撮る処理（状態遷移表）

撮る処理（Pillow の `ImageGrab.grab` など）は、途中で止める口がない。上限（SHOT-RANGE-02）を過ぎても終わらない撮る処理は、スレッドを持ったまま回り続ける。そういう撮る処理が残っている間に呼ばれても、新しく撮り始めず、すぐに返す。返らない呼び出しが積み重なって、あとの呼び出しが返らなくなることを防ぐため。

状態は、qata-agent のプロセスに一つ。

* 空き：上限を過ぎても終わっていない撮る処理が、一つもない
* 残りあり：上限を過ぎても終わっていない撮る処理が、一つ以上ある（数を数える）

| 出来事 ＼ 状態 | 空き | 残りあり |
| --- | --- | --- |
| `GET /screenshot` が来る | SHOT-WAIT-01：撮る処理を新しいスレッドで始め、上限まで待つ。空きのまま | SHOT-WAIT-02：撮らずに、すぐ `503` `screenshot_failed`（ERR-CAUSE-15）。残りありのまま |
| 撮る処理が上限のうちに終わる | SHOT-WAIT-03：結果を返す（SHOT-COMB）。空きのまま | SHOT-WAIT-04：結果を返す（残りありになる前に始めた呼び出し）。残りありのまま |
| 撮る処理が上限を過ぎても終わらない | SHOT-WAIT-05：`503` `screenshot_failed`（ERR-CAUSE-14）。その撮る処理を数えて、残りありへ | SHOT-WAIT-06：同じく `503`。数を一つ増やし、残りありのまま |
| 上限を過ぎた撮る処理が終わる | SHOT-WAIT-07：起きない（空きでは、上限を過ぎた撮る処理がない） | SHOT-WAIT-08：数を一つ減らす。ゼロになれば空きへ（次の呼び出しで撮れる）、まだあれば残りありのまま。結果（画像や例外）は捨て、終わったことをログに警告で残す。例外で終わったときは、例外の型と文を添える |

* 上限を過ぎたちょうどそのときに撮る処理が終わっていたら、数えずに、その結果を返す（空きのまま）
* 上限を過ぎていない撮る処理は数えない。同時に何本も呼ばれたときは、今までどおり、それぞれを別のスレッドで同時に撮る（数の上限は 0003 の「やらないこと」）

## 撮るものの値（値の範囲の表）

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| SHOT-RANGE-01 | 画像の大きさ | 全モニターを合わせた範囲（仮想画面）の、実際の画素の大きさ。モニターの枚数・解像度・拡大率が違っても、拡大率で縮めずに撮る。上限は置かない | モニター1枚のとき、その1枚の大きさ | なし（いつも仮想画面の大きさ） |
| SHOT-RANGE-02 | 撮るのを待つ時間 | 撮り始めてから 10 秒まで（起動のときに変えられない）。qata-server が qata-agent を待つ時間（15 秒）より短くする | 10 秒のうちに終われば撮れたものを返す | 10 秒を過ぎても終わらなければ、待つのをやめて `503` `screenshot_failed`（ERR-CAUSE-14）。撮る処理は止められないので回り続け、終わるまでは「残っている」に数える（SHOT-WAIT） |
| SHOT-RANGE-03 | 応答の本文の圧縮 | 圧縮しない。呼ぶ側が `Accept-Encoding: gzip` などを送っても、`Content-Encoding` を付けずにそのまま返す（契約） | — | なし（いつも圧縮しない） |

## 要件の段への提案

* SHOT-ROUTE-02・03：`HEAD` は、FastAPI が出す口（`/docs` など）では `200` になるが、`/screenshot` では `405` になる。`HEAD /screenshot` は `405` のままと、0003 で決まった
* SHOT-ROUTE-01：問い合わせの文字列（`?x=1` など）は見ずに撮ると、0003 で決まった
* SHOT-ROUTE-04：`/screenshot/` を `404` にする（SHOT-ROUTE-06。0003 で決まった）のに合わせて、FastAPI の末尾の `/` の送り直しを口ごとでなく全体で切った。そのため `/docs/` なども `307` でなく `404` になる。画面から試す口は契約の外なので、要件には書かずに、ここに残す
* SHOT-RANGE-02・SHOT-WAIT：待つ時間の上限は 10 秒にした（0003 で上限を置くと決まり、秒数は仮に決めた）。qata-server の 15 秒より短く、撮る処理（ふだんは 1 秒かからない）が遅いだけのときには掛からない長さにした
* SHOT-WAIT-02：上限を過ぎた撮る処理が残っているかは、プロセスの中で数を数えて見分ける。残っている間の `detail` は「前に撮り始めた処理が、10 秒を過ぎてもまだ終わっていない」にした（ERR-CAUSE-15）。上限を過ぎたときの `detail`（ERR-CAUSE-14）と分けて、呼ぶ側が「さっきのが詰まったまま」と分かるようにした
* 同時に何本も呼ばれたときは、それぞれを別のスレッドで同時に撮る。数の上限は 0003 の「やらないこと」で、qata-agent を何台もつなぐときに決める

## 未決

なし
