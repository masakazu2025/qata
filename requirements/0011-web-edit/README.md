# 0011 qata-web で、手順を作る・直す・名前を直す・消す

## どのアイディアのどのステップか

[アイディア 0001](../../ideas/0001-legacy-app-testing/) の [ステップ 10](../../ideas/0001-legacy-app-testing/steps.md)：qata-web で、手順を作る・直す・消すことができる。

* 新しい軸：インターフェース：qata-web から作る
* 前提にするもの：要件 [0010](../0010-web-view-run/)（qata-web で、手順を一覧し、中を見て、再生する。REST のインターフェースと画面の土台）。手順の形・保存・確かめは [0006](../0006-procedures/)〜[0009](../0009-procedure-values/)。どれも main に入っていて、作業者の PR もマージ済み

0006〜0010 の「決まったこと」は書き直さない（下の「0010 から変えること」の一つを除く）。qata-server の REST のインターフェースに、手順を作る・直す・名前を直す・消すエンドポイントを足し、MCP の `create_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure` が呼ぶのと同じ中身を呼べるようにする。qata-web に、手順を作る画面と直す画面、名前を直す・消す操作を足す。

## 目的

今は、qata-web で手順を一覧し、中を見て、再生できるが、作る・直す・名前を直す・消すには、Claude Code（MCP のツール）を使うしかない。

ブラウザで qata-web を開いたまま、新しい手順を作り、今ある手順の中身を直し、名前を直し、要らない手順を消せるようにする。アイディアの「手順にまとめて使い回す」の節の「手順は、qata-web からも、MCP からも、作れて使える」のうち、qata-web から作るところにあたる。これで、その一文を両方のインターフェースで受け終える。

## 言葉

0010 の「言葉」をそのまま使い、次を足す。

| 言葉 | 意味 |
| --- | --- |
| 手順の JSON | 手順を `contracts/schemas/procedure.schema.json` の形で書いた JSON の文字。MCP の `create_procedure`・`update_procedure` に渡すものと、`get_procedure`（REST の `GET /api/procedures/{name}`）が返すものと同じ形 |
| 作る画面 | qata-web の、新しい手順の JSON を書いて保存する画面 |
| 直す画面 | qata-web の、今ある手順の JSON を書き換えて保存する画面 |
| 確かめの表示 | 0010 の、再生を始める前に出すダイアログと同じく、操作を始める前に出して、始めるか取りやめるかを選ばせる表示 |

## やりたいこと

* qata-server の REST のインターフェースに、四つのエンドポイントを足す：手順を作る（`POST /api/procedures`）・直す（`PUT /api/procedures/{name}`）・名前を直す（`PATCH /api/procedures/{name}`）・消す（`DELETE /api/procedures/{name}`）。中身は、MCP の `create_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure` と同じ振る舞いを呼ぶ
* qata-web の一覧の画面から作る画面に、中身の画面から直す画面に移れるようにし、中身の画面に名前を直す・消す操作を置く
* 作る・直すは、手順の JSON を、画面の文字の入力欄に書いて保存する（下の「手順の JSON で書く」）

## 手順の JSON で書く（仮）

作る画面と直す画面では、手順を、操作ごとの入力欄（操作の名前を選び、引数を欄に入れる形）でなく、手順の JSON を一つの文字の入力欄に書いて保存する。

* 書ける中身・確かめ・誤りの説明は、MCP の `create_procedure`・`update_procedure` とまったく同じ（qata-server が確かめる）。qata-web は JSON を読み解かず、書いた文字をそのまま本文として送る
* 直す画面の入力欄には、`GET /api/procedures/{name}` が返した手順の JSON を、読みやすく字下げして入れておく

選んだ理由：

* この要件の軸は「qata-web から作る」インターフェースで、書ける中身は 0006〜0009 で決まっている。手順の JSON で書けば、新しく決める振る舞いは、エンドポイントと画面の移り方だけで済み、作業者の図や表とテストの組み合わせが小さく収まる
* 操作ごとの入力欄にすると、操作の種類（五つ）× 参照を書けるかどうか × 呼ぶ手順の値、と組み合わせが増える。さらに、後のステップ（12・13・16・34・35・37・38 など）で操作の種類を足すたびに、qata-web にも入力欄を足すことになる。手順の JSON なら、qata-server が新しい操作を受け付けた時点で、画面からも書ける
* 操作ごとの入力欄で作る・直すことは、[要件の候補](../candidates.md) に入れた。使ってみて要れば、そこからステップにする

## 0010 から変えること

