# 手順のパラメータと渡す値

手順に、呼ばれるときに受け取る値（パラメータ）の名前と種類を決め、操作の引数にパラメータの参照 `{"parameter": 〈名前〉}` を書く。`run_procedure` と `call_procedure` に渡す値 `values` を足し、再生では参照を渡した値に置き換えてから確かめ、実行する。保存の中の呼び出しは [procedure-call.md](procedure-call.md)、再生は [procedure-run.md](procedure-run.md)。

関わる要件：0009（requirements/0009-procedure-values/qata-server.md）。0006〜0008 の振る舞いの上に足す
関わる契約：contracts/qata-server/mcp.md（パラメータと渡す値・`run_procedure`・`procedure_values_mismatch`）、contracts/schemas/procedure.schema.json（`parameters`・参照・`values` の形）

コード：`src/qata_server/procedures/parameters.py`（パラメータの形）、`references.py`（参照の確かめと置き換え）、`values.py`（渡す値の形と、合っているか）、`value_schema.py`（`inputSchema`）、`definition.py`（保存する手順を引数から作る）、`calls.py`（保存のときの確かめ）、`plan.py`（置き換えてから、始める前の確かめ）、`service.py`・`run.py`（再生）
テスト：`tests/procedures/test_parameters.py`、`tests/procedures/test_values_save.py`、`tests/procedures/test_values_run.py`、`tests/mcp/test_values_tools.py`、`tests/test_contract_values.py`、`tests/db/test_engine.py`

## 値の範囲の表

数えるのは Unicode の文字（コードポイント）。

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| VAL-RANGE-01 | `parameters` の個数 | 省くか、1〜20 個 | 1・20 は受け付ける。0（空の並び）・21 は受け付けない | `invalid_arguments`（VAL-DEF-02） |
| VAL-RANGE-02 | パラメータの `name` | `^[a-z][a-z0-9_]{0,31}$`（全体が合う） | `a`・32 文字は受け付ける。空・33 文字・`Key`・`1a`・末尾の改行は受け付けない | `invalid_arguments`（VAL-DEF-06） |
| VAL-RANGE-03 | パラメータの `type` | `string` か `integer` | ほかの文字・文字でないものは受け付けない | `invalid_arguments`（VAL-DEF-07） |
| VAL-RANGE-04 | パラメータの `description` | 省くか、0〜200 文字 | 200 は受け付ける。201・`null` は受け付けない | `invalid_arguments`（VAL-DEF-08） |
| VAL-RANGE-05 | 文字の値 | 0〜500 文字 | 空の文字・500 は受け付ける。501 は受け付けない | `invalid_arguments`（VAL-ARGS-03） |
| VAL-RANGE-06 | 整数の値 | 整数（小数の部分が 0 の数 `1.0` も。TAP-ARGS-05 と同じ）。真偽は整数にしない。大きさの範囲は、置き換えた先の操作の決まりで見る | `1.0`・負の数はここでは受け付ける。`1.5`・`true`・`null`・並びは受け付けない | `invalid_arguments`（VAL-ARGS-03） |
| VAL-RANGE-07 | 説明に並べる、合わないパラメータの名前 | 足りない・種類が違う・余るのそれぞれで 20 個まで | 21 個目からは「ほか 〈残りの数〉 個」 | 切る |

## パラメータの形（条件の組み合わせの表）

`create_procedure`・`update_procedure`。`description`（手順の）の後、`operations` の前に確かめる。番号の小さいパラメータから順に見て、一つのパラメータの中は上の行から。どれも `invalid_arguments`。説明は、`parameters` の中の誤りは「parameters の 〈番号〉 番目のパラメータ：」を頭に付ける。渡した値は載せない。

