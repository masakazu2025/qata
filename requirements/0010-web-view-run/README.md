# 0010 qata-web で、手順を一覧し、中を見て、再生する

## どのアイディアのどのステップか

[アイディア 0001](../../ideas/0001-legacy-app-testing/) の [ステップ 9](../../ideas/0001-legacy-app-testing/steps.md)：qata-web で、手順を一覧し、中を見て、再生できる。

* 新しい軸：インターフェース：qata-web から見る・再生する
* 前提にするもの：要件 [0006](../0006-procedures/)（手順を保存して、名前で再生する）・[0007](../0007-wait-and-busy/)（再生中はほかを断り、決めた時間だけ待つ）・[0008](../0008-call-procedure/)（手順の中から、ほかの手順を呼ぶ）・[0009](../0009-procedure-values/)（呼ぶときに値を渡す）。どれも main に入っていて、作業者の PR もマージ済み

0006〜0009 の「決まったこと」（手順の形・保存・再生の振る舞い・再生中の決まり・取り消し・呼び出し・渡す値）は書き直さない。qata-server に、qata-web から呼ぶ REST のインターフェースを足し、MCP のツールと同じ中身（手順の一覧・中身・再生）を呼べるようにする。qata-web に、最初の画面（手順の一覧と、手順の中身を見て再生する画面）を作る。作る・直す・消すは、次のステップ 10 で足す。

## 目的

今の qata は、手順を Claude Code（MCP のクライアント）からしか扱えない。保存した手順を一覧したり、中を見たり、再生したりするにも、Claude Code に頼むか、JSON を読むしかない。

ブラウザで qata-web を開いて、保存した手順を一覧し、一つ選んで中の操作を見て、値を入れて再生し、結果（止まった場所や、撮った画像）を見られるようにする。アイディアの「手順にまとめて使い回す」の節の「手順は、qata-web からも、MCP からも、作れて使える」のうち、qata-web から使うところにあたる。

あわせて、qata-server に、ブラウザから呼ぶ初めてのインターフェース（REST）ができる。REST の再生は、テストする端末を実際に操作する。qata-server は同じ端末からだけ受けるが、同じ端末のブラウザで開いたほかのサイトのページからは、ブラウザを通して qata-server を呼べてしまう。そうした呼び出しを断る決まりを、このステップで入れる。

## 言葉

| 言葉 | 意味 |
| --- | --- |
| REST のインターフェース | qata-server が、qata-web のために出す HTTP のインターフェース。パスは `/api/` で始まる。形は `contracts/qata-server/openapi.yaml`（このステップで新しく足す） |
| 画面のファイル | qata-web をビルドしてできるファイル（HTML・JavaScript・CSS など）。`apps/web` で `npm run build` すると `apps/web/dist` にできる |
| 画面（qata-web の） | この要件で「画面」とだけ書くときは、qata-web のページのこと。テストする端末の画面は「テストする端末の画面」と書く |
| 画面の入口 | 利用する人がブラウザで開く URL。`http://127.0.0.1:<qata-server のポート>/` |
| オリジン | Web の言葉で、URL の方式・ホスト・ポートの組（`http://127.0.0.1:8100` など）。ブラウザは、ページのオリジンを、リクエストのヘッダー `Origin` で送る |
| qata-server のオリジン | qata-server が待ち受けるポートでの、`http://127.0.0.1:<ポート>`・`http://localhost:<ポート>`・`http://[::1]:<ポート>` の三つ |
| クロスサイトの呼び出し | 利用する人が同じ端末のブラウザで開いた、ほかのサイト（qata-server のオリジンでないページ）から、ブラウザを通して qata-server を呼ぶこと。JavaScript の `fetch`、フォームの送信、`iframe` での埋め込みなど |
| DNS リバインディング | ほかのサイトの名前（`evil.example` など）を、途中で `127.0.0.1` に向け直して、ブラウザにほかのサイトのページとして qata-server を呼ばせること。リクエストのヘッダー `Host` が、qata-server の名前でなくなる |
| 前面のウィンドウ | Windows で、今キーボードの入力を受けるウィンドウ（フォアグラウンドウィンドウ）。キーを押す操作は、ここに届く |
| 再生の結果 | REST で再生したときに返すもの。最後まで実行できた（撮った画像つき）か、途中で止まった（止まった場所・`code`・説明つき）か |
| 止まった場所 | 0008 の、再生で止まった操作までの呼び出しの道筋。一段ごとに、手順の名前・何番目の操作か・操作の名前 |

* 「オリジン」「クロスサイト」「DNS リバインディング」「フォアグラウンドウィンドウ」は Web と Windows で定まった言い方なので採った。用語集（general）にはまだない（用語集は更新を止めているので、ここに書く）

## やりたいこと

* qata-server に REST のインターフェースを足す：手順の一覧（`GET /api/procedures`）・手順の中身（`GET /api/procedures/{name}`）・手順の再生（`POST /api/procedures/{name}/runs`）。中身は、MCP の `list_procedures`・`get_procedure`・`run_procedure` と同じ振る舞いを呼ぶ
* qata-server が、画面のファイルを、画面の入口から配る。利用する人は qata-server だけを起動し、ブラウザで画面の入口を開く
* REST の再生と MCP の再生は、同じ「再生中」を分け合う（下の「再生中を分け合う」）
* qata-server が、クロスサイトの呼び出しと DNS リバインディングを断る（下の「ブラウザからの呼び出しを守る」）
* qata-web に、手順の一覧の画面と、手順の中身を見て再生する画面を作る。再生の結果（文字・止まった場所・撮った画像）を画面に出す。結果は保存しない
* 画面から再生を始める前に、キーやタップが前面のウィンドウに届くことを知らせ、確かめてから始める（下の「前面のウィンドウ」）

## 対象外

