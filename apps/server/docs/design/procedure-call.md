# 手順の中から、ほかの手順を呼ぶ（call_procedure）

手順の中の操作 `call_procedure`（引数は `name` と、省ける `values`。値は [procedure-values.md](procedure-values.md)）。保存した別の手順を名前で呼び、その手順の操作を先頭から順に実行してから、次の操作に進む。同じ名前のツールはなく、手順の中だけの操作。保存のときに、呼ぶ手順があること・循環しないこと・大きすぎないことを確かめ、ほかの手順から呼ばれている手順は消さない。再生では、呼び出しをたどって届く手順を始めに一度だけ読み、すべてを確かめてから流し、止まったら呼び出しの道筋を返す。

関わる要件：0008（requirements/0008-call-procedure/qata-server.md）。0006・0007 の振る舞い（[procedures.md](procedures.md)・[procedure-run.md](procedure-run.md)・[playback.md](playback.md)・[wait.md](wait.md)）の上に足す
関わる契約：contracts/qata-server/mcp.md（手順のツール・エラーの code）、contracts/schemas/procedure.schema.json（`call_procedure` の形）

コード：`src/qata_server/procedures/calls.py`（保存のときの確かめ）、`plan.py`（再生の前に、実行する操作を道筋つきで並べる）、`stored_calls.py`（名前と id の変換）、`run.py`（流す・ログ）、`service.py`（確かめと保存を重ねない・消すときの断り）、`store.py`（保存）
テスト：`tests/procedures/test_calls.py`、`tests/procedures/test_call_run.py`、`tests/mcp/test_call_tools.py`、`tests/test_contract_procedures.py`

## 値の範囲の表

| 番号 | 値 | 受け付ける範囲 | 範囲の外のとき |
| --- | --- | --- | --- |
| CALL-RANGE-01 | 入れ子の深さ | 起点の手順（保存する手順や、それを呼んでいる手順。再生するときは再生する手順）を 1 段目として 5 段まで。5 段は保存できる、6 段は保存できない | `procedure_too_large`（CALL-CHECK-03） |
| CALL-RANGE-02 | 呼び出しをすべて展開したときに実行する操作の個数 | `call_procedure` を除き、同じ手順を何度も呼べばその回数分を数えて、1000 個まで。1000 個は保存できる、1001 個は保存できない | `procedure_too_large`（CALL-CHECK-04） |
| CALL-RANGE-03 | 手順に書く操作の個数（`operation_count`・文字の「操作 〈個数〉 個」） | その手順に書いた操作の個数（1〜100）。`call_procedure` も一つと数え、呼ばれる手順の中は数えない | 101 個以上は `invalid_arguments`（PROC-ARGS-08） |
| CALL-RANGE-04 | 説明に並べる、呼んでいる手順の名前（`procedure_in_use`） | 20 個まで。21 個目からは「ほか 〈残りの数〉 個」 | 切る |

## 引数（条件の組み合わせの表）

上の行から順に見て、最初に当たった行で決める。どれも `invalid_arguments`（保存も再生もしない）。説明は、PROC-ARGS-09〜14 と同じく操作の番号を頭に付ける。渡した値は載せない。

| 番号 | 条件 | 結果（二行目） |
| --- | --- | --- |
| CALL-ARGS-01 | `name`・`values` のほかの引数がある | 「call_procedure が取らない引数：…」 |
| CALL-ARGS-02 | `name` がない（`arguments` が `{}`） | 「call_procedure には引数 name が要る」 |
| CALL-ARGS-03 | `name` が文字でない | 「name は、文字で渡す」 |
| CALL-ARGS-04 | `name` が名前の決まりに合わない（空・65 文字・`/` を含む・前後に空白など。PROC-RANGE-01・02） | 「name は、1〜64 文字で、…」 |
| CALL-ARGS-05 | すべて正しい | `values` の形（VAL-ARGS・VAL-REF-05）を確かめて、受け付ける（呼ぶ手順があるか・値が合うかは、保存の確かめで見る） |

## 保存のときの確かめ（条件の組み合わせの表）

`create_procedure`・`update_procedure`。PROC-ARGS の後、同じ名前がもうある（`create_procedure`。CALL-CHECK-06）・ない名前（`update_procedure`）の後に、次を上から順に確かめる。

CALL-CHECK-06：`create_procedure` で同じ名前がもうあるときは、呼ぶ手順の確かめより先に `procedure_already_exists`（例：もうある A で A を呼ぶ手順の `create_procedure`）。最初に当たったものだけを返し、保存しない・今ある手順も変えない。

