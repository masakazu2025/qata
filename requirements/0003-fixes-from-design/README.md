# 0003 設計の図や表で見つかった抜けを直す

## 目的

#29 で、qata-agent と qata-server の今ある機能を設計の図や表に起こした（#30・#32）。そのとき見つかった不具合と、決めていなかった振る舞いを直す。

進め方としては、作業者とレビュアーの箱で、振る舞いを変える仕事を初めて回す。

## やりたいこと

* エラーの文とログに、秘密（URL のユーザー名・パスワード、問い合わせの文字列など）が出ないようにする（[contracts/README.md](../../contracts/README.md) のアプリ共通の決まり）

* qata-server の HTTP の口（MCP の口の中を除く）も、ない道と受け付けないメソッドを、アプリ共通の code（`not_found`・`method_not_allowed`）で返す

* qata-agent の撮る処理が返らないときも、qata-agent が止まり続けず、決まった時間のうちにエラーを返す

* 決めずに出ていたもの（qata-server の説明の画面、`/screenshot/` の転送など）を、決めた形にそろえる

## やらないこと

* 同時に何本も呼ばれたときの数の上限（qata-server の `take_screenshot`）。qata-agent を何台もつなぐときに決める

* qata-agent の `GET /screenshot` の `HEAD`・問い合わせの文字列の扱い。今のまま（`HEAD` は `405`、問い合わせの文字列は見ない）

* qata-server の `GET /mcp` が SSE の流れを開いたままにすること。MCP の SDK の振る舞いのまま

* 404・405 のほかの、フレームワークが出す HTTP のエラーの `code`。口に引数が増えるときに決める

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-server | 秘密を伏せる、HTTP の口を共通の code にそろえる、説明の画面を消す、qata-agent の応答の圧縮を受けない、細かい直し | [qata-server.md](qata-server.md) |
| qata-agent | 撮る処理に待つ時間の上限を置く、`/screenshot/` を `404` にする、ポートが使われているときの文 | [qata-agent.md](qata-agent.md) |

二人の作業者には、同時に振ってよい。どちらも、相手の口の形を変えない。

## 契約

* [contracts/README.md](../../contracts/README.md)：アプリ共通の決まり（秘密を出さない）と、アプリ共通の code を HTTP の口に当てること（#34 で足した）

* [contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml)：撮る処理が待つ時間のうちに終わらないときも `screenshot_failed` にすること、応答を圧縮しないことを書き足した

## 受け入れ条件

1. qata-server の起動のエラーにも、道具の結果にも、qata-agent の場所に入れたユーザー名・パスワード・`?` から後ろが出ない

2. qata-server の `/mcp` のほかの道を呼ぶと、ない道は `404` の `not_found`、受け付けないメソッドは `405` の `method_not_allowed` が、Problem Details で返る。`/docs`・`/redoc`・`/openapi.json` は `404` になる

3. qata-agent の撮る処理が待つ時間のうちに終わらないと、`503` の `screenshot_failed` が返る。そのあと撮る処理が元に戻れば、次の呼び出しで撮れる

4. qata-agent の `/screenshot/` は `404` の `not_found` になる

5. 設計の図や表の「要件の段への提案」と「未決」のうち、この要件で決めたものが、決まったこととして書き直されている。不具合を示していた `xfail` のテストは、ふつうのテストになって通る