* qata-web から手順を作る・直す・名前を直す・消すこと。ステップ 10（そこで、作る・直す・消すエンドポイントを足す）
* 再生の結果と撮った画像を保存すること・後から見ること。エビデンスはステップ 25 から、テストの結果はステップ 21 から
* 再生を画面から止める（取り消す）手段・再生の全体にかける時間の上限（0006 から引き続き [要件の候補](../candidates.md)）。ブラウザの接続が切れたときに止めることは、下の「再生中を分け合う」で扱う
* 今どの手順を再生しているか（MCP の再生も含めて）を、画面に出し続けること。断られたときに `procedure_running` の説明で分かるだけにする。[要件の候補](../candidates.md) に入れた
* 途中で止まったときに、それまでに撮った画像を返すこと（MCP の `run_procedure` と同じく、止まったときは画像を返さない）。[要件の候補](../candidates.md) に入れた
* 撮った画像を実寸で見る・拡大する・画像の上の位置を読むこと。[要件の候補](../candidates.md) に入れた
* テストするアプリのウィンドウを前面に出す操作・再生を始める前に待つ時間を置くこと。[要件の候補](../candidates.md) に入れた
* 一つずつの操作（`take_screenshot`・`press_key`・`tap_screen`）を画面から呼ぶこと
* 名前が `.` か `..` の手順を、画面と REST で扱うこと。ブラウザと HTTP のクライアントが、URL のパスの `.`・`..` を、`%2E` と書いても読み替えてしまうため。一覧には出るが、中身は開けない。[要件の候補](../candidates.md) に入れた
* qata-server の起動の引数を足すこと（画面のファイルの場所を変える引数など）
* qata-server をポート 80 で起動して画面を使うこと。ブラウザが `Host` と `Origin` にポートを付けないので、画面からの呼び出しは `421`・`403` で断られる（ポートを省いた形は受けない）
* ブラウザが応答を待つ時間の上限（ブラウザによる。Firefox の既定は応答のヘッダーまで 300 秒）を超える長い再生を、画面から最後まで流すこと。上限を過ぎるとブラウザが接続を切り、再生はそこで止まる。長い再生は MCP から呼ぶ
* qata-web を qata-server と別のオリジンで配ること・ほかの端末のブラウザから開くこと・認証。ステップ 39
* MCP のツールの名前・引数・結果の形・意味を変えること（変えない）
* 画面の英語の表示・言葉を切り替えること。画面は日本語で書く

## 起動のしかた（仮）

利用する人は、次の順で起動して、画面の入口を開く。

1. 一度だけ（と、qata-web を更新したとき）、`apps/web` で `npm ci` と `npm run build` を実行して、画面のファイル（`apps/web/dist`）を作る
2. 今のとおり、qata-agent と qata-server（`apps/server` で `uv run qata-server`）を起動する
3. ブラウザで `http://127.0.0.1:8100/`（ポートを `--port` で変えたときは、そのポート）を開く

* qata-server は、チェックアウトしたリポジトリの `apps/web/dist` を、画面の入口（`/`）から配る（キーの名前の一覧を、チェックアウトした `contracts/` から読むのと同じ扱い）。qata-web は、配られたページから、同じオリジンの `/api/` を呼ぶ。別のオリジンから呼ばないので、CORS は使わない
* 画面のファイルがないとき（ビルドしていない）も、qata-server は起動し、MCP は今のとおり使える。画面の入口は `404`（`not_found`）を返し、起動のときのログに、画面のファイルがないことと、`apps/web` で `npm run build` することを出す
* 画面の中の場所（どの手順の中身か）は、URL の `#` の後ろで表す。中身の画面の URL には、`#` の後ろに手順の名前を入れる。qata-server は、画面のファイルにあるパスだけを配り、ないパスは今のとおり `404`（`not_found`）を返す（画面のためにないパスを入口の HTML に読み替えない）。`#` の後ろの形（名前のエンコードのしかたなど）は qata-web が決める
* `/docs`・`/redoc`・`/openapi.json` は、今のとおり置かない。REST の形は契約（`contracts/qata-server/openapi.yaml`）を正にする
* 開発のときに Vite の開発サーバーから画面を出す方法は、作業者に任せる（利用する人の起動のしかたには入れない）。ただし、そのために qata-server の確かめ（下の「ブラウザからの呼び出しを守る」）を緩めない

選んだ理由：利用する人が起動するものを増やさず（qata-agent と qata-server の二つのまま）、画面と REST を同じオリジンにすれば、ブラウザからの呼び出しを「qata-server のオリジンからだけ受ける」の一つの決まりで守れるため。別のサーバー（Vite のプレビューなど）で配ると、起動するものが三つになり、qata-server がそのオリジンを知って許す設定が要る。

## REST のインターフェース（仮）

形は下の「契約」に書く。ここでは振る舞いを書く。

### 手順の一覧

* `GET /api/procedures`：`200` で、`list_procedures` の結果の文字と同じ中身の JSON（`{"procedures": [{"name", "description", "operation_count"}, ...]}`。並びは名前の Unicode のコードポイントの順。説明のない手順は `description` が空の文字）を返す

### 手順の中身

* `GET /api/procedures/{name}`：`200` で、`get_procedure` の結果の文字と同じ中身の JSON（`procedure.schema.json` の形。`parameters` と参照は保存したとおり。`call_procedure` の `name` は呼ばれる手順の今の名前）を返す
* `{name}` は手順の名前を、URL のパスの決まり（RFC 3986）でパーセントエンコードしたもの。空白・`#`・`?`・`%`・日本語などを含む名前も、エンコードすれば指せる
* その名前の手順がないとき（名前の形に合わないものも）：`404`、`code` は `procedure_not_found`

### 手順の再生

* `POST /api/procedures/{name}/runs`：本文は JSON の `{"values": {...}}`（`values` は省いてよい。形と意味は `run_procedure` の `values` と同じ）。名前で指した手順を、`run_procedure` と同じ振る舞いで再生し、終わってから応答を返す（再生している間、応答は返らない。ブラウザが応答を待つ時間の上限を超える長い再生は、ブラウザが接続を切るので、下の「再生中を分け合う」のとおり止まる）
* 確かめる順は `run_procedure` と同じにし、その前に本文の受け取り方を見る：`Content-Type` が `application/json` か（`415`、`unsupported_media_type`）→ 本文の形（JSON として読めない、object でない、`values` のほかの欄がある、`values` の形が違う：`400`、`invalid_arguments`）→ 再生中か（`409`、`procedure_running`）→ 手順があるか（`404`、`procedure_not_found`）→ `values` が手順のパラメータと合うか（`422`、`procedure_values_mismatch`）→ 始める前の確かめ → 再生
  * `procedure_running` の説明（`detail`）は、MCP の二行目と同じく、再生中の手順の名前を書く
  * `procedure_values_mismatch` の説明は、MCP と同じく、合わないパラメータの名前と、足りない・余る・種類が違うのどれか。渡した値は書かない
  * ここまでで断ったときは、再生中を作らず、操作を一つも実行しない（0007・0009 のまま）
