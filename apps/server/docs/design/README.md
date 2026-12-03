# 設計の図や表

機能ごとに一つのファイル。要件のたびに、同じファイルを直して育てる。書き方はスキル design-models（ルートの `.claude/skills/design-models/`）にある。

表の行やマスの番号（`SHOT-CAUSE-03` など）は、テストから指す。どの番号もどれかのテストに書かれていることを、`tests/test_design.py` が確かめる。

| ファイル | 機能 | 番号の頭 | 図や表 |
| --- | --- | --- | --- |
| [mcp-endpoint.md](mcp-endpoint.md) | MCP の口（待ち受け・相手の確かめ・道とメソッド） | `EP` | シーケンス図、条件の組み合わせの表、値の範囲の表、原因ごとの表 |
| [take-screenshot.md](take-screenshot.md) | 道具 `take_screenshot` | `SHOT` | シーケンス図、道具の一覧、条件の組み合わせの表、原因ごとの表 |
| [press-key.md](press-key.md) | ツール `press_key` | `KEY` | シーケンス図、ツールの一覧、条件の組み合わせの表、原因ごとの表 |
| [tap-screen.md](tap-screen.md) | ツール `tap_screen` | `TAP` | シーケンス図、ツールの一覧、条件の組み合わせの表、値の範囲の表、原因ごとの表 |
| [procedures.md](procedures.md) | 手順の保存（作る・一覧・読む・直す・消す） | `PROC` | 値の範囲の表、状態遷移表、シーケンス図、ツールの一覧、条件の組み合わせの表、原因ごとの表 |
| [procedure-run.md](procedure-run.md) | 手順の再生 `run_procedure` | `RUN` | シーケンス図、条件の組み合わせの表、原因ごとの表 |
| [procedure-call.md](procedure-call.md) | 手順の中から、ほかの手順を呼ぶ `call_procedure` | `CALL` | 値の範囲の表、条件の組み合わせの表、シーケンス図、原因ごとの表、ログの表 |
| [playback.md](playback.md) | 再生中の断り（`procedure_running`）と取り消し | `PLAY` | 状態遷移表、シーケンス図、条件の組み合わせの表、原因ごとの表 |
| [procedure-values.md](procedure-values.md) | 手順のパラメータと、呼ぶときに渡す値 `values` | `VAL` | 値の範囲の表、条件の組み合わせの表、シーケンス図、原因ごとの表 |
| [wait.md](wait.md) | 手順の中の待つ操作 `wait` | `WAIT` | 値の範囲の表、条件の組み合わせの表、原因ごとの表 |
| [procedure-store.md](procedure-store.md) | 手順の保存先（SQLite） | `STORE` | 条件の組み合わせの表、原因ごとの表、保存の形と振る舞いの表 |
| [position-tables.md](position-tables.md) | 位置の表（読み込む・一覧する・引く） | `PTBL` | シーケンス図、条件の組み合わせの表、値の範囲の表、原因ごとの表 |
| [rest-api.md](rest-api.md) | qata-web 向けの REST のインターフェース（一覧・中身・再生） | `REST` | シーケンス図、条件の組み合わせの表、値の範囲の表、原因ごとの表 |
| [rest-write.md](rest-write.md) | REST で手順を作る・直す・名前を直す・消す | `REST` | シーケンス図、値の範囲の表、条件の組み合わせの表、原因ごとの表 |
| [browser-guard.md](browser-guard.md) | ブラウザからの呼び出しの確かめ（`Host`・`Origin`・`Sec-Fetch-Site`） | `GUARD` | 条件の組み合わせの表、値の範囲の表、原因ごとの表 |
| [web-files.md](web-files.md) | 画面のファイルを配る | `WEB` | 条件の組み合わせの表、値の範囲の表、原因ごとの表 |
| [agent-client.md](agent-client.md) | qata-agent の呼び出し | `AGT` | シーケンス図、条件の組み合わせの表、原因ごとの表、値の範囲の表 |
| [startup.md](startup.md) | 起動の設定 | `BOOT` | 条件の組み合わせの表、値の範囲の表、原因ごとの表 |
| [logging.md](logging.md) | ログの形と、出来事ごとのレベル | `LOG` | ログの形の表、出来事とレベルの表 |

## エラーの一覧

エラーの一覧は、各ファイルの原因ごとの表を正にする。

* ツールの結果で返すエラー：[take-screenshot.md の「失敗の原因」](take-screenshot.md#失敗の原因)、[press-key.md の「失敗の原因」](press-key.md#失敗の原因)、[tap-screen.md の「失敗の原因」](tap-screen.md#失敗の原因)と、[agent-client.md の「つなぐ・読むときの失敗」](agent-client.md#つなぐ読むときの失敗)・[「応答の見分け」](agent-client.md#応答の見分け)・[「キーを押す応答の見分け」](agent-client.md#キーを押す応答の見分け)・[「タップする応答の見分け」](agent-client.md#タップする応答の見分け)
* HTTP の口で返すエラー：[mcp-endpoint.md の「HTTP の口の失敗」](mcp-endpoint.md#http-の口の失敗)
* 手順のツールの結果で返すエラー：[procedures.md の「失敗の原因」](procedures.md#失敗の原因)・[procedure-run.md の「失敗の原因」](procedure-run.md#失敗の原因)・[playback.md の「失敗の原因」](playback.md#失敗の原因)・[wait.md の「失敗の原因」](wait.md#失敗の原因)・[procedure-call.md の「失敗の原因」](procedure-call.md#失敗の原因)・[procedure-values.md の「失敗の原因」](procedure-values.md#失敗の原因)
* 位置の表のツールの結果で返すエラー：[position-tables.md の「失敗の原因」](position-tables.md#失敗の原因)
* REST のインターフェースと画面のファイルで返すエラー：[rest-api.md の「失敗の原因」](rest-api.md#失敗の原因)・[rest-write.md の「失敗の原因」](rest-write.md#失敗の原因)・[browser-guard.md の「失敗の原因」](browser-guard.md#失敗の原因)・[web-files.md の「失敗の原因」](web-files.md#失敗の原因)
* 起動のときに止まる原因：[procedure-store.md の「起動の失敗」](procedure-store.md#起動の失敗)、[startup.md の「起動の失敗」](startup.md#起動の失敗)と、[press-key.md の KEY-CAUSE-05](press-key.md#失敗の原因)（キーの名前の一覧を読めない）

## 図や表とテストの決まり

* 振る舞いが決まっているマスは、今の振る舞いを確かめるテストにする
* 不具合と考えるマス（表に「不具合」と書いたもの）は、正しいと考える振る舞いを `xfail(strict=True, raises=AssertionError)` のテストで書く。直すと xpass になって落ちるので、そのときに表とテストを直す（[ADR 0006](../adr/0006-design-ids-in-tests.md)）