* 手順の一覧が空のときの出し方：0010 では「保存した手順がないことと、今は Claude Code（MCP のツール `create_procedure`）で作ること」を出す。この要件で画面から作れるようになるので、「保存した手順がないことと、作る画面に移る手段」を出す（Claude Code で作れることは、添えても添えなくてもよい）。0010 の要件のファイルは書き直さず、この要件を正にする

## 対象外

* 操作ごとの入力欄で手順を作る・直すこと（操作の名前を選ぶ、引数を欄に入れる、操作を並べ替える）。[要件の候補](../candidates.md) に入れた
* 画面で JSON を読み解いて、保存する前に誤りを出すこと・JSON の書き方を補うこと（色分け・補完）。誤りは qata-server が返すものだけを出す
* 直している間に、ほかの画面・MCP で同じ手順が直されたことを見つけること（版の確かめ）。今の MCP と同じく、後から保存したものが残る。[要件の候補](../candidates.md) に入れた
* 保存していない書きかけがあるときに、画面を移る・読み直す前に確かめること。書きかけは何も言わずに消える。[要件の候補](../candidates.md) に入れた
* 手順を写して別の名前で作ること（コピー）。[要件の候補](../candidates.md) に足した
* 手順をファイルに書き出す・読み込むこと（0006 から引き続き [要件の候補](../candidates.md)）
* 名前が `.` か `..` の手順を、直す・名前を直す・消すこと（REST でも画面でも指せない。0010 から引き続き [要件の候補](../candidates.md)）。作ることと、ほかの名前からこの名前に直すことは、MCP と同じく受け付ける
* 手順の版（直す前の中身を残す）・消した手順を戻すこと
* 再生中に、作る・直す・名前を直す・消すを断ること（MCP の保存のツールと同じく、断らない）
* MCP のツールの名前・引数・結果の形・意味を変えること（変えない）
* 0010 で決めた、一覧・中身・再生の REST と画面の振る舞い（上の「0010 から変えること」を除く）

## REST のインターフェース（仮）

形は下の「契約」に書く。ここでは振る舞いを書く。どのエンドポイントも、0010 の「ブラウザからの呼び出しを守る」の確かめ（接続元・`Host`・`Origin`・`Sec-Fetch-Site`）を、0010 と同じ順で通ってから、下の確かめに進む。再生中でも断らない（MCP の保存のツールと同じ）。

### 手順を作る

* `POST /api/procedures`：本文は手順の JSON。`create_procedure` と同じ振る舞いで保存し、`201` で、保存した手順の一覧の一行と同じ形（`{"name", "description", "operation_count"}`。説明のない手順は `description` が空の文字）を返す。`Location` は付けない
* 確かめる順：`Content-Type` が `application/json` か（`415`、`unsupported_media_type`）→ 本文が JSON として読めて、手順の形と操作の引数が正しいか（`400`、`invalid_arguments`）→ 同じ名前の手順がもうないか（`409`、`procedure_already_exists`）→ `create_procedure` の「保存と確かめ」の表（`422`。`call_procedure` の呼ぶ手順がない `procedure_not_found`・`procedure_call_cycle`・`procedure_too_large`・`procedure_values_mismatch`）→ 保存
* `detail` は、MCP の同じ `code` の説明と同じ中身（何番目の操作か・何番目のパラメータか・呼ぼうとした名前など）

### 手順を直す

* `PUT /api/procedures/{name}`：本文は手順の JSON。`update_procedure` と同じ振る舞いで、パスの名前で指した手順の説明・パラメータ・操作の並びを置き換え、`200` で、作るときと同じ形を返す。`description`・`parameters` を省くと、説明・パラメータのない手順になる（今のものは残さない）
* 本文の `name` は、パスの名前と同じでなければならない。違えば `400`（`invalid_arguments`。`detail` に、名前は名前を直すエンドポイントで直すこと）。名前は変えない
* 確かめる順：`Content-Type`（`415`）→ 本文の形（`400`）→ 本文の `name` がパスの名前と同じか（`400`）→ パスの名前の手順があるか（`404`、`procedure_not_found`）→ `update_procedure` の「保存と確かめ」の表（`422`。直す手順を呼んでいる手順が大きすぎなくなるかも含む）→ 保存

### 手順の名前を直す

* `PATCH /api/procedures/{name}`：本文は `{"name": <新しい名前>}`（ほかの欄は置かない）。`rename_procedure` と同じ振る舞いで、パスの名前で指した手順の名前を直し、`200` で、直した後の名前で、作るときと同じ形を返す。中身は変えない。呼んでいる手順の `call_procedure` は切れない（`get_procedure` で、呼ばれる手順の今の名前が返る）
* 新しい名前がパスの名前と同じときは、何も変えずに `200`
* 確かめる順：`Content-Type`（`415`）→ 本文の形（`400`。`name` がない・ほかの欄がある・手順の名前の形に合わない）→ パスの名前の手順があるか（`404`）→ 新しい名前の手順がもうないか（`409`、`procedure_already_exists`。どちらの手順も変えない）→ 直す