* 再生を始めたら、結果は `200` の再生の結果で返す。途中で止まったことは、HTTP のエラーにしない（再生を受け付けて最後まで扱えたので）
  * 最後まで実行できた：`{"outcome": "completed", "procedure_name": <名前>, "operation_count": <個数>, "images": [{"media_type": "image/png", "data": <PNG を base64 にしたもの>}, ...]}`。`operation_count` と `images` の並びは `run_procedure` と同じ（個数は、その手順に書いた操作の個数。画像は、呼ばれる手順の中で撮ったものも、撮った順に）。撮っていなければ `images` は空の並び
  * 途中で止まった（始める前の確かめで止まったときも）：`{"outcome": "stopped", "procedure_name": <名前>, "operation_count": <個数>, "stopped_at": [{"procedure_name": <名前>, "operation_number": <番号>, "operation": <操作の名前>}, ...], "code": <元の code>, "detail": <元の説明（あれば）>}`。`stopped_at` は、`run_procedure` の `procedure_step_failed` の二行目の道筋と同じ中身を、一段ずつ並べたもの（番号は手順ごとに 1 から、名前は再生を始めたときに読んだ名前）。`code` と `detail` は、二行目の「元の code」と三行目の「元の説明」と同じ。画像は返さない
* 予期しないエラー：`500`、`internal_error`（今の決まりのとおり `detail` を付けない）

### 本文と応答で共通のこと

* 応答の本文は JSON。エラーは Problem Details（`application/problem+json`、`problem.schema.json`）
* `/api/` の下のないパス（末尾に `/` を付けた `/api/procedures/` も）は `404`（`not_found`）、あるパスを受け付けないメソッドで呼んだら `405`（`method_not_allowed`、`Allow` 付き）。転送（`307`）はしない
* 渡した値と、置き換えた後の値は、応答の説明とログに出さない（0009 のまま）

## 再生中を分け合う（仮）

* 「再生中」は、今のとおり qata-server 全体で一つ。REST の再生も MCP の再生も、同じ再生中に入り、同じ決まりで断る
  * REST で再生している間：MCP の `take_screenshot`・`press_key`・`tap_screen`・`run_procedure` は `procedure_running`（二行目は、REST で再生している手順の名前）。REST の再生も `409` の `procedure_running`
  * MCP で再生している間：REST の再生は `409` の `procedure_running`（説明は、MCP で再生している手順の名前）
  * 手順を読む REST（一覧と中身）は、再生中でも断らない（0007 で、保存するツールを断らないのと同じ）
* REST で再生している間に、呼んだ側の接続が切れたら（ブラウザのタブを閉じた・ページを読み直した・HTTP のクライアントが時間切れで切ったなど）、MCP で呼ぶ側が切れたときと同じく、それが分かった時点で次の操作に進まずに止め、再生中を解く（0007 の「呼ぶ側が切れたとき」のまま。`wait` の途中ならやめ、qata-agent を呼んでいる途中の操作は、その呼び出しが終わってから止める）。結果は返さず、ログに出す

選んだ理由：テストする端末は一つで、インターフェースが違っても、同時に二つの再生が端末を操作すると、どちらも思った結果にならないため。0007 の決まりを、インターフェースをまたいでそのまま効かせる。

## ブラウザからの呼び出しを守る（仮）

qata-server は今のとおり、ループバックのアドレスで待ち受け、接続元がループバックでなければ `403`（`client_not_allowed`）で断る。そのうえで、同じ端末のブラウザを通したクロスサイトの呼び出しと DNS リバインディングを、次で断る。

### REST のインターフェースと画面のファイル（`/mcp` の外）

| 確かめること | 当たったとき | 守るもの |
| --- | --- | --- |
| ヘッダー `Host` が、`127.0.0.1:<ポート>`・`localhost:<ポート>`・`[::1]:<ポート>`（ポートは qata-server が待ち受けるもの）のどれか | ほかなら `421`、`code` は `host_not_allowed` | DNS リバインディング |
| （`/api/` の下だけ。パスはパーセントデコードした後のもので見る）ヘッダー `Origin` があるなら、qata-server のオリジンのどれかと同じ | ほかなら（`null` も、同じホストの別のポートも）`403`、`code` は `origin_not_allowed` | クロスサイトの呼び出し |
| （`/api/` の下だけ）ヘッダー `Sec-Fetch-Site` があるなら、`same-origin` か `none` | ほか（`cross-site`・`same-site`）なら `403`、`code` は `origin_not_allowed` | `Origin` を送らないブラウザの呼び出し |
| （`POST` だけ）`Content-Type` のメディアタイプが `application/json`（大文字と小文字は区別しない。`; charset=utf-8` などのパラメータは見ない） | ほかなら `415`、`code` は `unsupported_media_type` | フォームの送信など、ブラウザが事前の確かめ（プリフライト）なしで送れる呼び出し |

* 確かめる順は、接続元（`client_not_allowed`）→ `Host` → （`/api/` の下）`Origin` と `Sec-Fetch-Site` → パスとメソッド（`404`・`405`）→ `Content-Type` → 本文、の順。最初に当たったものだけを返す
* CORS の許可は、どの応答にも付けない（`Access-Control-Allow-Origin` などのヘッダーを返さない）。`OPTIONS`（プリフライト）は、`/api/` のパスでは `405`（`method_not_allowed`）で返す（ほかの確かめに先に当たれば、その応答）
* `Origin` も `Sec-Fetch-Site` もない呼び出し（curl など、ブラウザでないクライアント）は、ほかの確かめを通れば受ける（接続元がループバックであることで守る。今の `/mcp` と同じ）
* 画面のファイルの応答のうち、HTML を返すものはみな（`/` と `/index.html` を含む）、ほかのサイトのページに埋め込ませないヘッダー（`Content-Security-Policy: frame-ancestors 'none'` と `X-Frame-Options: DENY`）を付ける。ほかのサイトが画面を見えないように埋め込み、利用する人に再生を押させること（クリックジャッキング）を防ぐ
* 画面は、qata-server から配るファイルだけで動き、ほかのオリジンからスクリプト・スタイル・フォント・画像を読み込まない

