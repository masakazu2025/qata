# ログ

qata-server が出すログの形と、どの出来事をどのレベルで出すか。夜に止まった原因を、朝にログだけで追えるようにする（`.claude/skills/worker-flow/coding-rules.md` の「ログ」）。

関わる要件：0004（requirements/0004-key-press/qata-server.md。ツールが呼ばれたこと・返した code・押したキーの名前）、0005（requirements/0005-tap/qata-server.md。タップした座標）。形はコーディングの決まりに合わせる仕事（`notes/2026-11-30-coding-rules.md`）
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

秘密：ログに出す値は、ツールの名前・`code`・qata-agent の応答の型や状態・httpx の例外の `repr`・一覧の中のキーの名前・確かめたあとの座標の整数だけ。qata-agent の場所は起動のときに `@`・`?`・`#` を断る（[startup.md](startup.md)）ので、出しても秘密は入らないが、ログには出さない。

## 要件の段への提案

なし

## 未決

* LOG-EVENT-06 を `debug` にしたので、既定のレベルでは qata-agent の失敗の詳しい様子（例外の `repr`）が出ない。出すのは LOG-EVENT-03 の `code` まで。レベルを起動の引数で変えられるようにするかは、夜に回す段（実行の段）で決める
