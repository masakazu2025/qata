# 手順の中の待つ操作（wait）

手順の操作 `wait`（引数は `milliseconds`）。同じ名前のツールがない、手順の中だけの操作で、再生で `wait` に来たら、qata-agent を呼ばずに、決めた時間だけ待ってから次の操作に進む。保存のときと再生を始める前に、ほかの操作と同じく引数を確かめる。

関わる要件：0007（requirements/0007-wait-and-busy/qata-server.md）
関わる契約：contracts/schemas/procedure.schema.json（`wait` の形）、contracts/qata-server/mcp.md（手順のツール）

コード：`src/qata_server/operations/model.py`（`parse_wait_arguments`）、`src/qata_server/operations/wait.py`（待つ・時計）、`src/qata_server/operations/execute.py`（操作の名前の一覧と確かめ）、`src/qata_server/procedures/service.py`（再生）、`src/qata_server/procedures/schema.py`（`inputSchema`）
テスト：`tests/operations/test_wait.py`、`tests/procedures/test_wait_run.py`、`tests/mcp/test_wait_tools.py`、`tests/test_contract_procedures.py`

## `milliseconds` の範囲（値の範囲の表）

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| WAIT-RANGE-01 | `milliseconds` | 1〜60000 の整数 | 1・60000 は受け付ける。0・60001・負の数は受け付けない | `invalid_arguments`（WAIT-ARGS-04） |
| WAIT-RANGE-02 | `milliseconds` の型 | 整数。小数の部分が 0 の数（`1000.0`）は整数として受ける（TAP-ARGS-05 と同じ。契約の `integer`）。小数（`1.5`）・文字（`"1000"`）・真偽・`null` は受け付けない | `1000.0` は受け付ける。`1.5`・`"1000"`・`true`・`null` は受け付けない | `invalid_arguments`（WAIT-ARGS-03） |
| WAIT-RANGE-03 | 長く待つとき | 60 秒より長く待つときは `wait` を続けて書く。操作の個数（1〜100 個。PROC-RANGE-05）に数える | なし | なし |

## 引数（条件の組み合わせの表）

保存のとき（`create_procedure`・`update_procedure`）と、再生を始める前の確かめで、同じ関数で確かめる。上の行から順に見て、最初に当たった行で決める。渡した値は説明に載せない（欄の名前と誤り方だけ）。

| 番号 | 条件 | 結果（`invalid_arguments` の説明） |
| --- | --- | --- |
| WAIT-ARGS-01 | `milliseconds` のほかの引数がある（`seconds` など） | 「wait が取らない引数：」に名前を並べたもの（PROC-RANGE-06） |
| WAIT-ARGS-02 | `milliseconds` がない | 「wait には引数 milliseconds が要る」 |
| WAIT-ARGS-03 | `milliseconds` が整数でない（WAIT-RANGE-02） | 「milliseconds は、整数で渡す（ミリ秒）」 |
| WAIT-ARGS-04 | `milliseconds` が 1〜60000 の外 | 「milliseconds は、1〜60000 の整数で渡す（ミリ秒）」 |
| WAIT-ARGS-05 | すべて正しい | 受け付ける |

| 番号 | 場面 | 結果 |
| --- | --- | --- |
| WAIT-SAVE-01 | `create_procedure`・`update_procedure` で、`wait` の引数が WAIT-ARGS-01〜04 | `invalid_arguments`。説明は「operations の 〈番号〉 番目の操作：」に、WAIT-ARGS の説明を続けたもの（PROC-ARGS-14 と同じ形）。保存しない |
| WAIT-SAVE-02 | 引数が正しい `wait` を含む手順を保存する | 保存して「手順 〈名前〉 を保存した（操作 〈個数〉 個）」。個数に `wait` を数える。`get_procedure` は同じ中身を返す |
| WAIT-SAVE-03 | 再生を始める前の確かめで、`wait` の引数が WAIT-ARGS-01〜04（保存先の中身が、あとで決まりから外れていたとき） | 一つも実行せずに `procedure_step_failed`（元の code は `invalid_arguments`、何番目の `wait` か）。RUN-CHECK-02 と同じ |

