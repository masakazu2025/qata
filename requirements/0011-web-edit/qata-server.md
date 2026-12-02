# 0011 qata-web で、手順を作る・直す・名前を直す・消す：qata-server への機能要件

全体は [README.md](README.md) にある。

## 機能要件

* REST のインターフェースに、四つのエンドポイントを足す：`POST /api/procedures`（作る）・`PUT /api/procedures/{name}`（直す）・`PATCH /api/procedures/{name}`（名前を直す）・`DELETE /api/procedures/{name}`（消す）。中身は、MCP の `create_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure` が呼ぶのと同じ振る舞いを呼ぶ
* `Content-Type` の確かめを、本文を受けるメソッド（`POST`・`PUT`・`PATCH`）に広げる。パスごとの `Allow` を直す
* 受け渡しの形は [contracts/qata-server/openapi.yaml](../../contracts/qata-server/openapi.yaml)（この要件で足す）と [contracts/schemas/procedure.schema.json](../../contracts/schemas/procedure.schema.json) を正とする（README の「契約」を、先に入れる）

## 設計の範囲

### 決まったこと

作業者が変えてはいけない振る舞い。0006〜0010 の「決まったこと」はそのまま守り、次を足す。MCP のツールの名前・引数・結果・意味は変えない。

* 四つのエンドポイント（仮）
  * どれも、0010 のブラウザからの呼び出しの確かめ（接続元 → `Host` → `/api/` の下の `Origin` と `Sec-Fetch-Site` → パスとメソッド）を、0010 と同じ順で通ってから、下の確かめに進む。最初に当たったものだけを返す
  * `POST /api/procedures`：本文は手順の JSON。確かめる順は、`Content-Type`（`415` `unsupported_media_type`）→ 本文が JSON として読めて手順の形と操作の引数が正しいか（`400` `invalid_arguments`）→ 同じ名前がないか（`409` `procedure_already_exists`）→ `create_procedure` の保存の確かめの表（`422`：呼ぶ手順がない `procedure_not_found`・`procedure_call_cycle`・`procedure_too_large`・`procedure_values_mismatch`）→ 保存。保存できたら `201` で `{"name", "description", "operation_count"}`（`ProcedureSummary`。説明がなければ空の文字）。`Location` は付けない
  * `PUT /api/procedures/{name}`：本文は手順の JSON。確かめる順は、`Content-Type`（`415`）→ 本文の形（`400`）→ 本文の `name` がパスの名前と同じか（違えば `400` `invalid_arguments`。`detail` に、名前は `PATCH` で直すこと）→ パスの名前の手順があるか（`404` `procedure_not_found`）→ `update_procedure` の保存の確かめの表（`422`。直す手順を呼んでいる手順の大きさも）→ 保存。直せたら `200` で `ProcedureSummary`。`description`・`parameters` を省くと、ない手順になる
  * `PATCH /api/procedures/{name}`：本文は `{"name": <新しい名前>}`。確かめる順は、`Content-Type`（`415`）→ 本文の形（`400`。`name` がない・ほかの欄がある・手順の名前の形に合わない）→ パスの名前の手順があるか（`404`）→ 新しい名前の手順がないか（`409` `procedure_already_exists`。どちらも変えない）→ 直す。直せたら `200` で、新しい名前の `ProcedureSummary`。新しい名前がパスの名前と同じときは、何も変えずに `200`
  * `DELETE /api/procedures/{name}`：本文と `Content-Type` は見ない。確かめる順は、パスの名前の手順があるか（`404`）→ ほかの手順から呼ばれていないか（`409` `procedure_in_use`。`detail` に直接呼んでいる手順の名前を、名前の Unicode のコードポイントの順で）→ 消す。消せたら `204`（本文なし）
  * どこで断っても、保存せず、今ある手順を変えない
  * `detail` は、MCP の同じツールの同じ `code` の説明と同じ中身（何番目の操作か・何番目のパラメータか・呼ぼうとした名前・循環する名前の並び・合わないパラメータの名前など）
  * `procedure_not_found` の HTTP のステータスは、パスの名前の手順がないときは `404`、本文の `call_procedure` の呼ぶ手順がないときは `422`
  * パスの名前の形に合わない名前は、0010 の `GET` と同じく `404` の `procedure_not_found`（`detail` に名前を載せない）。ただし `PUT` では、確かめる順のとおり、本文の `name`（形に合うもの）と必ず違うので `400` の `invalid_arguments` になる
  * 予期しないエラーは `500` の `internal_error`（`detail` なし）
