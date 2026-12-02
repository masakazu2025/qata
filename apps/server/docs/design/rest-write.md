# REST で手順を作る・直す・名前を直す・消す

qata-web のために、手順を作る（`POST /api/procedures`）・直す（`PUT /api/procedures/{name}`）・名前を直す（`PATCH /api/procedures/{name}`）・消す（`DELETE /api/procedures/{name}`）を受ける。中身は MCP の `create_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure` が呼ぶのと同じ `ProcedureService`。パスとメソッド・`Content-Type` は [rest-api.md](rest-api.md)、接続元・`Host`・`Origin` の確かめは [browser-guard.md](browser-guard.md)、手順の形と保存の確かめは [procedures.md](procedures.md)・[procedure-call.md](procedure-call.md)・[procedure-values.md](procedure-values.md)。

関わる要件：0011（requirements/0011-web-edit/qata-server.md）
関わる契約：contracts/qata-server/openapi.yaml、contracts/qata-server/mcp.md（「保存と確かめ」）、contracts/schemas/procedure.schema.json、contracts/schemas/problem.schema.json

コード：`src/qata_server/rest/`（`procedure_writes.py` エンドポイント、`body.py` 本文の受け取り、`answers.py`）、`src/qata_server/procedures/`（`service.py` 一つの振る舞い、`lookup.py` 本文の形）、`src/qata_server/errors.py`
テスト：`tests/rest/test_write.py`・`test_write_body.py`・`test_write_refusals.py`・`test_write_shared.py`

## やり取り（シーケンス図）

番号：`REST-WSEQ-01`（保存する・直す・消す）、`REST-WSEQ-02`（本文の確かめで断る）、`REST-WSEQ-03`（保存の確かめで断る）

```mermaid
sequenceDiagram
    participant W as ブラウザ（qata-web）
    participant R as rest/
    participant S as ProcedureService
    participant D as 保存先（SQLite）

    W->>R: POST・PUT・PATCH・DELETE
    alt REST-WSEQ-02 Content-Type か本文の形が違う
        R-->>W: 415・400 の Problem（中身を呼ばない）
    else
        R->>S: create・update・rename_and_read・delete
        S->>S: ほかの保存を待たせる（MCP の保存とも一列）
        S->>D: 読んで確かめる
        alt REST-WSEQ-03 断る
            S-->>R: QataError
            R-->>W: 404・409・422 の Problem（何も変えない）
        else REST-WSEQ-01 通る
            S->>D: 書く
            S-->>R: 終わった
            R-->>W: 201・200 の ProcedureSummary、204
        end
    end
```

## 本文の形（値の範囲の表）

`POST`・`PUT`・`PATCH`。当たれば `400` `invalid_arguments` で、中身を呼ばない。本文の大きさに上限は置かない。

