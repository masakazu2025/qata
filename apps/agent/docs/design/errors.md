# エラー

HTTP の口のエラーを、Problem Details に `code` を足した形（`application/problem+json`）で返す。エラーの一覧は、この表を正とする。

関わる要件：0001（requirements/0001-screenshot/qata-agent.md）、0002（requirements/0002-mcp-screenshot/qata-agent.md）、0003（requirements/0003-fixes-from-design/qata-agent.md）、0004（requirements/0004-key-press/qata-agent.md）、0005（requirements/0005-tap/qata-agent.md）
関わる契約：contracts/schemas/problem.schema.json、contracts/README.md（アプリ共通の code）、contracts/qata-agent/openapi.yaml

> 0001・0002 で作ったものを、あとから図や表に起こした。`code` と HTTP のステータスを決めた理由は [ADR 0002](../adr/0002-error-codes.md)。起動で止まる原因は [startup.md](startup.md) にある。
>
> 例外を `code` に変えるのは `problem.py` の一か所だけ（[ADR 0009](../adr/0009-error-handling.md)）。中身は `code` を持つ例外（`AgentError` の子）を投げる。

## 失敗の原因（原因ごとの表）

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| ERR-CAUSE-01 | 相手がループバックのアドレスでない | 受けたとき（パスを見る前） | `403` `client_not_allowed` | `detail`：「同じ端末（127.0.0.1）からだけ受ける」 |
| ERR-CAUSE-02 | 相手のアドレスが分からない、または IP のアドレスでない | 同上 | 同上 | 同上 |
| ERR-CAUSE-03 | ないパスを呼んだ（末尾に `/` を足した `/screenshot/`・`/key-press/` も） | パスを振り分けるとき | `404` `not_found` | なし（`detail` を付けない） |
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
| ERR-CAUSE-16 | `POST /key-press` の本文が JSON として読めない（空・UTF-8 で読めない（UTF-16・UTF-32 も）・文法の誤り・入れ子が深すぎる） | 本文を確かめるとき（KEY-BODY-01） | `400` `invalid_request`。押さない | `detail`：「要求の本文が JSON として読めない」 |
| ERR-CAUSE-17 | 本文が JSON のオブジェクトでない | 同上（KEY-BODY-02） | 同上 | `detail`：「要求の本文が JSON のオブジェクトでない」 |
| ERR-CAUSE-18 | 本文に `key` のほかの欄がある | 同上（KEY-BODY-03） | 同上 | `detail`：「要求の本文に、受け付けない欄がある（受け付けるのは key だけ）」。欄の名前は載せない |
| ERR-CAUSE-19 | 本文に `key` がない | 同上（KEY-BODY-04） | 同上 | `detail`：「要求の本文に key がない」 |
| ERR-CAUSE-20 | `key` が文字列でない | 同上（KEY-BODY-05） | 同上 | `detail`：「key が文字列でない」 |
| ERR-CAUSE-21 | `key` が、受け付けるキーの名前の一覧にない | 同上（KEY-BODY-06） | 同上 | `detail`：「key が、受け付けるキーの名前の一覧（contracts/schemas/key-name.schema.json）にない」。受けた値は載せない |
| ERR-CAUSE-22 | キーを押す前に、画面がロックされている（ロック画面・サインイン画面・UAC の確認の画面） | 押す前（KEY-COMB-01） | `503` `input_failed`。押さない | `detail`：「キーを押せなかった: 画面がロックされている（…）」 |
| ERR-CAUSE-23 | キーを押す前に、このセッションが画面に出ていない | 同上 | 同上 | `detail`：「キーを押せなかった: このセッションが画面に出ていない（…）」 |
| ERR-CAUSE-24 | キーを押す前に、ログオフしている | 同上 | 同上 | `detail`：「キーを押せなかった: ログオフしている（…）」 |
| ERR-CAUSE-25 | Windows が入力を受け付けなかった（`SendInput` が、送った 2 件より少ない数を返した） | 押すとき（KEY-COMB-04〜06） | `503` `input_failed` | `detail`：「キーを押せなかった: Windows が入力を受け付けなかった（送った 2 件のうち <数> 件。エラー <番号>）」 |
| ERR-CAUSE-26 | 押す処理が、待つ時間の上限（5 秒）までに終わらない | 押すとき（KEY-WAIT-01） | `503` `input_failed` | `detail`：「キーを押せなかった: 押す処理が 5 秒のうちに終わらなかった（あとで押されることがある）」 |
| ERR-CAUSE-27 | 上限を過ぎても終わっていない押す処理が、まだ残っている | 押し始める前（KEY-WAIT-02） | `503` `input_failed`。押さずに、すぐ返す | `detail`：「キーを押せなかった: 前に押し始めた処理が、5 秒を過ぎてもまだ終わっていない」 |
| ERR-CAUSE-28 | Windows でない | 押すとき（KEY-COMB-07） | `503` `input_failed` | `detail`：「キーを押せなかった: Windows でないので、キーを送れない」 |
| ERR-CAUSE-29 | キーを送る呼び出し（`SendInput`）が例外を投げた（ctypes の引数の誤り・`OSError` など） | 押すとき（KEY-COMB-08） | `503` `input_failed` | `detail`：「キーを押せなかった: キーを送る呼び出しが失敗した（<例外の型>: <例外の文>）」。渡すのは決まったスキャンコードだけなので、秘密は入らない |
| ERR-CAUSE-30 | `POST /tap` の本文が JSON として読めない | 本文を確かめるとき（TAP-BODY-01） | `400` `invalid_request`。タップしない | `detail`：「要求の本文が JSON として読めない」 |
| ERR-CAUSE-31 | `POST /tap` の本文が JSON のオブジェクトでない | 同上（TAP-BODY-02） | 同上 | `detail`：「要求の本文が JSON のオブジェクトでない」 |
| ERR-CAUSE-32 | `POST /tap` の本文に `x`・`y` のほかの欄がある | 同上（TAP-BODY-03） | 同上 | `detail`：「要求の本文に、受け付けない欄がある（受け付けるのは x と y だけ）」。欄の名前は載せない |
| ERR-CAUSE-33 | `POST /tap` の本文に `x` か `y` がない | 同上（TAP-BODY-04・05） | 同上 | `detail`：「要求の本文に x がない」か「要求の本文に y がない」 |
| ERR-CAUSE-34 | `x` か `y` が整数でない | 同上（TAP-BODY-06・08） | 同上 | `detail`：「x が整数でない」か「y が整数でない」。受けた値は載せない |
| ERR-CAUSE-35 | `x` か `y` が負の数 | 同上（TAP-BODY-07・09） | 同上 | `detail`：「x が負の数」か「y が負の数」 |
| ERR-CAUSE-36 | タップする前に、画面がロックされている（ロック画面・サインイン画面・UAC の確認の画面） | タップする前（TAP-COMB-01） | `503` `input_failed`。タップしない | `detail`：「タップできなかった: 画面がロックされている（…）」 |
| ERR-CAUSE-37 | タップする前に、このセッションが画面に出ていない | 同上 | 同上 | `detail`：「タップできなかった: このセッションが画面に出ていない（…）」 |
| ERR-CAUSE-38 | タップする前に、ログオフしている | 同上 | 同上 | `detail`：「タップできなかった: ログオフしている（…）」 |
| ERR-CAUSE-39 | 位置が、呼ばれたときの画面の幅か高さの外 | 範囲を確かめるとき（TAP-POS-02・03） | `400` `position_out_of_screen`。タップしない | `detail`：「位置が画面の外: 受け付ける範囲は 0 ≤ x < <幅>、0 ≤ y < <高さ>（画像の幅と高さ）」 |
| ERR-CAUSE-40 | 位置が、幅と高さの内側だが、どのモニターにも入らない（モニターの間の隙間） | 同上（TAP-POS-04） | 同上 | `detail`：「位置が画面の外: その位置にモニターがない。受け付ける範囲は …」 |
| ERR-CAUSE-41 | Windows がタッチの入力（触れる・離す）を受け付けなかった（`InjectTouchInput` が FALSE） | 送るとき（TAP-COMB-06〜08） | `503` `input_failed` | `detail`：「タップできなかった: Windows がタッチの入力を受け付けなかった（触れる入力。エラー <番号>）」（離す入力のときは「離す入力」） |
| ERR-CAUSE-42 | タッチの入力を使えない（`InitializeTouchInjection` が FALSE） | 送る前（TAP-COMB-05） | `503` `input_failed` | `detail`：「タップできなかった: Windows がタッチの入力を受け付けなかった（タッチの入力を使えない。エラー <番号>）」 |
| ERR-CAUSE-43 | タップする処理が、待つ時間の上限（5 秒）までに終わらない | タップするとき（TAP-WAIT-01） | `503` `input_failed` | `detail`：「タップできなかった: タップする処理が 5 秒のうちに終わらなかった（あとでタップされることがある）」 |
| ERR-CAUSE-44 | 上限を過ぎても終わっていないタップする処理が、まだ残っている | タップし始める前（TAP-WAIT-02） | `503` `input_failed`。タップせずに、すぐ返す | `detail`：「タップできなかった: 前にタップし始めた処理が、5 秒を過ぎてもまだ終わっていない」 |
| ERR-CAUSE-45 | Windows でない | タップするとき（TAP-COMB-09） | `503` `input_failed` | `detail`：「タップできなかった: Windows でないので、タッチの入力を送れない」 |
| ERR-CAUSE-46 | タッチの入力を送る呼び出しが例外を投げた | 送るとき（TAP-COMB-10・11） | `503` `input_failed` | `detail`：「タップできなかった: タッチの入力を送る呼び出しが失敗した（<例外の型>: <例外の文>）」。渡すのは決まった値と座標だけなので、秘密は入らない |
| ERR-CAUSE-47 | 画面の形（仮想画面・モニターの四角）を読めなかった | 範囲を確かめる前（TAP-POS-07） | `503` `input_failed`。タップしない | `detail`：「タップできなかった: 画面の大きさを読めなかった（…）」 |