| 番号 | 条件 | 説明 |
| --- | --- | --- |
| VAL-DEF-01 | `parameters` が並びでない（`null` も） | 「parameters は、パラメータの並びで渡す」 |
| VAL-DEF-02 | 0 個か 21 個以上 | 「parameters は、1〜20 個にする」 |
| VAL-DEF-03 | パラメータがオブジェクトでない | 「name と type を持つオブジェクトで渡す」 |
| VAL-DEF-04 | `name`・`type`・`description` のほかの欄がある | 「取らない欄：」に名前を並べたもの |
| VAL-DEF-05 | `name`・`type` のどちらかがない | 「欄 〈名前〉 が要る」 |
| VAL-DEF-06 | `name` が文字でない・決まりに合わない | 「name は、英小文字で始め、英小文字・数字・_ だけの 1〜32 文字にする」 |
| VAL-DEF-07 | `type` が `string`・`integer` でない | 「type は、string か integer にする」 |
| VAL-DEF-08 | `description` が文字でない・201 文字以上 | 「description は、200 文字までの文字で渡す」 |
| VAL-DEF-09 | 前のパラメータと同じ `name`（番号は後のほうを言う） | 「name が、前のパラメータと重なっている」 |
| VAL-DEF-10 | すべて正しい（どの操作からも参照しないパラメータがあってもよい） | 受け付ける。並びは書いたとおり |

## 参照の確かめ（条件の組み合わせの表）

手順の中の操作を確かめるとき、`operation` と `arguments` の形（PROC-ARGS-09〜13）の後、引数の値（PROC-ARGS-14）の前に見る。引数は書いた順に見る。参照を書ける場所は `press_key` の `key`・`tap_screen` の `x` と `y`・`wait` の `milliseconds`・`call_procedure` の `values` の値だけ。書ける場所では、オブジェクトの値はすべて参照のつもりとして見る。ほかの場所では、`parameter` の欄を持つオブジェクトを参照とみなす。どれも `invalid_arguments`。説明は「operations の 〈番号〉 番目の操作：」を頭に付ける。参照したパラメータの名前は、名前の決まりに合うときだけ「（参照したパラメータ：〈名前〉）」と載せる。

| 番号 | 条件 | 説明 |
| --- | --- | --- |
| VAL-REF-01 | 書けない場所に参照がある（`take_screenshot` の引数、`call_procedure` の `name`、操作が取らない欄） | 「〈欄〉 には、パラメータの参照を書けない」 |
| VAL-REF-02 | 参照の形が違う（`parameter` のほかの欄がある、`parameter` がない、名前が決まりに合わない） | 「〈欄〉 の参照は、parameter（パラメータの名前）の欄だけを持つ形にする」 |
| VAL-REF-03 | その手順の `parameters` にない名前を参照する | 「〈欄〉 が参照するパラメータが、この手順の parameters にない」 |
| VAL-REF-04 | `press_key`・`tap_screen`・`wait` で、参照するパラメータの種類が違う（`key` は `string`、ほかは `integer`） | 「〈欄〉 には 〈種類〉 のパラメータを参照する」 |
| VAL-REF-05 | `call_procedure` の `values` の参照 | 形（VAL-REF-02）とあるか（VAL-REF-03）だけを見る。種類は保存の確かめ（VAL-MATCH） |
| VAL-REF-06 | 参照が正しい | 参照でない残りの引数を、今の決まり（PROC-ARGS-14・WAIT-ARGS・CALL-ARGS）で確かめる |

## 渡す値の形（条件の組み合わせの表）

`run_procedure` の `values` と `call_procedure` の `values`。上の行から順に見て、`values` の中は書いた順に一つずつ。どれも `invalid_arguments`。渡した値と、決まりに合わないキーは、説明に載せない。

| 番号 | 条件 | 説明 |
| --- | --- | --- |
| VAL-ARGS-01 | `values` がオブジェクトでない（`null`・並び・文字） | 「values は、パラメータの名前をキーにしたオブジェクトで渡す」 |
| VAL-ARGS-02 | キーが、パラメータの名前の決まりに合わない | 「values のキーは、パラメータの名前にする」 |
| VAL-ARGS-03 | 値が、500 文字までの文字でも整数でもない（`call_procedure` では参照でもない） | 「values のパラメータ 〈名前〉 の値は、500 文字までの文字か整数で渡す」（`call_procedure` では「…か整数か、パラメータの参照で渡す」） |
| VAL-ARGS-04 | `run_procedure` の値が参照（オブジェクト） | VAL-ARGS-03 と同じ（参照は受け付けない） |
| VAL-ARGS-05 | 省いた・`{}`・すべて正しい | 受け付ける。省くのは `{}` と同じ。パラメータと合うかは VAL-MATCH |

`run_procedure` の引数は、`name`・`values` のほかの引数（「run_procedure が取らない引数：…」）→ `name` がない → `name` が文字でない（PROC-ARGS-16〜19）→ `values`（VAL-ARGS-01〜04）の順に見る。

