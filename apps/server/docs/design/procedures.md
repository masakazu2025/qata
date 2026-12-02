# 手順の保存（作る・一覧する・読む・直す・消す）

MCP のツール `create_procedure`・`list_procedures`・`get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`。名前を付けた操作の並び（手順）を、qata-server の保存先に持つ。作る・直す・名前を直す・消すは、REST からも同じ中身を呼ぶ（[rest-write.md](rest-write.md)）。再生（`run_procedure`）は [procedure-run.md](procedure-run.md)、保存先の場所と形は [procedure-store.md](procedure-store.md)。

関わる要件：0006（requirements/0006-procedures/qata-server.md）、0007（requirements/0007-wait-and-busy/qata-server.md。`wait`）、0009（requirements/0009-procedure-values/qata-server.md。パラメータは [procedure-values.md](procedure-values.md)）
関わる契約：contracts/qata-server/mcp.md（手順のツールとエラーの code）、contracts/schemas/procedure.schema.json（手順の形）、contracts/schemas/key-name.schema.json・screen-position.schema.json（操作の引数）

コード：`src/qata_server/mcp/tools/procedures.py`・`procedure_by_name.py`（ツール）、`src/qata_server/procedures/`（`model.py` 値と引数の規則、`schema.py` ツールの `inputSchema`、`service.py` 一つの振る舞い、`storage.py` 保存先の型、`store.py` 保存）、`src/qata_server/operations/execute.py`（操作の引数の確かめ）
テスト：`tests/mcp/test_procedures.py`、`tests/procedures/`、`tests/db/`、`tests/test_contract_procedures.py`

## 手順の形（値の範囲の表）

形の正は契約の `procedure.schema.json`。ここは、qata-server が確かめる範囲を並べたもの。数えるのは Unicode の文字（コードポイント）。

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| PROC-RANGE-01 | `name` の長さ | 1〜64 文字 | 1 文字・64 文字は受け付ける。0 文字・65 文字は受け付けない | `invalid_arguments`（PROC-ARGS-04） |
| PROC-RANGE-02 | `name` の文字 | 前後に空白（改行・全角の空白を含む）を置かない。制御文字（`U+0000`〜`U+001F`・`U+007F`）と `/` を入れない。中の空白（` ` や全角の空白）はよい | 先頭か末尾の空白、`\n`・`\t`・`/` は受け付けない。中の空白は受け付ける | `invalid_arguments`（PROC-ARGS-04） |
| PROC-RANGE-03 | `name` の比べ方 | 書いたとおりの文字で比べる。大文字と小文字は別の名前。Unicode の正規化はしない（`é` の一文字と `e` に結合記号は別の名前） | なし | 別の名前として扱う |
| PROC-RANGE-04 | `description` の長さ | 省くか、0〜500 文字 | 500 文字は受け付ける。501 文字は受け付けない。空の文字は受け付け、説明のない手順と区別して保存する | `invalid_arguments`（PROC-ARGS-06） |
| PROC-RANGE-05 | `operations` の個数 | 1〜100 個 | 1 個・100 個は受け付ける。0 個・101 個は受け付けない | `invalid_arguments`（PROC-ARGS-08） |
| PROC-RANGE-06 | 説明に載せる欄の名前 | 一つ 40 文字・5 個まで（[tap-screen.md](tap-screen.md) の TAP-RANGE-01・02 と同じ関数） | 同じ | 切る |
| PROC-RANGE-07 | 説明に載せる手順の名前 | 名前の決まり（PROC-RANGE-01・02）に合うものだけ。合わない名前は載せない | なし | 載せずに、決まりに合わないことだけ書く（PROC-CAUSE-02） |

## 保存の状態遷移（状態 × 出来事）

状態は、ある名前の手順が「ない」か「ある」か。ツールで手順を指すのは名前だけで、名前は `rename_procedure` で直せる。手順ごとに変わらない id を中で持ち（[procedure-store.md](procedure-store.md) の STORE-DATA-02）、ツールには出さない。名前を直しても id は変わらない。

