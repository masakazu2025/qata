# ログ

qata-server が出すログの形と、どの出来事をどのレベルで出すか。夜に止まった原因を、朝にログだけで追えるようにする（`.claude/skills/worker-flow/coding-rules.md` の「ログ」）。

関わる要件：0008（requirements/0008-call-procedure/qata-server.md。呼び出しの出入り・保存の確かめで断ったこと）、0006（requirements/0006-procedures/qata-server.md。手順の名前と、何番目のどの操作か）、0004（requirements/0004-key-press/qata-server.md。ツールが呼ばれたこと・返した code・押したキーの名前）、0005（requirements/0005-tap/qata-server.md。タップした座標）、0007（requirements/0007-wait-and-busy/qata-server.md。断ったこと・待ったこと・取り消しで止めたこと）。形はコーディングの決まりに合わせる仕事（`notes/2026-11-30-coding-rules.md`）
関わる契約：contracts/README.md（アプリ共通の決まり：秘密を出さない）

コード：`src/qata_server/log.py`（形と文脈）、`src/qata_server/mcp/server.py`（ツールの口の出入り）、`src/qata_server/__main__.py`（起動のときに `log.setup()`）
テスト：`tests/test_log.py`、`tests/mcp/test_screenshot.py`・`tests/mcp/test_operations.py`（ツールの口のログ）、`tests/agent/test_key_press.py`・`tests/agent/test_tap.py`（qata-agent に頼む操作）

## ログの形

| 番号 | どんなとき | 出すもの |
| --- | --- | --- |
| LOG-FORM-01 | どれでも | 一件を一行で：`<時刻> <レベル> qata-server <ロガーの名前> <文>`。ロガーの名前は `qata_server.<モジュール>` |
| LOG-FORM-02 | 文脈がある（口で `log.add_context()` に入れた） | 文のあとに、空白で区切って `key=value` を並べる。順は `operation`・`procedure`・`step`・`run`・`code` に決め、入れていない名前は出さない |
| LOG-FORM-03 | 文脈がない | 文で終わる（後ろに空白も付けない） |
| LOG-FORM-04 | 文や例外のスタックに改行がある | 改行を `\n`（`\r` は `\r`）の二文字にして、一行にする |
| LOG-FORM-05 | `log.add_context()` の with を抜けた | 文脈を入る前に戻す。入れ子にしたときは、内側の値が勝ち、抜けると外側の値に戻る |
| LOG-FORM-06 | `log.add_context()` に、上の五つにない名前を渡した | `ValueError`（作る側の誤り。ログは出さない） |
| LOG-FORM-07 | `log.setup()` を何度も呼んだ（テストで `main` を何度も呼ぶなど） | 出す口は一つだけにし、同じ行を二度出さない |
| LOG-FORM-08 | qata-server の外のロガー（uvicorn の `uvicorn`・`uvicorn.error`・`uvicorn.access`、MCP の SDK の `mcp.*`）が出す | 同じ一行の形（LOG-FORM-01〜04）で出す。uvicorn は `info` から（起動・待ち受け・アクセス・ツールの外で起きた例外）、MCP の SDK は呼び出しごとの決まった文が `info` なので `warning` から。uvicorn には `log_config=None` を渡し、uvicorn の既定の形に付け直させない |

## 出来事とレベル

レベルの決め方：`error` は人が見ること、`warning` は倒して続けたこと、`info` は口の出入り、`debug` はそれ以外。既定は `info` 以上を出す。

