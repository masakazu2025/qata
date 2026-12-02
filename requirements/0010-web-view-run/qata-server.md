# 0010 qata-web で、手順を一覧し、中を見て、再生する：qata-server への機能要件

全体は [README.md](README.md) にある。

## 機能要件

* qata-web のための REST のインターフェースを足す：`GET /api/procedures`（一覧）・`GET /api/procedures/{name}`（中身）・`POST /api/procedures/{name}/runs`（再生）。中身は、MCP の `list_procedures`・`get_procedure`・`run_procedure` が呼ぶのと同じ振る舞いを呼ぶ
* REST の再生も、MCP の再生と同じ「再生中」に入れる。呼んだ側の接続が切れたら、MCP と同じく止める
* チェックアウトしたリポジトリの `apps/web/dist`（画面のファイル）を、`/` から配る
* `/mcp` の外で `Host` を、`/api/` の下で `Origin` と `Sec-Fetch-Site` を、`POST` で `Content-Type` を確かめ、クロスサイトの呼び出しと DNS リバインディングを断る。CORS の許可は返さない。画面のファイルの応答に、埋め込ませないヘッダーを付ける
* 受け渡しの形は [contracts/qata-server/openapi.yaml](../../contracts/qata-server/openapi.yaml)（REST のインターフェース。この要件で新しく足す）と [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md)（MCP のインターフェース。今の振る舞いを書き足すだけ）を正とする（README の「契約」を、先に入れる）

## 設計の範囲

### 決まったこと

作業者が変えてはいけない振る舞い。0006〜0009 の「決まったこと」はそのまま守り、次を足す。MCP のツールの名前・引数・結果・意味は変えない。

* REST のインターフェース（仮）
  * `GET /api/procedures` は、`list_procedures` の結果の文字と同じ中身の JSON を `200` で返す
  * `GET /api/procedures/{name}` は、`get_procedure` の結果の文字と同じ中身の JSON を `200` で返す。`{name}` はパーセントエンコードした手順の名前。ない名前（名前の形に合わないものも）は `404` の `procedure_not_found`
  * `POST /api/procedures/{name}/runs` の本文は `{"values": {...}}`（`values` は省いてよく、形と意味は `run_procedure` の `values` と同じ。ほかの欄は置かない）。再生が終わってから応答を返す
  * 再生の確かめる順：`Content-Type` が `application/json`（`415` `unsupported_media_type`）→ 本文の形（`400` `invalid_arguments`）→ 再生中か（`409` `procedure_running`、`detail` に再生中の手順の名前）→ 手順があるか（`404` `procedure_not_found`）→ `values` が合うか（`422` `procedure_values_mismatch`、`detail` は MCP と同じ中身）→ 始める前の確かめ → 再生。ここまでで断ったら、再生中を作らず、操作を一つも実行しない
  * 再生を始めた後は `200` の再生の結果で返す。最後まで実行できたら `outcome` が `completed`（`procedure_name`・`operation_count`・`images`）。途中で止まったら（始める前の確かめで止まったときも）`outcome` が `stopped`（`procedure_name`・`operation_count`・`stopped_at`・`code`・あれば `detail`）で、画像は返さない。中身は `run_procedure` の結果と同じ（個数・画像の順・道筋・元の `code`・元の説明）
  * 予期しないエラーは `500` の `internal_error`（`detail` なし）
  * `/api/` の下のないパス（末尾の `/` も）は `404` `not_found`、あるパスを受け付けないメソッド（`OPTIONS` も）は `405` `method_not_allowed`（`Allow` 付き）。転送しない
  * エラーは Problem Details（`application/problem+json`）。渡した値と置き換えた後の値は、応答の説明とログに出さない
* 再生中を分け合う（仮）
  * 再生中は qata-server 全体で一つ。REST で再生している間は、MCP の `take_screenshot`・`press_key`・`tap_screen`・`run_procedure` を `procedure_running`（二行目は REST で再生している手順の名前）で断り、REST の再生も `409` で断る。MCP で再生している間は、REST の再生を `409` で断る
  * 一覧と中身の REST は、再生中でも断らない
  * REST で再生している間に、呼んだ側の接続が切れたら、MCP で呼ぶ側が切れたときと同じく（0007）、それが分かった時点で次の操作に進まずに止め、再生中を解く。`wait` の途中ならやめ、qata-agent を呼んでいる途中の操作はその呼び出しが終わってから止める。ログに、何番目の操作の後で取り消しにより止めたかを出す
* 画面のファイルを配る（仮）
  * チェックアウトしたリポジトリの `apps/web/dist` を、`/` から配る（`/` は `index.html`）。そこにあるファイルだけを配り、ないパスは今のとおり `404` の `not_found`（ないパスを `index.html` に読み替えない）
  * 画面のファイルがなくても起動し、MCP は使える。そのときの `/` は `404` の `not_found`。起動のときのログ（`warning`）に、画面のファイルがないことと、`apps/web` で `npm run build` することを出す（場所の絶対パスは出さない）
  * 起動の引数は足さない。`/docs`・`/redoc`・`/openapi.json` は今のとおり置かない