### `/mcp`（変えない）

今の `/mcp` は、MCP の SDK が、次でクロスサイトの呼び出しと DNS リバインディングを断っていることを確かめた。振る舞いは変えず、契約（`mcp.md` の「つなぎ方」）に、今の振る舞いとして書き足すだけにする。

* 確かめる順は、`POST` の `Content-Type` → `Host` → `Origin`（MCP の SDK の順）
* `Host` が `127.0.0.1`・`localhost`・`[::1]`（ポートは問わない）でなければ `421`（本文は `Invalid Host header`）
* `Origin` があり、`http://127.0.0.1`・`http://localhost`・`http://[::1]`（ポートは問わない）のどれでもなければ `403`（本文は `Invalid Origin header`）
* `POST` の `Content-Type` が `application/json` でなければ `400`（本文は `Invalid Content-Type header`）。ツールは呼ばない
* `OPTIONS` は `405`（JSON-RPC のエラー）で、CORS の許可を付けない。ブラウザは、`application/json` を送る前のプリフライトで止まる

`Origin` のポートを問わないので、同じ端末のほかのポートで開いたページからの `Origin` は、この確かめを通る。それでも、ツールを呼ぶ `POST` は `application/json` でなければ断られ、`application/json` で送るにはプリフライトが要り、CORS の許可を返さないので、ブラウザは送らない。そのため今のままで守れていると判断した（`Origin` を qata-server のオリジンだけに絞ることは、MCP の SDK の設定で、qata-server のポートを知って行う作りの話になるので、この要件では変えない）。

選んだ理由：REST の再生はテストする端末を実際に操作するので、`Origin` があるブラウザの呼び出しは、qata-server が配った画面からのものだけを受ける。プリフライトだけに頼らず、ブラウザが送るヘッダー（`Origin`・`Sec-Fetch-Site`）でも断り、二重に守る。

## 前面のウィンドウ（仮）

今は qata-agent・qata-server・ブラウザが同じ端末で動くので、画面で再生を押すと、ブラウザが前面のウィンドウのまま操作が始まる。キーを押す操作は前面のウィンドウに届くので、テストするアプリでなくブラウザに届きうる。タップは、その位置に表示されているもの（ブラウザが重なっていればブラウザ）に届く。

* 画面で再生を押すと、すぐには始めず、確かめの表示（ダイアログ）を出す。表示には、再生する手順の名前と、次の意味のことを書く：「再生を始めると、この端末で、手順の操作（キー・タップ）がそのまま送られる。キーは前面のウィンドウ（このブラウザのことがある）に届き、タップはその位置に表示されているものに届く。手順の初めに、テストするアプリのウィンドウをタップする操作を置くと、そのウィンドウが前面になる」。始めるボタンと、取りやめるボタンを置く。始めるボタンを押したときだけ、REST の再生を呼ぶ
* qata-server と qata-agent は変えない（ウィンドウを前面に出す操作は足さない）
* ブラウザに届いたキー（`F5` など）でページが読み直されると、接続が切れて、再生はそこで止まる（上の「再生中を分け合う」）

選んだ理由：ウィンドウを前面に出す操作や、始める前に待つ時間は、新しい操作の種類や決まりになり、この要件の軸（qata-web から見る・再生する）の外になるため。手順の初めにテストするアプリをタップすれば、今ある操作だけで前面を切り替えられる。後で別の端末から呼ぶ（ステップ 39）と、ブラウザとテストするアプリが別の端末になり、この問題はなくなる。

## 画面（仮）

画面の部品・見た目・文面は qata-web の作業者に任せる（機能要件の「任せること」）。出すものは次のとおり。

### 手順の一覧（画面の入口）

* 保存した手順を、`GET /api/procedures` の並びのとおりに並べる。一つずつ、名前・説明・操作の個数を出す。名前を選ぶと、その手順の中身の画面に移る
* 一つもないときは、保存した手順がないことと、今は Claude Code（MCP のツール `create_procedure`）で作ることを出す
* 読めなかったとき（qata-server につながらない、エラーが返った）は、そのことと、返った `code` と説明（あれば）を出す

### 手順の中身

* 名前・説明・パラメータ（名前・種類・説明）・操作の並びを出す。操作は、1 から数えた番号と、操作の名前と、引数を出す
  * 引数は、操作ごとに読める形で出す：`press_key` はキーの名前、`tap_screen` は位置 (x, y)、`wait` はミリ秒、`call_procedure` は呼ぶ手順の名前と渡す値。`take_screenshot` は引数なし
  * パラメータの参照は、書いたとおりの値と見分けがつく形で、パラメータの名前を出す
  * `call_procedure` の呼ぶ手順の名前から、その手順の中身の画面に移れる
  * 画面が知らない操作の名前（後のステップで足す操作）は、操作の名前と、引数の JSON をそのまま出す
* その手順がないとき（`procedure_not_found`）は、そのことと、一覧に戻る手段を出す
* 中身の画面の URL を開き直す（ブラウザで読み直す・URL を貼って開く）と、同じ手順の中身が出る

### 再生と再生の結果

* 中身の画面に、パラメータごとの入力欄と、再生するボタンを置く。パラメータのない手順は、入力欄を出さない
  * `string` の欄は、0〜500 文字の文字を入れる（空でもよい）
  * `integer` の欄は、半角の数字（前に `-` を付けてもよい）で書いた整数だけを受け付ける。空や整数でないときは、その欄にそのことを出し、再生を呼ばない