## 再生（条件の組み合わせの表）

| 番号 | 状況 | 結果 |
| --- | --- | --- |
| WAIT-RUN-01 | 再生で `wait` に来た | 決めた時間より短くは待たずに、次の操作に進む。qata-agent は呼ばない。qata-server の都合で少し長くなるのは構わない |
| WAIT-RUN-02 | `wait` で待っている間 | 再生中のまま。`take_screenshot`・`press_key`・`tap_screen`・`run_procedure` は `procedure_running`（PLAY-STATE-05・07） |
| WAIT-RUN-03 | `wait` の中で予期しない例外 | `internal_error` を元の `code` にして `procedure_step_failed`（RUN-CAUSE-06 と同じ）。`wait` は、ほかには失敗しない |
| WAIT-RUN-04 | `wait` を含む手順が最後まで実行できた | 「手順 〈名前〉 を再生した（操作 〈個数〉 個）」の個数に `wait` を数える。`wait` は画像も何も足さない（`take_screenshot` の画像だけが続く。RUN-FORM-01・02） |
| WAIT-RUN-05 | `wait` を続けて書いて、合計が長い | 再生の全体にかける時間の上限は置かない（RUN-RULE-03）。操作ごとの待ちは、一つ 60 秒まで |
| WAIT-RUN-06 | `wait` の途中で取り消された | 待つのをやめる（PLAY-STOP-01） |

## ツールの一覧（tools/list）

| 番号 | 項目 | 返すもの |
| --- | --- | --- |
| WAIT-LIST-01 | `create_procedure`・`update_procedure` の `inputSchema` | 契約の `procedure.schema.json` の `oneOf` に `wait` の形（`milliseconds` が 1〜60000 の整数、ほかの引数なし）を足したもの。コードに持ち、テストで契約のファイルを開いた形と突き合わせる（PROC-LIST-02） |
| WAIT-LIST-02 | `wait` というツール | 置かない（`tools/list` に `wait` がない。呼ぶと、ないツールとして断る。SHOT-CAUSE-02） |
| WAIT-LIST-03 | ほかのツールの `inputSchema` | 変えない |

## 失敗の原因

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| WAIT-CAUSE-01 | `milliseconds` が決まりに合わない（保存のとき） | `create_procedure`・`update_procedure` | `invalid_arguments`（WAIT-SAVE-01） | 何番目の操作のどの欄がどう誤っているか。渡した値は分からない |
| WAIT-CAUSE-02 | `milliseconds` が決まりに合わない（再生を始める前） | `run_procedure` | `procedure_step_failed`、元の code は `invalid_arguments`（WAIT-SAVE-03）。一つも実行しない | 何番目の `wait` がどう誤っているか |
| WAIT-CAUSE-03 | 待っている間の予期しない例外（時計の失敗など） | 再生の `wait` | `internal_error` を元の code にして `procedure_step_failed`（WAIT-RUN-03）。ログに様子を出す | 何番目の操作（wait）で止まったか |

WAIT-CAUSE-03 は、要件にも契約にもなく、作り方を選んだことで生まれた原因。

## 要件の段への提案

* WAIT-RANGE-02：`milliseconds` は、小数の部分が 0 の数（`1000.0`）を整数として受けると仮に決めた（契約の `integer` は、JSON Schema では `1000.0` も整数。タップの座標と同じ扱い）
* WAIT-ARGS-03・04：誤りの文は、整数でないときと範囲の外のときを分け、どちらも値は載せないと仮に決めた
* WAIT-RUN-01：待つ時間は「少なくとも決めた時間」。待つ前後の時刻を測り、足りなければ残りを待ち直す。待つ時計はテストで差し替えられる部品にした

## 未決

なし
