# 再生中の断りと取り消し（procedure_running）

手順を再生している間（`run_procedure` か REST の再生が、再生を始めてから終わるまで）を「再生中」として持ち、再生中は、テストする端末を操作するツールと、ほかの再生を、qata-agent を呼ばずにすぐ断る。呼ぶ側が切れたり取り消したりしたら、再生を止めて再生中を解く。再生そのものは [procedure-run.md](procedure-run.md)、手順の中の `wait` は [wait.md](wait.md)。

関わる要件：0007（requirements/0007-wait-and-busy/qata-server.md）、0010（requirements/0010-web-view-run/qata-server.md。REST の再生）
関わる契約：contracts/qata-server/openapi.yaml（再生中を分け合う・切断）、contracts/qata-server/mcp.md（`procedure_running`、`take_screenshot`・`press_key`・`tap_screen`・`run_procedure` の再生中の断り）

コード：`src/qata_server/procedures/playback.py`（再生中かどうか）、`src/qata_server/app.py`（`Backend`。三つのツールの断り）、`src/qata_server/procedures/service.py`（`run`。始めと終わり）、`src/qata_server/procedures/run.py`（操作を順に実行する・取り消し）、`src/qata_server/mcp/cancel.py`（MCP で呼ぶ側が切れた・取り消した、を知る）、`src/qata_server/rest/disconnect.py`（REST で呼んだ側の接続が切れた、を知る）
テスト：`tests/procedures/test_playback.py`、`tests/mcp/test_busy.py`、`tests/test_cancel.py`、`tests/rest/test_shared.py`

## 状態と出来事（状態遷移表）

状態は「待機中」と「再生中」の二つ。持つのは qata-server 全体で一つ（どの MCP クライアントからも同じ。何台かの端末ごとには持たない）。引数の確かめは、再生中かどうかより先にする。上の三つのツールは `take_screenshot`・`press_key`・`tap_screen`。

| 番号 | 状態 | 出来事 | 結果 | 次の状態 |
| --- | --- | --- | --- | --- |
| PLAY-STATE-01 | 待機中 | 三つのツール（引数が正しい） | 今のとおり、qata-agent を呼ぶ | 待機中 |
| PLAY-STATE-02 | 待機中 | `run_procedure`（引数が正しく、手順があって `values` が合う） | 手順を読み、確かめて、その場で（間にほかの呼び出しを入れずに）再生中にし、再生を始める | 再生中 |
| PLAY-STATE-03 | 待機中 | `run_procedure`（引数が誤り・ない名前・`values` が合わない・読めない手順） | `invalid_arguments`・`procedure_not_found`・`procedure_values_mismatch`・`internal_error`。再生中を作らない | 待機中 |
| PLAY-STATE-04 | 待機中 | 手順を保存するツール六つ | 今のとおり | 待機中 |
| PLAY-STATE-05 | 再生中 | 三つのツール（引数が正しい） | `procedure_running`。qata-agent を呼ばず、待たずにすぐ返す。何もしない | 再生中 |
| PLAY-STATE-06 | 再生中 | 三つのツール（引数が誤り） | `invalid_arguments`（再生中かどうかより先に確かめる） | 再生中 |
| PLAY-STATE-07 | 再生中 | `run_procedure`（引数が正しい。再生中と同じ名前・ほかの保存した名前・ない名前のどれも） | `procedure_running`。手順を読まない。再生中を作らない | 再生中 |
| PLAY-STATE-08 | 再生中 | `run_procedure`（引数が誤り） | `invalid_arguments` | 再生中 |
| PLAY-STATE-09 | 再生中 | 手順を保存するツール六つ | 再生中でないときと同じ結果。断らない。再生は始めに読んだ中身で最後まで流す（RUN-RULE-01） | 再生中 |
| PLAY-STATE-10 | 再生中 | 最後まで実行できた | 結果を返す | 待機中 |
| PLAY-STATE-11 | 再生中 | `procedure_step_failed` で止まった・始める前の確かめで止まった・呼ぶ手順が読めない（RUN-CAUSE-01〜05・08） | そのエラーを返す | 待機中 |
| PLAY-STATE-12 | 再生中 | 予期しないエラーで終わった | `internal_error`（RUN-CAUSE-06 は `procedure_step_failed`） | 待機中 |
| PLAY-STATE-13 | 再生中 | 呼ぶ側が切れた・取り消した（PLAY-STOP） | 止める。結果は返さない | 待機中 |
| PLAY-STATE-14 | 待機中 | 取り消しの通知が来た（再生中でない・ほかの呼び出しの番号） | 何もしない | 待機中 |

## REST と MCP で再生中を分け合う（状態遷移表）

再生中は、どちらのインターフェースから始めても同じ一つ。上の表の「三つのツール」と `run_procedure` の行は、REST で始めた再生中でも同じ。