* 再生するボタンを押すと、上の「前面のウィンドウ」の確かめを出し、始めるを押したら REST の再生を呼ぶ。返るまでの間は、再生していることを出し、再生するボタンを押せなくする
* 返ったら、結果を中身の画面に出す。次に再生したら、前の結果は新しい結果に置き換える
  * 最後まで実行できた：「手順 <名前> を再生した（操作 <個数> 個）」の意味のことと、撮った画像を撮った順に並べ、1 から数えた番号を付ける。画像は画面の幅に収めて出す。撮っていなければ、画像がないことを出す
  * 途中で止まった：止まったことと、止まった場所（一段ずつ「手順 <名前> の <番号> 番目の操作（<操作の名前>）」）、`code`、説明（あれば）。それまでの操作は実行済みで、元に戻していないこと
  * 断られた（`409`・`404`・`422`・`400` など）：断られたことと、返った `code` と説明（`procedure_running` なら、再生中の手順の名前が分かる）
  * 返らなかった（qata-server につながらない、接続が切れた）：そのこと
* 結果は保存しない。画面を移る・読み直すと消える。画面の中でほかの画面に移っても、始めた再生は止めない（結果は見られなくなる）。ブラウザのタブを閉じる・読み直すと、接続が切れて再生は止まる

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-server | REST のインターフェース（一覧・中身・再生）を足し、MCP と同じ中身を呼ぶ。REST の再生も再生中に入れる。画面のファイルを配る。`Host`・`Origin`・`Sec-Fetch-Site`・`Content-Type` の確かめと、埋め込ませないヘッダー | [qata-server.md](qata-server.md) |
| qata-web | 手順の一覧の画面と、手順の中身を見て再生する画面。再生の前の確かめと、再生の結果の表示 | [qata-web.md](qata-web.md) |

qata-agent は変えない。qata-server から、今のとおり呼ばれるだけ。

qata-web は、qata-server の契約（`openapi.yaml`）から型を作って呼ぶので、qata-server の作業者の PR を待たずに、契約から作り始められる。二つの PR がどちらもマージされてから、下の受け入れ条件を通しで確かめる。

## 契約

担当に振る前に、次を入れる（入れる時期は、リードの決まりの「一回りの流れ」の 3）。今ある MCP のツールの名前・形・意味は変えない。`contracts/qata-server/openapi.yaml` は新しく足すファイルで、`contracts/schemas/` は変えない。

qata-server のテストが突き合わせる REST の形と、qata-web が型を作る元を足すので、二人の作業者を、どちらも契約を入れた後の main から切らせる扱いになる。

### `contracts/qata-server/openapi.yaml`（新しく足す）

OpenAPI 3.1。名前は、コーディングの決まりの「命名」（JSON の欄と `code` は snake_case、REST のパスは kebab-case の複数形の名詞）に従う。

* `info`：タイトルは `qata-server`。説明に、qata-web のための REST のインターフェースであること、MCP のインターフェースは `mcp.md` にあること、同じ端末からだけ受けること（下の「受け付ける呼び出し」）を書く
* `servers`：`http://127.0.0.1:8100`（ポートの既定。起動のときに変えられる、と説明に書く）
* 受け付ける呼び出し（`info` の説明か、各パスの説明に書く）：上の「ブラウザからの呼び出しを守る」の表と順、CORS の許可を付けないこと、`Origin` も `Sec-Fetch-Site` もない呼び出しは受けること

#### パス

| メソッドとパス | 引数 | 本文 | `200` の応答 | エラー（HTTP と `code`） |
| --- | --- | --- | --- | --- |
| `GET /api/procedures` | なし | なし | `ProcedureList` | `403` `client_not_allowed`・`origin_not_allowed`、`421` `host_not_allowed`、`405` `method_not_allowed`、`500` `internal_error` |
| `GET /api/procedures/{name}` | パスの `name`（文字。手順の名前をパーセントエンコードしたもの） | なし | `procedure.schema.json`（`$ref: ../schemas/procedure.schema.json`） | 上の四つと、`404` `procedure_not_found` |
| `POST /api/procedures/{name}/runs` | パスの `name`（同上） | `RunRequest`（必須。`application/json`） | `RunResult` | 上の四つと、`400` `invalid_arguments`、`404` `procedure_not_found`、`409` `procedure_running`、`415` `unsupported_media_type`、`422` `procedure_values_mismatch` |

* エラーの本文は、どれも `application/problem+json` の `../schemas/problem.schema.json`
* `/api/` の下のないパスは `404` `not_found`、あるパスを受け付けないメソッド（`OPTIONS` も）は `405` `method_not_allowed`（`Allow` 付き）。どちらも、アプリ共通の code（`contracts/README.md`）のとおりと書く
* `POST /api/procedures/{name}/runs` の説明に、上の「手順の再生」の確かめる順・再生中を MCP と分け合うこと・止まったことは `200` の `stopped` で返すこと・呼んだ側の接続が切れたら止めることを書く
* `GET /api/procedures` の説明に、並びが名前の Unicode のコードポイントの順であることを書く。`GET /api/procedures/{name}` の説明に、`get_procedure` と同じ中身であること（`parameters` と参照を保存したとおり、`call_procedure` の `name` は今の名前）を書く

#### `components.schemas`

