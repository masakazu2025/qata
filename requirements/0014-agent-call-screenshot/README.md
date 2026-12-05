# 0014 qata-agent の `POST /call` と、qata-server の MCP のツールで、スクリーンショットを撮る

## どのアイディアのどのステップか

[アイディア 0003](../../ideas/0003-agent-remote-operation/) の [ステップ 1〜3](../../ideas/0003-agent-remote-operation/steps.md)（一つ目の区切りまで）を、一つの要件に束ねたもの。束ねることは、steps.md の「要件のまとまり」（1〜3（経路））で人と決まっている。

| ステップ | 中身 | 新しい軸 | 受け持つアプリ |
| --- | --- | --- | --- |
| 1 | qata-agent が `POST /call` 一つで機能の名前と引数を受け、ディスパッチャーを通して機能に渡し、結果を返す。知らない機能の名前は断る | インターフェース：qata-agent の `POST /call` | qata-agent |
| 2 | `POST /call` で、スクリーンショットを一枚撮って返す（保存しない） | 操作の種類：スクリーンショット | qata-agent |
| 3 | qata-server が MCP のツールを出し、qata-agent の `POST /call` を通してスクリーンショットを撮って、結果を返す。呼ぶ先の qata-agent は一つで、設定で決める | インターフェース：qata-server の MCP | qata-server |

* 束ねても、ステップごとの新しい軸は一つのまま。受け入れ条件と設計の範囲は、ステップごとに分けて書く
* 前提にするもの：なし。アイディア 0003 の最初の要件で、qata-agent・qata-server ともコードがない（作り直しの前の掃除で消した）。契約（`contracts/`）も空なので、下の「契約」の項目を、担当に振る前にリードが入れる
* 根拠は、アイディア 0003 の README（人と決めたこと・人の言葉）と steps.md、Windows の事実は [notes/2026-12-05-windows-facts.md](../../notes/2026-12-05-windows-facts.md)。作り直しの前の実装と要件は根拠にしない

## 目的

MCP のクライアント（Claude Code など）から qata-server のツールを呼び、qata-server が qata-agent の `POST /call` を通してスクリーンショットを撮って返す、一本の経路を通す（アイディアの一つ目の区切り）。

後のステップ（4〜16）は、この経路の上に qata-agent の機能を足していく。そのため、この要件で決めるのは、どの機能にも共通する受け渡し（`POST /call` の受け方・断り方、MCP のツールの形）と、最初の機能のスクリーンショットだけにする。

## 言葉

アイディア 0003 の「言葉」（`POST /call`・機能・ディスパッチャー・ツール）に、次を足す。

| 言葉 | 意味 |
| --- | --- |
| 呼び出し | `POST /call` に送る一回の要求。機能の名前と引数からなる。英語の名前は `call` |
| 機能の名前 | 呼び出しで、どの機能を実行するかを指す名前。英語の名前は `function` |
| 仮想画面 | 端末につないだすべてのモニターを合わせた四角（Windows の virtual screen） |

* 用語集（`docs/glossary/domain.md`）の「ツール」「キーの名前」「画面の位置」の行は、作り直しの前のツール（`take_screenshot` など）と `GET /screenshot` を指したままになっている。直すのは製品ドキュメントの作業者で、この要件では使わない（この要件の言葉は、この表とアイディアの「言葉」を正にする）

## やりたいこと

* qata-agent（ステップ 1）：エンドポイントを `POST /call` 一つにする。呼び出しは、どれもディスパッチャーを通してから機能を実行する。知らない機能の名前・形の誤った呼び出し・機能の引数の誤りは、何も実行せずに断る。同じ端末からの呼び出しだけを受ける
* qata-agent（ステップ 2）：最初の機能として、スクリーンショットを一枚撮って返す機能を置く。保存はしない
* qata-server（ステップ 3）：MCP のツールを一つ出す。ツールは、機能の名前と引数を受けて、そのまま qata-agent の `POST /call` に渡し、結果を MCP の結果に変えて返す。呼ぶ先の qata-agent は、設定で決めた一つ

## MCP のツールを、機能ごとに作るか一つにまとめるか

steps.md で、この要件で決めるとしたもの。**機能の名前と引数をそのまま qata-agent の `POST /call` に渡す、一つのツール `call_agent` にする**。人が決めた（2026-12-05）。ツールの名前 `call_agent` も、人が決めた名前。