ERR-CAUSE-02・11・13・15 は、要件にも契約にもなく、作り方（FastAPI で受ける、Pillow で撮って PNG にする、止められない撮る処理を残したまま待つのをやめる）を選んだことで生まれた原因。ERR-CAUSE-14 は 0003 で要件と契約に入った。ERR-CAUSE-16〜24 は 0004 の要件にある。ERR-CAUSE-25〜29 の見分け方は、要件で作業者に任された（ERR-CAUSE-26〜29 は、`TimedRunner` で回すこと・Windows の API で送ることを選んだことで生まれた原因）。ERR-CAUSE-30〜41 は 0005 の要件にある。ERR-CAUSE-42〜47 は、Windows の API（タッチの入力の初期化・画面の形の読み取り）と `TimedRunner` を選んだことで生まれた原因。画面の状態を調べられないときはエラーにせず、撮ってみる（[screen-state.md](screen-state.md) の STATE-READ）。

## エラーの形（決まりの表）

どのエラーにも当てはまる決まり。

| 番号 | 決まり |
| --- | --- |
| ERR-FORM-01 | `content-type` は `application/problem+json` |
| ERR-FORM-02 | 中身は契約の `contracts/schemas/problem.schema.json` に合う。`type` は `about:blank` |
| ERR-FORM-03 | `status` は HTTP のステータスと同じ。`code` ごとに `status` と `title` が一つに決まる。`code` が違っても `status` が同じことがある（`screenshot_failed` と `input_failed` はどちらも `503`。どちらかは、呼んだパスと `code` で見分ける。0004 で決まった。`invalid_request` と `position_out_of_screen` はどちらも `400`） |
| ERR-FORM-04 | `detail` を付けるのは `client_not_allowed`・`invalid_request`・`position_out_of_screen`・`screenshot_failed`・`input_failed` だけ |