## 渡す値が合っているか（条件の組み合わせの表）

呼ぶ手順のパラメータと、渡す値を比べる。参照は、参照する呼ぶ側のパラメータの種類で比べる。合わないものは、`procedure_values_mismatch` で、説明は「手順 〈呼ぶ手順の名前〉 の parameters と values が合わない（足りない：〈名前〉、種類が違う：〈名前〉、余る：〈名前〉）」。当たったものだけを、この順で全部書く。足りない・種類が違うはパラメータの順、余るは `values` に書いた順。

| 番号 | 足りない値 | 種類の違う値 | 余る値 | 結果 |
| --- | --- | --- | --- | --- |
| VAL-MATCH-01 | なし | なし | なし | 合っている（パラメータのない手順に、`values` なし・`{}` も） |
| VAL-MATCH-02 | あり | なし | なし | 「足りない：…」 |
| VAL-MATCH-03 | なし | あり（`string` に整数、`integer` に文字） | なし | 「種類が違う：…」 |
| VAL-MATCH-04 | なし | なし | あり（パラメータのない手順に値を渡すのも） | 「余る：…」 |
| VAL-MATCH-05 | 二つ以上が同時にある | | | 当たったものを「、」でつないで全部書く |
| VAL-MATCH-06 | 参照を渡し、参照する呼ぶ側のパラメータの種類が違う | | | 「種類が違う：…」（呼ばれる側の名前） |

## 保存のとき（条件の組み合わせの表）

| 番号 | 決まり | 振る舞い |
| --- | --- | --- |
| VAL-SAVE-01 | 確かめる順 | 形と引数（`invalid_arguments`。VAL-DEF・VAL-REF・VAL-ARGS もここ）→ `procedure_already_exists`・`procedure_not_found` → 0008 の確かめ（CALL-CHECK-01〜05）→ `procedure_values_mismatch`。最初に当たったものだけを返し、保存しない・今ある手順も変えない |
| VAL-SAVE-02 | 合わない `call_procedure` が二つ以上 | 番号の小さい操作を言う：「operations の 〈番号〉 番目の操作：」に VAL-MATCH の説明を続ける |
| VAL-SAVE-03 | 呼ばれる手順を直して、呼んでいる手順の `values` と合わなくなる | 断らずに保存する（呼んでいる手順は見ない） |
| VAL-SAVE-04 | 呼ばれる手順の直しと、呼ぶ手順の保存が同時 | 呼ぶ手順の確かめと保存の間に、呼ぶ先のパラメータは変わらない（CALL-SAVE-01 の順番待ち） |
| VAL-SAVE-05 | `get_procedure` | 保存したとおりの `parameters`（並びも、`description` を省いたかも）と参照と `values` を返す。欄の順は `name`・`description`・`parameters`・`operations`。`parameters` を省いて保存したものは出さない |
| VAL-SAVE-06 | `update_procedure` で `parameters` を省く | パラメータのない手順になる（今のパラメータは残さない） |
| VAL-SAVE-07 | `list_procedures` | 今の形のまま（パラメータは出さない） |
| VAL-SAVE-08 | 起動し直し・`rename_procedure` | パラメータ・参照・`values` はそのまま。呼ばれる手順の名前を直しても、`values` は残る |
| VAL-SAVE-09 | 保存先の `parameters` の中身が形に合わない・JSON として読めない（手で直されたなど） | その手順は「読めない手順」（CALL-CAUSE-07・08 と同じ） |

## 再生のとき（条件の組み合わせの表）