* 選んだ理由
  * 後のステップ（4〜16）で機能を足すとき、qata-server に要る手は、ツールの説明（クライアントに見せる `description`）に機能を一つ書き足すことだけになる。qata-server は仮の実装で、あとで作り直す前提（アイディアの「目的」）なので、機能ごとの手を qata-server に置かない
  * 機能の名前と引数の決まりは、qata-agent の契約一か所になる。qata-server が機能ごとの引数を写して持たないので、二つのアプリで食い違わない
  * MCP のツールと `POST /call` が同じ形（機能の名前と引数）になり、qata-server の役割が「呼ぶ先を決めて渡す」だけになる
* とらなかった案：機能ごとにツールを作る（スクリーンショットなら `take_screenshot` のツール）。MCP のクライアントに機能ごとの引数の形（`inputSchema`）を見せられる利点はあるが、後のステップのたびに qata-server にツールを足すことになる。引数の形は、一つのツールの説明に書いて補う
* 後のステップへの響き：steps.md の 4〜6・8〜12・14〜16 は、どれも qata-agent に機能を足し、qata-server の `call_agent` の説明（`description`。MCP のインターフェースの一部）に機能を足す。そのため「受け持つアプリ」を「qata-agent・qata-server」にした

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-agent | `POST /call` とディスパッチャー（ステップ 1）、スクリーンショットの機能（ステップ 2） | [qata-agent.md](qata-agent.md) |
| qata-server | MCP のツール `call_agent`（ステップ 3） | [qata-server.md](qata-server.md) |

qata-web は、アイディアのとおり扱わない。

## 契約

担当に振る前に、リードが次を入れる。今の `contracts/` は空なので、どれも新しく足すもの（今ある受け渡しは壊さない）。

要件で決めるのは、外から見た振る舞い（何を受けて、何を返し、いつ断るか）まで。下の「契約に書く項目」は、形の細部で、リードが契約で決める。要件の中の名前・`code`・状態コードは、受け入れ条件を書くための案で、契約で変えてよい（変えたら、受け入れ条件は契約の名前で読む）。ただし、MCP のツールの名前 `call_agent` は人が決めた名前なので、案ではなく、契約でも変えない。

### 要件で決めること（外から見た振る舞い）

* qata-agent のエンドポイントは `POST /call` だけ。呼び出しは「機能の名前」と「引数（JSON の object）」からなる
* 断るときは、何も実行しない。断った理由は、RFC 9457 の Problem Details に qata のエラーコード（`code`）を足した形で返す（[contracts/README.md](../../contracts/README.md) の「形式」）
* 成功の応答は、どの機能も同じ一つの形の JSON にする。画像は、その JSON の中に入れる（仮）。qata-server が機能ごとの手を持たずに、画像を MCP の画像に変えられるようにするため
* qata-server の MCP のツールは、`call_agent` 一つ（人が決めた。上の「MCP のツールを、機能ごとに作るか一つにまとめるか」）。引数は qata-agent の呼び出しと同じ「機能の名前」と「引数」。qata-agent が断った呼び出しは、qata-agent の `code` のまま、`isError` の結果で返す
* 下の各機能要件のファイルの「決まったこと」

### 契約に書く項目（形の細部。リードが書く）

`contracts/qata-agent/openapi.yaml`（新しく足す）

* `POST /call` の要求の本文の形：機能の名前と引数の欄の名前（案：`function`・`arguments`）、`arguments` を省いてよいこと（省いたら空の object と同じ）、ほかの欄を置かないこと
* 受け付ける `Content-Type`（`application/json` だけ）
* 成功の応答の形：どの機能にも共通の JSON の形と、その中の画像の表し方（案：`{"result": ...}` の中に、`{"type": "image", "mime_type": "image/png", "data": <base64>}` の形の値を置く）
* 断るときの状態コードと `code` の一覧（下の「エラーの code」）
* 機能の一覧と、機能ごとの名前・引数の形（JSON Schema）・結果の形。この要件で載せるのはスクリーンショットだけ（案：名前 `take_screenshot`、引数は空の object で、ほかの欄を置かない、結果は PNG の画像一つ）
* 既定の待ち受けのアドレス（`127.0.0.1`）とポート番号。qata-server の既定の呼ぶ先と合わせる

