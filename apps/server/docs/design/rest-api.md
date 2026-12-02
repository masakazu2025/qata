# REST のインターフェース

qata-web のために、手順の一覧・中身・再生を、HTTP の `/api/` で受ける（作る・直す・名前を直す・消すは [rest-write.md](rest-write.md)）。中身は MCP の `list_procedures`・`get_procedure`・`run_procedure` が呼ぶのと同じ `ProcedureService` の関数を呼ぶ。接続元・`Host`・`Origin` の確かめは [browser-guard.md](browser-guard.md)、再生中の分け合いと、呼んだ側の接続が切れたときの止め方は [playback.md](playback.md)。

関わる要件：0010（requirements/0010-web-view-run/qata-server.md）、0011（requirements/0011-web-edit/qata-server.md。パスとメソッド、`Content-Type`）
関わる契約：contracts/qata-server/openapi.yaml、contracts/schemas/procedure.schema.json、contracts/schemas/problem.schema.json

コード：`src/qata_server/rest/`（`procedures.py` エンドポイント、`body.py` 本文の受け取り、`answers.py` 例外を Problem に変える・ログ、`disconnect.py` 切断の見張り、`methods.py` 受け付けないメソッド）、`src/qata_server/errors.py`（`code` と HTTP の状態の表）
テスト：`tests/rest/`

## やり取り（シーケンス図）

番号：`REST-SEQ-01`（再生して結果を返す）、`REST-SEQ-02`（始める前に断る）、`REST-SEQ-03`（始めた後に止まる）、`REST-SEQ-04`（読む）

```mermaid
sequenceDiagram
    participant W as ブラウザ（qata-web）
    participant R as rest/
    participant S as ProcedureService
    participant G as AgentClient

    alt REST-SEQ-04 読む
        W->>R: GET /api/procedures・/api/procedures/{name}
        R->>S: list()・get(name)
        R-->>W: 200 application/json
    else 再生する
        W->>R: POST /api/procedures/{name}/runs
        R->>R: Content-Type と本文を確かめる
        R->>S: run(name, values)
        alt REST-SEQ-02 始める前に断る
            S-->>R: QataError（再生中・ない・values が合わない）
            R-->>W: 409・404・422 の Problem
        else REST-SEQ-01 最後まで実行できた
            S->>G: 操作を順に実行
            S-->>R: RunResult
            R-->>W: 200 outcome=completed
        else REST-SEQ-03 途中で止まった
            S-->>R: RunStoppedError
            R-->>W: 200 outcome=stopped
        end
    end
```

## パスとメソッド（条件の組み合わせの表）

[browser-guard.md](browser-guard.md) の確かめを通った呼び出しについて。

| 番号 | パス | メソッド | 結果 |
| --- | --- | --- | --- |
| REST-ROUTE-01 | `/api/procedures` | `GET` | 一覧（REST-GET） |
| REST-ROUTE-02 | `/api/procedures/{name}` | `GET` | 中身（REST-GET） |
| REST-ROUTE-03 | `/api/procedures/{name}/runs` | `POST` | 再生（REST-CHECK・REST-RUN） |
| REST-ROUTE-04 | `/api/procedures`・`/api/procedures/{name}`・`/api/procedures/{name}/runs` | ほかのメソッド（`OPTIONS`・`HEAD` も） | `405` `method_not_allowed`。`Allow` にそのパスのメソッド（順に `GET, POST`・`GET, PUT, PATCH, DELETE`・`POST`） |
| REST-ROUTE-05 | `/api/` の下のほかのパス | どれでも | `404` `not_found` |
| REST-ROUTE-06 | `/api/procedures/`（末尾に `/`） | どれでも | 転送せず `404` `not_found` |
| REST-ROUTE-08 | `/api/procedures` | `POST` | 作る（[rest-write.md](rest-write.md) の REST-NEW） |
| REST-ROUTE-09 | `/api/procedures/{name}` | `PUT`・`PATCH` | 直す・名前を直す（REST-PUT・REST-PATCH） |
| REST-ROUTE-10 | `/api/procedures/{name}` | `DELETE` | 消す（REST-DEL） |
| REST-ROUTE-07 | 名前の中に `%2F` がある | どれでも | パスはパーセントデコードした後で見るので、`/` で区切られたパスになる。ほかのエンドポイントに当たれば、そのエンドポイントとして扱う（`POST /api/procedures/a%2Fruns` は手順 `a` の再生、`GET` なら `405`）。当たらなければ `404` `not_found`（`GET /api/procedures/a%2Fb`） |

## 手順を読む（条件の組み合わせの表）