### 手順を消す

* `DELETE /api/procedures/{name}`：`delete_procedure` と同じ振る舞いで消し、`204`（本文なし）を返す。本文と `Content-Type` は見ない
* 確かめる順：パスの名前の手順があるか（`404`）→ ほかの手順から呼ばれていないか（`409`、`procedure_in_use`。`detail` に、直接呼んでいる手順の名前を、名前の Unicode のコードポイントの順で）→ 消す

### 共通のこと

* `{name}` は 0010 と同じく、手順の名前をパーセントエンコードしたもの。名前の形に合わない名前は `404` の `procedure_not_found`。ただし `PUT` では、本文の `name`（形に合うもの）と必ず違うので、確かめる順のとおり `400` の `invalid_arguments` になる
* 同じ `code` の HTTP のステータスは、どこで当たったかで分ける：パスの名前の手順がないときの `procedure_not_found` は `404`、本文の `call_procedure` の呼ぶ手順がないときは `422`。`procedure_already_exists`・`procedure_in_use` は `409`
* 確かめと保存の間に、ほかの保存（MCP の保存のツールも、この四つのエンドポイントも）が入って、循環・大きすぎる手順・ない手順への呼び出しができることはない（今の MCP の保存の決まりを、インターフェースをまたいで効かせる）
* 再生中に、再生している手順を直す・名前を直す・消すことも断らない。再生は、始めに読んだ中身と名前で最後まで流す（0006・0008 のまま）
* 本文の大きさに上限は置かない（0010 の再生と同じ）
* パスとメソッド：`/api/procedures` は `GET`・`POST`、`/api/procedures/{name}` は `GET`・`PUT`・`PATCH`・`DELETE`、`/api/procedures/{name}/runs` は `POST` だけ。ほかのメソッド（`OPTIONS`・`HEAD` も）は `405`（`method_not_allowed`、`Allow` にそのパスのメソッド）
* `Content-Type` の確かめ（`415`）は、本文を受けるメソッド（`POST`・`PUT`・`PATCH`）で行う。決まり（メディアタイプが `application/json`、大文字と小文字は区別しない、パラメータは見ない）は 0010 のまま
* ログは、0010 の REST と同じ形（呼ばれたことと、返した `code`）で出し、文脈の `operation` は同じ中身の MCP のツールの名前にする。保存した・直した・名前を直した・消したことは、MCP のツールと同じ出来事で出す。本文の手順の JSON（説明・操作の引数）はログに出さない

## 画面（仮）

画面の部品・見た目・文面は qata-web の作業者に任せる（機能要件の「任せること」）。出すものは次のとおり。

### 一覧から作る

* 手順の一覧の画面（空のときも、読めなかったときも）に、作る画面に移る手段を置く
* 一覧が空のときは、上の「0010 から変えること」のとおり出す

### 作る画面

* 手順の JSON を書く文字の入力欄と、保存するボタンと、取りやめる手段を置く
* 入力欄には、初めから、手順の JSON の書き方が分かるひな形を入れておく（中身は任せる。名前が空のままなら、保存で `invalid_arguments` が返る）
* 書ける操作と引数の書き方を、画面の中で読める（文の中身と、どこに出すかは任せる）
* 保存するボタンを押すと、入力欄の文字をそのまま本文にして `POST /api/procedures` を呼ぶ。返るまでの間は、保存していることを出し、保存するボタンと入力欄を押せなくする
* 保存できたら（`201`）、返った名前の手順の中身の画面に移る
* 断られたら（Problem）、作る画面のまま、入力欄の文字を残して、断られたことと、`code` と説明（あれば）を出す。書き直して、もう一度保存できる
* 返らなかったら（つながらない・切れた）、そのことと、保存されたかどうか分からないので一覧で確かめることを出す。入力欄の文字は残す
* 取りやめると、何も保存せずに一覧の画面に移る（書きかけは確かめずに消える）

### 直す画面