```yaml
ProcedureList:
  type: object
  required: [procedures]
  additionalProperties: false
  properties:
    procedures:
      type: array
      items: { $ref: "#/components/schemas/ProcedureSummary" }
ProcedureSummary:
  type: object
  required: [name, description, operation_count]
  additionalProperties: false
  properties:
    name: { type: string }
    description: { type: string, description: "ないときは空の文字" }
    operation_count: { type: integer, minimum: 1, description: "その手順に書いた操作の個数。call_procedure も一つと数える" }
RunRequest:
  type: object
  additionalProperties: false
  properties:
    values:
      type: object
      description: "run_procedure の values と同じ。省けば {} と同じ"
      propertyNames: { $ref: "../schemas/procedure.schema.json#/$defs/parameterName" }
      additionalProperties:
        oneOf:
          - { type: string, maxLength: 500 }
          - { type: integer }
RunResult:
  oneOf:
    - $ref: "#/components/schemas/RunCompleted"
    - $ref: "#/components/schemas/RunStopped"
  discriminator:
    propertyName: outcome
    mapping:
      completed: "#/components/schemas/RunCompleted"
      stopped: "#/components/schemas/RunStopped"
RunCompleted:
  type: object
  required: [outcome, procedure_name, operation_count, images]
  additionalProperties: false
  properties:
    outcome: { const: completed }
    procedure_name: { type: string }
    operation_count: { type: integer, minimum: 1 }
    images:
      type: array
      description: "手順の中の take_screenshot で撮った画像。呼ばれる手順の中で撮ったものも、撮った順に"
      items: { $ref: "#/components/schemas/Image" }
RunStopped:
  type: object
  required: [outcome, procedure_name, operation_count, stopped_at, code]
  additionalProperties: false
  properties:
    outcome: { const: stopped }
    procedure_name: { type: string }
    operation_count: { type: integer, minimum: 1 }
    stopped_at:
      type: array
      minItems: 1
      description: "再生した手順から、止まった操作までの道筋。run_procedure の procedure_step_failed の二行目と同じ中身"
      items: { $ref: "#/components/schemas/StoppedStep" }
    code: { type: string, pattern: "^[a-z][a-z0-9_]*$", description: "元の code。run_procedure の procedure_step_failed の二行目の、で止まった：の後と同じ" }
    detail: { type: string, description: "元の説明。ないときは出さない" }
StoppedStep:
  type: object
  required: [procedure_name, operation_number, operation]
  additionalProperties: false
  properties:
    procedure_name: { type: string, description: "再生を始めたときに読んだ名前" }
    operation_number: { type: integer, minimum: 1, description: "その手順の中で 1 から数えた番号" }
    operation: { type: string, description: "操作の名前（tap_screen など）" }
Image:
  type: object
  required: [media_type, data]
  additionalProperties: false
  properties:
    media_type: { const: image/png }
    data: { type: string, contentEncoding: base64 }
```

#### エラーの code（REST のインターフェースで返すもの）

| `code` | HTTP | どんなとき |
| --- | --- | --- |
| `client_not_allowed` | 403 | 接続元がループバックでない（今のまま。`/mcp` と同じ） |
| `host_not_allowed` | 421 | （新しく足す）`Host` が qata-server の名前とポートでない（DNS リバインディング）。`/mcp` の外 |
| `origin_not_allowed` | 403 | （新しく足す）`/api/` の下で、`Origin` が qata-server のオリジンでない、または `Sec-Fetch-Site` が `same-origin`・`none` でない |
| `not_found` | 404 | アプリ共通。ないパス |
| `method_not_allowed` | 405 | アプリ共通。あるパスを受け付けないメソッドで呼んだ（`OPTIONS` も） |
| `unsupported_media_type` | 415 | （新しく足す）`POST` の `Content-Type` が `application/json` でない |
| `invalid_arguments` | 400 | 本文が JSON として読めない・形が `RunRequest` と違う（MCP の `invalid_arguments` と同じ意味） |
| `procedure_not_found` | 404 | その名前の手順がない（MCP と同じ意味） |
| `procedure_running` | 409 | 再生中に再生を呼んだ。MCP の再生中も含む。`detail` に再生中の手順の名前（MCP と同じ意味） |
| `procedure_values_mismatch` | 422 | `values` が手順のパラメータと合わない。`detail` に合わないパラメータの名前と、どれか。渡した値は書かない（MCP と同じ意味） |
| `internal_error` | 500 | アプリ共通。`detail` は付けない |

### `contracts/qata-server/mcp.md`（書き足すだけ。意味は変えない）

* 「つなぎ方」に、今の `/mcp` の振る舞いとして、上の「`/mcp`（変えない）」の四つ（`Host`・`Origin`・`Content-Type`・`OPTIONS`）を書き足す
* 「つなぎ方」か「手順のツール」の節に、再生中は qata-server 全体で一つで、REST のインターフェース（`openapi.yaml`）の再生も再生中に入ること（REST で再生している間は、`procedure_running` の二行目が、REST で再生している手順の名前になること）を書き足す。今の「手順の再生中は」の意味は変えない
* 冒頭に、qata-web のための REST のインターフェースは `openapi.yaml` にあることを足す

### `contracts/README.md`（変えない）

「アプリ共通の code」は変えない。`host_not_allowed`・`origin_not_allowed`・`unsupported_media_type` は、今は qata-server だけのものとして `openapi.yaml` に書く。

## 受け入れ条件

### 対話できるデスクトップの画面がなくても確かめられるもの

qata-agent を止めた状態で、qata-server を起動し、curl・MCP のクライアント・ヘッドレスのブラウザ（Playwright など）で確かめる。テストする端末の画面には働きかけない。始める前に、`apps/web` で `npm ci` と `npm run build` を実行しておく。ポートは既定の `8100` とする。

用意する手順（MCP の `create_procedure` で保存する）：

* W：パラメータ `ms`（`integer`、説明「待つ時間」）、操作は `wait` の `milliseconds` に `ms` の参照
* L：`wait` 20000 → `take_screenshot`
* A：`tap_screen` (10, 20) → `press_key` `KeyA`
* C：`call_procedure` W（`values` `{"ms": 1000}`）→ `call_procedure` A
* N：名前は `メモ帳 #1 ?50%`、操作は `wait` 1000
* S：`take_screenshot` → `take_screenshot`

REST のインターフェース（curl。`/api/` を呼ぶときは `Origin` を付けない）：

