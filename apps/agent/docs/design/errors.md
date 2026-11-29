# エラー

HTTP の口のエラーを、Problem Details に `code` を足した形（`application/problem+json`）で返す。エラーの一覧は、この表を正とする。

関わる要件：0001（requirements/0001-screenshot/qata-agent.md）、0002（requirements/0002-mcp-screenshot/qata-agent.md）
関わる契約：contracts/schemas/problem.schema.json、contracts/README.md（アプリ共通の code）、contracts/qata-agent/openapi.yaml

> 0001・0002 で作ったものを、あとから図や表に起こした。`code` と HTTP のステータスを決めた理由は [ADR 0002](../adr/0002-error-codes.md)。起動で止まる原因は [startup.md](startup.md) にある。

## 失敗の原因（原因ごとの表）

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| ERR-CAUSE-01 | 相手がループバックのアドレスでない | 受けたとき（パスを見る前） | `403` `client_not_allowed` | `detail`：「同じ端末（127.0.0.1）からだけ受ける」 |
| ERR-CAUSE-02 | 相手のアドレスが分からない、または IP のアドレスでない | 同上 | 同上 | 同上 |
| ERR-CAUSE-03 | ないパスを呼んだ | パスを振り分けるとき | `404` `not_found` | なし（`detail` を付けない） |
| ERR-CAUSE-04 | あるパスを、受け付けないメソッドで呼んだ | 同上 | `405` `method_not_allowed`。`Allow` の見出しを付ける | 受け付けるメソッド（`Allow`）。`detail` は付けない |
| ERR-CAUSE-05 | 画面がロックされている（ロック画面・サインイン画面・UAC の確認の画面） | 撮る前（SHOT-COMB-01） | `503` `screenshot_failed` | `detail`：「画面を撮れなかった: 画面がロックされている（…）」 |
| ERR-CAUSE-06 | このセッションが画面に出ていない（ユーザーの切り替え・リモートデスクトップの切断） | 撮る前（SHOT-COMB-01） | `503` `screenshot_failed` | `detail`：「画面を撮れなかった: このセッションが画面に出ていない（…）」 |
| ERR-CAUSE-07 | ログオフしている（サインインしているユーザーがいない） | 撮る前（SHOT-COMB-01） | `503` `screenshot_failed` | `detail`：「画面を撮れなかった: ログオフしている（…）」 |
| ERR-CAUSE-08 | 撮る間に、ロックなどで撮れない状態になった | 撮ったあと（SHOT-COMB-03） | `503` `screenshot_failed` | `detail`：ERR-CAUSE-05〜07 のうち、撮ったあとの状態の文 |
| ERR-CAUSE-09 | 撮る処理が例外を投げた（デスクトップのないセッションなど） | 撮るとき（SHOT-COMB-04） | `503` `screenshot_failed` | `detail`：「画面を撮れなかった: <例外の文>」 |
| ERR-CAUSE-10 | 撮る処理が例外を投げ、調べ直すと撮れない状態だった | 撮るとき（SHOT-COMB-05） | `503` `screenshot_failed` | `detail`：ERR-CAUSE-05〜07 のうち、調べ直したときの状態の文 |
| ERR-CAUSE-11 | 撮れた画像を PNG にできなかった | PNG にするとき（SHOT-COMB-07） | `500` `internal_error` | なし（中の様子を漏らさない） |
| ERR-CAUSE-12 | ほかの、予期しない例外 | どこでも | `500` `internal_error` | なし（中の様子を漏らさない）。スタックトレースは uvicorn がログに出す |
| ERR-CAUSE-13 | フレームワークが `404`・`405` のほかの HTTP のエラーを出した（今の口では起きない） | パスを振り分けるとき・口の中 | `500` `internal_error`。フレームワークが付けた見出しはそのまま返す | なし |
| ERR-CAUSE-14 | 撮る処理が返らない | 撮るとき | 返らない（待つ時間の上限を置いていない。SHOT-RANGE-02）。返らない呼び出しはスレッドを持ったままになり、呼び直しが続いて anyio の既定の上限（40 本）に届くと、そのあとの呼び出しも返らなくなる | 未決 |

ERR-CAUSE-02・11・13・14 は、要件にも契約にもなく、作り方（FastAPI で受ける、Pillow で撮って PNG にする、待つ時間の上限を置かない）を選んだことで生まれた原因。画面の状態を調べられないときはエラーにせず、撮ってみる（[screen-state.md](screen-state.md) の STATE-READ）。

## エラーの形（決まりの表）

どのエラーにも当てはまる決まり。

| 番号 | 決まり |
| --- | --- |
| ERR-FORM-01 | `content-type` は `application/problem+json` |
| ERR-FORM-02 | 中身は契約の `contracts/schemas/problem.schema.json` に合う。`type` は `about:blank` |
| ERR-FORM-03 | `status` は HTTP のステータスと同じ。`code` ごとに `status` と `title` が一つに決まり、`code` が違えば `status` も違う |
| ERR-FORM-04 | `detail` を付けるのは `client_not_allowed` と `screenshot_failed` だけ |

| `code` | HTTP | `title` |
| --- | --- | --- |
| `client_not_allowed` | 403 | `Client not allowed` |
| `not_found` | 404 | `Not found` |
| `method_not_allowed` | 405 | `Method not allowed` |
| `internal_error` | 500 | `Internal error` |
| `screenshot_failed` | 503 | `Screenshot failed` |

`not_found`・`method_not_allowed`・`internal_error` は、契約のアプリ共通の `code`。

## 要件の段への提案

* ERR-CAUSE-13：フレームワークが `404`・`405` のほかの HTTP のエラー（`400` など）を出すと、`500` `internal_error` になる。今の口（引数を取らない `GET /screenshot` だけ）では起きない。口に引数が増えるときに、どの `code` にするかを決めてほしい
* ERR-CAUSE-14：撮る処理が返らないときの振る舞いは、[screenshot.md](screenshot.md) の SHOT-RANGE-02 と同じ問い。返らない呼び出しがスレッドを持ったままになり、呼び直しが続くと後の呼び出しも返らなくなることも、そちらに書いた

## 未決

* ERR-CAUSE-14 の「利用者が分かること」：撮る処理が返らないときに、上限を置いてエラーで返すか（SHOT-RANGE-02）