| 番号 | 状況 | 結果 |
| --- | --- | --- |
| VAL-RUN-01 | 引数の形の誤り（VAL-ARGS） | `invalid_arguments`。再生中かどうかより先 |
| VAL-RUN-02 | 再生中 | `procedure_running`。手順があるか・値が合うかより先（PLAY-STATE-07） |
| VAL-RUN-03 | 手順がない | `procedure_not_found`。再生中を作らない |
| VAL-RUN-04 | `values` が、再生する手順のパラメータと合わない | `procedure_values_mismatch`（VAL-MATCH の説明）。再生中を作らず、qata-agent を呼ばない |
| VAL-RUN-05 | 合っている | 再生中にして、すべての参照を渡す値に置き換えた後の操作で、始める前の確かめ（RUN-CHECK・CALL-RUN-05）をする。すべて通れば実行する |
| VAL-RUN-06 | `call_procedure` の `values` が、呼ばれる手順の今のパラメータと合わない | `procedure_step_failed`、元の `code` は `procedure_values_mismatch`、道筋の最後の一段はその `call_procedure`。ない・循環・深さの後に見る。一つも実行しない |
| VAL-RUN-07 | 置き換えた後の値が、操作の決まりに合わない（一覧にないキー、負の座標、1〜60000 の外の `wait`） | `procedure_step_failed`、元の `code` は `invalid_arguments`。説明に、同じ名前の操作の説明と、次の行に「パラメータの値を使った欄：〈欄〉（パラメータ 〈名前〉）」。一つも実行しない |
| VAL-RUN-08 | `press_key` の `key`・`tap_screen` の `x` と `y`・`wait` の `milliseconds` の参照 | 渡した値で実行する（書いたとおりの値と同じ振る舞い） |
| VAL-RUN-09 | 呼ぶ側のパラメータを、二段・三段の呼び出しで渡していく | 一番内側の操作に、一番外で渡した値が届く。呼ぶ側のパラメータは、`values` で渡したものだけが呼ばれる手順に届く |
| VAL-RUN-10 | 同じ手順を、違う `values` で二回呼ぶ | 呼び出しごとの値で置き換える |
| VAL-RUN-11 | 再生の途中で、手順が直される | 渡す値と中身は、始めに一度だけ決まった（読んだ）もので流す |
| VAL-RUN-12 | 最後まで実行できた | 「手順 〈名前〉 を再生した（操作 〈個数〉 個）」。渡した値は入れない |

## 渡した値の出し方（条件の組み合わせの表）

「渡した値」は、`run_procedure` の `values` と、`call_procedure` の `values` で渡って参照に置き換わった値のすべて。参照を一つでも置き換えた操作では、その操作の引数の値を一つも出さない。値を出していた場所では、代わりに「（渡した値）」と書く。

| 番号 | 場所 | 振る舞い |
| --- | --- | --- |
| VAL-HIDE-01 | エラーの説明（引数の誤り・値が合わない・置き換えた後の値の誤り） | 値を載せない。載せるのはパラメータの名前と欄の名前だけ |
| VAL-HIDE-02 | 待つときのログ（LOG-EVENT-20） | 「待つ（（渡した値） ミリ秒）」 |
| VAL-HIDE-03 | qata-agent に頼むときのログ（LOG-EVENT-07・08） | 「qata-agent にキーを押させる：（渡した値）」「qata-agent にタップさせる：((渡した値), (渡した値))」の形 |
| VAL-HIDE-04 | qata-agent が、送った値と違う値を返したとき（AGT-PRESS・AGT-TAP）の説明とログ | 送った値は「（渡した値）」 |
| VAL-HIDE-05 | 値を置き換えた操作で、予期しない例外 | ログに例外の文とスタックを出さず、例外の型の名前だけを出す（文に値が入りうるため） |
| VAL-HIDE-06 | qata-agent が返したエラーの説明（`detail`） | そのまま通す。契約の qata-agent は、受けた要求の中身を `detail` に入れない（制限事項。「要件の段への提案」） |

## ツールの一覧（tools/list）

| 番号 | 項目 | 返すもの |
| --- | --- | --- |
| VAL-LIST-01 | `create_procedure`・`update_procedure` の `inputSchema` | 契約の `procedure.schema.json` の `$ref`・`$defs` を開いた形。`parameters` と、参照を書ける場所の形が入る |
| VAL-LIST-02 | `run_procedure` の `inputSchema` | 契約の mcp.md のとおり（`name` と、省ける `values`） |
| VAL-LIST-03 | ほかのツールの `inputSchema` | 変えない |
| VAL-LIST-04 | `description` | `create_procedure`・`update_procedure` に、パラメータと参照と `values`、`procedure_values_mismatch`。`run_procedure` に、パラメータのある手順は `values` で値を渡すこと |

## やり取り（シーケンス図）

番号：`VAL-SEQ-01`（置き換えて流せる）、`VAL-SEQ-02`（値が合わずに断る）、`VAL-SEQ-03`（始める前の確かめで止まる）