| `code` | HTTP | `title` |
| --- | --- | --- |
| `invalid_request` | 400 | `Invalid request` |
| `position_out_of_screen` | 400 | `Position out of screen` |
| `client_not_allowed` | 403 | `Client not allowed` |
| `not_found` | 404 | `Not found` |
| `method_not_allowed` | 405 | `Method not allowed` |
| `internal_error` | 500 | `Internal error` |
| `screenshot_failed` | 503 | `Screenshot failed` |
| `input_failed` | 503 | `Input failed` |

`not_found`・`method_not_allowed`・`internal_error` は、契約のアプリ共通の `code`。

## 秘密を出さない（決まりの表）

契約のアプリ共通の決まり（エラーの文とログに秘密を出さない）を、qata-agent で当てはめたもの。qata-agent は秘密を設定に持たないので、出しうるのは呼ぶ側が送ってきたものだけ。

| 番号 | 出しうる場所 | 決まり |
| --- | --- | --- |
| ERR-SECRET-01 | uvicorn のアクセスのログ（`"GET /screenshot?... HTTP/1.1" 200` の行） | パスの `?` から後ろを外して出す。呼ぶ側が qata-agent の場所に問い合わせの文字列（合言葉など）を入れていても、ログに残さない |
| ERR-SECRET-02 | エラーの `detail` と、そのログ（`AgentError` を返すとき警告で出す）、上限を過ぎた撮る処理・押す処理・タップする処理が例外で終わったときの警告のログ（SHOT-WAIT-08・KEY-WAIT-03・TAP-WAIT-03） | 受けた要求の中身（パス・問い合わせの文字列・見出し・本文）を入れない。入れるのは、決まった文と、撮る処理・キーやタッチの入力を送る呼び出し・画面の形を読む呼び出しの例外の文と、一覧にあると確かめたあとのキーの名前と、受け付けたあとの位置（整数の組）と画面の幅と高さだけ。本文の誤り（ERR-CAUSE-16〜21・30〜35）では、受けた欄の名前も値も載せない |
| ERR-SECRET-03 | `internal_error` の応答 | `detail` を付けない（ERR-FORM-04）。例外の文とスタックトレースは、uvicorn のエラーのログにだけ出る |

