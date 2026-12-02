# 手順の再生（run_procedure）

MCP のツール `run_procedure`。保存した手順を名前で読み、渡した値 `values` でパラメータの参照を置き換え（[procedure-values.md](procedure-values.md)）、中の操作を先頭から順に一つずつ実行し、失敗したらそこで止める。操作は同じ名前のツール（`take_screenshot`・`press_key`・`tap_screen`）と同じ振る舞いで、qata-agent を呼ぶ部品（[agent-client.md](agent-client.md)）に実行させる。`wait` は、qata-agent を呼ばずに決めた時間だけ待つ（[wait.md](wait.md)）。`call_procedure` に来たら、呼ばれる手順の操作を順に実行する（[procedure-call.md](procedure-call.md)）。再生している間は「再生中」で、ほかを断る（[playback.md](playback.md)）。

関わる要件：0006（requirements/0006-procedures/qata-server.md）、0007（requirements/0007-wait-and-busy/qata-server.md。再生中の断り・`wait`）
関わる契約：contracts/qata-server/mcp.md（`run_procedure` と `procedure_step_failed`）、contracts/schemas/procedure.schema.json

コード：`src/qata_server/mcp/tools/procedure_run.py`（ツール）、`src/qata_server/procedures/service.py`（`run`）、`src/qata_server/operations/execute.py`（操作を確かめて実行する）
テスト：`tests/procedures/test_run.py`、`tests/mcp/test_procedures.py`

## やり取り（シーケンス図）

番号：`RUN-SEQ-01`（最後まで実行できる）、`RUN-SEQ-02`（途中で止まる）、`RUN-SEQ-03`（始める前の確かめで止まる）、`RUN-SEQ-04`（手順がない）

```mermaid
sequenceDiagram
    participant C as MCP クライアント
    participant T as run_procedure
    participant S as ProcedureService
    participant D as 保存先
    participant G as AgentClient

    C->>T: tools/call run_procedure {"name": "..."}
    T->>S: run(name)
    S->>D: 手順を一度だけ読む
    alt RUN-SEQ-04 手順がない
        D-->>S: なし
        S-->>T: QataError(procedure_not_found)
        T-->>C: isError, "procedure_not_found\n..."
    else 手順がある
        D-->>S: 手順
        S->>S: すべての操作の引数を今の決まりで確かめ直す（RUN-CHECK）
        alt RUN-SEQ-03 受け付けない操作がある
            S-->>T: QataError(procedure_step_failed、元の code は invalid_arguments)
            T-->>C: isError（qata-agent は一度も呼ばない）
        else 全部受け付ける
            loop 先頭から順に
                S->>G: 操作を実行（RUN-STEP）
                alt 成功
                    G-->>S: 成功（take_screenshot は画像）
                else RUN-SEQ-02 失敗
                    G--xS: QataError（code、説明）
                    S-->>T: QataError(procedure_step_failed)。次の操作は実行しない
                    T-->>C: isError, 画像は入れない
                end
            end
            S-->>T: 撮った画像の並び
            T-->>C: RUN-SEQ-01 content: [text, image, ...]
        end
    end
```

## 再生の決まり（条件の組み合わせの表）

| 番号 | 決まり | 振る舞い |
| --- | --- | --- |
| RUN-RULE-01 | 手順を読む | 始めに一度だけ読む（再生中にする前に、間を空けずに読む。PLAY-STATE-02）。再生の途中で `update_procedure`・`delete_procedure` があっても、読んだ中身で最後まで流す |
| RUN-RULE-02 | 失敗したとき | そこで止める。次の操作は実行しない。呼び直さない。実行済みの操作は元に戻さない |
| RUN-RULE-03 | 全体の時間の上限 | 置かない。操作ごとの待つ時間（qata-agent を待つ 15 秒。[ADR 0003](../adr/0003-agent-timeout.md)）と、`wait` で決めた時間（一つ 60 秒まで）だけがかかる |
| RUN-RULE-04 | 再生中のほかの呼び出し | 手順を保存するツールは断らない（再生は始めに読んだ中身で流す）。`take_screenshot`・`press_key`・`tap_screen`・`run_procedure` は `procedure_running` で断る（[playback.md](playback.md) の PLAY-STATE） |
| RUN-RULE-05 | 画像 | `take_screenshot` で撮った画像は、撮った順に覚えておき、最後まで実行できたときだけ返す。保存はしない |