* 手順の中身の画面に、直す画面に移る手段を置く
* 直す画面を開くと、`GET /api/procedures/{name}` で手順を読み、手順の JSON を字下げして入力欄に入れる。読めなかったときの出し方は、0010 の中身の画面と同じ（ないときは、ないことと一覧に戻る手段）
* 名前は直す画面では直せないこと（名前を直すのは、中身の画面の名前を直す操作）を、入力欄の近くに出す
* 保存するボタンを押すと、入力欄の文字をそのまま本文にして `PUT /api/procedures/{name}`（パスは、開いた手順の名前）を呼ぶ。返るまでの間は、保存していることを出し、保存するボタンと入力欄を押せなくする
* 保存できたら（`200`）、その手順の中身の画面に移る（中身は読み直す）
* 断られたとき・返らなかったときは、作る画面と同じく、直す画面のまま文字を残して出す（返らなかったときは「直されたかどうか分からない」）
* 取りやめると、何も保存せずに、その手順の中身の画面に移る
* 直す画面の URL を開き直す（読み直す・貼って開く）と、その手順を読み直した直す画面が出る（書きかけは残らない）

### 名前を直す

* 手順の中身の画面に、名前を直す操作を置く。押すと、新しい名前の入力欄（初めは今の名前）と、直すボタンと、取りやめるボタンのある表示を出す
* 直すボタンを押すと、入力欄の文字を `name` にして `PATCH /api/procedures/{name}` を呼ぶ（画面では名前の形を確かめない）。返るまでの間は、直していることを出し、直すボタンを押せなくする
* 直せたら（`200`）、返った名前の手順の中身の画面に移る（URL も新しい名前になる）
* 断られたとき（`procedure_already_exists`・`invalid_arguments`・`procedure_not_found` など）は、表示を閉じずに、断られたことと `code` と説明（あれば）を出す。返らなかったときは、そのことと、直されたかどうか分からないことを出す
* 取りやめると、何もせずに表示を閉じる

### 消す

* 手順の中身の画面に、消す操作を置く。押すと、確かめの表示を出す。表示には、消す手順の名前と、消すと元に戻せないことを書き、消すボタンと取りやめるボタンを置く（初めのフォーカスは取りやめるボタン）。消すボタンを押したときだけ `DELETE /api/procedures/{name}` を呼ぶ。返るまでの間は、消していることを出し、消すボタンを押せなくする
* 消せたら（`204`）、手順の一覧の画面に移る
* 断られたとき（`procedure_in_use` なら、`detail` に呼んでいる手順の名前がある）は、表示を閉じずに、断られたことと `code` と説明（あれば）を出す。返らなかったときは、そのことと、消されたかどうか分からないことを出す
* 取りやめると、何もせずに表示を閉じる

### 名前が `.`・`..` になったとき

* 作る・名前を直すで、保存した名前が `.` か `..` のときは、中身の画面に移らず、一覧の画面に移る（その手順は、0010 のとおり、一覧に出るが画面では開けない）

### 再生との関わり

* 中身の画面で、自分で始めた再生の結果を待っている間も、直す画面に移る・名前を直す・消すことはできる（qata-server は断らない）。画面を移ると、0010 のとおり再生は止めず、結果は見られなくなる

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-server | REST のエンドポイント（作る・直す・名前を直す・消す）を足し、MCP の保存のツールと同じ中身を呼ぶ。`Content-Type` の確かめを `PUT`・`PATCH` に広げ、`Allow` を直す | [qata-server.md](qata-server.md) |
| qata-web | 一覧から作る画面へ、中身から直す画面へ移る手段。作る画面・直す画面、名前を直す・消す表示。一覧が空のときの出し方を変える | [qata-web.md](qata-web.md) |

qata-agent は変えない（作る・直す・名前を直す・消すは、テストする端末を操作しない）。

qata-web は、0010 と同じく、契約（`openapi.yaml`）から型を作って呼ぶので、qata-server の作業者の PR を待たずに、契約から作り始められる。二つの PR がどちらもマージされてから、下の受け入れ条件を通しで確かめる。

## 契約

担当に振る前に、次を入れる（入れる時期は、リードの決まりの「一回りの流れ」の 3）。今あるパス・メソッド・項目の名前・形・意味は変えない（足すだけ）。`contracts/schemas/` と `contracts/README.md` は変えない。

二人の作業者を、どちらも契約を入れた後の main から切らせる扱いになる（0010 と同じ）。

### `contracts/qata-server/openapi.yaml`（足す）

#### `info` の説明

* 確かめの 5 を、「`POST` では」から「本文を受けるメソッド（`POST`・`PUT`・`PATCH`）では」に広げる。`DELETE` は本文と `Content-Type` を見ないことを書く（今ある `POST` の振る舞いは変えない）

#### パス

今ある `GET /api/procedures`・`GET /api/procedures/{name}`・`POST /api/procedures/{name}/runs` は変えない。次を足す。