* 保存先を分け合う（仮）
  * MCP の保存のツールと四つのエンドポイントは、同じ保存先を読み書きする。確かめと保存の間に、ほかの保存（MCP からも REST からも）を入れない（0008 の決まりを、インターフェースをまたいで効かせる）
  * 再生中でも、四つのエンドポイントは断らない。再生している手順を直す・名前を直す・消しても、再生は始めに読んだ中身と名前で最後まで流す（0006・0008 のまま）
* パスとメソッド（仮）
  * `/api/procedures` は `GET`・`POST`。`/api/procedures/{name}` は `GET`・`PUT`・`PATCH`・`DELETE`。`/api/procedures/{name}/runs` は `POST`。ほかのメソッド（`OPTIONS`・`HEAD` も）は `405` `method_not_allowed`（`Allow` にそのパスのメソッド）。0010 の「`GET` への `HEAD` は `405`」はそのまま
  * `Content-Type` の確かめは、`POST`・`PUT`・`PATCH` で、パスとメソッドの後、本文の前に行う。決まりは 0010 のまま（メディアタイプが `application/json`、大文字と小文字は区別しない、パラメータは見ない）
  * 本文の大きさに上限は置かない
* ログ（仮）
  * REST の呼び出しは、0010 の REST と同じ形（呼ばれた・返した `code`）で出す。文脈の `operation` は、同じ中身の MCP のツールの名前（`create_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`）。`procedure` は、名前の決まりに合う名前だけ
  * 保存した・直した・名前を直した・消したことは、MCP のツールと同じ出来事で出す
  * 本文の手順の JSON（説明・パラメータ・操作の引数）は、ログに出さない
* 実装で決めたこと（仮）
  * 組になっていないサロゲート（`\ud800` など）のある本文は `400` `invalid_arguments`（保存すると、読み出しの応答を作れなくなるため）
  * 保存先で読めない手順の `PATCH` は、`500` `internal_error` で、名前を直さない（MCP の `rename_procedure` は直せるが、REST は応答の説明と操作の個数を作れないため）
  * `PATCH` の本文の余分な欄の名前は `detail` に載せない。`POST`・`PUT` は MCP の説明と同じく、余分な欄の名前（40 文字・5 個まで）を載せる
  * 文面：`PUT` の名前の違いの `detail` は「本文の name は、パスの名前と同じにする（名前は PATCH で直す）」。`title` は `Procedure already exists`・`Procedure in use`・`Procedure call cycle`・`Procedure too large`
* `/mcp` と MCP のツールの振る舞いは変えない。0010 で足した一覧・中身・再生の REST の振る舞いも変えない（`Allow` の中身と、`POST /api/procedures` が `405` でなくなることを除く）

### 任せること

作業者が仮に決めて進め、PR の説明の「要件の段への提案」に書くこと。

* 四つのエンドポイントを `rest/` のどこに置くかと、`ProcedureService` の関数を MCP と REST から呼ぶ形（0010 の形に合わせて）
* 本文を手順の形で確かめるところを、`create_procedure`・`update_procedure` の確かめと一つにする形（`detail` の中身が MCP と同じになる範囲で）
* 上で決めたもののほかの、Problem の `title` と `detail` の文面
* ログの出来事の番号とレベル
* 契約の `openapi.yaml` を、テストでどう突き合わせるか

### 扱わないこと

設計の図や表に出してはいけない状態や操作。

* 版の確かめ（`ETag`・`If-Match` など）で、直している間のほかの保存を見つけること
* 手順を写して別の名前で作ること、ファイルに書き出す・読み込むこと、手順の版、消した手順を戻すこと
* 再生中に、作る・直す・名前を直す・消すを断ること
* 名前が `.`・`..` の手順を、パスで指せるようにすること
* `PATCH` で名前のほかの欄（説明・操作など）を直すこと。JSON Merge Patch などの、ほかの本文の形
* `201` の `Location`、作った手順の中身を応答で返すこと
* CORS で別のオリジンを許すこと・認証・ほかの端末から受けること（ステップ 39）
* MCP のツールの名前・引数・結果を変えること
* 0006〜0010 の対象外のまま：断らずに待たせること、再生を止めるエンドポイント、一つずつの操作の REST
