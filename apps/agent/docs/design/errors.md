# エラー

HTTP の口のエラーを、Problem Details に `code` を足した形（`application/problem+json`）で返す。エラーの一覧は、この表を正とする。

関わる要件：0001（requirements/0001-screenshot/qata-agent.md）、0002（requirements/0002-mcp-screenshot/qata-agent.md）、0003（requirements/0003-fixes-from-design/qata-agent.md）
関わる契約：contracts/schemas/problem.schema.json、contracts/README.md（アプリ共通の code）、contracts/qata-agent/openapi.yaml

> 0001・0002 で作ったものを、あとから図や表に起こした。`code` と HTTP のステータスを決めた理由は [ADR 0002](../adr/0002-error-codes.md)。起動で止まる原因は [startup.md](startup.md) にある。
>
> 例外を `code` に変えるのは `problem.py` の一か所だけ（[ADR 0009](../adr/0009-error-handling.md)）。中身は `code` を持つ例外（`AgentError` の子）を投げる。

## 失敗の原因（原因ごとの表）

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| ERR-CAUSE-01 | 相手がループバックのアドレスでない | 受けたとき（パスを見る前） | `403` `client_not_allowed` | `detail`：「同じ端末（127.0.0.1）からだけ受ける」 |
| ERR-CAUSE-02 | 相手のアドレスが分からない、または IP のアドレスでない | 同上 | 同上 | 同上 |
| ERR-CAUSE-03 | ないパスを呼んだ（末尾に `/` を足した `/screenshot/` も） | パスを振り分けるとき | `404` `not_found` | なし（`detail` を付けない） |
| ERR-CAUSE-04 | あるパスを、受け付けないメソッドで呼んだ | 同上 | `405` `method_not_allowed`。`Allow` の見出しを付ける | 受け付けるメソッド（`Allow`）。`detail` は付けない |
| ERR-CAUSE-05 | 画面がロックされている（ロック画面・サインイン画面・UAC の確認の画面） | 撮る前（SHOT-COMB-01） | `503` `screenshot_failed` | `detail`：「画面を撮れなかった: 画面がロックされている（…）」 |
| ERR-CAUSE-06 | このセッションが画面に出ていない（ユーザーの切り替え・リモートデスクトップの切断） | 撮る前（SHOT-COMB-01） | `503` `screenshot_failed` | `detail`：「画面を撮れなかった: このセッションが画面に出ていない（…）」 |
| ERR-CAUSE-07 | ログオフしている（サインインしているユーザーがいない） | 撮る前（SHOT-COMB-01） | `503` `screenshot_failed` | `detail`：「画面を撮れなかった: ログオフしている（…）」 |
| ERR-CAUSE-08 | 撮る間に、ロックなどで撮れない状態になった | 撮ったあと（SHOT-COMB-03） | `503` `screenshot_failed` | `detail`：ERR-CAUSE-05〜07 のうち、撮ったあとの状態の文 |
| ERR-CAUSE-09 | 撮る処理が例外を投げた（デスクトップのないセッションなど） | 撮るとき（SHOT-COMB-04） | `503` `screenshot_failed` | `detail`：「画面を撮れなかった: <例外の文>」 |
| ERR-CAUSE-10 | 撮る処理が例外を投げ、調べ直すと撮れない状態だった | 撮るとき（SHOT-COMB-05） | `503` `screenshot_failed` | `detail`：ERR-CAUSE-05〜07 のうち、調べ直したときの状態の文 |
| ERR-CAUSE-11 | 撮れた画像を PNG にできなかった | PNG にするとき（SHOT-COMB-07） | `500` `internal_error` | なし（中の様子を漏らさない） |
| ERR-CAUSE-12 | ほかの、予期しない例外（`code` を決めていない `AgentError` も） | どこでも | `500` `internal_error` | なし（中の様子を漏らさない。`AgentError` の文も `detail` に付けない）。スタックトレースは uvicorn がログに出す |
| ERR-CAUSE-13 | フレームワークが `404`・`405` のほかの HTTP のエラーを出した（今の口では起きない） | パスを振り分けるとき・口の中 | `500` `internal_error`。フレームワークが付けた見出しはそのまま返す | なし |
| ERR-CAUSE-14 | 撮る処理が、待つ時間の上限（10 秒）までに終わらない | 撮るとき（SHOT-WAIT-05・06） | `503` `screenshot_failed` | `detail`：「画面を撮れなかった: 撮る処理が 10 秒のうちに終わらなかった」 |
| ERR-CAUSE-15 | 上限を過ぎても終わっていない撮る処理が、まだ残っている | 撮り始める前（SHOT-WAIT-02） | `503` `screenshot_failed`。撮らずに、すぐ返す | `detail`：「画面を撮れなかった: 前に撮り始めた処理が、10 秒を過ぎてもまだ終わっていない」。残っていた処理が終われば、次の呼び出しで撮れる |

ERR-CAUSE-02・11・13・15 は、要件にも契約にもなく、作り方（FastAPI で受ける、Pillow で撮って PNG にする、止められない撮る処理を残したまま待つのをやめる）を選んだことで生まれた原因。ERR-CAUSE-14 は 0003 で要件と契約に入った。画面の状態を調べられないときはエラーにせず、撮ってみる（[screen-state.md](screen-state.md) の STATE-READ）。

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

## 秘密を出さない（決まりの表）

契約のアプリ共通の決まり（エラーの文とログに秘密を出さない）を、qata-agent で当てはめたもの。qata-agent は秘密を設定に持たないので、出しうるのは呼ぶ側が送ってきたものだけ。

| 番号 | 出しうる場所 | 決まり |
| --- | --- | --- |
| ERR-SECRET-01 | uvicorn のアクセスのログ（`"GET /screenshot?... HTTP/1.1" 200` の行） | パスの `?` から後ろを外して出す。呼ぶ側が qata-agent の場所に問い合わせの文字列（合言葉など）を入れていても、ログに残さない |
| ERR-SECRET-02 | エラーの `detail` と、そのログ（`screenshot_failed` のとき警告で出す）、上限を過ぎた撮る処理が例外で終わったときの警告のログ（SHOT-WAIT-08） | 受けた要求の中身（パス・問い合わせの文字列・見出し）を入れない。入れるのは、決まった文と、撮る処理の例外の文だけ |
| ERR-SECRET-03 | `internal_error` の応答 | `detail` を付けない（ERR-FORM-04）。例外の文とスタックトレースは、uvicorn のエラーのログにだけ出る |

## 要件の段への提案

* ERR-CAUSE-13：フレームワークが `404`・`405` のほかの HTTP のエラー（`400` など）を出すと、`500` `internal_error` になる。0003 で、口に引数が増えるときに決めることになった
* ERR-CAUSE-15：上限を過ぎた撮る処理が残っている間の呼び出しは、上限を過ぎたとき（ERR-CAUSE-14）と同じ `screenshot_failed` にし、`detail` の文で分けた。`code` を分けると契約が変わるため
* ERR-SECRET-01：0003 では秘密を伏せるのは qata-server の受け持ちだが、qata-server が qata-agent の場所に入れた問い合わせの文字列は、そのまま qata-agent に届き、uvicorn のアクセスのログに出ていた。アプリ共通の決まりに合わせて、qata-agent でも `?` から後ろを外した

## 未決

なし