| 番号 | 本文 | `detail` |
| --- | --- | --- |
| REST-JSON-01 | 空・JSON として読めない・UTF-8 でない・深く入れ子で読めない | 本文を JSON として読めない |
| REST-JSON-02 | どこかの文字に、組になっていないサロゲート（`\ud800` など）がある | 同じ（MCP のインターフェースは、JSON として読めないと断る） |
| REST-JSON-03 | JSON だが object でない（`[]`・`"a"`・`1`・`null`） | 本文は、JSON のオブジェクトにする |
| REST-JSON-04 | `POST`・`PUT`：object だが、手順の形や操作の引数が違う | `create_procedure`・`update_procedure` の同じ誤りの説明と同じ（[procedures.md の「引数」](procedures.md#引数条件の組み合わせの表)） |
| REST-JSON-05 | `PATCH`：`name` のほかの欄がある | 本文の欄は、name だけにする（欄の名前は載せない） |
| REST-JSON-06 | `PATCH`：`name` がない | 本文には欄 name が要る |
| REST-JSON-07 | `PATCH`：`name` が文字でない・手順の名前の形に合わない | 「name は、文字で渡す」か「name は、1〜64 文字で、…」 |
| REST-JSON-08 | 大きい本文（1 MiB を超える、無視される空白を含むなど） | 大きさでは断らない |

## 作る（条件の組み合わせの表）

上の行から順に見て、最初に当たったものだけを返す。どれで断っても、何も保存しない。

| 番号 | 条件 | 結果 |
| --- | --- | --- |
| REST-NEW-01 | `Content-Type` が違う（本文も誤り） | `415` `unsupported_media_type` |
| REST-NEW-02 | 本文の形が違う（同じ名前の手順があっても） | `400` `invalid_arguments` |
| REST-NEW-03 | 同じ名前の手順がもうある（呼ぶ手順がなくても） | `409` `procedure_already_exists`、「手順 〈名前〉 がもうある」 |
| REST-NEW-04 | 呼ぶ手順がない | `422` `procedure_not_found`、何番目の操作かと呼ぼうとした名前 |
| REST-NEW-05 | 呼び出しが循環する | `422` `procedure_call_cycle`、循環する名前の並び |
| REST-NEW-06 | 展開すると大きすぎる | `422` `procedure_too_large` |
| REST-NEW-07 | `call_procedure` の `values` が呼ぶ手順のパラメータと合わない | `422` `procedure_values_mismatch`、パラメータの名前 |
| REST-NEW-08 | どれにも当たらない | 保存して `201` と `ProcedureSummary`。`Location` は付けない |

## 直す（条件の組み合わせの表）

上の行から順。どれで断っても、保存せず、今ある手順を変えない。

| 番号 | 条件 | 結果 |
| --- | --- | --- |
| REST-PUT-01 | `Content-Type` が違う | `415` |
| REST-PUT-02 | 本文の形が違う（パスの名前の手順がなくても） | `400` `invalid_arguments` |
| REST-PUT-03 | 本文の `name` がパスの名前と違う（パスの名前の手順がなくても） | `400` `invalid_arguments`、「本文の name は、パスの名前と同じにする（名前は PATCH で直す）」。名前は載せない |
| REST-PUT-04 | パスの名前が名前の形に合わず、本文の形は正しい | 本文の `name` は形に合うので必ず違い、REST-PUT-03 と同じ `400` |
| REST-PUT-05 | パスの名前の手順がない（呼ぶ手順がなくても） | `404` `procedure_not_found`、「手順 〈名前〉 がない」。作らない |
| REST-PUT-06 | 呼ぶ手順がない・循環・大きすぎる・値が合わない | `422`（`code` は REST-NEW-04〜07 と同じ） |
| REST-PUT-07 | 直す手順を呼んでいる手順が、直した後の中身で大きすぎる | `422` `procedure_too_large` |
| REST-PUT-08 | どれにも当たらない | 説明・パラメータ・操作の並びを置き換えて `200` と `ProcedureSummary`。省いた `description`・`parameters` は、ない手順になる |

## 名前を直す（条件の組み合わせの表）

| 番号 | 条件 | 結果 |
| --- | --- | --- |
| REST-PATCH-01 | `Content-Type` が違う | `415` |
| REST-PATCH-02 | 本文の形が違う（パスの名前の手順がなくても） | `400` `invalid_arguments` |
| REST-PATCH-03 | パスの名前の手順がない（新しい名前の手順があっても） | `404` `procedure_not_found` |
| REST-PATCH-04 | パスの名前が名前の形に合わない | `404` `procedure_not_found`。`detail` に名前を載せない |
| REST-PATCH-05 | 新しい名前の手順がもうある（パスの名前と違う） | `409` `procedure_already_exists`、新しい名前。どちらの手順も変えない |
| REST-PATCH-06 | 新しい名前がパスの名前と同じ | 何も変えずに `200` |
| REST-PATCH-07 | どれにも当たらない | 名前だけを直して `200` と、新しい名前の `ProcedureSummary`。呼んでいる手順の `call_procedure` は切れない |
| REST-PATCH-08 | パスの名前の手順が、保存先で読めない | `500` `internal_error`。名前を直さない（応答の説明と操作の個数が分からないため） |

## 消す（条件の組み合わせの表）

本文と `Content-Type` は見ない。

| 番号 | 条件 | 結果 |
| --- | --- | --- |
| REST-DEL-01 | パスの名前の手順がない | `404` `procedure_not_found` |
| REST-DEL-02 | パスの名前が名前の形に合わない | `404`。`detail` に名前を載せない |
| REST-DEL-03 | ほかの手順から呼ばれている | `409` `procedure_in_use`、直接呼んでいる手順の名前をコードポイントの順（21 個目からは個数）。消さない |
| REST-DEL-04 | どれにも当たらない | 消して `204`（本文なし） |
| REST-DEL-05 | `Content-Type` が違う・本文がある | 見ずに、上の行のとおり |

## 返すもの（条件の組み合わせの表）

| 番号 | どんなとき | 返すもの |
| --- | --- | --- |
| REST-RESP-01 | 作る・直す・名前を直すの成功 | `{"name", "description", "operation_count"}`（一覧の一行と同じ）。説明がなければ `description` は空の文字。`call_procedure` も一つと数える |
| REST-RESP-02 | 名前が `.`・`..` の手順を作る・ほかの名前からこの名前に直す | MCP と同じく受け付ける |
| REST-RESP-03 | 名前に記号や日本語がある（空白・`#`・`?`・`%`） | パーセントデコードした名前の手順を、直す・名前を直す・消す |
| REST-RESP-04 | 保存した中身 | 同じ中身を `create_procedure`・`update_procedure` で保存したときと同じ（`get_procedure` の結果が同じ） |
| REST-RESP-05 | 断るとき | `code` と `detail` は、同じ中身の MCP のツールと同じ（本文の形の REST-JSON-01・03・05・06 と REST-PUT-03 は REST だけ） |

## 保存先と再生（条件の組み合わせの表）

| 番号 | 状況 | 結果 |
| --- | --- | --- |
| REST-SHARE-01 | MCP と REST で、作る・直す・名前を直す・消すを混ぜる | 保存先は一つ。どちらから作った手順も、もう一方で扱え、読んだ中身が同じ |
| REST-SHARE-02 | 再生中に、作る・直す・名前を直す・消す（再生している手順も） | 断らない。再生は、始めに読んだ中身と名前で最後まで流す |
| REST-SHARE-03 | 合わせると循環する二つの保存が、同時に来る（MCP と REST、REST どうし） | 一方が確かめと保存を終えるまで、もう一方を待たせる。片方だけ保存し、もう片方は `procedure_call_cycle` |
| REST-SHARE-04 | 呼ぶ手順を消すと、その手順を呼ぶ手順の保存が、同時に来る | 片方だけが通り、ない手順への呼び出しはできない |
| REST-SHARE-05 | 名前を直すのと同時に、同じ手順を直す | `200` の応答の説明と操作の個数は、名前を直した時点の中身 |

## ログ（条件の組み合わせの表）

| 番号 | 出来事 | レベル | 文と文脈 |
| --- | --- | --- | --- |
| REST-WLOG-01 | 呼ばれた・結果を返した | info | REST が呼ばれた、REST が結果を返した。`operation` は同じ中身の MCP のツールの名前。`procedure` は、名前の決まりに合う名前だけ |
| REST-WLOG-02 | 保存した・直した・名前を直した・消した | info | MCP と同じ出来事（[logging.md](logging.md) の LOG-EVENT-09〜11・18） |
| REST-WLOG-03 | 断った | info | REST がエラーを返した。`code`。保存の確かめで断ったときは、MCP と同じ「保存の確かめで断った」も出す |
| REST-WLOG-04 | 本文の手順の JSON（説明・パラメータ・操作の引数・欄の名前） | 出さない | どのレベルのログにも出さない |
| REST-WLOG-05 | 保存先への書き込みが失敗した | error | 例外のスタック。SQL に渡した値は伏せる（保存先の接続の設定。MCP のインターフェースでも同じ） |

## 失敗の原因

原因ごとの表。ブラウザからの呼び出しを断るものは [browser-guard.md](browser-guard.md#失敗の原因)、パスとメソッドは [rest-api.md](rest-api.md#パスとメソッド条件の組み合わせの表)。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| REST-WCAUSE-01 | `Content-Type` が `application/json` でない（`POST`・`PUT`・`PATCH`） | `rest/body.py` | `415` `unsupported_media_type` | `application/json` で送ること |
| REST-WCAUSE-02 | 本文の形が違う・`PUT` の名前がパスと違う | `rest/`、`procedures/` | `400` `invalid_arguments` | どこが違うか |
| REST-WCAUSE-03 | パスの名前の手順がない | `ProcedureService` | `404` `procedure_not_found` | ない名前 |
| REST-WCAUSE-04 | 同じ名前の手順がもうある（作る・名前を直す） | `ProcedureService` | `409` `procedure_already_exists` | どの名前があるか |
| REST-WCAUSE-05 | ほかの手順から呼ばれている手順を消す | `ProcedureService` | `409` `procedure_in_use` | 呼んでいる手順の名前 |
| REST-WCAUSE-06 | 本文の呼ぶ手順がない | `procedures/calls.py` | `422` `procedure_not_found` | 何番目の操作か、呼ぼうとした名前 |
| REST-WCAUSE-07 | 呼び出しが循環する | `procedures/calls.py` | `422` `procedure_call_cycle` | 循環する名前の並び |
| REST-WCAUSE-08 | 展開すると大きすぎる | `procedures/calls.py` | `422` `procedure_too_large` | 超えた手順と、深さか個数 |
| REST-WCAUSE-09 | `values` が呼ぶ手順のパラメータと合わない | `procedures/calls.py` | `422` `procedure_values_mismatch` | パラメータの名前 |
| REST-WCAUSE-10 | 保存先に書けない・壊れている | 保存先 | `500` `internal_error`（`detail` なし）。書きかけは残さない | 失敗したこと |
| REST-WCAUSE-11 | 呼ぶ手順が保存先で読めない | `procedures/calls.py` | `500` `internal_error` | 失敗したこと |
| REST-WCAUSE-12 | 本文を送り終える前に接続が切れた | `rest/answers.py` | 返さない（届かない）。何も保存しない | なし |
| REST-WCAUSE-13 | 本文を送った後で接続が切れた | `rest/` | 返らない。保存は最後まで行う | 画面に、保存されたか分からないことが出る |
| REST-WCAUSE-14 | 本文が大きい | `rest/body.py` | 上限は置かない。全部をメモリに読む | なし |
| REST-WCAUSE-15 | ほかの保存が終わらない | `ProcedureService` | 順番を待つ。待つ時間の上限は置かない（MCP と同じ） | 返らない |

## 要件の段への提案

* REST-PUT-04：パスの名前が形に合わない `PUT` は、決めた確かめる順（本文の名前の一致が、手順があるかより先）では `404` にならず `400` になる。確かめる順を正にした（本文も誤っていれば、本文の形の `400`）
* REST-JSON-02：組になっていないサロゲートのある本文は、保存すると読み出しの応答を作れなくなるので、JSON として読めない本文として断ることにした
* REST-PATCH-08：保存先で読めない手順の `PATCH` は、`rename_procedure`（直せる）と違い、`500` で何も変えないことにした。応答の説明と操作の個数が作れず、直した後でエラーを返すと、直っていないように見えるため。画面は、読めない手順の中身を出せないので、この操作に進まない
* REST-JSON-05：`PATCH` の余分な欄の名前は `detail` に載せない（再生の本文の REST-BODY-05 と同じ）。`POST`・`PUT` は、`create_procedure`・`update_procedure` の説明と同じなので、欄の名前（40 文字・5 個まで）を載せる

## 未決

なし