| メソッドとパス | operationId | 引数 | 本文 | 成功の応答 | エラー（HTTP と `code`） |
| --- | --- | --- | --- | --- | --- |
| `POST /api/procedures` | `createProcedure` | なし | `../schemas/procedure.schema.json`（必須。`application/json`） | `201` `ProcedureSummary` | `400` `invalid_arguments`、`409` `procedure_already_exists`、`415` `unsupported_media_type`、`422` `procedure_not_found`・`procedure_call_cycle`・`procedure_too_large`・`procedure_values_mismatch`、と共通の四つ |
| `PUT /api/procedures/{name}` | `updateProcedure` | パスの `name`（`ProcedureName`） | `../schemas/procedure.schema.json`（必須。`application/json`） | `200` `ProcedureSummary` | `400` `invalid_arguments`、`404` `procedure_not_found`、`415`、`422`（`POST` と同じ四つ）、と共通の四つ |
| `PATCH /api/procedures/{name}` | `renameProcedure` | パスの `name` | `RenameRequest`（必須。`application/json`） | `200` `ProcedureSummary` | `400` `invalid_arguments`、`404` `procedure_not_found`、`409` `procedure_already_exists`、`415`、と共通の四つ |
| `DELETE /api/procedures/{name}` | `deleteProcedure` | パスの `name` | なし | `204`（本文なし） | `404` `procedure_not_found`、`409` `procedure_in_use`、と共通の四つ |

* 共通の四つは、0010 のとおり `403` `client_not_allowed`・`origin_not_allowed`、`405` `method_not_allowed`、`421` `host_not_allowed`、`500` `internal_error`
* エラーの本文は、どれも `application/problem+json` の `../schemas/problem.schema.json`
* 各パスの説明に、上の「REST のインターフェース」の確かめる順と、同じ中身の MCP のツールの名前と、再生中でも断らないことを書く。`PUT` の説明に、本文の `name` がパスの名前と違えば `400` であることを、`422` の説明に、`procedure_not_found` は本文の `call_procedure` の呼ぶ手順がないとき（パスの名前の手順がないときは `404`）であることを書く
* `ProcedureName` の説明（名前が `.`・`..` の手順は指せない）は、足した三つのメソッドにもそのまま当たる

#### `components.schemas`（足す）

```yaml
RenameRequest:
  type: object
  required: [name]
  additionalProperties: false
  properties:
    name:
      $ref: "../schemas/procedure.schema.json#/properties/name"
      description: 新しい名前。MCP の rename_procedure の new_name と同じ
```

`ProcedureSummary` は今のものを使う（作る・直す・名前を直すの応答。`description` は、ないときは空の文字）。

#### エラーの code（足すものはない）

足すエンドポイントで返す `code` は、どれも今あるもの（MCP の `mcp.md` の「エラーの code」と、0010 で足した `unsupported_media_type` など）で、意味も同じ。HTTP のステータスは次のとおり。

| `code` | HTTP | どんなとき |
| --- | --- | --- |
| `invalid_arguments` | 400 | 本文が JSON として読めない・形が違う（手順の形・操作の引数・パラメータ・参照の誤り）。`PUT` で本文の `name` がパスの名前と違う |
| `procedure_not_found` | 404 | パスの名前の手順がない（名前の形に合わないものも。ただし `PUT` で形に合わないときは、本文の `name` と違うので `400`） |
| `procedure_not_found` | 422 | `POST`・`PUT` の本文の `call_procedure` の呼ぶ手順がない。`detail` に何番目の操作かと、呼ぼうとした名前 |
| `procedure_already_exists` | 409 | `POST` で同じ名前の手順がもうある。`PATCH` で新しい名前の手順がもうある |
| `procedure_in_use` | 409 | `DELETE` で、ほかの手順から呼ばれている。`detail` に、直接呼んでいる手順の名前 |
| `procedure_call_cycle` | 422 | `POST`・`PUT` で、呼び出しが循環する |
| `procedure_too_large` | 422 | `POST`・`PUT` で、呼び出しを展開すると大きすぎる |
| `procedure_values_mismatch` | 422 | `POST`・`PUT` で、`call_procedure` の `values` が呼ぶ手順のパラメータと合わない |
| `unsupported_media_type` | 415 | `POST`・`PUT`・`PATCH` の `Content-Type` が `application/json` でない |

### `contracts/qata-server/mcp.md`（書き足すだけ。意味は変えない）

* 「保存と確かめ」の「確かめと保存の間に、ほかの `create_procedure`・`update_procedure`・`delete_procedure` が入って…」の文に、REST のインターフェース（`openapi.yaml`）の作る・直す・名前を直す・消すも入らないことを足す。保存先は、MCP と REST で一つを分け合うことを書く