| 番号 | 出来事 | どこで | レベル | 文 | 文脈 |
| --- | --- | --- | --- | --- | --- |
| LOG-EVENT-01 | ツールが呼ばれた（名前が、登録の表にあるツールの名前） | MCP のインターフェース（`call_tool`） | info | ツールが呼ばれた | `operation=<ツールの名前>` |
| LOG-EVENT-02 | ツールが結果を返した（撮れた画像、押したキー、タップした位置） | MCP のインターフェース | info | ツールが結果を返した | `operation` |
| LOG-EVENT-03 | ツールがエラーの結果を返した（`QataError`。引数の誤りも、qata-agent の失敗も） | MCP のインターフェース | info | ツールがエラーを返した | `operation`、`code=<code>` |
| LOG-EVENT-04 | ツールの中で予期しない例外が起きた（`internal_error` を返す） | MCP のインターフェース | error | ツールで予期しないエラー。例外のスタックを、ここで一回だけ付ける | `operation`、`code=internal_error` |
| LOG-EVENT-05 | ないツールの名前で呼ばれた（SHOT-CAUSE-02） | MCP のインターフェース | 出さない | なし（名前は呼ぶ側の値で、長さも中身も決まっていないため） | なし |
| LOG-EVENT-06 | qata-agent とのやり取りが失敗した（つながらない、PNG でない、など。AGT-CAUSE・AGT-COMB・AGT-PRESS） | `agent/` | debug | 何が起きたかと、例外の種類と文（`repr`）。場所の URL は出さない（[agent-client.md](agent-client.md)） | 口で入れた文脈（`operation`） |
| LOG-EVENT-07 | qata-agent にキーを押させる（引数を確かめたあと） | `agent/` | debug | qata-agent にキーを押させる：〈キーの名前〉。名前は一覧の中のものだけなので、そのまま出す（一覧にない値は KEY-ARGS-04 で断り、ログにも出さない） | 口で入れた文脈（`operation`） |
| LOG-EVENT-08 | qata-agent に画面の位置をタップさせる（引数を確かめたあと） | `agent/` | debug | qata-agent にタップさせる：(〈x〉, 〈y〉)。確かめたあとの 0 以上の整数の組だけなので、そのまま出す（整数でない値は [tap-screen.md](tap-screen.md) の TAP-ARGS-03 で断り、ログにも出さない） | 口で入れた文脈（`operation`） |
| LOG-EVENT-09 | 手順を保存した（`create_procedure`） | `procedures/service.py` | info | 手順を保存した | `operation`、`procedure=<名前>` |
| LOG-EVENT-10 | 手順を直した（`update_procedure`） | `procedures/service.py` | info | 手順を直した | `operation`、`procedure` |
| LOG-EVENT-11 | 手順を消した（`delete_procedure`） | `procedures/service.py` | info | 手順を消した | `operation`、`procedure` |
| LOG-EVENT-19 | 再生中なので、ツールを断った（`procedure_running`。引数の確かめのあと） | `procedures/playback.py` | info | 再生中なので断った | `operation=<断ったツールの名前>`、`procedure=<再生中の手順の名前>`、`code=procedure_running`。名前は、名前の決まりに合うものだけ（PLAY-FORM-03）。続けて、口が LOG-EVENT-03 も出す |
| LOG-EVENT-23 | `values` が合わないので `run_procedure` を断った | `procedures/service.py` | info | 値が合わないので再生を断った（足りない：…、種類が違う：…、余る：…。パラメータの名前だけ） | `operation=run_procedure`、`procedure`、`code=procedure_values_mismatch` |
| LOG-EVENT-20 | 手順の中の `wait` で待つ（待ち始めるとき） | `procedures/run.py` | info | 待つ（〈ミリ秒〉 ミリ秒）。値を置き換えた操作では、〈ミリ秒〉は「（渡した値）」（[procedure-values.md](procedure-values.md) の VAL-HIDE） | LOG-EVENT-13 と同じ（`operation=wait`、`procedure`、`step`） |
| LOG-EVENT-21 | 呼ぶ側が切れた・取り消したので、再生を止めた | `procedures/run.py` | info | 取り消しにより再生を止めた（〈最後に終わった操作までの道筋〉の後。一つも終わらないうちは「0 番目の操作の後」。CALL-PATH-04） | `operation=run_procedure`、`procedure`。結果は返さない（届かないため）ので、LOG-EVENT-02・03 は出ない |
| LOG-EVENT-22 | 呼ばれる手順に入った・出た、保存の確かめで断った | `procedures/run.py`・`procedures/service.py` | info | [procedure-call.md](procedure-call.md) の CALL-LOG-01・02 | 同じ |
| LOG-EVENT-18 | 手順の名前を直した（`rename_procedure`） | `procedures/service.py` | info | 手順の名前を直した | `operation`、`procedure=<新しい名前>` |
| LOG-EVENT-12 | 手順の再生を始める（読んで、確かめ直したあと） | `procedures/run.py` | info | 手順の再生を始める（操作 〈個数〉 個） | `operation=run_procedure`、`procedure` |
| LOG-EVENT-13 | 手順の中の操作を実行する | `procedures/run.py` | info | 操作を実行する | `operation=<操作の名前>`、`procedure`、`step=<番号>` |
| LOG-EVENT-14 | 手順の中の操作が成功した | `procedures/run.py` | info | 操作を実行した | LOG-EVENT-13 と同じ |
| LOG-EVENT-15 | 手順の再生が途中で止まった（操作が `QataError` で失敗した） | `procedures/run.py` | error | 手順の再生が途中で止まった | LOG-EVENT-13 と同じに、`code=<元の code>`。始める前の確かめで止まるとき（RUN-CHECK-02）は、操作を実行していないのでログを出さず、ツールのエラー（LOG-EVENT-03）だけ |
| LOG-EVENT-16 | 手順の再生が最後まで終わった | `procedures/run.py` | info | 手順の再生が終わった | `operation=run_procedure`、`procedure` |
| LOG-EVENT-17 | 手順の中の操作で予期しない例外が起きた | `procedures/run.py` | error | 操作で予期しないエラー。例外のスタックを付ける（この一回だけ） | LOG-EVENT-15 と同じに、`code=internal_error` |

位置の表の出来事は [position-tables.md の「ログ」](position-tables.md#ログ)。

値を置き換えた手順の操作では、LOG-EVENT-07・08・17 に値も例外の文も出さない（VAL-HIDE-03〜05）。

REST の呼び出しの出来事は [rest-api.md の「ログ」](rest-api.md#ログ条件の組み合わせの表)と [rest-write.md の「ログ」](rest-write.md#ログ条件の組み合わせの表)（保存の出来事 LOG-EVENT-09〜11・18 は、REST から呼んでも同じ）、ブラウザからの呼び出しを断った出来事は [browser-guard.md](browser-guard.md) の GUARD-FORM-03、画面のファイルの出来事は [web-files.md](web-files.md) の WEB-STATE と「失敗の原因」。

秘密：ログに出す値は、ツールの名前・手順の名前（決まりに合うもの）・操作の番号と名前・`code`・qata-agent の応答の型や状態・httpx の例外の `repr`・一覧の中のキーの名前・確かめたあとの座標の整数だけ。qata-agent の場所は起動のときに `@`・`?`・`#` を断る（[startup.md](startup.md)）ので、出しても秘密は入らないが、ログには出さない。

## 要件の段への提案

なし

## 未決

* LOG-EVENT-06 を `debug` にしたので、既定のレベルでは qata-agent の失敗の詳しい様子（例外の `repr`）が出ない。出すのは LOG-EVENT-03 の `code` まで。レベルを起動の引数で変えられるようにするかは、夜に回す段（実行の段）で決める