## 要件の段への提案

* ERR-CAUSE-13：フレームワークが `404`・`405` のほかの HTTP のエラー（`400` など）を出すと、`500` `internal_error` になる。0003 で、口に引数が増えるときに決めることになった
* ERR-CAUSE-15：上限を過ぎた撮る処理が残っている間の呼び出しは、上限を過ぎたとき（ERR-CAUSE-14）と同じ `screenshot_failed` にし、`detail` の文で分けた。`code` を分けると契約が変わるため
* ERR-SECRET-01：0003 では秘密を伏せるのは qata-server の受け持ちだが、qata-server が qata-agent の場所に入れた問い合わせの文字列は、そのまま qata-agent に届き、uvicorn のアクセスのログに出ていた。アプリ共通の決まりに合わせて、qata-agent でも `?` から後ろを外した
* ERR-CAUSE-16〜21：`invalid_request` の `detail` の文は仮に決めた。どの欄がどう誤っているかだけを書き、受けた値と欄の名前は載せない
* ERR-CAUSE-39・40：`position_out_of_screen` の `title` は `Position out of screen` にした（契約は `code` だけを決めている）
* ERR-CAUSE-25：受け付けた数と、Windows のエラーの番号（`GetLastError`）を `detail` に添えた。どちらも秘密にならない

## 未決

なし