## 受け入れ条件

### 対話できるデスクトップの画面がなくても確かめられるもの

qata-agent を止めた状態で、qata-server を起動し、curl・MCP のクライアント・ヘッドレスのブラウザ（Playwright など）で確かめる。テストする端末の画面には働きかけない（作る・直す・名前を直す・消すは、テストする端末を操作しない）。始める前に、`apps/web` で `npm ci` と `npm run build` を実行しておく。ポートは既定の `8100` とし、手順のない保存先（`--db-file` で新しいファイルを指す）で起動する。

用意する手順（MCP の `create_procedure` で保存する）：

* W：パラメータ `ms`（`integer`、説明「待つ時間」）、操作は `wait` の `milliseconds` に `ms` の参照
* A：`tap_screen` (10, 20) → `press_key` `KeyA`
* C：`call_procedure` W（`values` `{"ms": 1000}`）→ `call_procedure` A
* L：`wait` 20000 → `take_screenshot`
* H：`wait` 1 を 100 個

REST のインターフェース（curl。`Origin` は付けない。本文を送るものは `Content-Type: application/json`）：

1. `POST /api/procedures` を、本文 `{"name": "R", "description": "作った", "operations": [{"operation": "wait", "arguments": {"milliseconds": 100}}]}` で呼ぶと、`201` で `{"name": "R", "description": "作った", "operation_count": 1}` が返る。MCP の `get_procedure` R が、送った本文と同じ中身を返し、`GET /api/procedures` に R が入る
2. もう一度同じ本文で呼ぶと、`409` で `procedure_already_exists`。R は変わらない（`get_procedure` R が 1 と同じ）
3. `POST /api/procedures` を次の本文で呼ぶと、どれも `400` の `invalid_arguments`（`application/problem+json`）で、何も保存しない（`GET /api/procedures` の中身が呼ぶ前と同じ）
   * `[]`・JSON として読めない文字（`{`）・`name` のない本文
   * 操作が `{"operation": "jump", "arguments": {}}` の手順、`wait` の `milliseconds` が `0` の手順：`detail` に「1 番目の操作」の意味のことが入る
   * パラメータを書かずに `wait` の `milliseconds` に `{"parameter": "ms"}` を書いた手順：`detail` に、何番目の操作かと `ms` が入る
4. `POST /api/procedures` を次の本文で呼ぶと、どれも `422` で、何も保存しない
   * 名前 X、操作 `call_procedure` NoSuch：`code` は `procedure_not_found`、`detail` に 1 番目の操作と `NoSuch`
   * 名前 Y、操作 `call_procedure` Y：`procedure_call_cycle`
   * 名前 Z、操作 `call_procedure` W（`values` なし）：`procedure_values_mismatch`、`detail` に `ms`
   * 名前 V、操作 `call_procedure` H を 11 個：`procedure_too_large`
5. `Content-Type: text/plain`（本文は 1 の形の正しい JSON、名前 T）と、`Content-Type` なしで `POST /api/procedures` を呼ぶと、どちらも `415` の `unsupported_media_type`。T は保存されない
6. `PUT /api/procedures/R` を、本文 `{"name": "R", "operations": [{"operation": "take_screenshot", "arguments": {}}]}` で呼ぶと、`200` で `{"name": "R", "description": "", "operation_count": 1}`。MCP の `get_procedure` R は、`description` がなく、操作が `take_screenshot` 一つ
7. `PUT` を次で呼ぶと、それぞれ次が返り、どの手順も変わらない
   * `PUT /api/procedures/R` で本文の `name` が `R2`：`400` の `invalid_arguments`
   * `PUT /api/procedures/NoSuch` で本文の `name` が `NoSuch`：`404` の `procedure_not_found`
   * `PUT /api/procedures/W` で本文が `{"name": "W", "parameters": [{"name": "ms", "type": "integer"}], "operations": [{"operation": "call_procedure", "arguments": {"name": "C"}}]}`：`422` の `procedure_call_cycle`
   * `PUT /api/procedures/R` で `Content-Type: text/plain`：`415`
