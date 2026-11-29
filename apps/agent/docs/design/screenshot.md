# スクリーンショットを撮る口

`GET /screenshot` が呼ばれたら、撮れる状態かを確かめてから全モニターを一枚に撮り、PNG で返す。撮れないときは `screenshot_failed` を返す。

関わる要件：0001（requirements/0001-screenshot/qata-agent.md）、0002（requirements/0002-mcp-screenshot/qata-agent.md）
関わる契約：contracts/qata-agent/openapi.yaml、contracts/schemas/problem.schema.json

> 0001・0002 で作ったものを、あとから図や表に起こした。画面の状態の見分け方は [screen-state.md](screen-state.md)、エラーの一覧は [errors.md](errors.md) にある。

## やり取り（シーケンス図）

番号：`SHOT-SEQ-01`（撮れる）、`SHOT-SEQ-02`（撮る前から撮れない状態）、`SHOT-SEQ-03`（撮る処理が失敗する）、`SHOT-SEQ-04`（撮る間に撮れない状態になる）

```mermaid
sequenceDiagram
    participant C as 呼ぶ側（同じ端末）
    participant A as 口（app.py）
    participant S as 撮る処理（screenshot.py）
    participant W as 画面の状態（session.py）
    participant P as Pillow

    C->>A: GET /screenshot
    A->>A: 相手がループバックか（違えば 403。SHOT-ROUTE-05）
    A->>S: capture_png()
    S->>W: screen_state()（撮る前）
    alt SHOT-SEQ-02 撮る前から撮れない状態
        W-->>S: LOCKED / DISCONNECTED / LOGGED_OFF
        S-->>A: ScreenshotError（状態ごとの理由）
        A-->>C: 503 problem（screenshot_failed）
    else 撮れる状態
        W-->>S: AVAILABLE
        S->>P: ImageGrab.grab(all_screens=True)
        alt SHOT-SEQ-03 撮る処理が失敗する
            P--xS: 例外
            S->>W: screen_state()（調べ直す）
            W-->>S: 状態
            S-->>A: ScreenshotError（撮れない状態ならその理由、撮れる状態なら例外の文）
            A-->>C: 503 problem（screenshot_failed）
        else 撮れた
            P-->>S: 画像
            S->>W: screen_state()（撮ったあと）
            alt SHOT-SEQ-01 撮れる
                W-->>S: AVAILABLE
                S->>S: PNG にする
                S-->>A: PNG のバイト列
                A-->>C: 200 image/png
            else SHOT-SEQ-04 撮る間に撮れない状態になる
                W-->>S: LOCKED など
                S-->>A: ScreenshotError（状態ごとの理由）
                A-->>C: 503 problem（screenshot_failed）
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
| SHOT-ROUTE-04 | ループバック | 上のどれでもない | どれでも | `404` `not_found`（ERR-CAUSE-03） |
| SHOT-ROUTE-05 | ループバックでない、または分からない | どれでも | どれでも | `403` `client_not_allowed`。撮らない（ERR-CAUSE-01・02） |
| SHOT-ROUTE-06 | ループバック | `/screenshot/`（末尾に `/`） | `GET` | `307` で `/screenshot` へ送り直す（FastAPI の既定の振る舞い） |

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

## 撮るものの値（値の範囲の表）

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| SHOT-RANGE-01 | 画像の大きさ | 全モニターを合わせた範囲（仮想画面）の、実際の画素の大きさ。モニターの枚数・解像度・拡大率が違っても、拡大率で縮めずに撮る。上限は置かない | モニター1枚のとき、その1枚の大きさ | なし（いつも仮想画面の大きさ） |
| SHOT-RANGE-02 | 撮るのを待つ時間 | 上限を置かない。撮る処理が返るまで待つ | なし | 未決。今は、撮る処理が返らないと応答も返らない。撮る処理はスレッドで回すので、返らない呼び出しはスレッドを持ったままになる。呼ぶ側が諦めて呼び直すたびに持ったままのスレッドが増え、anyio の既定の上限（40 本）に届くと、撮る処理が元に戻っても、そのあとの `GET /screenshot` は空きを待ち続けて返らなくなる |

## 要件の段への提案

* SHOT-ROUTE-06：`/screenshot/` は、FastAPI の既定で `307` になり、`/screenshot` へ送り直す。要件にも契約にもない振る舞い。今は既定のままにした。`404` にそろえるかを決めてほしい
* SHOT-ROUTE-02・03：`HEAD` は、FastAPI が出す口（`/docs` など）では `200` になるが、`/screenshot` では `405` になる。要件にない。`HEAD /screenshot` で撮らずに済むよう、今のままにした
* SHOT-ROUTE-01：問い合わせの文字列（`?x=1` など）は見ずに撮る。要件にない。今はそのままにした
* SHOT-RANGE-02：撮る処理に待つ時間の上限がない。Pillow の撮る処理が返らないと、呼ぶ側は自分の上限まで待つ（qata-server は 15 秒で `agent_timeout` にする）。qata-agent の側にも上限を置くかを決めてほしい。返らない呼び出しはスレッドを持ったままになるので、qata-server が 15 秒で諦めて呼び直すことが続くと、anyio の既定の上限（40 本）に届き、そのあとは撮る処理が元に戻っても `GET /screenshot` が返らなくなる。上限を置くなら、撮る処理を止められない（Pillow の撮る処理は途中で止める口がない）ことも合わせて考える必要がある
* 同時に何本も呼ばれたときは、それぞれを別のスレッドで同時に撮る。qata-agent では数の上限を置いておらず、anyio の既定の上限（40 本）を超えた分は空きを待つ。要件にない。今の使い方（qata-server から一本ずつ）では困らないので、そのままにした

## 未決

* SHOT-RANGE-02 の「範囲の外のとき」：撮る処理が返らないときに、qata-agent が上限を置いて `screenshot_failed` などで返すか