| 番号 | 状態 | 出来事 | 結果 | 次の状態 |
| --- | --- | --- | --- | --- |
| PLAY-STATE-15 | REST で再生中 | MCP の `take_screenshot`・`press_key`・`tap_screen`・`run_procedure` | `procedure_running`。二行目は、REST で再生している手順の名前 | 再生中 |
| PLAY-STATE-16 | REST で再生中 | REST の再生 | `409` `procedure_running` | 再生中 |
| PLAY-STATE-17 | MCP で再生中 | REST の再生 | `409` `procedure_running`。`detail` は MCP で再生している手順の名前 | 再生中 |
| PLAY-STATE-18 | REST で再生中 | 最後まで実行できた・途中で止まった・予期しないエラー | REST の結果を返す | 待機中 |

## やり取り（シーケンス図）

番号：`PLAY-SEQ-01`（再生中に断る）、`PLAY-SEQ-02`（二つの再生を同時に呼ぶ）、`PLAY-SEQ-03`（呼ぶ側が取り消す）

```mermaid
sequenceDiagram
    participant A as クライアント A
    participant B as クライアント B
    participant S as ProcedureService
    participant P as Playback
    participant G as AgentClient

    A->>S: run_procedure（引数を確かめた後）
    S->>P: ensure_idle、手順を読んで確かめ、begin(名前)（間にほかの呼び出しは入らない）
    P-->>S: 再生中にした
    par PLAY-SEQ-01 再生中にほかが呼ぶ
        B->>P: take_screenshot（引数を確かめた後）ensure_idle
        P-->>B: QataError(procedure_running)。qata-agent は呼ばない
    and PLAY-SEQ-02 二つ目の run_procedure
        B->>S: run_procedure
        S->>P: begin(名前)
        P-->>S: QataError(procedure_running)。手順は読まない
    end
    loop 操作ごと
        S->>G: 操作を実行（取り消されても、この呼び出しは終わるまで待つ）
    end
    alt PLAY-SEQ-03 呼ぶ側が切れた・取り消した
        A--xS: 切断・notifications/cancelled
        S->>S: 次の操作に進まない。wait の途中なら待つのをやめる
        S->>P: 解く。結果は返さない
    else 最後まで・途中で止まった・予期しないエラー
        S->>P: 解く
        S-->>A: 結果
    end
```

## 同時の呼び出し（条件の組み合わせの表）

| 番号 | 状況 | 結果 |
| --- | --- | --- |
| PLAY-RACE-01 | `run_procedure` が同時に二つ来た | 一つだけが再生を始め、もう一つは `procedure_running`。どちらが始めるかは決めない。見ることと再生中にすることの間に、ほかの呼び出しは入らない |
| PLAY-RACE-02 | 一つずつのツール（`take_screenshot` など）が動いている間に、`run_procedure` が来た | 断らずに再生を始める。動いていたツールは、そのまま終わる |
| PLAY-RACE-03 | 一つずつのツール同士が重なった | 今のとおり断らない |
| PLAY-RACE-04 | 再生を始めた MCP クライアントと、別の MCP クライアント（別の接続）が呼ぶ | どちらからでも同じく断る（再生中かどうかは qata-server 全体で一つ） |

## `procedure_running` の結果（条件の組み合わせの表）

| 番号 | どんなとき | 結果 |
| --- | --- | --- |
| PLAY-FORM-01 | 再生中に断るとき | `isError` が `true`、`content` は文字一つ。一行目が `procedure_running`、二行目が「手順 〈再生中の手順の名前〉 を再生している。再生が終わってから呼び直す」 |
| PLAY-FORM-02 | 再生を始めたあとに、その手順が `rename_procedure` で名前を直された | 二行目の名前は、再生を始めたときの名前 |
| PLAY-FORM-03 | 再生中の名前が、名前の決まりに合わない（保存先が手で直されたときだけ起きる）間に断るとき | 名前は載せず、「手順 （名前の決まりに合わない名前） を再生している。…」（説明の形を崩さないため。[procedures.md](procedures.md) の PROC-RANGE-07 と同じ考え方） |

## 取り消し（条件の組み合わせの表）

呼ぶ側が再生の返りを待たずに切れた、または `notifications/cancelled` を送ってきたとき。qata-server は MCP のインターフェースを、セッションを持たない形で置く（[ADR 0001](../adr/0001-mcp-lowlevel-server.md)）。この形では、SDK は切断も取り消しの通知も再生に伝えない（作りながら確かめた）ので、`run_procedure` の POST だけを、自分で見る（[ADR 0016](../adr/0016-playback-state-and-cancel.md)）。