| 番号 | 状態 | 出来事 | 結果 | 次の状態 |
| --- | --- | --- | --- | --- |
| PROC-STATE-01 | ない | `create_procedure` | 保存して、「手順 〈名前〉 を保存した（操作 〈個数〉 個）」 | ある |
| PROC-STATE-02 | ある | `create_procedure` | `procedure_already_exists`。今ある手順は変えない | ある（前の中身のまま） |
| PROC-STATE-03 | ない | `get_procedure` | `procedure_not_found` | ない |
| PROC-STATE-04 | ある | `get_procedure` | 保存した `name`・`description`・`operations` の JSON。`description` を省いて保存したものは出さない | ある |
| PROC-STATE-05 | ない | `update_procedure` | `procedure_not_found`。作らない | ない |
| PROC-STATE-06 | ある | `update_procedure` | 説明と操作の並びを丸ごと置き換え、「手順 〈名前〉 を直した（操作 〈個数〉 個）」。`description` を省くと説明なしになる | ある（新しい中身） |
| PROC-STATE-07 | ない | `delete_procedure` | `procedure_not_found` | ない |
| PROC-STATE-08 | ある | `delete_procedure` | 消して、「手順 〈名前〉 を消した」。ほかの手順から呼ばれているときは消さずに `procedure_in_use`（CALL-DEL-01） | ない（呼ばれているときは、ある） |
| PROC-STATE-09 | 一つもない | `list_procedures` | `{"procedures": []}` | 変わらない |
| PROC-STATE-10 | いくつかある | `list_procedures` | 名前、説明（ないときは空の文字）、操作の個数を、名前のコードポイントの順に | 変わらない |
| PROC-STATE-12 | ない | `rename_procedure`（今の名前がない） | `procedure_not_found`。作らない | ない |
| PROC-STATE-13 | ある（`new_name` の手順はない） | `rename_procedure` | 名前だけを `new_name` に直し、中身（説明・操作の並び）と id は変えない。「手順 〈名前〉 の名前を 〈新しい名前〉 に直した」 | `new_name` の手順がある（今の名前は、ない） |
| PROC-STATE-14 | ある | `rename_procedure`（`new_name` が今の名前と同じ） | 何も変えず、PROC-STATE-13 と同じ文字を返す | 変わらない |
| PROC-STATE-15 | ある（`new_name` の手順もある） | `rename_procedure` | `procedure_already_exists`。どちらの手順も変えない | 変わらない |
| PROC-STATE-11 | ない | 同じ名前の `create_procedure` が同時に二つ | 片方だけ保存され、もう片方は `procedure_already_exists`（どちらが残るかは決めない） | ある |

保存の失敗（PROC-CAUSE-04）は、どの状態でも、保存しかけたものを残さず、状態を変えない。`run_procedure` の列は [procedure-run.md](procedure-run.md)。

## やり取り（シーケンス図）

番号：`PROC-SEQ-01`（作れる）、`PROC-SEQ-02`（同じ名前がある）、`PROC-SEQ-03`（引数が誤っている）、`PROC-SEQ-04`（保存に失敗する）

```mermaid
sequenceDiagram
    participant C as MCP クライアント
    participant T as create_procedure
    participant S as ProcedureService
    participant D as 保存先（SQLite）

    C->>T: tools/call create_procedure {name, description, operations}
    T->>T: 手順の形と操作の引数を確かめる（PROC-ARGS）
    alt PROC-SEQ-01 作れる
        T->>S: create(手順)
        S->>D: 挿入（名前が主キー）
        D-->>S: 保存した
        S-->>T: 保存した
        T-->>C: content: [text「手順 名前 を保存した（操作 3 個）」]
    else PROC-SEQ-02 同じ名前がある
        S->>D: 挿入
        D--xS: 主キーの重なり
        S-->>T: QataError(procedure_already_exists)
        T-->>C: isError, "procedure_already_exists\n..."（今ある手順は変えない）
    else PROC-SEQ-03 引数が誤っている
        T-->>C: isError, "invalid_arguments\n..."（保存しない）
    else PROC-SEQ-04 保存に失敗する
        S->>D: 挿入
        D--xS: 書けない・壊れているなど
        S-->>T: 例外（QataError でない）。書きかけは取り消す
        T-->>C: isError, "internal_error"（説明なし。様子はログに出す）
    end
```

`update_procedure`・`delete_procedure`・`get_procedure` も同じ流れで、ない名前のとき `procedure_not_found` になる。

## ツールの一覧（tools/list）

