# 0014 MCP のツール `call_agent`：qata-server への機能要件

全体は [README.md](README.md) にある。受け持つのは、ステップ 3（qata-server の MCP）。

## 機能要件

* MCP のサーバーとして、ツール `call_agent` を一つ出す（人が決めた。README の「MCP のツールを、機能ごとに作るか一つにまとめるか」）
* `call_agent` は、機能の名前と引数を受け、設定で決めた一つの qata-agent の `POST /call` にそのまま渡し、qata-agent の応答を MCP の結果に変えて返す
* この要件で呼べる機能は、スクリーンショットだけ（qata-agent の側で決まる）
* 受け渡しの形は `contracts/qata-server/mcp.md` と、呼ぶ先の `contracts/qata-agent/openapi.yaml` を正とする（README の「契約」を、先に入れる）

## 設計の範囲

### 決まったこと

作業者が変えてはいけない振る舞い。

つなぎ方

* MCP の Streamable HTTP で待ち受ける（仮）。待ち受けは `127.0.0.1` だけ（仮）。パスと既定のポート番号は契約のとおりで、ポート番号は起動の引数で変えられる
* MCP の Streamable HTTP の仕様のとおり、`Origin` のヘッダーを確かめ、ループバックでない出どころからの要求は断る（仮）。断るときの状態コードと本文は契約のとおり（案：403）。`Origin` のない要求は断らない
* インターフェースは MCP だけ。REST のエンドポイントは置かない（アイディアの「やらないこと」）

呼ぶ先

* 呼ぶ先の qata-agent は一つ。起動の引数（か設定）で、qata-agent の URL を一つ決める。省いたら、同じ端末の契約の既定のポートの qata-agent（`http://127.0.0.1:<既定のポート>`）
* ツールの引数で呼ぶ先を選ぶことはしない（ステップ 22）

`call_agent`

* MCP のツールは `call_agent` 一つ（人が決めた。2026-12-05）。名前も `call_agent` で、契約で変えない。機能ごとのツールは作らない
* 引数は、機能の名前と、引数（JSON の object。省いてよい）。形は契約のとおり。qata-agent の `POST /call` の本文と同じ形にする
* qata-server は、機能の名前と引数の中身を見ずに、そのまま qata-agent に渡す（仮）。機能の名前が qata-agent にあるか、引数がその機能に合うかは、qata-agent が決める。qata-server が見るのは、ツールの引数の形（機能の名前が文字であること、引数が object であること）だけで、合わなければ qata-agent を呼ばずに `invalid_arguments` を返す。MCP のライブラリが、ツールのコードに渡す前に `inputSchema` で断る作りなら、ライブラリのエラーのままでよい（どちらでも、qata-agent は呼ばない）。どちらになるかを仕様書に書く
* `arguments` に JSON を入れた文字が来て、MCP のライブラリがそれを object として読み直すなら、その object を受けて qata-agent に渡してよい（仮）。qata-agent に届くのは object で、形の確かめは qata-agent が変わらずにする。JSON として読めない文字や、読んで object にならない文字は、上のとおり断る。仕様書の制約事項に書く
* `description`（クライアントに見せる説明）に、呼べる機能と、機能ごとの引数を挙げる。この要件では、スクリーンショット（引数なし）だけ。後のステップで機能が増えたら、ここに足す（仮）
* 結果の変え方（仮）
  * qata-agent が成功を返したら、結果の中の画像は MCP の画像（`ImageContent`）に、それ以外の値は JSON の文字（`TextContent`）にする。画像だけの結果（スクリーンショット）なら、MCP の画像一つにする。機能ごとの変え方を持たない（契約の「画像の表し方」だけを見て変える）
  * qata-agent が Problem Details を返したら、`isError` を `true` にし、文字の一行目に qata-agent の `code` をそのまま、二行目から説明（qata-agent の `detail`）を書く
* qata-server が自分で返すエラー（仮）：どれも `isError` を `true` にし、文字の一行目に `code`、二行目から説明
  * `agent_unreachable`：qata-agent につながらない。説明に、qata-agent が動いているか・呼ぶ先の設定を見るように書く
  * `agent_timeout`：qata-agent の応答を 60 秒待っても返らない（仮）。待つのをやめるだけで、qata-agent の側の実行は止めない（qata-agent の側の時間切れはステップ 7）。クライアントが呼び直すと、qata-agent に返らない呼び出しが溜まりうる（qata-agent.md の「決まったこと」）ので、仕様書の制約事項とリスクにも書く
  * `agent_bad_response`：qata-agent の応答が、契約の形に合わない
  * `invalid_arguments`：ツールの引数の形の誤り（上のとおり、qata-agent を呼ばない）
  * `internal_error`：予期しない例外。中の様子を結果に出さない
* エラーの説明とログに、呼ぶ先の URL のユーザー名・パスワードと、問い合わせの文字列（`?` から後ろ）を出さない（[coding-rules.md](../../.claude/skills/worker-flow/coding-rules.md) の「ログ」）
* 撮った画像を qata-server に持たない（保存はステップ 13）

### 任せること

作業者が仮に決めて進め、PR の説明の「要件の段への提案」に書くこと。

* 起動の引数の名前と書き方（ポート番号と、呼ぶ先の qata-agent の URL を変えられること、省いたら既定になることは守る）。仕様書に書く
* MCP のライブラリと、qata-agent を呼ぶ HTTP のクライアントの選び方。ADR に残す
* `description` の文面（呼べる機能と、その引数が分かること）
* `agent_bad_response` に当たる応答の見分け方の細部（状態コードと本文の形が契約と合わないとき）
* エラーの説明の文面（入れる中身は「決まったこと」のとおり）
* ログの出来事とレベル（[coding-rules.md](../../.claude/skills/worker-flow/coding-rules.md) の「ログ」に沿って）

### 扱わないこと

設計の図や表に出してはいけない状態や操作。

* スクリーンショットを qata-server に保存すること・読み出すツール（ステップ 13）
* 端末を何台か登録して、呼ぶ先を選ぶこと（ステップ 22）。呼ぶ先は一つのままにし、呼ぶ先の一覧の状態を持たない
* 別の端末の qata-agent を認証つきで呼ぶこと（ステップ 23）
* qata-agent が実行中で断ったときの扱い（ステップ 7）
* qata-agent の起動の知らせを受けること（ステップ 26）
* 意味のある手順・テストケース・判定など、qata-server の意味のある機能（アイディアの「やらないこと」）
* REST のエンドポイントと qata-web（アイディアの「やらないこと」）
* 機能ごとの MCP のツール（README の「とらなかった案」）