## 始める前の確かめ（条件の組み合わせの表）

保存したあとで、契約のキーの名前の一覧などが変わりうるので、すべての操作の引数を、今の決まりで確かめ直す。確かめる関数は、保存するときと同じ（[procedures.md](procedures.md) の PROC-ARGS-12〜14）。

| 番号 | 手順の中の操作 | 結果 |
| --- | --- | --- |
| RUN-CHECK-01 | すべて、今の決まりに合う | 先頭から実行する |
| RUN-CHECK-02 | 受け付けない操作がある（呼ばれる手順の中も。呼ぶ手順がない・循環・大きすぎも同じ扱い。CALL-RUN-05）（今は一覧にないキーの名前、知らない操作の名前など）。番号の小さいものを言う | 一つも実行せずに `procedure_step_failed`。呼び出しのない手順では「手順 〈名前〉 の 〈番号〉 番目の操作（〈操作の名前〉）で止まった：invalid_arguments」と、二行目から確かめで出た説明。呼ばれる手順の中の操作・ない手順・循環・大きすぎは、元の `code` と道筋の形が [procedure-call.md](procedure-call.md) の CALL-RUN-05・CALL-PATH-03。qata-agent は呼ばない |

## 操作の実行（条件の組み合わせの表）

| 番号 | 操作の名前 | 呼ぶもの | 成功したとき |
| --- | --- | --- | --- |
| RUN-STEP-01 | `take_screenshot` | `AgentClient.get_screenshot()` | PNG を覚える。画像として結果に入れる |
| RUN-STEP-02 | `press_key` | `AgentClient.press_key(key)` | 何も覚えない |
| RUN-STEP-03 | `tap_screen` | `AgentClient.tap(x, y)` | 何も覚えない |
| RUN-STEP-04 | `wait` | 呼ばない（時計で、決めた時間より短くは待たずに待つ。[wait.md](wait.md) の WAIT-RUN-01） | 何も覚えない |

RUN-STEP-01〜03 の呼び出しは、ツールとして呼ぶときと同じ部品の同じ関数（再生中の断りは通らない。再生の中の呼び出しなので）。待つ時間の上限・`code` の分け方・qata-agent の応答の確かめ方は、[agent-client.md](agent-client.md) のとおり同じ。

## 結果の形（条件の組み合わせの表）

| 番号 | どんなとき | `isError` | `content` |
| --- | --- | --- | --- |
| RUN-FORM-01 | 最後まで実行できた。`take_screenshot` がある | `false` | 先頭に文字「手順 〈名前〉 を再生した（操作 〈個数〉 個）」、続けて撮った画像を撮った順に一つずつ（`image/png`。形は `take_screenshot` と同じ） |
| RUN-FORM-02 | 最後まで実行できた。`take_screenshot` がない | `false` | 文字を一つだけ（RUN-FORM-01 の先頭と同じ） |
| RUN-FORM-03 | 途中で止まった（RUN-CAUSE-01〜05） | `true` | 文字を一つだけ。画像は、止まる前に撮れたものも入れない。形は下 |
| RUN-FORM-04 | 手順がない | `true` | 文字を一つだけ。`procedure_not_found`（[procedures.md](procedures.md) の PROC-CAUSE-02） |

RUN-FORM-03 の文字：

```
procedure_step_failed
手順 〈名前〉 の 〈番号〉 番目の操作（〈操作の名前〉）で止まった：〈元の code〉
〈元の説明（あれば）〉
```