| 番号 | 項目 | 返すもの |
| --- | --- | --- |
| PROC-LIST-01 | ツール | 手順のツール七つが、`take_screenshot`・`press_key`・`tap_screen` と並んである。三つの `inputSchema` は変えない（`wait` は、`create_procedure`・`update_procedure` の中だけ。WAIT-LIST） |
| PROC-LIST-02 | `create_procedure`・`update_procedure` の `inputSchema` | 契約の `procedure.schema.json` の `$ref`（`key-name.schema.json`・`screen-position.schema.json`）を開いて一つの形にしたもの。`$schema`・`$id`・`title`・`description`（契約の説明の欄）・`$defs`（開いた後は要らない）は除き、キーの名前の `enum` は契約の一覧と同じ名前を同じ順で入れる。コードに持ち、テストで契約のファイルを開いた形と突き合わせる |
| PROC-LIST-03 | `list_procedures` の `inputSchema` | 引数なし。`take_screenshot` と同じ |
| PROC-LIST-04 | `get_procedure`・`delete_procedure` の `inputSchema` | `{"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"], "additionalProperties": false}`（`run_procedure` は VAL-LIST-02） |
| PROC-LIST-05 | `description` | 契約が決めた意味のこと。`create_procedure` は、ツールで手順を指すのは名前だけで名前は `rename_procedure` で直せること、書ける操作の名前と引数（`take_screenshot`・`press_key`・`tap_screen`は同じ名前のツールと同じ。`wait` は同じ名前のツールのない手順の中だけの操作で、決めた時間だけ待つ）。`update_procedure` は、名前は変えず（`rename_procedure` で直す）、説明と操作の並びを丸ごと置き換え、説明を省くと説明のない手順になること。`rename_procedure` は、名前だけを直して中身は変えないこと、同じ名前なら何も変えないこと、ない名前・新しい名前がもうあるときのエラー。`run_procedure` は、先頭から順に実行して失敗したらそこで止まること、止まったときはそれまでの操作は実行済みで元に戻さないこと、再生中はほかの `run_procedure` と三つのツールを断ること。`take_screenshot`・`press_key`・`tap_screen` は、再生中は `procedure_running` で断ること（[playback.md](playback.md)）。ほかの手順のツールは再生中も断らない |
| PROC-LIST-06 | `rename_procedure` の `inputSchema` | 契約の mcp.md のとおり `{"type": "object", "properties": {"name": {"type": "string"}, "new_name": 〈契約の procedure.schema.json の name と同じ形〉}, "required": ["name", "new_name"], "additionalProperties": false}`。コードに持ち、テストで契約のファイルと突き合わせる |

## 引数（条件の組み合わせの表）

MCP の SDK は引数を `inputSchema` で確かめないので、ツールの中で確かめる。上の行から順に見て、最初に当たった行で決める。どの `invalid_arguments` でも、保存も再生もしない。渡した値は説明に載せない（欄の名前と誤り方だけ）。

### `create_procedure`・`update_procedure`

| 番号 | 条件 | 結果（`invalid_arguments` の二行目） |
| --- | --- | --- |
| PROC-ARGS-01 | `name`・`description`・`parameters`・`operations` のほかの引数がある | 「〈ツール名〉 が取らない引数：」に名前を並べたもの（PROC-RANGE-06） |
| PROC-ARGS-02 | `name`・`operations` のどちらか、または両方がない（`arguments` を省く・`null`・`{}` も） | 「〈ツール名〉 には引数 〈名前〉 が要る」 |
| PROC-ARGS-03 | `name` が文字でない | 「name は、文字で渡す」 |
| PROC-ARGS-04 | `name` が名前の決まりに合わない（PROC-RANGE-01・02） | 「name は、1〜64 文字で、前後に空白を置かず、制御文字と / を入れない」 |
| PROC-ARGS-05 | `description` が文字でない（`null` も） | 「description は、文字で渡す」 |
| PROC-ARGS-06 | `description` が 501 文字以上 | 「description は、500 文字までにする」 |
| PROC-ARGS-07 | `operations` が並びでない | 「operations は、操作の並びで渡す」 |
| PROC-ARGS-08 | `operations` が 0 個か 101 個以上 | 「operations は、1〜100 個にする」 |
| PROC-ARGS-09 | 並びの中に、オブジェクトでないものがある | 「operations の 〈番号〉 番目の操作：operation と arguments を持つオブジェクトで渡す」 |
| PROC-ARGS-10 | 操作に、`operation`・`arguments` のほかの欄がある | 「operations の 〈番号〉 番目の操作：取らない欄：」に名前を並べたもの |
| PROC-ARGS-11 | 操作に、`operation`・`arguments` のどちらかがない | 「operations の 〈番号〉 番目の操作：欄 〈名前〉 が要る」 |
| PROC-ARGS-12 | `operation` が文字でない、または五つの名前のどれでもない | 「operations の 〈番号〉 番目の操作：operation は、take_screenshot・press_key・tap_screen・wait・call_procedure のどれかにする」 |
| PROC-ARGS-13 | `arguments` がオブジェクトでない | 「operations の 〈番号〉 番目の操作：arguments は、オブジェクトで渡す」 |
| PROC-ARGS-14 | `arguments` が、同じ名前のツールの引数の決まりに合わない（取らない引数・ない・型・範囲・キーの名前が一覧にない・`take_screenshot` に引数がある）。`wait` は [wait.md](wait.md) の WAIT-ARGS、`call_procedure` は [procedure-call.md](procedure-call.md) の CALL-ARGS | 「operations の 〈番号〉 番目の操作：」に、同じ名前のツールが返す説明（[press-key.md](press-key.md) の KEY-ARGS・[tap-screen.md](tap-screen.md) の TAP-ARGS）。`take_screenshot` は「take_screenshot は引数を取らない：〈名前〉」 |
| PROC-ARGS-15 | すべて正しい | 保存する（PROC-STATE-01・06）。`1.0` のように小数の部分が 0 の座標は整数として受ける（TAP-ARGS-05 と同じ） |