8. `PATCH /api/procedures/R` を本文 `{"name": "R 改"}` で呼ぶと、`200` で `{"name": "R 改", "description": "", "operation_count": 1}`。`GET /api/procedures/R` は `404`、`GET /api/procedures/R%20%E6%94%B9` は `200`
9. `PATCH` を次で呼ぶと、それぞれ次が返る
   * `PATCH /api/procedures/A` を `{"name": "A2"}`：`200`。そのあと `GET /api/procedures/C` の 2 番目の操作の `call_procedure` の `name` が `A2`（呼び出しは切れない）。続けて `PATCH /api/procedures/A2` を `{"name": "A"}` で戻す
   * `PATCH /api/procedures/W` を `{"name": "C"}`：`409` の `procedure_already_exists`。W も C も変わらない
   * `PATCH /api/procedures/W` を `{"name": "W"}`：`200`、何も変わらない
   * `PATCH /api/procedures/NoSuch` を `{"name": "N"}`：`404` の `procedure_not_found`
   * `PATCH /api/procedures/W` を `{"new_name": "N"}`・`{"name": "a/b"}`・`{"name": "N", "other": 1}`：`400` の `invalid_arguments`
10. `DELETE /api/procedures/W` は `409` の `procedure_in_use`、`detail` に `C`。W は消えない。`DELETE /api/procedures/R%20%E6%94%B9` は `204` で本文なし。そのあとの `GET` は `404`、もう一度 `DELETE` すると `404` の `procedure_not_found`
11. パスとメソッド：`PUT /api/procedures` は `405` で `Allow` が `GET` と `POST`。`POST /api/procedures/W` は `405` で `Allow` が `GET`・`PUT`・`PATCH`・`DELETE`。`OPTIONS /api/procedures` と `OPTIONS /api/procedures/W` も `405`。0010 の受け入れ条件 1〜8 の、一覧・中身・再生の応答は変わらない（`POST /api/procedures` が `405` でなくなったことを除く）
12. 再生中でも断らない：MCP で `run_procedure` L を呼んで返りを待つ間に、`PUT /api/procedures/L` を本文 `{"name": "L", "operations": [{"operation": "wait", "arguments": {"milliseconds": 1}}]}` で呼ぶと、すぐに `200`。`POST /api/procedures` で新しい手順 P（`wait` 1）を作ると `201`、`DELETE /api/procedures/P` は `204`。MCP の `run_procedure` L は、20 秒より後に、始めに読んだ中身で 2 番目の操作（`take_screenshot`）まで進み、`procedure_step_failed` の `agent_unreachable` で返る
13. MCP と REST で保存先を分け合う：REST で作った手順を MCP の `update_procedure`・`rename_procedure`・`delete_procedure` で、MCP で作った手順を REST で、直す・名前を直す・消すことができ、どちらから読んでも同じ中身になる（1・6・8・10 と同じ確かめを、もう一方のインターフェースで行う）
14. MCP の `tools/list` のツールの名前と `inputSchema` は、この要件の前と同じ

ブラウザからの呼び出しを守る（curl とヘッドレスのブラウザ）：

15. `Origin: http://evil.example` を付けた `POST /api/procedures`（正しい本文）・`PUT /api/procedures/A`・`PATCH /api/procedures/A`・`DELETE /api/procedures/A` と、`Origin` なしで `Sec-Fetch-Site: cross-site` を付けた `DELETE /api/procedures/A` は、どれも `403` の `origin_not_allowed`。手順は作られず、A は変わらず、消えない。どの応答にも `Access-Control-Allow-` で始まるヘッダーがない
16. `Origin: http://127.0.0.1:8100` を付けた `POST /api/procedures`（名前 Q、`wait` 1）は `201`、`DELETE /api/procedures/Q` は `204`
17. ヘッドレスのブラウザで、qata-server と別のオリジン（`http://127.0.0.1:8765` などに、確かめのための HTML を置いて配る）のページを開く。そのページが、(1) `fetch` で `DELETE /api/procedures/A`、(2) `fetch` で `application/json` の `PUT /api/procedures/A`、(3) フォームの送信（`text/plain`）で `POST /api/procedures`、を行う。(1)(2) はブラウザがエラーにし、(3) は `403`（`origin_not_allowed`）が返る。そのあと `GET /api/procedures` で、A があり中身が変わらず、手順が増えていない

画面（ヘッドレスのブラウザ）：