| 番号 | 確かめること | 当たったときの `code` と説明 |
| --- | --- | --- |
| CALL-CHECK-01 | `name` の手順がない（番号の小さい操作を先に言う） | `procedure_not_found`「operations の 〈番号〉 番目の操作：呼ぶ手順 〈名前〉 がない」 |
| CALL-CHECK-02 | 呼び出しが循環する。自分の名前を呼ぶのも（`create_procedure` では、保存する自分の名前は、あるものとして見る。`procedure_not_found` にしない）。番号の小さい操作を先に言う | `procedure_call_cycle`「operations の 〈番号〉 番目の操作：呼び出しが循環する：A → B → A」（保存する手順から始め、保存する手順に戻る名前の並び） |
| CALL-CHECK-03 | 入れ子の深さが 5 段を超える手順ができる | `procedure_too_large`「手順 〈名前〉 を展開すると、入れ子の深さが 〈段数〉 段になる（5 段まで）」。操作の番号は言わない |
| CALL-CHECK-04 | 実行する操作が 1000 個を超える手順ができる | `procedure_too_large`「手順 〈名前〉 を展開すると、実行する操作が 〈個数〉 個になる（1000 個まで）」 |
| CALL-CHECK-05 | `update_procedure` で、直す手順を呼んでいる手順（呼び出しをたどって届くものすべて）が、直した後の中身で CALL-CHECK-03・04 に当たる | 同じ `procedure_too_large`。名前は、超えた手順のうち、名前のコードポイントの順で先のもの。深さを先に見る。直す手順は保存しない |
| CALL-CHECK-07 | どれにも当たらない | `values` が合うかを見て（VAL-SAVE-01・02）、合えば保存する。呼ぶ手順は、保存の中で手順の id で結ぶ |

| 番号 | 振る舞い |
| --- | --- |
| CALL-SAVE-01 | 確かめと保存の間に、ほかの `create_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure` を入れない（REST の作る・直す・名前を直す・消すも。[rest-write.md](rest-write.md) の REST-SHARE。service に書き込みの順番待ちを一つ置き、読む・確かめる・書くを一続きにする）。A が B を呼ぶ更新と、B が A を呼ぶ更新を同時に呼ぶと、片方だけが保存され、もう片方は `procedure_call_cycle` |
| CALL-SAVE-02 | 呼び出しは、保存の中では手順の id で結ぶ。呼ばれる手順の名前を `rename_procedure` で直しても切れず、`get_procedure` は `call_procedure` の `name` を今の名前で返す |

## 消すとき（条件の組み合わせの表）

| 番号 | 条件 | 結果 |
| --- | --- | --- |
| CALL-DEL-01 | ほかの手順から呼ばれている手順の `delete_procedure`（再生中かどうかと関係なく） | `procedure_in_use`。消さない。説明に、直接呼んでいる手順の名前を、名前のコードポイントの順で入れる（例：「手順 B は、ほかの手順から呼ばれている（呼んでいる手順：「A」、「C」）」） |
| CALL-DEL-02 | 呼んでいる手順が 21 個以上（CALL-RANGE-04） | 20 個を並べ、「ほか 〈残りの数〉 個」を付ける |
| CALL-DEL-03 | 呼んでいる手順を消した後の `delete_procedure` | 消せる |
| CALL-DEL-04 | ない名前 | `procedure_not_found`（`procedure_in_use` より先） |

## 再生の振る舞い（条件の組み合わせの表）

| 番号 | 決まり | 振る舞い |
| --- | --- | --- |
| CALL-RUN-01 | 流す順 | `call_procedure` に来たら、呼ばれる手順の操作を先頭から順に実行し、終わったら呼ぶ側の次の操作に進む。呼ばれる手順の中にも呼び出しがあってよい。呼び出しは、始めに展開した一つの並びにして流す |
| CALL-RUN-02 | 画像 | 呼ばれる手順の中の `take_screenshot` の画像も、撮った順に結果に入れる |
| CALL-RUN-03 | 呼ばれる手順の中で止まった | 再生全体を止める。呼ぶ側の残りの操作は実行しない。呼び直さない・元に戻さない |
| CALL-RUN-04 | 読む | 始めに、手順の全体を一度だけ読む。途中で直された・名前を直された・消されたときも、始めに読んだ中身と名前で最後まで流す |
| CALL-RUN-05 | 始める前の確かめ | 実行する順に歩き、最初に当たった操作で、qata-agent を一度も呼ばずに `procedure_step_failed`。元の `code` は、操作の引数が誤り `invalid_arguments`、呼ぶ手順がない `procedure_not_found`、循環 `procedure_call_cycle`、大きすぎ `procedure_too_large`。一つの `call_procedure` では、ない・循環・深さの順に見る |
| CALL-RUN-06 | 実行する操作が 1000 個を超える（保存した後に手順が足されたなど） | 1001 個目の操作を含む、一番内側の `call_procedure`（呼び出しの中でなければ、その操作）が、道筋の最後の一段。元の `code` は `procedure_too_large` |
| CALL-RUN-07 | 結果の文字 | 「手順 〈指した手順の名前〉 を再生した（操作 〈その手順に書いた操作の個数〉 個）」 |
| CALL-RUN-08 | 再生する手順、または呼ぶ手順が保存先で読めない（CALL-CAUSE-07・08） | `internal_error`（`procedure_step_failed` ではない。操作は始まらない）。中身が決まりから外れた操作は CALL-RUN-05 |