番号は 1 から数える。呼ばれる手順の中で止まったときは、二行目が呼び出しの道筋になる（[procedure-call.md](procedure-call.md) の CALL-PATH。一段だけなら、この形のまま）。元の説明がないとき（`internal_error`）は、三行目を付けない。

## 失敗の原因

原因ごとの表。どれも `procedure_step_failed` で、止まった操作の番号と名前、元の `code` を二行目に書く。元の説明は三行目から（あれば）。

| 番号 | 原因 | どこで起きるか | 元の `code` | 利用者が分かること |
| --- | --- | --- | --- | --- |
| RUN-CAUSE-01 | qata-agent につながらない・遅い・応答がおかしい | `AgentClient` | `agent_unreachable`・`agent_timeout`・`agent_error`（[agent-client.md](agent-client.md)）。`agent_timeout` のときは、その操作が実行されたか分からない | 何番目のどの操作で、どの `code` で止まったか。qata-agent の場所と理由 |
| RUN-CAUSE-02 | 画面を撮れない（ロック中など） | `take_screenshot` の操作 | `screenshot_failed`。説明は qata-agent の `detail` | 同上 |
| RUN-CAUSE-03 | キーを押せない・タップできない（ロック中など） | `press_key`・`tap_screen` の操作 | `input_failed`。説明は qata-agent の `detail` | 同上 |
| RUN-CAUSE-04 | 位置が画面の外 | `tap_screen` の操作 | `position_out_of_screen`。説明は qata-agent の `detail`（受け付ける範囲） | 同上 |
| RUN-CAUSE-05 | 始める前の確かめで、受け付けない操作があった（RUN-CHECK-02） | `ProcedureService` | `invalid_arguments`（呼び出しをたどった先では、`procedure_not_found`・`procedure_call_cycle`・`procedure_too_large` も。CALL-RUN-05）。操作は一つも実行していない | 何番目のどの操作がどう誤っているか |
| RUN-CAUSE-06 | 操作の中で予期しない例外 | 操作の実行 | `internal_error`（説明なし。様子は LOG-EVENT-17 で出す） | 何番目のどの操作で止まったか |
| RUN-CAUSE-07 | 手順がない | 読むとき | `procedure_not_found`（`procedure_step_failed` ではない。操作は始まっていない） | [procedures.md](procedures.md) の PROC-CAUSE-02 |
| RUN-CAUSE-08 | 保存先から読めない・中身が読めない | 読むとき | `internal_error`（`procedure_step_failed` ではない。操作は始まっていない） | なし |

RUN-CAUSE-06 は `wait` の中でも起きる（WAIT-CAUSE-03）。RUN-CAUSE-06・08 は、要件にも契約にもなく、作り方を選んだことで生まれた原因。ログ：LOG-EVENT-12〜17（[logging.md](logging.md)）。引数（キーの名前・画面の位置）はログに出してよいが、操作の誤りの値は出さない。

## 要件の段への提案

* RUN-CAUSE-06：操作の中で予期しない例外が起きたときは、`internal_error` を元の `code` にして、`procedure_step_failed` で返すと仮に決めた（ツールを直接呼んだときの `internal_error` と同じ分け方）
* RUN-RULE-05：撮った画像は最後まで実行できたときだけ返し、止まったときは前に撮れたものも入れない（契約のとおり）。画像は、再生の間メモリに持つ。`take_screenshot` が最大 100 個ある手順では、PNG 100 枚分（一枚は最大 64 MB まで受ける。[ADR 0005](../adr/0005-agent-response-limit.md)）のメモリが要りうる。手順あたりの画像の数や大きさの上限は置かない（制限事項）
* RUN-RULE-04：0006 では、再生中に別の呼び出しが同じ qata-agent を使うと操作が混ざった。0007 で、再生中は断る（[playback.md](playback.md)）

## 未決

なし