| 番号 | 状況 | 結果 |
| --- | --- | --- |
| PLAY-STOP-01 | `wait` の途中で取り消された | 待つのをやめ、次の操作に進まない |
| PLAY-STOP-02 | qata-agent を呼んでいる途中で取り消された | その呼び出しは途中で切らず、終わるのを待つ。終わったら、次の操作に進まずに止める |
| PLAY-STOP-03 | 操作と操作の間（または最後の操作が終わったとき）に取り消された | 次の操作に進まない |
| PLAY-STOP-04 | 止めた | 再生中を解く。結果は返さない。ログに、どの操作の後で取り消しにより止めたかを出す（LOG-EVENT-21。呼び出しがあれば道筋の形。CALL-PATH-04。0 番目は、一つも終わらないうちに止めたとき） |
| PLAY-STOP-05 | `run_procedure` を送った接続が、返りを待たずに切れた | PLAY-STOP-01〜04 のとおり止める |
| PLAY-STOP-06 | 取り消しの通知の `requestId` が、再生中の `run_procedure` の番号と同じ | PLAY-STOP-01〜04 のとおり止める |
| PLAY-STOP-07 | 取り消しの通知の `requestId` が、再生中のどの `run_procedure` の番号にも当たらない | 何もしない（再生を続ける） |
| PLAY-STOP-09 | 一つ目の操作を始める前に取り消されていた | 一つ目の操作に進まず、qata-agent を呼ばずに止める。ログは「0 番目の操作の後」 |
| PLAY-STOP-10 | 取り消した `run_procedure` の POST に、まだ何も返していない（取り消しの通知のとき。接続が開いている） | JSON-RPC のエラー `-32800`（`Request cancelled`）を HTTP 200 で返す（SDK が取り消した呼び出しに返すものと同じ） |
| PLAY-STOP-11 | 本文を読み終える前に、接続が切れた POST | 何もせずに終わる。再生は始まらない |
| PLAY-STOP-12 | 取り消されたあとに、守られた qata-agent の呼び出しが失敗した | 取り消しとして止める（LOG-EVENT-21 を出す。`procedure_step_failed` にはしない。結果は届かないため） |
| PLAY-STOP-08 | `run_procedure` でないツールの呼び出しの接続が切れた・取り消された（`procedure_running` で断られたものも含む） | 再生は止めない（そのツールの扱いは今のまま） |
| PLAY-STOP-13 | REST の再生を呼んだ接続が、返りを待たずに切れた | PLAY-STOP-01〜04 のとおり止めて、再生中を解く（`wait` の途中ならやめ、qata-agent を呼んでいる途中なら、その呼び出しが終わってから） |
| PLAY-STOP-14 | REST の再生でない呼び出し（読む REST、`409` で断られた REST の再生）の接続が切れた | 再生は止めない |
| PLAY-STOP-15 | REST の再生の本文を読み終える前に、接続が切れた | 何も実行しない。再生中を作らない |

REST の切断は、再生している間だけ接続の知らせ（`http.disconnect`）を待って見る（[ADR 0020](../adr/0020-rest-interface.md)）。

## 失敗の原因

原因ごとの表。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| PLAY-CAUSE-01 | 再生中に `take_screenshot`・`press_key`・`tap_screen`・`run_procedure` を呼んだ | `Backend`（三つのツール）、`ProcedureService`（`run_procedure`） | `procedure_running`（PLAY-FORM-01）。qata-agent を呼ばない。何もしない | どの手順を再生しているか。再生が終わってから呼び直すこと |
| PLAY-CAUSE-02 | 呼ぶ側が切れた・取り消した | `run_procedure` の再生 | 結果は返さない（届かない）。ログに出す（PLAY-STOP-04） | ログで、何番目の操作の後に止めたか |
| PLAY-CAUSE-03 | 取り消しの通知の `requestId` が、別のクライアントの再生中の番号と重なった | `mcp/cancel.py` | 再生を止める（通知にクライアントを区別する印がなく、番号だけで当てるため。制限事項。「要件の段への提案」） | なし |
| PLAY-CAUSE-04 | 再生の途中で予期しない例外 | 再生 | RUN-CAUSE-06・08 のとおり。再生中は解く（PLAY-STATE-12） | RUN の表のとおり |

PLAY-CAUSE-03 は、要件にも契約にもなく、作り方を選んだことで生まれた原因。ログに出す値は、ツールの名前・再生中の手順の名前（名前の決まりに合うものだけ）・`code`・操作の番号だけ。

## 要件の段への提案

* 取り消しの通知（PLAY-STOP-06・PLAY-CAUSE-03）：qata-server は、セッションを持たない形で MCP を置くので、通知は別の POST で届き、どの接続の再生を指すかが番号だけでしか分からない。ほかのクライアントが、たまたま同じ番号の取り消しを送ると止まる。同じ端末の少数のクライアントで使う前提なので、仮にこのままにした。セッションを持つ形に変えるか、クライアントごとの印を付けるかは、何台かの端末とクライアントを足すとき（ステップ 36・37）に決め直す
* PLAY-FORM-03：再生中の名前が、名前の決まりに合わないときは、名前を載せないと仮に決めた

## 未決

なし