`contracts/qata-server/mcp.md`（新しく足す）

* つなぎ方：MCP の Streamable HTTP、待ち受けのアドレス（`127.0.0.1`）・パス（案：`/mcp`）・既定のポート番号
* ループバックでない `Origin` の要求を断るときの応答：HTTP の状態コード（案：403）と本文の形
* ツール `call_agent` の名前・`description`（呼べる機能と、その引数を挙げる）・`inputSchema`
* 結果の形：qata-agent の成功の結果のうち、画像は MCP の画像（`ImageContent`）に、それ以外は JSON の文字（`TextContent`）に変えること。並びの順
* エラー：`isError` を `true` にし、文字の一行目に `code`、二行目から説明。qata-agent の `code` をそのまま渡すことと、qata-server が自分で返す `code`（下の「エラーの code」）

`contracts/schemas/`（新しく足す）

* Problem Details に `code` を足した形（アプリ共通。qata-agent の応答で使う）

### エラーの code（案）

| `code` | 返すアプリ | どんなとき | 状態コード（案） |
| --- | --- | --- | --- |
| `invalid_request` | qata-agent | 本文が JSON として読めない・object でない、機能の名前がない・文字でない、`arguments` が object でない、ほかの欄がある | 400 |
| `unsupported_media_type` | qata-agent | `Content-Type` が `application/json` でない | 415 |
| `origin_not_allowed` | qata-agent | `Origin` のヘッダーが付いている（ブラウザを通した、ほかのサイトからの呼び出し） | 403 |
| `unknown_function` | qata-agent | 機能の名前が、qata-agent の知らないもの | 404 |
| `invalid_arguments` | qata-agent・qata-server | qata-agent：引数が、その機能の引数の形に合わない。qata-server：ツールの引数の形の誤り（機能の名前がないなど。qata-agent を呼ばずに返す） | 400（qata-agent） |
| `screen_unavailable` | qata-agent | 画面がロック中・画面に出ていない・ログオフ中で、撮れない | 409 |
| `screenshot_failed` | qata-agent | ほかの理由で撮れなかった | 500 |
| `internal_error` | qata-agent・qata-server | 予期しない例外 | 500（qata-agent） |
| `agent_unreachable` | qata-server | qata-agent につながらない（動いていない・設定の呼ぶ先が違う） | ― |
| `agent_timeout` | qata-server | qata-agent の応答を、待てる時間の上限まで待っても返らない | ― |
| `agent_bad_response` | qata-server | qata-agent の応答が、契約の形に合わない | ― |

`code` の一覧は、作業者が作りながら足すことがある（[contracts/README.md](../../contracts/README.md)）。足したら PR の説明に一覧で書く。

## 受け入れ条件

ステップごとに分けて書く。番号の順に行う。qata-agent と qata-server は同じ端末で動かす。qata-agent・qata-server の起動のしかた（引数の書き方）は、作業者の仕様書（`docs/spec/<アプリ>/`）のとおりにする。

下の「既定のポート」は、契約に書いた既定のポート番号のこと。`POST /call` は PowerShell の `Invoke-WebRequest`（か curl）で送り、本文は `Content-Type: application/json` で送る（行に書いたときを除く）。

### ステップ 1：`POST /call`（対話できるデスクトップの画面がなくても確かめられる）

qata-agent を、引数を付けずに起動しておく。