`parameters` は `description` の後、`operations` の前に確かめる（VAL-DEF）。操作の中の参照は、PROC-ARGS-13 の後、14 の前に確かめる（VAL-REF）。

操作がいくつも誤っているときは、番号の小さい操作を先に言う。一つの操作の中では、PROC-ARGS-09〜14 の順。

### `get_procedure`・`delete_procedure`・`run_procedure`

`run_procedure` は、ほかに `values` を取る（[procedure-values.md](procedure-values.md) の「渡す値の形」）。

| 番号 | 条件 | 結果 |
| --- | --- | --- |
| PROC-ARGS-16 | `name` のほかの引数がある | `invalid_arguments`「〈ツール名〉 が取らない引数：…」 |
| PROC-ARGS-17 | `name` がない | `invalid_arguments`「〈ツール名〉 には引数 name が要る」 |
| PROC-ARGS-18 | `name` が文字でない | `invalid_arguments`「name は、文字で渡す」 |
| PROC-ARGS-19 | `name` が文字 | 保存先を引く。決まりに合わない名前の手順はないので `procedure_not_found`（PROC-CAUSE-02）。長さの上限は確かめない（載せないため） |

### `list_procedures`

| 番号 | 条件 | 結果 |
| --- | --- | --- |
| PROC-ARGS-20 | 引数がある | `invalid_arguments`「list_procedures は引数を取らない：〈名前〉」 |

### `rename_procedure`

上の行から順に見る。

| 番号 | 条件 | 結果 |
| --- | --- | --- |
| PROC-ARGS-21 | `name`・`new_name` のほかの引数がある | `invalid_arguments`「rename_procedure が取らない引数：…」 |
| PROC-ARGS-22 | `name`・`new_name` のどちらか、または両方がない | `invalid_arguments`「rename_procedure には引数 〈名前〉 が要る」 |
| PROC-ARGS-23 | `name`・`new_name` のどちらかが文字でない | `invalid_arguments`「〈欄〉 は、文字で渡す」 |
| PROC-ARGS-24 | `new_name` が名前の決まりに合わない（PROC-RANGE-01・02） | `invalid_arguments`「new_name は、1〜64 文字で、前後に空白を置かず、制御文字と / を入れない」。`name` は決まりを確かめない（PROC-ARGS-19 と同じ） |

## 結果の形（条件の組み合わせの表）

| 番号 | どんなとき | `isError` | `content` |
| --- | --- | --- | --- |
| PROC-FORM-01 | 作れた・直せた・名前を直せた・消せた | `false` | 文字を一つだけ。PROC-STATE-01・06・08・13・14 の文 |
| PROC-FORM-02 | `list_procedures` | `false` | 文字を一つだけ。JSON `{"procedures": [{"name", "description", "operation_count"}, ...]}`。字下げは 2 文字、日本語はそのまま（`\u` にしない）。`description` は、ないときは空の文字 |
| PROC-FORM-03 | `get_procedure`（説明あり） | `false` | 文字を一つだけ。`{"name", "description", "operations"}` の JSON（パラメータがあれば `operations` の前に `parameters`。VAL-SAVE-05）。欄の順はこのとおり。操作の中は `operation`・`arguments` の順 |
| PROC-FORM-04 | `get_procedure`（説明なしで保存したもの） | `false` | PROC-FORM-03 から `description` の欄を除いたもの。空の文字で保存したものは、`description` を空の文字で出す |
| PROC-FORM-05 | 失敗した | `true` | 文字を一つだけ。一行目に `code`、二行目から説明（[take-screenshot.md](take-screenshot.md) の SHOT-FORM と同じ） |

## 失敗の原因