## 止まったところの道筋（条件の組み合わせの表）

`procedure_step_failed` の二行目は、`run_procedure` で指した手順から止まった操作までの道筋。三行目からの元の説明は、止まった操作の元の説明のまま。

| 番号 | 条件 | 二行目 |
| --- | --- | --- |
| CALL-PATH-01 | 呼ばれる手順の中で止まった | 一段ごとに「手順 〈名前〉 の 〈番号〉 番目の操作（〈操作の名前〉）」を書き、` → ` でつなぎ、最後に「で止まった：〈元の code〉」。番号は手順ごとに 1 から数える。名前は始めに読んだ名前 |
| CALL-PATH-02 | 呼び出しのない手順で止まった | 一段だけ。0006 の形と同じ |
| CALL-PATH-03 | 始める前の確かめで止まった | 当たった操作までの道筋。ない手順を呼ぶ・循環する・深さを超える呼び出しは、その `call_procedure` の操作が最後の一段 |
| CALL-PATH-04 | 取り消しで止めたときのログ | 「取り消しにより再生を止めた（〈最後に終わった操作までの道筋〉の後）」。一つも終わらないうちは「0 番目の操作の後」 |

## 再生中の決まりとの関係（条件の組み合わせの表）

| 番号 | 条件 | 結果 |
| --- | --- | --- |
| CALL-BUSY-01 | 呼ばれる手順を再生している間 | 再生中のまま。呼び出しは `procedure_running` の断りを通らない。ほかのツールは `procedure_running` で断り、二行目の名前は `run_procedure` で指した手順の名前 |
| CALL-BUSY-02 | 呼ばれる手順の中の `wait` の途中で、呼ぶ側が取り消した | 待つのをやめ、次の操作に進まずに止め、再生中を解く（PLAY-STOP） |
| CALL-BUSY-03 | 再生中に、呼ばれる手順を `update_procedure`・`rename_procedure` で直す、`delete_procedure` する | 直すのは断らない（再生は始めに読んだ中身で流す）。消すのは、呼ばれている手順なら `procedure_in_use` |

## やり取り（シーケンス図）

番号：`CALL-SEQ-01`（呼ばれる手順を流す）、`CALL-SEQ-02`（呼ばれる手順の中で止まる）、`CALL-SEQ-03`（保存の確かめで断る）

```mermaid
sequenceDiagram
    participant C as MCP クライアント
    participant S as ProcedureService
    participant D as 保存先
    participant G as AgentClient

    C->>S: run_procedure A
    S->>D: 手順の全体を一度だけ読む
    S->>S: 実行する順に歩いて確かめる（CALL-RUN-05）
    alt CALL-SEQ-01 最後まで流せる
        loop 展開した並びの順に
            S->>G: 操作を実行（A の操作、B の操作、A の次の操作 …）
            G-->>S: 成功（画像は撮った順に覚える）
        end
        S-->>C: 「手順 A を再生した」と画像
    else CALL-SEQ-02 呼ばれる手順 B の中で止まる
        S->>G: B の 3 番目の操作
        G--xS: QataError
        S-->>C: procedure_step_failed、二行目に A → B の道筋。A の残りは実行しない
    end
    C->>S: create_procedure（呼び出しを含む）
    S->>S: 呼ぶ手順がある・循環しない・大きすぎない（CALL-CHECK）
    alt CALL-SEQ-03 断る
        S-->>C: procedure_not_found・procedure_call_cycle・procedure_too_large。保存しない
    end
```