1. qata-agent が、`127.0.0.1` の既定のポートだけで待ち受けている（`Get-NetTCPConnection -State Listen` で、そのポートの `LocalAddress` が `127.0.0.1` だけ。`0.0.0.0` や端末のほかのアドレスがない）
2. 起動の引数でポート番号を変えて、もう一つ qata-agent を起動すると、そのポートで待ち受ける。既定のポートを使っている間に、同じポートでもう一つ起動すると、理由を一行出して、0 でない終了コードで終わる（どちらも、確かめたら止める）
3. `POST /call` に次を送ると、どれも、行ごとの状態コードと `code` の Problem Details が返る。どの行でも、スクリーンショットは撮られない（qata-agent のログに、機能を実行した記録（qata-agent.md の「決まったこと」の、機能の名前の一行）がない。確かめの前に、正しいスクリーンショットの呼び出しを一度送り、その一行が出ることを見ておく。対話できるデスクトップの画面がなく `screen_unavailable` が返っても、機能は実行されるので、一行は出る）
   * 機能の名前 `no_such_function`、引数なし：`unknown_function`
   * 本文が `{`（JSON として読めない）：`invalid_request`
   * 本文が `[]`（object でない）：`invalid_request`
   * 機能の名前の欄がない（`{"arguments": {}}`）：`invalid_request`
   * 機能の名前が数（`{"function": 1}` の形）：`invalid_request`
   * `arguments` が `[]`：`invalid_request`
   * 一番外に、ほかの欄（`"extra": 1`）がある：`invalid_request`
   * `Content-Type: text/plain` で、正しい本文（スクリーンショットの呼び出し）を送る：`unsupported_media_type`
   * 正しい本文に、ヘッダー `Origin: http://example.com` を付ける：`origin_not_allowed`
4. 次は、どれも `POST /call` のほかのエンドポイントがないことを示す応答（404 か 405）になり、何も実行しない：`GET /call`、`POST /take_screenshot`、`GET /screenshot`

### ステップ 2：スクリーンショット（対話できるデスクトップの画面で確かめる）

ロックしていないデスクトップで、qata-agent を起動しておく。

5. `POST /call` に、スクリーンショットの機能の名前と、空の引数（`{}`）を送ると、200 と成功の応答の JSON が返り、その中に PNG の画像が一つある。画像を取り出してファイルに書くと、開いたときに、そのときのデスクトップが写っている
6. 引数を省いた呼び出しも、5 と同じく撮れる
7. 5 の画像の大きさ（幅・高さ）が、仮想画面の、拡大率で縮めない実際の画素の大きさと同じ。モニター 1 枚の端末では、そのモニターの解像度（Windows の設定の「ディスプレイの解像度」）と同じ。拡大率を 100% でない値（例：125%・150%）にしても、解像度と同じ大きさで撮れる
8. 引数に `{"no_such_argument": 1}`（スクリーンショットの機能の引数にない欄）を付けると、`invalid_arguments` が返り、撮らない
9. 端末に、撮った画像のファイルが残らない（qata-agent のフォルダ・一時フォルダに、呼ぶたびに増えるファイルがない）
10. ロックした状態で撮る：`notes/2026-12-05-windows-facts.md` の「確かめる手順（実機（手動））」の「ロックした状態」のとおり、15 秒待ってから呼ぶ呼び出しを打ち、その間に Win+L でロックする。サインインし直して結果を見ると、黒い画像ではなく `screen_unavailable` が返っている。スタートのメニューの「ユーザーの切り替え」でも同じ
11. （モニターを 2 枚以上つなげる端末があるときだけ）拡大率の違うモニターを 2 枚つなぐと、5 の画像に両方のモニターが縮まずに写り、大きさが仮想画面の大きさと同じ（同じ notes の「モニター 2 枚以上・拡大率違い」の手順）。確かめられないときは、確かめていない受け入れ条件として残す

### ステップ 3：qata-server の MCP のツール

qata-server を、呼ぶ先の設定を付けずに（既定の呼ぶ先で）起動し、MCP のクライアント（MCP Inspector か Claude Code）から、契約のつなぎ方でつなぐ。12〜15 と 18 は、ロックしていないデスクトップで、ステップ 2 の qata-agent を動かしたまま行う。

12. qata-server の待ち受けと出どころ
    * `127.0.0.1` だけで待ち受けている（1 と同じ確かめ方）
    * 契約の MCP のパスに、ヘッダー `Origin: http://example.com` を付けて、MCP の `initialize` の JSON-RPC を `Invoke-WebRequest`（か curl）で送ると、契約の状態コード（案：403）と本文で断られる。同じ要求を `Origin` を付けずに送ると、断られない