* ブラウザからの呼び出しを守る（仮）
  * 確かめる順：接続元がループバック（今のまま、`403` `client_not_allowed`）→ `Host`（`/mcp` の外。`127.0.0.1:<ポート>`・`localhost:<ポート>`・`[::1]:<ポート>` のどれか。ポートは待ち受けるもの。ほかは `421` `host_not_allowed`）→（`/api/` の下。パスはパーセントデコードした後のもので、ルーティングと同じに見る）`Origin`（あるなら qata-server のオリジン `http://127.0.0.1:<ポート>`・`http://localhost:<ポート>`・`http://[::1]:<ポート>` のどれか。ほかは `null` も含めて `403` `origin_not_allowed`）と `Sec-Fetch-Site`（あるなら `same-origin` か `none`。ほかは `403` `origin_not_allowed`）→ パスとメソッド → `Content-Type`（`POST`。メディアタイプが `application/json` か。大文字と小文字は区別せず、`charset` などのパラメータは見ない）→ 本文。最初に当たったものだけを返す
  * `Origin` も `Sec-Fetch-Site` もない呼び出しは、ほかの確かめを通れば受ける
  * どの応答にも、CORS の許可（`Access-Control-Allow-` で始まるヘッダー）を付けない
  * 画面のファイルの応答のうち、HTML を返すものはみな（`/` と `/index.html` を含む）、`Content-Security-Policy` の `frame-ancestors 'none'` と `X-Frame-Options: DENY` を付ける
  * `/mcp` の振る舞い（MCP の SDK の `Host`・`Origin`・`Content-Type` の確かめ、`OPTIONS` の `405`）は変えない
  * ログには、断ったこと（`code` とパス。`Origin`・`Host` の値はそのまま出さない）を出す
* ログ（仮）
  * REST の呼び出しも、ツールの呼び出しと同じ形で、呼ばれたことと返した `code`（再生の結果なら `outcome` と元の `code`）を出す
* 実装で決めたこと（仮）
  * パスのパーセントエンコードは、デコードした後のパスでルーティングする。名前に `%2F` を含むパスは区切りが増えるので、ほかのエンドポイントに当たらなければ `404` の `not_found`、当たればそのエンドポイントとして扱う
  * `GET` のエンドポイントへの `HEAD` は `405`。本文に `values` のほかの欄があるとき、欄の名前は `detail` に載せない。`Host` は大文字と小文字を区別して比べる
  * 画面のファイルには、HTML でないものにも埋め込ませないヘッダーを付け、あわせて `X-Content-Type-Options: nosniff` と `Cache-Control: no-cache` を付ける。起動の後でビルドし直しても、起動し直さずに今あるものを配る。`HEAD` は受け、ほかのメソッドは `405`（`Allow: GET, HEAD`）
  * 再生の本文の大きさに上限は置かない（`/mcp` と同じ）

### 任せること

作業者が仮に決めて進め、PR の説明の「要件の段への提案」に書くこと。

* `rest/` のファイルの分け方と、`procedures/service.py` を MCP と REST から呼ぶ形（アプリの構造の目指す形の「移すとき」の 9）。ADR に残す
* 接続が切れたことを知るしかた（今の MCP の取り消しのしくみを広げるか、REST の側で別に見るか）。切れたら止めること・再生中を解くことを守る範囲で
* `Host`・`Origin`・`Sec-Fetch-Site`・`Content-Type` を確かめる場所（ASGI のミドルウェアか、FastAPI の依存か）と、今の `LoopbackOnly` との並べ方。決まった順を守る範囲で
* 画面のファイルの場所の見つけ方（契約を見つけるのと同じしかたなど）。テストでは場所を差し替えられるようにしてよい（起動の引数には出さない）
* Problem の `title` と `detail` の文面（`detail` に入れる中身は「決まったこと」のとおり）
* ログの出来事の番号とレベル（画面のファイルがないことは `warning`）
* 契約の `openapi.yaml` を、テストでどう突き合わせるか（応答を JSON Schema で確かめるなど）

### 扱わないこと

設計の図や表に出してはいけない状態や操作。

* 手順を作る・直す・名前を直す・消す REST（ステップ 10）
* 再生の結果・画像を保存すること、後から読むエンドポイント（ステップ 21・25）
* 再生を止めるエンドポイント、今の再生中を返すエンドポイント、再生の全体にかける時間の上限
* 途中で止まったときに、それまでに撮った画像を返すこと
* 一つずつの操作（撮る・キー・タップ）の REST
* CORS で別のオリジンを許すこと、qata-server のオリジンを設定で変えること、認証、ほかの端末から受けること（ステップ 39）
* 画面のためにないパスを `index.html` に読み替えること（画面の中の場所は `#` の後ろで表す）
* 画面のファイルの場所を変える起動の引数・環境変数
* MCP のツールの名前・引数・結果を変えること、`/mcp` の `Origin` の確かめを絞ること
* ウィンドウを前面に出す操作（qata-agent も含めて）
* 名前が `.`・`..` の手順を REST で指せるようにすること
* 0006〜0009 の対象外のまま：手順の版、断らずに待たせること、複数の端末