原因ごとの表。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| PROC-CAUSE-01 | 引数が誤っている | 呼ばれたとき | `invalid_arguments`（PROC-ARGS の各行）。保存しない | どの欄がどう誤っているか。操作の誤りは何番目か。渡した値は分からない |
| PROC-CAUSE-02 | その名前の手順がない（決まりに合わない名前も） | `get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`・`run_procedure` | `procedure_not_found`。説明は「手順 〈名前〉 がない」。決まりに合わない名前のときは名前を載せず、「その名前の手順はない（名前の決まりに合わない）」 | 名前の手順がないこと。名前は呼んだ側が渡した値（決まりに合うときだけ載せる） |
| PROC-CAUSE-03 | 同じ名前の手順がもうある | `create_procedure`、`rename_procedure`（`new_name`） | `procedure_already_exists`。説明は「手順 〈名前〉 がもうある」（`rename_procedure` では新しい名前）。今ある手順は変えない | 同じ名前があること |
| PROC-CAUSE-04 | 保存に失敗した（ファイルに書けない・壊れている・ディスクがいっぱいなど） | 保存先 | `internal_error`（説明なし）。書きかけは取り消す（トランザクション）。様子はログに出す | なし |
| PROC-CAUSE-05 | 保存した中身が読めない（保存先の中身が手で直されたなど） | `get_procedure`・`list_procedures`。ほかのツールへの広がりは CALL-CAUSE-08 | `internal_error`（説明なし）。様子はログに出す | なし |
| PROC-CAUSE-06 | ほかのどれでもない例外 | どこでも | `internal_error` | なし |

PROC-CAUSE-04・05 は、要件にも契約にもなく、保存先に SQLite を選んだことで生まれた原因。ログ：ツールが呼ばれたこと・返した `code` は [logging.md](logging.md) の LOG-EVENT-01〜04。保存・直す・消すは LOG-EVENT-09〜11・18。呼び出しの確かめと消すときの断りは [procedure-call.md](procedure-call.md) の CALL-CAUSE。

## 要件の段への提案

* PROC-ARGS-04・PROC-RANGE-02：名前の前後の空白は、契約の `pattern` の `\s`（JSON Schema が使う ECMAScript の空白。改行・全角の空白・`U+FEFF` を含む）に合わせて断る。制御文字の範囲は `U+0000`〜`U+001F` と `U+007F` だけ（`U+0080`〜`U+009F` は断らない）と仮に決めた。契約の `pattern` のとおり
* PROC-ARGS-09〜14：操作の誤りの文は、操作の番号を頭に付け、中は同じ名前のツールの説明をそのまま使うと仮に決めた。いくつも誤っているときに先に言う順（番号の小さい操作、中は PROC-ARGS-09〜14 の順）も仮に決めた
* SHOT-ARGS-03（[take-screenshot.md](take-screenshot.md)）：手順の中の `take_screenshot` と同じ関数にしたので、`take_screenshot` のツールに渡した引数の名前も、一つ 40 文字・5 個までに切る（6 個以上は「ほか 〈残りの数〉 個」）。ツールとしての振る舞いを、長い名前のときだけ変えた（表と、テスト `test_screenshot_argument_names_are_cut` を直した）
* PROC-STATE-13〜15：`rename_procedure` で `new_name` が今の名前と同じなら、手順があれば何も変えずに成功にする（契約のとおり）
* SHOT-ARGS-03（[take-screenshot.md](take-screenshot.md)）：手順の中の `take_screenshot` と同じ関数にしたので、`take_screenshot` のツールに渡した引数の名前も、一つ 40 文字・5 個までに切る（6 個以上は「ほか 〈残りの数〉 個」）。ツールとしての振る舞いを、長い名前のときだけ変えた（表と、テスト `test_screenshot_argument_names_are_cut` を直した）
* PROC-STATE-13〜15：`rename_procedure` で `new_name` が今の名前と同じなら、手順があれば何も変えずに成功にする（契約のとおり）
* PROC-ARGS-19・PROC-CAUSE-02：`get_procedure`・`delete_procedure`・`run_procedure` の `name` は、名前の決まりを確かめず、保存先を引いて `procedure_not_found` にすると仮に決めた。決まりに合わない名前は、改行などで説明の形（一行目が `code`）を崩しうるので、説明に載せない
* PROC-STATE-02：`update_procedure` と同じ中身を `create_procedure` で作ろうとしても、同じ名前があれば `procedure_already_exists`（中身が同じでも成功にはしない）
* PROC-FORM-02〜04：JSON の字下げは 2 文字、日本語はそのまま出すと仮に決めた
* `list_procedures`・`get_procedure` の結果は `structuredContent` を使わず、文字の JSON で返す（要件のとおり）。MCP の SDK のクライアントが JSON として読むには、文字を自分で読む

## 未決

なし