13. ツールの一覧（`tools/list`）に、`call_agent` だけがある。`inputSchema` が契約のとおりで、`description` に、呼べる機能（スクリーンショット）とその引数が書いてある
14. `call_agent` を、スクリーンショットの機能の名前と空の引数で呼ぶと、`isError` でない結果が返り、中に PNG の画像（MCP の画像）が一つある。大きさが、5 で直接撮った画像と同じ
15. `call_agent` を次で呼ぶと、どれも `isError` で、文字の一行目が行ごとの `code` の結果が返る（qata-agent の `code` がそのまま来る）
    * 機能の名前 `no_such_function`：`unknown_function`
    * スクリーンショットの機能の名前と、引数 `{"no_such_argument": 1}`：`invalid_arguments`
16. qata-agent を止めて、次を確かめる
    * `call_agent` をスクリーンショットの呼び出しで呼ぶと、`isError` で一行目が `agent_unreachable` の結果が返る。二行目からの説明に、qata-agent が動いているか・呼ぶ先の設定を見るように書いてある
    * 機能の名前を渡さずに呼ぶと、`agent_unreachable` が返らない（qata-server が、qata-agent を呼ぶ前に断っている）。MCP のクライアント（MCP Inspector など）が `inputSchema` を見て送る前に断るときは、MCP の `tools/call` の JSON-RPC を、契約の MCP のパスに直接送る（`Invoke-WebRequest` か curl。`initialize` から順に送る）。返るのは、`isError` で一行目が `invalid_arguments` の結果にする。ただし、qata-server の MCP のライブラリが、ツールのコードに渡す前に断る作りなら、ライブラリのエラー（JSON-RPC のエラーか、`isError` の結果）でもよく、どちらになるかを qata-server の仕様書に書く
17. qata-server を止め、呼ぶ先の設定を、2 で使った「既定でないポート」の qata-agent に変えて起動し直す。そのポートで qata-agent を起動しておくと、`call_agent` でスクリーンショットが撮れる。既定のポートの qata-agent を止めていても撮れる
18. Claude Code に qata-server をつなぎ、「スクリーンショットを撮って」と頼むと、Claude Code が `call_agent` を呼び、撮った画面を見て中身を答えられる（一つ目の区切り。人が確かめる）

### テストで確かめるもの（作業者の PR の説明に、どのテストかを書く）

19. qata-agent：どの呼び出しも、ディスパッチャーを通ってから機能が実行される（機能を差し替えたテストで、ディスパッチャーを通らずに機能が呼ばれる経路がない）。断る呼び出しでは、機能が呼ばれない
20. qata-agent：スクリーンショットの機能が、ロック中・画面に出ていない・ログオフ中を、それぞれ `screen_unavailable` にする。撮る部分が例外を投げたときは `screenshot_failed` にする（Windows の部分を差し替えたテスト）
21. qata-server：qata-agent の応答（成功・Problem Details・形の合わない応答・つながらない・時間切れ）ごとに、MCP の結果が契約のとおりになる（qata-agent を差し替えたテスト）。時間切れは、待てる時間の上限を短くして確かめる
22. どの `code` を返すかの一覧が、それぞれの作業者の PR の説明にある

## 確かめていない受け入れ条件の扱い

10・11・18 は、対話できるデスクトップの画面と人の手が要る。人がいない間に確かめられなかったものは、本体の作業フォルダの `local/pending-checks.md` に手順を書き、振り返りの `## 制限事項` に残す（スキル hold-or-stack の「制限事項」）。

## 扱わないこと

* 同時に来た呼び出しの決め方（実行中なら断る）と、実行中の呼び出しが終わらないときの qata-agent の側の時間切れ（ステップ 7）。この要件では、同時に来た呼び出しの振る舞いを決めず、受け入れ条件にも入れない
* スクリーンショットの保存（端末に：ステップ 12、qata-server に：ステップ 13）
* キー・タッチ（ステップ 4〜6）、ファイル（8〜11）、コマンド（14）、テストするアプリ（15・16）
* 端末を何台か登録して呼ぶ先を選ぶこと（ステップ 22）と、別の端末から認証つきで呼ばれること（ステップ 23）
* qata-agent 自身の状態を返すこと（ステップ 24）・ログオンでの自動起動（25）・常駐の画面とスタンドアロン（27）
* qata-server の REST と qata-web（アイディアの「やらないこと」）
* 画面の解像度やモニターの並びを返すこと（アイディアの「やらないこと」）。画像の大きさは PNG の中にあるものだけ
* PyInstaller で配る形にすること（アイディアの「前提」。決まりの見直しで決める）