1. `GET /api/procedures` が `200` で、MCP の `list_procedures` の結果と同じ中身（名前の順・説明・操作の個数）の JSON を返す
2. `GET /api/procedures/W` が `200` で、MCP の `get_procedure` W と同じ中身（`parameters` と参照も）を返す。N も、名前をパーセントエンコードした `GET /api/procedures/%E3%83%A1%E3%83%A2%E5%B8%B3%20%231%20%3F50%25` で中身が返る。ない名前は `404`、`application/problem+json` で `code` が `procedure_not_found`
3. `POST /api/procedures/W/runs` を、`Content-Type: application/json`・本文 `{"values": {"ms": 1000}}` で呼ぶと、1 秒より後に `200` で `{"outcome": "completed", "procedure_name": "W", "operation_count": 1, "images": []}` が返る
4. `POST /api/procedures/A/runs`（本文 `{}`）が `200` で、`outcome` が `stopped`、`stopped_at` が `[{"procedure_name": "A", "operation_number": 1, "operation": "tap_screen"}]`、`code` が `agent_unreachable`、`detail` がある
5. `POST /api/procedures/C/runs`（本文 `{}`）が、1 秒より後に `200` で、`stopped_at` が `[{"procedure_name": "C", "operation_number": 2, "operation": "call_procedure"}, {"procedure_name": "A", "operation_number": 1, "operation": "tap_screen"}]`、`code` が `agent_unreachable`
6. `POST /api/procedures/W/runs` を `{"values": {"ms": 0}}` で呼ぶと、すぐに `200` で、`outcome` が `stopped`、`stopped_at` が `[{"procedure_name": "W", "operation_number": 1, "operation": "wait"}]`、`code` が `invalid_arguments`（始める前の確かめで止まった）
7. `POST /api/procedures/W/runs` を次で呼ぶと、それぞれ次が返る（どれも `application/problem+json`、操作は一つも実行しない）
   * 本文 `{}`（足りない）・`{"values": {"ms": "1000"}}`（種類が違う）・`{"values": {"ms": 1000, "other": 1}}`（余る）：`422`、`procedure_values_mismatch`。`detail` に、それぞれ `ms`・`ms`・`other` が入り、`1000` は入らない
   * 本文 `[]`・`{"other": 1}`・`{"values": {"Bad": 1}}`・`{"values": {"ms": 1.5}}`・JSON として読めない文字：`400`、`invalid_arguments`
   * `Content-Type: text/plain`（本文は正しい JSON）・`Content-Type` なし：`415`、`unsupported_media_type`
   * `POST /api/procedures/NoSuch/runs`（本文 `{}`）：`404`、`procedure_not_found`
8. `GET /api/procedures/W/runs` は `405` の `method_not_allowed` で `Allow` に `POST`。`POST /api/procedures` は `405`。`GET /api/nothing`・`GET /api/procedures/`（末尾に `/`）は `404` の `not_found`。`GET /docs`・`GET /openapi.json` は今のとおり `404` の `not_found`

再生中を分け合う（MCP のクライアントと curl を同時に使う）：

9. MCP で `run_procedure` L を呼んで返りを待つ間に、`POST /api/procedures/W/runs`（`{"values": {"ms": 1000}}`）を呼ぶと、すぐに `409` で `code` が `procedure_running`、`detail` に `L` が入る。同じ間に、本文 `[]` で呼ぶと `400`（形の確かめが先）、`POST /api/procedures/NoSuch/runs` は `409`（再生中が、手順があるかより先）。`GET /api/procedures` と `GET /api/procedures/W` は `200`（読むことは断らない）
10. curl で `POST /api/procedures/L/runs`（本文 `{}`）を呼んで返りを待つ間に、MCP で `take_screenshot`・`press_key`・`tap_screen`・`run_procedure` W を呼ぶと、どれも `procedure_running` で、二行目に `L` が入る
11. curl で `POST /api/procedures/L/runs` を、待つ時間の上限 3 秒（`--max-time 3`）で呼び、curl が時間切れで終わったら、すぐ後（2 秒以内）に MCP で `take_screenshot` を呼んで、`procedure_running` でなく `agent_unreachable` が返る（接続が切れて再生中が解けた）。qata-server のログに、取り消しで止めたことが出る

ブラウザからの呼び出しを守る（curl）：

12. `POST /api/procedures/L/runs`（`application/json`・本文 `{}`）を、次のヘッダーを付けて呼ぶと、すぐに `403` で `code` が `origin_not_allowed`。直後に MCP で `take_screenshot` を呼んで `agent_unreachable`（再生を始めていない）
    * `Origin: http://evil.example`・`Origin: http://localhost:3000`（同じホストの別のポート）・`Origin: null`・`Origin: https://127.0.0.1:8100`（方式が違う）
    * `Origin` なしで `Sec-Fetch-Site: cross-site`・`Sec-Fetch-Site: same-site`
    * `GET /api/procedures` に `Origin: http://evil.example` を付けても `403` の `origin_not_allowed`
    * パスの一部をパーセントエンコードした `POST /%61pi/procedures/L/runs` に `Origin: http://evil.example` を付けても `403` の `origin_not_allowed`
13. `Origin: http://127.0.0.1:8100`・`Origin: http://localhost:8100`・`Sec-Fetch-Site: same-origin`（`Origin` なし）を付けて `POST /api/procedures/W/runs`（`{"values": {"ms": 1000}}`）を呼ぶと、どれも `200` の `completed`
14. `Host: evil.example:8100` を付けて `GET /api/procedures` と `GET /` を呼ぶと、どちらも `421` で `code` が `host_not_allowed`。`Host: localhost:8100` なら `200`。`Host: 127.0.0.1:9999`（ポートが違う）なら `421`
15. `OPTIONS /api/procedures/L/runs` を、`Origin: http://evil.example` と `Access-Control-Request-Method: POST` と `Access-Control-Request-Headers: content-type` を付けて呼ぶと、応答に `Access-Control-Allow-Origin` も、ほかの `Access-Control-Allow-` で始まるヘッダーもない。1〜14 のどの応答にも `Access-Control-Allow-Origin` がない
16. `GET /` と `GET /index.html` の応答のヘッダーに、`Content-Security-Policy` の `frame-ancestors 'none'` と、`X-Frame-Options: DENY` がある
17. `/mcp` が今のとおり：`Content-Type: application/json` と `Origin: http://evil.example` を付けた `POST /mcp`（`tools/list`）は `403`、`Content-Type: text/plain` の `POST /mcp`（`tools/call` で `run_procedure` L）は `400` で、直後の `take_screenshot` は `agent_unreachable`（再生していない）。`OPTIONS /mcp` は `405` で `Access-Control-Allow-Origin` がない。`tools/list` のツールの名前と `inputSchema` は、この要件の前と同じ
18. ヘッドレスのブラウザで、qata-server と別のオリジン（`http://127.0.0.1:8765` などに、確かめのための HTML を置いて配る）のページを開く。そのページが、(1) `fetch` で `application/json` の `POST /api/procedures/L/runs`、(2) `fetch` で `application/json` の `POST /mcp`（`tools/call` で `run_procedure` L）、(3) フォームの送信（`text/plain`）で `POST /api/procedures/L/runs`、(4) `iframe` で `http://127.0.0.1:8100/` と `http://127.0.0.1:8100/index.html#<W の中身の画面の # の後ろ>` の埋め込み、を行う。(1)(2) はブラウザがエラーにし、(3) は `403`（`origin_not_allowed`）が返り、(4) は画面が表示されない。そのあと MCP で `take_screenshot` を呼んで `agent_unreachable`（どれも再生を始めていない）。qata-server のログに、L の再生を始めたことが出ない

