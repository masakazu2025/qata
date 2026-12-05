# 0013 qata-agent の機能を中継する：qata-server への機能要件

全体は [README.md](README.md) にある。アイディア 0002 のステップ 2 にあたる。

## 機能要件

* 中継の MCP のツール `list_agent_functions`・`call_agent_function` を足す（README の「中継」）
* 中継の REST のエンドポイント `GET /api/agent-functions`・`POST /api/agent-calls` を足す。中身は MCP のツールと同じ
* 中継は、機能の一覧（`contracts/qata-agent/functions.json`）を読み、機能ごとのコードを書かずに、qata-agent の `POST /call` に渡して結果を返す
* 今のツール `take_screenshot`・`press_key`・`tap_screen` と、手順の再生の中の同じ操作が qata-agent を呼ぶところを、`POST /call` に付け替える。振る舞いは変えない
* ツールを足すと落ちるテスト（`test_contract_position_tables.py` の、ツールの名前の集合を `==` で比べるところ）を、今あるツールが残ることの確かめ（含む）に直す（[要件の候補](../candidates.md) から入れた）
* 受け渡しの形は [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md)・[contracts/qata-server/openapi.yaml](../../contracts/qata-server/openapi.yaml)・[contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml)・`contracts/qata-agent/functions.json` を正とする（README の「契約」を、先に入れる）

## 設計の範囲

### 決まったこと

作業者が変えてはいけない振る舞い。

* 中継は、機能ごとのコードを持たない（人と決めた。アイディア 0002）。機能の一覧に機能が足されたら、qata-server のコードを変えずに、その機能が `list_agent_functions`・`call_agent_function`・REST の両方に出て呼べる（テストで確かめる）
* 機能の一覧は、契約のファイル `contracts/qata-agent/functions.json` から読む（仮。今キーの名前の一覧を読んでいるのと同じ形）。一覧を出すときは `$ref` を開いて一つの形にする。qata-agent を呼ばずに一覧を出す
* MCP のツールの形・結果・エラー（仮）：README の「中継」の「MCP のツール」と「中継のエラー」のとおり
* REST の形・ステータス（仮）：README の「中継」の「REST のエンドポイント」と「中継のエラー」のとおり。`/api/` の下の今の決まり（接続元・`Host`・`Origin`・`Sec-Fetch-Site`・`Content-Type`・CORS を付けない・ないパスとメソッド）をそのまま当てる
* 確かめる順（仮）：README の「中継の確かめる順」のとおり。引数の形 → 再生中 → 機能があるか → 引数がその機能の形に合うか → qata-agent を呼ぶ
* 引数の確かめは、機能の一覧の `arguments`（JSON Schema 2020-12）で行う。合わなければ qata-agent を呼ばずに `invalid_arguments`
* 再生中の断り（仮）：`call_agent_function` と `POST /api/agent-calls` は、手順の再生中（MCP でも REST でも）は、qata-agent を呼ばずに `procedure_running`（REST は `409`）で断る。今の、テストする端末を操作するツールと同じ扱い。`list_agent_functions` と `GET /api/agent-functions` は断らない
* qata-agent の応答の見分け（仮）
  * `200`：本文が呼び出しの結果の形（`function`・`result`・`images` だけ）で、`function` が送った名前と同じで、`result` が一覧のその機能の `result` の形に合い、`images` のどれも `media_type` が `image/png` で `data` が PNG の base64 のときだけ、実行できたとする。違えば `agent_error`
  * 2xx でないとき：Problem として読めて、`code` がアプリ共通のもの（`not_found`・`method_not_allowed`・`internal_error`）でも `client_not_allowed` でもなければ、その `code` と `detail` をそのまま返す。REST では qata-agent のステータスをそのまま返す。ほかは `agent_error`（REST は `502`）
  * つながらない・上限までに応答がない：今と同じく `agent_unreachable`・`agent_timeout`（REST は `502`・`504`）
* 待つ時間と読む大きさの上限は、今の qata-agent の呼び出しと同じ（全体 15 秒・つなぐまで 5 秒。画像は PNG にして 64 MB まで。エラーの本文は 64 KB まで）。base64 にした本文の大きさの上限は、PNG の 64 MB が収まるように決める
* 中継は、引数の値と、結果の中身（`result` と画像）を、エラーの説明とログに出さない。出してよいのは、機能の名前・`code`・qata-agent の `detail`。qata-agent の `detail` は、今と同じく秘密を伏せる決まりに従う
* 中継の MCP の結果の文字は、JSON の `{"function": <名前>, "result": <result>}`。画像は、その後ろに `images` の順で MCP の画像として入れる。REST の `200` の本文は `{"function", "result", "images"}` で、画像は今の `Image` の形
* 今のツールの付け替え
  * `take_screenshot`・`press_key`・`tap_screen` は、qata-agent の `POST /call` を、同じ名前の機能と同じ引数で呼ぶ
  * 名前・説明・`inputSchema`・結果の文字と画像・エラーの `code` と説明・再生中の断りは、どれも今と同じ（`press_key` の `input_failed` のほかの qata-agent のエラーを `agent_error` にする、などの今の見分けも同じ）。qata-agent の新しい `code`（`function_not_found`）や、`invalid_request` が返ったときは `agent_error`
  * 手順の再生の中の同じ操作も、上と同じ。手順の形・保存・始める前の確かめ・`procedure_step_failed` の中身・撮った画像を結果に入れること・渡した値をログと説明に出さないことは変えない
  * 位置の表のツール・手順を保存するツール・REST の手順のエンドポイントは変えない

### 任せること

作業者が仮に決めて進め、PR の説明の「要件の段への提案」に書くこと。

* 機能の一覧を読むとき（起動のときか、初めて使うときか）と、読めないとき・形がおかしいときの扱い（起動で止めるか、中継のツールで `internal_error` にするか）。今のキーの名前の一覧の扱いにそろえるのがよい
* JSON Schema の確かめに使うライブラリと、`$ref` の開き方（今の `procedure.schema.json` を開くやり方をそのまま使ってよい）
* `invalid_arguments` の説明の文面（どの欄がどう誤っているか。値は載せない）
* qata-agent の呼び出しの中の作り（今の `AgentClient` を一つの呼び方にまとめるかなど）と、設計の図や表（`agent-client.md`・`take-screenshot.md`・`press-key.md`・`tap-screen.md`・`rest-api.md` など）の分け直し
* 中継を置くフォルダ（アプリの構造の目指す形の `operations` か、新しい機能のフォルダか）

### 扱わないこと

設計の図や表に出してはいけない状態や操作。

* 端末を何台か登録して、呼ぶ qata-agent を選ぶこと（ステップ 15）。中継が呼ぶのは、起動のときの `--agent-url` の qata-agent だけ
* qata-agent が、実行中の呼び出しがあるときに断る `code`（ステップ 4 で足す）を、見分けて扱うこと。この要件では、上の「qata-agent の応答の見分け」のとおり、ほかの `code` と同じにそのまま返す
* 手順の中から中継で機能を呼ぶこと・手順に書ける操作を増やすこと
* 今のツールを、中継にまとめる・なくすこと
* 中継の結果や画像を保存すること（ステップ 12）
* 機能ごとに再生中の断りを変えること（どの機能もテストする端末を操作するものとして扱う）
* 意味論（意味のある指示を具体の操作に変えることなど）