| 番号 | 呼び出し | 状況 | 結果 |
| --- | --- | --- | --- |
| REST-GET-01 | 一覧 | 手順がある | `200`。`list_procedures` の結果の文字と同じ中身（名前のコードポイントの順。説明がなければ空の文字） |
| REST-GET-02 | 一覧 | 手順が一つもない | `200` `{"procedures": []}` |
| REST-GET-03 | 中身 | その名前の手順がある | `200`。`get_procedure` の結果の文字と同じ中身（`description`・`parameters` は省いて保存したら出さない。参照は保存したとおり。`call_procedure` の `name` は今の名前） |
| REST-GET-04 | 中身 | 名前をパーセントエンコードして指す（空白・`#`・`?`・`%`・日本語） | デコードした名前の手順が返る |
| REST-GET-05 | 中身 | その名前の手順がない | `404` `procedure_not_found`、`detail` は「手順 〈名前〉 がない」 |
| REST-GET-06 | 中身 | 名前の形に合わない名前 | `404` `procedure_not_found`。`detail` に名前を載せない |
| REST-GET-07 | 一覧・中身 | 再生中 | 断らずに `200` |
| REST-GET-08 | 一覧・中身 | 保存先の手順が読めない | `500` `internal_error`（`detail` なし） |

## `Content-Type`（値の範囲の表）

本文を受けるメソッド（`POST`・`PUT`・`PATCH`）で確かめる。パスとメソッドの後、本文の前。

| 番号 | ヘッダー `Content-Type` | 結果 |
| --- | --- | --- |
| REST-TYPE-01 | `application/json` | 受ける |
| REST-TYPE-02 | `application/json; charset=utf-8` など、パラメータ付き | 受ける（パラメータは見ない） |
| REST-TYPE-03 | `Application/JSON` など、大文字と小文字が違う | 受ける |
| REST-TYPE-04 | `text/plain`・`application/x-www-form-urlencoded`・`multipart/form-data` | `415` `unsupported_media_type` |
| REST-TYPE-05 | ない・空 | `415` |
| REST-TYPE-06 | 似た別の型（`application/problem+json`・`application/jsonx`・`application/json, text/plain`） | `415` |
| REST-TYPE-07 | ヘッダーが二つ以上 | `415` |
| REST-TYPE-08 | 再生と作るの `POST`、`PUT`、`PATCH` | どれも REST-TYPE-01〜07 のとおり |
| REST-TYPE-09 | `DELETE`・`GET` | `Content-Type` を見ない |

## 再生の本文（値の範囲の表）

| 番号 | 本文 | 結果 |
| --- | --- | --- |
| REST-BODY-01 | `{}` | `values` は `{}` と同じ |
| REST-BODY-02 | `{"values": {...}}`。値は 0〜500 文字の文字か整数（`1.0` は整数。`run_procedure` と同じ） | 受ける |
| REST-BODY-03 | 空・JSON として読めない・UTF-8 でない | `400` `invalid_arguments` |
| REST-BODY-04 | object でない（`[]`・`"a"`・`1`・`null`） | `400` |
| REST-BODY-05 | `values` のほかの欄がある | `400`。欄の名前は `detail` に載せない |
| REST-BODY-06 | `values` が object でない（`null`・`[]`） | `400` |
| REST-BODY-07 | `values` のキーがパラメータの名前の形でない | `400` |
| REST-BODY-08 | 値が受け付けない形（`1.5`・真偽・`null`・参照の object・501 文字） | `400`。渡した値は `detail` に載せない |
| REST-BODY-09 | 深く入れ子にした JSON（読み取りが再帰の上限を超える） | `400` |

本文の大きさに上限は置かない（今の `/mcp` と同じ。呼べるのは同じ端末のプログラムと、qata-server が配った画面だけ）。

## 再生の確かめる順（条件の組み合わせの表）

当たった最初のものだけを返す。`REST-CHECK-01`〜`05` のどれで断っても、再生中を作らず、操作を一つも実行しない。

| 番号 | `Content-Type` | 本文の形 | 再生中 | 手順 | `values` | 結果 |
| --- | --- | --- | --- | --- | --- | --- |
| REST-CHECK-01 | 誤り | 問わない | 問わない | 問わない | 問わない | `415` `unsupported_media_type` |
| REST-CHECK-02 | 正しい | 誤り | 問わない | 問わない | 問わない | `400` `invalid_arguments` |
| REST-CHECK-03 | 正しい | 正しい | 再生中 | 問わない（ない名前も） | 問わない | `409` `procedure_running`、`detail` に再生中の手順の名前 |
| REST-CHECK-04 | 正しい | 正しい | 待機中 | ない | 問わない | `404` `procedure_not_found` |
| REST-CHECK-05 | 正しい | 正しい | 待機中 | ある | 合わない | `422` `procedure_values_mismatch`、`detail` にパラメータの名前と、足りない・余る・種類が違う（渡した値は書かない） |
| REST-CHECK-06 | 正しい | 正しい | 待機中 | ある | 合う | 再生中にして、始める前の確かめと再生（REST-RUN） |

## 再生の結果（条件の組み合わせの表）

再生を始めた後は、どれも `200`。