## 失敗の原因

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| CALL-CAUSE-01 | 呼ぶ手順がない | 保存（CALL-CHECK-01） | `procedure_not_found` | 何番目の操作か、呼ぼうとした名前（手順の名前は載せてよい） |
| CALL-CAUSE-02 | 循環する | 保存（CALL-CHECK-02） | `procedure_call_cycle` | 何番目の操作か、循環する名前の並び |
| CALL-CAUSE-03 | 大きすぎる（深さ・個数） | 保存（CALL-CHECK-03〜05） | `procedure_too_large` | 超えた手順の名前と、深さか個数のどちらを超えたか |
| CALL-CAUSE-04 | 呼ばれている手順を消そうとした | `delete_procedure`（CALL-DEL-01） | `procedure_in_use` | 直接呼んでいる手順の名前 |
| CALL-CAUSE-05 | 始める前の確かめで当たった（引数・ない・循環・大きすぎ） | `run_procedure`（CALL-RUN-05・06） | `procedure_step_failed`。元の `code` は保存のときと同じ。一つも実行しない | 道筋と元の `code` |
| CALL-CAUSE-06 | 呼ばれる手順の中の操作が失敗した | `run_procedure`（CALL-RUN-03） | `procedure_step_failed`。元の `code` は、その操作を同じ名前のツールで呼んだときと同じ | 道筋と元の `code`・元の説明 |
| CALL-CAUSE-07 | 保存した呼び出しの先がない・操作の並びの形が違う・操作の並びが JSON として読めない（保存先が手で直されたなど）。その手順が「読めない手順」になる | 読むとき | `get_procedure`・`list_procedures` は `internal_error`（説明なし。PROC-CAUSE-05） | なし |
| CALL-CAUSE-08 | 読めない手順が一つあるときの、ほかのツール（作り方で手順の全体を読むので、広がり方を決める） | `create_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`・`run_procedure` | 関係のない手順は、今までどおり使える。`delete_procedure` は、読めない手順も消せる（呼ばれているかは見ない。ツールから直せるように）。読めない手順の `run_procedure`、読めない手順を呼ぶ手順の保存・再生は `internal_error`。読めない手順と同じ名前の `create_procedure` は `procedure_already_exists`。読めない手順の `update_procedure` は置き換えられる。深さと個数を数えるときは、読めない手順を 1 段・操作 1 個と数える。直す手順自身が読めなくても、自分を呼べば `procedure_call_cycle` | なし（読んだときに CALL-LOG-03 を出す） |

CALL-CAUSE-07・08 は、作り方（id で結ぶ）を選んだことで生まれた原因。ログには、秘密になるものを出さない（出すのは、手順の名前・道筋・`code` だけ）。

## ログ

| 番号 | 出来事 | レベル | 文 | 文脈 |
| --- | --- | --- | --- | --- |
| CALL-LOG-01 | 呼ばれる手順に入った・出た（`call_procedure` を境に。再生の中） | info | 「呼ばれる手順に入った（〈呼び出しの道筋〉）」「呼ばれる手順から出た（〈呼び出しの道筋〉）」。道筋は、呼び出しの操作までの一段ずつ | `procedure=<呼ばれる手順の名前>`（再生した手順の文脈の中で） |
| CALL-LOG-03 | 手順の全体を読んだとき、読めない手順があった（CALL-CAUSE-08。読むたびに一件ずつ） | warn | 保存先に読めない手順がある | `procedure=<名前>`（名前の決まりに合うときだけ） |
| CALL-LOG-02 | 保存の確かめで断った（CALL-CHECK-01〜05） | info | 保存の確かめで断った | `procedure=<保存する手順の名前>`、`code`。続けてツールの入口（`mcp/server.py`）が LOG-EVENT-03 も出す |

CALL-PATH-04 は、取り消しで止めたログの形（[logging.md](logging.md) の LOG-EVENT-21 を直したもの）。

## 要件の段への提案

* 保存の中の呼び出しは、操作の並びの JSON の中に、呼ぶ手順の id（`procedure_id`）を入れた形で持つ（[ADR 0017](../adr/0017-call-storage.md)）。表は増やさず、移行も要らない（今ある手順に呼び出しはない）
* CALL-CHECK-05：超えた手順が複数あるとき、名前のコードポイントの順で先のものを言うと仮に決めた。深さと個数の両方を超えるときは深さを言う
* CALL-RUN-06：個数を超えたときの道筋の最後の一段は、1001 個目の操作を含む一番内側の `call_procedure` と仮に決めた
* CALL-RANGE-04：呼んでいる手順の名前は 20 個まで並べ、残りは個数にすると仮に決めた（説明が際限なく長くならないように）
* 呼ばれる手順の中の取り消しの扱い（0007）は変えず、ログの「何番目の操作の後」だけを道筋の形にした
* 再生の前に、手順の全体（保存されたすべての手順）を一度に読む。手順が数百を超えるほど増えたら、届く手順だけを読む作りに替える

## 未決

なし