18. qata-server を、手順のない別の新しい保存先（`--db-file`）で起動し直して `http://127.0.0.1:8100/` を開くと、保存した手順がないことと、作る画面に移る手段が出る（「今は Claude Code で作る」とだけ書いて、画面から作れないように読める文は出ない）。元の保存先で起動し直して開くと、手順がある一覧にも、作る画面に移る手段がある。19 からは、元の保存先のまま確かめる
19. 作る画面に移ると、入力欄に手順の JSON のひな形が入っている。入力欄を `{"name": "S1", "description": "画面で作った", "operations": [{"operation": "wait", "arguments": {"milliseconds": 100}}]}` にして保存すると、S1 の中身の画面に移り、説明「画面で作った」と、1 番目の操作 `wait` 100 ミリ秒が出る。`GET /api/procedures/S1` も同じ中身
20. 作る画面で、入力欄を `{` にして保存すると、作る画面のまま、断られたことと `invalid_arguments` が出て、入力欄に `{` が残る。続けて S1 と同じ名前の JSON にして保存すると、`procedure_already_exists` が出る。取りやめると、一覧の画面に移り、手順は増えていない
21. W の中身の画面から直す画面に移ると、入力欄に、`GET /api/procedures/W` と同じ中身の JSON（パラメータ `ms` と参照も）が入っていて、名前は名前を直す操作で直すことが出ている。`description` に「待つだけ」を足して保存すると、W の中身の画面に移り、説明「待つだけ」が出る。直す画面で `name` を `W2` に書き換えて保存すると、直す画面のまま `invalid_arguments` が出て、文字が残る。直す画面を読み直すと、W を読み直した中身が出る。取りやめると、W の中身の画面に移り、W は変わらない
22. S1 の中身の画面で名前を直す操作を押し、`S1 改` にして直すと、`S1 改` の中身の画面に移り、URL の `#` の後ろも新しい名前になり、読み直しても `S1 改` の中身が出る。W の中身の画面で `C` に直そうとすると、表示を閉じずに `procedure_already_exists` が出る。取りやめると、何も変わらない
23. W の中身の画面で消す操作を押すと、確かめの表示に W の名前と元に戻せないことが出て、初めのフォーカスが取りやめるボタンにある。取りやめると、W は消えない。消すボタンを押すと、表示を閉じずに `procedure_in_use` と、呼んでいる手順 C が出て、W は消えない。`S1 改` の中身の画面で消すと、一覧の画面に移り、`S1 改` は一覧にない
24. 作る画面で、名前が `メモ帳 #1 ?50%`（操作は `wait` 100）の手順を作ると、その中身の画面に移る。続けて次を行うと、それぞれ次が出る
    * 直す画面で `description` に「記号の名前」を足して保存すると、その手順の中身の画面に移り、説明「記号の名前」が出る
    * 名前を直すで `メモ帳 #1 ?50% 改` にすると、その中身の画面に移り、読み直しても出る。`GET /api/procedures/%E3%83%A1%E3%83%A2%E5%B8%B3%20%231%20%3F50%25` は `404`
    * 消すと一覧の画面に移り、一覧に `メモ帳 #1 ?50% 改` がない
    * 名前が `.` の手順を作ると、一覧の画面に移り、一覧の `.` に画面では開けないことが添えてある
25. 画面を開いている間のリクエストは、どれも `http://127.0.0.1:8100` に行く（ほかのオリジンに行かない）
26. qata-server の作業者の PR に、次を確かめるテストと、どのテストかが書いてある
    * 四つのエンドポイントが、MCP の `create_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure` と同じ中身を呼ぶ（保存した中身・断る `code`・`detail` の中身が同じ）
    * 確かめる順（`Content-Type` → 形 → `PUT` の名前の一致 → パスの手順があるか・同じ名前がないか → 保存の確かめの表）と、どこで断っても保存せず今ある手順を変えないこと
    * `procedure_not_found` の HTTP のステータスを、パスの手順と本文の呼ぶ手順で分けること
    * 再生中でも断らないこと。確かめと保存の間に、MCP と REST の保存が入らないこと
    * `Allow` と `405`、`PUT`・`PATCH` の `Content-Type` の確かめ、`DELETE` で本文を見ないこと
    * 本文の手順の JSON がログに出ないこと
27. qata-web の作業者の PR に、次を確かめるテスト（qata-server をモックにした部品と画面のテスト、か E2E）と、どのテストかが書いてある
    * 一覧から作る画面へ、中身から直す画面へ移ること。一覧が空のときの出し方
    * 作る・直す：入力欄の文字をそのまま送ること、保存している間の表示、保存できた・断られた・返らなかったの出し方と移り先、取りやめ、直す画面の読み直し
    * 名前を直す・消す：表示、取りやめ、直せた・消せた・断られた・返らなかったの出し方と移り先。消すの初めのフォーカス
    * 保存した名前が `.`・`..` のときに一覧に移ること
28. どんなときにどのエラーを返すかの一覧が、qata-server の作業者の PR の説明にある（足したエンドポイントの `code` と HTTP のステータス）

### 対話できるデスクトップの画面で確かめるもの

なし（作る・直す・名前を直す・消すは、テストする端末を操作しない。画面はヘッドレスのブラウザで確かめられる）。