| 番号 | 状況 | 結果 |
| --- | --- | --- |
| REST-RUN-01 | 最後まで実行できた。撮っていない | `outcome`=`completed`、`procedure_name`、`operation_count`（その手順に書いた操作の個数）、`images`=`[]` |
| REST-RUN-02 | 最後まで実行できた。撮った（呼ばれる手順の中でも） | `images` に、撮った順に `{"media_type": "image/png", "data": base64}` |
| REST-RUN-03 | 操作が失敗して止まった | `outcome`=`stopped`、`stopped_at`（一段）、`code`（元の `code`）、`detail`（元の説明） |
| REST-RUN-04 | 呼ばれる手順の中で止まった | `stopped_at` は、再生した手順から止まった操作までの一段ずつ |
| REST-RUN-05 | 始める前の確かめで止まった | `outcome`=`stopped`。操作は一つも実行しない |
| REST-RUN-06 | 元の説明がない（操作の中の予期しない例外は `code`=`internal_error`） | `detail` の欄を出さない |
| REST-RUN-07 | 撮った後で止まった | 画像は返さない（`images` の欄がない） |
| REST-RUN-08 | 操作の外の予期しない例外（呼ぶ手順が保存先で読めないなど） | `500` `internal_error`（`detail` なし）。再生中は解く |

## ログ（条件の組み合わせの表）

作る・直す・名前を直す・消すは [rest-write.md の「ログ」](rest-write.md#ログ条件の組み合わせの表)。文脈の `operation` は、同じ中身の MCP のツールの名前（`list_procedures`・`get_procedure`・`run_procedure`）。`procedure` は、名前の決まりに合う名前だけ。

| 番号 | 出来事 | レベル | 文と文脈 |
| --- | --- | --- | --- |
| REST-LOG-01 | 呼ばれた | info | REST が呼ばれた。`operation`・`procedure` |
| REST-LOG-02 | 読んだ中身を返した | info | REST が結果を返した |
| REST-LOG-03 | 再生の結果を返した | info | REST が再生の結果を返した（outcome=〈completed か stopped〉）。`stopped` なら `code`=元の `code` |
| REST-LOG-04 | Problem を返した（`415`・`400`・`409`・`404`・`422`） | info | REST がエラーを返した。`code` |
| REST-LOG-05 | 予期しない例外 | error | REST で予期しないエラー（例外のスタックをここで一回だけ）。`code`=`internal_error` |
| REST-LOG-06 | 本文を読み終える前に接続が切れた | info | 本文を読む前に接続が切れた。何も実行しない |
| REST-LOG-07 | 渡した値と、置き換えた後の値 | 出さない | どの応答の説明にも、どのログにも出さない（止まった結果の `detail` も） |

## 失敗の原因

原因ごとの表。ブラウザからの呼び出しを断るものは [browser-guard.md の「失敗の原因」](browser-guard.md#失敗の原因)。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| REST-CAUSE-01 | `Content-Type` が `application/json` でない | `rest/body.py` | `415` `unsupported_media_type` | `application/json` で送ること |
| REST-CAUSE-02 | 本文の形が違う | `rest/body.py`、`procedures/lookup.py` | `400` `invalid_arguments` | 本文のどこが違うか |
| REST-CAUSE-03 | 再生中に再生を呼んだ | `ProcedureService.run` | `409` `procedure_running` | どの手順を再生しているか |
| REST-CAUSE-04 | その名前の手順がない | `ProcedureService` | `404` `procedure_not_found` | ない名前 |
| REST-CAUSE-05 | `values` が手順のパラメータと合わない | `ProcedureService.run` | `422` `procedure_values_mismatch` | どのパラメータがどう合わないか |
| REST-CAUSE-06 | 再生の途中で操作が失敗した（qata-agent につながらない・遅い・エラーを返した） | `procedures/run.py` | `200` `outcome`=`stopped` | どこで、どの `code` で止まったか |
| REST-CAUSE-07 | 保存先が読めない・壊れている、などの予期しない失敗 | `procedures/`、`rest/answers.py` | `500` `internal_error` | 失敗したこと（中の様子は出さない） |
| REST-CAUSE-08 | 呼んだ側の接続が切れた | `rest/disconnect.py` | 返さない（届かない）。再生を止める（[playback.md](playback.md)） | ログで、どこで止めたか |
| REST-CAUSE-09 | 撮った画像が多い・大きいので、応答が大きくなる | `rest/procedures.py` | 上限は置かない。画像は base64 にしてメモリに持つ（MCP の `run_procedure` と同じ） | なし |
| REST-CAUSE-10 | 再生が長く、ブラウザが応答を待つ上限を超える | ブラウザ | ブラウザが接続を切るので、REST-CAUSE-08 と同じ | 画面に返らなかったことが出る |

## 要件の段への提案

* REST-ROUTE-07：名前に `%2F` を含むパスは、デコードした後で `/` の区切りになるので、名前の形に合わない名前（`procedure_not_found`）としては扱わない。ほかのエンドポイントに当たればそのエンドポイントとして扱い（`a%2Fruns` は手順 `a` の `runs`）、当たらなければ `not_found` にした
* REST-ROUTE-04：`GET` のエンドポイントへの `HEAD` は `405` にした
* REST-BODY-05：`values` のほかの欄があるとき、欄の名前は `detail` に載せない（欄の名前に値が入っていても出さないため）

## 未決

なし