```mermaid
sequenceDiagram
    participant C as MCP クライアント
    participant S as ProcedureService
    participant D as 保存先
    participant G as AgentClient

    C->>S: run_procedure（name、values。形を確かめた後）
    S->>S: 再生中なら procedure_running
    S->>D: 手順の全体を一度だけ読む（間にほかの呼び出しを入れない）
    alt VAL-SEQ-02 values がパラメータと合わない
        S-->>C: procedure_values_mismatch。再生中にしない
    else 合っている
        S->>S: 再生中にして、参照を値に置き換えながら、実行する順に確かめる
        alt VAL-SEQ-03 置き換えた後の値・呼び出しの values が合わない
            S-->>C: procedure_step_failed（道筋）。qata-agent は呼ばない
        else VAL-SEQ-01
            S->>G: 置き換えた後の操作を順に実行
            S-->>C: 「手順 〈名前〉 を再生した」
        end
    end
```

## 失敗の原因

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| VAL-CAUSE-01 | パラメータ・参照の形の誤り | `create_procedure`・`update_procedure` | `invalid_arguments`（VAL-DEF・VAL-REF） | 何番目のパラメータ（操作）か、欄の名前、参照したパラメータの名前 |
| VAL-CAUSE-02 | `values` の形の誤り | `create_procedure`・`update_procedure`・`run_procedure` | `invalid_arguments`（VAL-ARGS） | どのパラメータの値がどう誤っているか。渡した値は分からない |
| VAL-CAUSE-03 | `call_procedure` の `values` が呼ぶ手順のパラメータと合わない | `create_procedure`・`update_procedure` | `procedure_values_mismatch`（VAL-SAVE-02） | 何番目の操作か、呼ぶ手順の名前、合わないパラメータの名前と理由 |
| VAL-CAUSE-04 | `run_procedure` の `values` が合わない | `run_procedure` | `procedure_values_mismatch`（VAL-RUN-04） | 手順の名前、合わないパラメータの名前と理由 |
| VAL-CAUSE-05 | 呼ばれる手順が後で直され、保存してある `values` と合わない | `run_procedure` の始める前の確かめ | `procedure_step_failed`（`procedure_values_mismatch`。VAL-RUN-06） | 道筋と、合わないパラメータの名前 |
| VAL-CAUSE-06 | 置き換えた後の値が操作の決まりに合わない | 同上 | `procedure_step_failed`（`invalid_arguments`。VAL-RUN-07） | 道筋と、どのパラメータの値か |
| VAL-CAUSE-07 | 保存先の `parameters` が読めない | 読むとき | `internal_error`（VAL-SAVE-09） | なし |

ログは、保存の確かめで断ったこと（CALL-LOG-02 と同じ）と、`run_procedure` を値が合わずに断ったこと（LOG-EVENT-23）。

## 要件の段への提案

* VAL-DEF・VAL-REF・VAL-ARGS・VAL-MATCH：説明の文面を仮に決めた。足りない・種類が違う・余るがいくつも当たるときは全部言う（呼ばれる手順のパラメータの名前を直したとき、足りないと余るの両方が見えるように）。名前はそれぞれ 20 個まで
* VAL-RUN-07：置き換えた後の値が合わないときは、どの欄がどのパラメータの値かを二行目以降に足すと仮に決めた
* VAL-HIDE：値を置き換えた操作では、置き換えていない引数の値も合わせて伏せると仮に決めた（欄ごとに分けると抜けやすいため）
* VAL-HIDE-05：値を置き換えた操作の予期しない例外は、スタックを出さないと仮に決めた（原因を追う手がかりは減る）
* VAL-HIDE-06：qata-agent の説明（`detail`）は通す。また、qata-agent の側のログには、押したキー・タップした位置が今のとおり残りうる（qata-agent は変えない決まりのため）。渡した値を端末のログにも残さないなら、qata-agent と契約の話になる
* VAL-SAVE-09：保存先の `parameters` が壊れた手順は、操作の並びが壊れた手順と同じ扱いにした
* VAL-RUN-02〜04：「再生中か → 手順があるか → 値が合うか」を、再生中を作る前に、間を空けずに確かめる作りにした（[ADR 0019](../adr/0019-check-before-playing.md)）。このため、ない名前の `run_procedure` も、再生中を作らなくなった（0007 では、手順を読む短い間だけ再生中になった）

## 未決

なし