画面（ヘッドレスのブラウザ）：

19. `http://127.0.0.1:8100/` を開くと、手順の一覧が出て、W・L・A・C・N・S が名前の順に並び、それぞれ説明と操作の個数が出る。手順のない保存先（`--db-file` で空のファイルを指して起動し直す）では、手順がないことと、Claude Code で作ることが出る。画面を開いている間のリクエストは、どれも `http://127.0.0.1:8100` に行く（ほかのオリジンに行かない）
20. 一覧で W を選ぶと、W の中身の画面に移り、パラメータ `ms`（`integer`、「待つ時間」）と、1 番目の操作 `wait` がパラメータ `ms` の参照であることが、書いたとおりの値と見分けがつく形で出る。C を選ぶと、1 番目の `call_procedure` に W と渡す値 `ms` 1000 が出て、W を選ぶと W の中身の画面に移る。中身の画面で読み直しても、同じ手順の中身が出る。N の中身も開けて、読み直しても出る。URL の `#` の後ろの手順の名前を、ない名前に書き換えて開くと、手順がないことと、一覧に戻る手段が出る
21. L の中身の画面で再生するボタンを押すと、確かめの表示が出て、手順の名前 L と、キーとタップが前面のウィンドウに届くことが書いてある。取りやめるを押すと何も始まらない（直後に MCP で `take_screenshot` を呼んで `agent_unreachable`）。W の中身の画面で、`ms` に `1000` を入れて再生するボタンを押し、確かめの表示で始めるを押すと、再生していることが出て再生するボタンが押せなくなり、1 秒より後に、W を再生した（操作 1 個）ことと、画像がないことが出る
22. W の `ms` に `abc`・空・`1.5` を入れて押すと、その欄に整数でないことが出て、確かめの表示も再生も始まらない。`0` を入れて再生すると、止まったことと、`wait` の 1 番目で `invalid_arguments` で止まったことが出る
23. A を再生すると、止まったこと、止まった場所「手順 A の 1 番目の操作（tap_screen）」、`agent_unreachable`、説明、それまでの操作は元に戻していないことが出る。C を再生すると、止まった場所が二段（C の 2 番目の `call_procedure`、A の 1 番目の `tap_screen`）で出る
24. MCP で `run_procedure` L を呼んで返りを待つ間に、画面で W を再生すると、断られたことと `procedure_running` と、再生中の手順 L の名前が出る
25. 撮った画像の出し方：qata-agent の代わりに、`GET /screenshot` に決まった PNG を返すスタブ（`local/` に置き、テストする端末を操作しない）を立て、qata-server を `--agent-url` でそれに向けて起動し直す。S を画面で再生すると、S を再生した（操作 2 個）ことと、画像が 2 枚、1・2 の番号を付けて、ページの幅に収まって出る。同じことを curl で `POST /api/procedures/S/runs` を呼ぶと、`images` に 2 つの `image/png` が入る
26. `apps/web/dist` がない状態で qata-server を起動すると、起動して MCP の `list_procedures` が使え、`GET /` は `404` の `not_found`、起動のときのログに、画面のファイルがないことと `npm run build` が出る
27. qata-server の作業者の PR に、次を確かめるテストと、どのテストかが書いてある
    * REST の三つのエンドポイントが、MCP と同じ中身を呼ぶ（一覧・中身の中身が `list_procedures`・`get_procedure` と同じ、再生の結果が `run_procedure` と同じ中身）
    * 再生中を REST と MCP で分け合う（どちらで再生していても、もう一方の再生と操作のツールを断る）
    * REST の再生の確かめる順（`Content-Type` → 形 → 再生中 → 手順があるか → 値が合うか → 始める前の確かめ）と、断ったときに再生中を作らないこと
    * 呼んだ側の接続が切れたら止めて、再生中を解くこと
    * `Host`・`Origin`・`Sec-Fetch-Site`・`Content-Type` の確かめの組み合わせと順、CORS の許可を返さないこと、埋め込ませないヘッダー
    * 渡した値が、応答の説明とログに出ないこと
28. qata-web の作業者の PR に、次を確かめるテスト（qata-server をモックにした部品と画面のテスト、か E2E）と、どのテストかが書いてある
    * 一覧・中身（操作の名前ごとの引数の出し方、参照の出し方、知らない操作の名前）・ないとき・空のとき
    * 再生の前の確かめ（取りやめると呼ばない）、整数の欄の確かめ、再生している間の表示
    * 再生の結果の四つ（最後まで実行できた・途中で止まった・断られた・返らなかった）の出し方と、画像の並び
29. どんなときにどのエラーを返すかの一覧が、qata-server の作業者の PR の説明にある（REST で足した `code` と HTTP のステータス）

### 対話できるデスクトップの画面で確かめるもの（人がいない間は実行せず、人が戻ってから実行する）

ロックしていないデスクトップ（実機でも VM でもよい）で、qata-agent と qata-server を同じ端末で起動し、同じ端末のブラウザで画面の入口を開いて、人が確かめる。リードは、人がいない間はこの確かめを実行せず、手順を `local/pending-checks.md` に残す。

30. メモ帳を開き、MCP の `take_screenshot` で本文の位置を読む。0009 の「パラメータと参照の書き方」の例の手順（本文をタップ → キーを押す → 画面を撮る）を MCP で保存する。ブラウザを前面にしたまま、画面でその手順を開き、`key` に `KeyA`、`x`・`y` に本文の位置を入れて再生し、確かめの表示で始めるを押すと、メモ帳の本文に `a` が入り（ブラウザには入らない。IME を切った状態で）、画面に、再生したことと、本文に `a` が入った画像が 1 枚出る
