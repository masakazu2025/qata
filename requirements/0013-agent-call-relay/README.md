# 0013 qata-agent の呼び出しのエンドポイントを一つにし、qata-server の中継と qata-web の試作の画面で一本の経路を通す

## どのアイディアのどのステップか

[アイディア 0002](../../ideas/0002-agent-rebuild/) の [ステップ 1・2・3](../../ideas/0002-agent-rebuild/steps.md) を、一つの要件に束ねる（リードの指示。steps.md の「並べた理由」のとおり）。

| ステップ | 中身 | 新しい軸 | 受け持つアプリ |
| --- | --- | --- | --- |
| 1 | qata-agent が、機能ごとのエンドポイントをやめ、呼び出しのエンドポイント一つで、機能の名前と引数を受けて、今ある三つの機能を一回実行して結果を返す | インターフェース：qata-agent の呼び出しのエンドポイント | qata-agent |
| 2 | qata-server が、契約に載った qata-agent の機能を、機能ごとのコードを書かずに中継し、MCP と REST に同じ形で出す。今のツールと手順の再生が qata-agent を呼ぶところも、呼び出しのエンドポイントに付け替える（振る舞いは変えない） | インターフェース：qata-server の中継 | qata-server |
| 3 | qata-web に、後で捨てる試作の画面を置く。契約の引数から入力欄を出して機能を呼び、結果を表示する | インターフェース：qata-web の試作の画面 | qata-web |

* 束ねる理由：qata-agent の機能ごとのエンドポイントをなくすので、ステップ 1 だけを先に入れると、今の qata-server（ツールと手順の再生）が qata-agent を呼べなくなる。三つを同じ一周で入れる
* 前提にするもの：アイディア 0001 のステップ 1〜11 の要件（[0001](../0001-screenshot/)〜[0012](../0012-position-table/)）。どれも main に入っていて、作業者の PR もマージ済み
* 0001〜0012 の「決まったこと」は書き直さない。この要件で変えるのは、qata-agent のエンドポイントの形と、qata-server が qata-agent を呼ぶところだけ。今の MCP のツール（`take_screenshot`・`press_key`・`tap_screen`）・手順・位置の表の振る舞いは変えない

## 目的

qata-server から qata-agent の機能を呼べることを保証し、一本の経路を通す。経路が一度通ったら、そのあと機能を足すのは、qata-agent と契約だけで済む形にする（アイディアの目的）。

この要件の後に、人が、qata-web の試作の画面から、qata-server の中継を通って、qata-agent の今ある三つの機能（画面を撮る・キーを一つ押す・一点をタッチする）が動くことを確かめる（steps.md の一つ目の区切り）。

## 言葉

アイディア 0002 の「言葉」の表（機能の呼び出し・呼び出しのエンドポイント・中継・試作の画面）を使う。この要件で足す言葉：

| 言葉 | 意味 |
| --- | --- |
| 機能 | qata-agent が、名前で呼ばれて一回実行するもの。この要件では `take_screenshot`・`press_key`・`tap_screen` の三つ。英語の名前は `function` |
| 引数 | 機能の呼び出しで、機能に渡す値の object。英語の名前は `arguments` |
| 機能の一覧 | 契約に置く、qata-agent の機能の名前・説明・引数の形・結果の形の並び（下の「機能の一覧の形」）。qata-agent・qata-server・qata-web は、ここを正として機能を知る。英語の名前は `agent_functions` |
| 呼び出しの結果 | 機能を一回実行できたときに返すもの。機能ごとの結果（`result`）と、撮った画像の並び（`images`）からなる |

* 「タッチ」はアイディアの言葉。今ある機能の名前（`tap_screen`）と契約は「タップ」と書いているので、この要件でも、機能の中身は「タップ」と書く（触れて、すぐ離す。0005 のまま）
* 用語集は更新を止めているので、ここに書く。「機能の一覧」は、API の世界でいうカタログ（何を呼べるかと、その引数の形の一覧）にあたる。用語集の更新を再開したときに、言葉を選び直す

## やりたいこと

* qata-agent：機能ごとのエンドポイント（`GET /screenshot`・`POST /key-press`・`POST /tap`）をなくし、呼び出しのエンドポイント `POST /call` 一つにする。本文で機能の名前と引数を受け、その機能を一回実行して、呼び出しの結果を返す。三つの機能の振る舞い（撮るもの・押すもの・タップするもの・断る場合・待つ時間の上限）は今と同じ
* 契約に、機能の一覧を置く。三つの機能を載せる
* qata-server：
  * 中継の MCP のツールを二つ足す（`list_agent_functions`・`call_agent_function`）
  * 中継の REST のエンドポイントを二つ足す（`GET /api/agent-functions`・`POST /api/agent-calls`）。MCP と同じ中身
  * 中継は、機能の一覧を契約から読み、機能ごとのコードを書かずに渡す。一覧に機能が足されたら、qata-server のコードを変えずに中継できる
  * 今のツール（`take_screenshot`・`press_key`・`tap_screen`）と手順の再生が qata-agent を呼ぶところを、`POST /call` に付け替える。振る舞いは変えない
* qata-web：後で捨てる試作の画面を一つ足す。機能の一覧から機能を選び、引数の形から入力欄を出して呼び、結果を表示する。今の手順の画面は変えない

## 対象外

* 受け付けの判定（届いた呼び出しを一か所に通し、実行中なら次を断る）。ステップ 4。この要件では、今の qata-agent の断り方（上限を過ぎても終わっていない処理が残っているときに断る）を、機能ごとに今のまま残す
* 機能を足すこと・今の三つの機能を広げること（キーの同時押し・撮った画面を保存する など）。ステップ 5〜14
* 端末を何台か登録して選ぶこと。ステップ 15。中継が呼ぶ qata-agent は、今と同じ一つ（qata-server の起動のときの `--agent-url`）
* シナリオ・記録・qata-agent 自身のこと（アイディアの「二つ目の区切りの後に足すもの」）
* 今のツール（`take_screenshot`・`press_key`・`tap_screen`）を、中継のツールにまとめる・なくすこと。今のツールは残し、中継と並べる（下の「今のツールと中継」）。[要件の候補](../candidates.md) に足した
* 手順の中から、中継で機能を呼ぶこと（手順に書ける操作は今のまま）
* qata-web の試作の画面を、本番の画面として育てること・デザインのすり合わせ・本番の画面の基準でのレビュー
* 意味論（意味のある指示を具体の操作に変えることなど）を、qata-agent にも中継にも入れること
* 別の端末からの呼び出しと認証（qata-agent・qata-server とも、今と同じく同じ端末からだけ受ける）

## 呼び出しのエンドポイントの形（仮）

qata-agent の `POST /call`。パスの名前は、命名の決まり（qata-agent の操作のパスは単数）に合わせた。

* 要求の本文：`application/json` の `{"function": <機能の名前>, "arguments": <引数の object>}`。`arguments` は省いてよく、省けば `{}` と同じ。ほかの欄は置かない
* 実行できたとき：`200`、`application/json` の呼び出しの結果

  ```json
  { "function": "take_screenshot", "result": {}, "images": [{ "media_type": "image/png", "data": "<PNG を base64 にしたもの>" }] }
  ```

  * `function`：呼んだ機能の名前
  * `result`：機能ごとの結果の object。形は機能の一覧の `result`
  * `images`：撮った画像の並び（0 個以上）。一つは `{"media_type": "image/png", "data": <base64>}` で、qata-server の REST の `Image`（今の再生の結果の画像）と同じ形
* 応答の本文は、今と同じく圧縮しない
* 選んだ理由：
  * 画像を `result` から分けて `images` に置くのは、中継が機能を知らなくても、画像を MCP の画像（`image` の content）と REST の `Image` に移せるようにするため
  * 画像を `image/png` の本文で返さず JSON の中に入れるのは、どの機能も同じ形で返し、中継が応答の形を機能ごとに見分けなくて済むようにするため。base64 で大きさが 3 分の 4 ほどに増える
  * 機能の名前を、今の MCP のツールと手順の操作の名前（`take_screenshot`・`press_key`・`tap_screen`）とそろえたのは、後で足すシナリオの並びの一つ一つ（機能の名前と引数）を、手順の操作と同じ名前で書けるようにするため

### 三つの機能（仮）

| 機能 | 引数 | `result` | `images` | 中身と断る場合 |
| --- | --- | --- | --- | --- |
| `take_screenshot` | なし（`{}`） | `{}` | PNG が一つ | 今の `GET /screenshot` と同じ（全モニターを一枚に撮る。ロック中・ログオフ中などは `503` `screenshot_failed`。上限 10 秒） |
| `press_key` | `{"key": <キーの名前>}`。`key-name.schema.json` | `{"key": <押したキーの名前>}` | なし | 今の `POST /key-press` と同じ（押せない状態は `503` `input_failed`。上限 5 秒） |
| `tap_screen` | `{"x", "y"}`。`screen-position.schema.json` | `{"x", "y"}`（タップした位置） | なし | 今の `POST /tap` と同じ（押せない状態は `503` `input_failed`、画面の外は `400` `position_out_of_screen`。上限 5 秒） |

### 断るとき（仮）

確かめる順。最初に当たったものだけを返す。

1. 接続元が同じ端末でない：`403` `client_not_allowed`（今と同じ）
2. ないパス：`404` `not_found`。なくした `/screenshot`・`/key-press`・`/tap` も。あるパス（`/call`）を `POST` でないメソッドで呼ぶ：`405` `method_not_allowed`
3. 本文が JSON として読めない・object でない・`function` と `arguments` のほかの欄がある・`function` がない・文字でない・`arguments` が object でない：`400` `invalid_request`
4. `function` が機能の一覧にない：`400` `function_not_found`（新しい code）。`detail` に呼べる機能の名前を書く
5. 引数が、その機能の引数の形に合わない：`400` `invalid_request`。`detail` には、どの欄がどう誤っているかを書き、受け付けなかった値そのものは載せない（0004・0005 と同じ）
6. 機能の中の確かめと実行：今のエンドポイントと同じ（画面の状態 → 範囲 → 実行。`screenshot_failed`・`input_failed`・`position_out_of_screen`）

## 機能の一覧の形（仮）

契約の新しいファイル `contracts/qata-agent/functions.json`。

```json
{
  "functions": [
    {
      "name": "press_key",
      "description": "名前で指したキーを一つ押して、すぐ離す。…",
      "arguments": {
        "type": "object",
        "properties": { "key": { "$ref": "../schemas/key-name.schema.json" } },
        "required": ["key"],
        "additionalProperties": false
      },
      "result": {
        "type": "object",
        "properties": { "key": { "$ref": "../schemas/key-name.schema.json" } },
        "required": ["key"],
        "additionalProperties": false
      }
    }
  ]
}
```

* 一つの機能は `name`（機能の名前。snake_case の `動詞_名詞`）・`description`（人と MCP のクライアントが読む説明。日本語）・`arguments`（引数の形。JSON Schema 2020-12 の object）・`result`（`result` の形。同じく object）だけ
* 並びの順は、qata-server の一覧と qata-web の選択肢の順になる。三つは `take_screenshot`・`press_key`・`tap_screen` の順
* `$ref` は、`contracts/schemas/` の今のスキーマを指してよい。qata-server は、一覧を出すときに `$ref` を開いて一つの形にする（0006 の `procedure.schema.json` と同じ）
* 選んだ理由：qata-server が今、キーの名前の一覧を契約のファイルから読んでいる（qata-server の ADR 0012）のと同じ形にした。qata-agent に一覧を返すエンドポイントを足す案もあるが、「呼び出しのエンドポイントを一つにする」から外れるのと、qata-agent が止まっていても一覧を出せるほうが試作の画面を確かめやすいので、採らなかった

## 中継（仮）

### MCP のツール

* `list_agent_functions`：引数なし。文字一つで、中身は JSON の `{"functions": [{"name", "description", "arguments", "result"}, ...]}`。機能の一覧の並びのとおりで、`$ref` を開いたもの。qata-agent を呼ばない
* `call_agent_function`：引数 `function`（必須、1 文字以上の文字）・`arguments`（省いてよい、object）。qata-agent の `POST /call` に渡す
  * 実行できたとき：`isError` は `false`。`content` の先頭に文字一つ（中身は JSON の `{"function": <名前>, "result": <result>}`）、その後ろに `images` の画像を並びの順に一つずつ（`{"type": "image", "mimeType": "image/png", "data": <base64>}`）
  * 失敗したとき：今のツールと同じく、`isError` を `true` にし、一行目に `code`、二行目から説明

### REST のエンドポイント

* `GET /api/agent-functions`：`200` で `list_agent_functions` と同じ JSON
* `POST /api/agent-calls`：本文は `{"function", "arguments"}`（`call_agent_function` の引数と同じ）。実行できたら `200` で `{"function": <名前>, "result": <result>, "images": [<Image>, ...]}`。失敗したら Problem Details（下の「中継のエラー」）
* `/api/` の下の今の決まり（接続元・`Host`・`Origin`・`Content-Type`・CORS を付けない）は、そのまま当てる

### 中継の確かめる順

`call_agent_function` と `POST /api/agent-calls` で同じ。最初に当たったものだけを返す。

1. 引数（本文）の形：`function` がない・文字でない・空、`arguments` が object でない、ほかの欄がある → `invalid_arguments`
2. 手順の再生中 → `procedure_running`（今の、テストする端末を操作するツールと同じ。qata-agent を呼ばない）
3. `function` が機能の一覧にない → `function_not_found`（qata-agent を呼ばない）
4. `arguments` が、その機能の `arguments` の形に合わない → `invalid_arguments`（qata-agent を呼ばない。説明に、どの欄がどう誤っているかを書き、値は載せない）
5. qata-agent の `POST /call` を呼ぶ。応答を下の「中継のエラー」で見分ける

### 中継のエラー

| どんなとき | `code`（MCP の一行目・REST の `code`） | REST の HTTP |
| --- | --- | --- |
| 上の 1・4 | `invalid_arguments` | `400` |
| 上の 2 | `procedure_running`（二行目・`detail` は今と同じく、再生中の手順の名前） | `409` |
| 上の 3 | `function_not_found` | `400` |
| qata-agent につながらない・待つ時間の上限までに応答がない | `agent_unreachable`・`agent_timeout`（今と同じ） | `502`・`504` |
| qata-agent が Problem を返し、`code` がアプリ共通のもの（`not_found`・`method_not_allowed`・`internal_error`）と `client_not_allowed` でない | qata-agent の `code` をそのまま。説明は qata-agent の `detail` | qata-agent が返したステータス |
| 上のほかの qata-agent のエラー（アプリ共通の code・`client_not_allowed`・Problem として読めない）、`200` の形が呼び出しの結果と違う・`function` が送った名前と違う・`result` が一覧の `result` の形に合わない・画像が PNG でない | `agent_error` | `502` |

* qata-agent の `code` をそのまま返すのは、機能を足して qata-agent の `code` が増えても、qata-server の契約とコードを変えずに済むようにするため。どの `code` がありうるかは、qata-agent の契約を正とする
* 中継は、引数の値と結果の中身（画像も）を、エラーの説明とログに出さない。出してよいのは、機能の名前・`code`・qata-agent の `detail`（0009 の、渡した値を出さない決まりと同じ考え。後で足すファイルの機能では、中身が秘密になりうるため）
* 待つ時間と、読む大きさの上限は、今の qata-agent の呼び出しと同じ（全体 15 秒。画像は PNG で 64 MB まで）

### 今のツールと中継

* 今のツール `take_screenshot`・`press_key`・`tap_screen` は、名前・引数・結果・エラーの `code` と説明・再生中の断りを変えずに残す。中で、qata-agent の `POST /call` を、それぞれ同じ名前の機能で呼ぶ
* 手順の再生の中の `take_screenshot`・`press_key`・`tap_screen` も同じ。手順の形・再生の振る舞い・`procedure_step_failed` の中身は変えない
* 中継の `call_agent_function` で同じ機能を呼んでも、今のツールと同じことがテストする端末に起きる。違うのは、結果とエラーの形（中継は qata-agent の `code` をそのまま返す。今の `press_key` は `input_failed` のほかを `agent_error` にする）
* 選んだ理由：今のツールは、手順の操作の名前と引数の正にもなっていて、まとめると手順の形と 0006〜0009 の受け入れ条件に響く。この要件では並べて残し、まとめるかは後で決める

## エラーの code（足すもの）

| アプリ | `code` | どんなとき |
| --- | --- | --- |
| qata-agent | `function_not_found` | `POST /call` で、`function` が機能の一覧にない（`400`） |
| qata-server | `function_not_found` | `call_agent_function`・`POST /api/agent-calls` で、`function` が機能の一覧にない（REST は `400`） |

* `invalid_request`（qata-agent）・`invalid_arguments`・`procedure_running`・`agent_unreachable`・`agent_timeout`・`agent_error`（qata-server）は、意味のまま、上の場合にも使う

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-agent | 呼び出しのエンドポイント `POST /call` を作り、今の三つの機能をそこから呼べるようにする。機能ごとのエンドポイントをなくす | [qata-agent.md](qata-agent.md) |
| qata-server | 中継の MCP のツール二つと REST のエンドポイント二つを足す。今のツールと手順の再生が qata-agent を呼ぶところを `POST /call` に付け替える | [qata-server.md](qata-server.md) |
| qata-web | 試作の画面を一つ足す | [qata-web.md](qata-web.md) |

* qata-agent の中の作り（入口一つ・受け付けの一か所・機能のフォルダ）は、要件に書かない。リードが、作業者への指示で、アプリの構造の目指す形を渡す
* 三つは同じ一周で入れる。qata-server と qata-web は、契約（下）を正にして、qata-agent と同時に作ってよい。qata-server の作業者は、qata-agent の作業者の PR がマージされる前は、`POST /call` をモックにして作る

## 契約

担当に振る前に、次を入れる（入れる時期は、リードの決まりの「一回りの流れ」の 3）。qata-agent の機能ごとのエンドポイントをなくすのは、今あるパスを消す変更だが、人と決めたこと（2026-12-05。アイディア 0002）。そのほかは足すだけ。

### `contracts/qata-agent/openapi.yaml`

* `/screenshot`・`/key-press`・`/tap` を消し、`POST /call` を一つ置く（上の「呼び出しのエンドポイントの形」）
  * 要求の本文：`function`（必須、文字）・`arguments`（省いてよい、object）。`additionalProperties: false`
  * `200`：`function`・`result`（object）・`images`（`media_type` が `image/png`・`data` が base64 の object の並び）。三つとも必須
  * `400`：`invalid_request`・`function_not_found`・`position_out_of_screen`。`503`：`screenshot_failed`・`input_failed`。`default`：アプリ共通の code
  * 説明（`description`）に、機能と、その引数・結果の形は `functions.json` を正とすること、機能ごとの中身と断る場合は `functions.json` の各機能の `description` にあることを書く
* `info.description` を「Windows 上で、機能の名前と引数を受けて機能を一回実行し、結果を返す」の意味に直す

### `contracts/qata-agent/functions.json`（新しく足す）

* 上の「機能の一覧の形」と「三つの機能」のとおりに、三つの機能を書く
* 各機能の `description` に、今の `openapi.yaml` の三つのエンドポイントの `description` と、断る場合（`code` と HTTP のステータス、`detail` で分かること）を移す。`tap_screen` の座標の基準は「`take_screenshot` の画像の画素の位置」に直す
* 中身を JSON Schema で確かめるスキーマは置かない（仮）。qata-agent・qata-server のテストで、形を確かめる

### `contracts/qata-server/mcp.md`

* `take_screenshot`・`press_key`・`tap_screen` の説明の「qata-agent の `GET /screenshot`（`POST /key-press`・`POST /tap`）を呼んで」を「qata-agent の `POST /call` を、機能 `take_screenshot`（`press_key`・`tap_screen`）で呼んで」に直す。ほかは変えない
* 「位置の表のツール」の節の後に「中継のツール」の節を足し、上の「中継」の MCP のツール・確かめる順・エラーを書く。各ツールの説明（クライアントに見せる `description`）は次の意味のこと
  * `list_agent_functions`：「qata-agent で呼べる機能の一覧（名前・説明・引数の形・結果の形）を返す」
  * `call_agent_function`：「qata-agent の機能を、名前と引数で一回呼び、結果を返す。呼べる機能と引数の形は `list_agent_functions` で分かる」と、テストする端末を実際に操作すること
* `inputSchema`
  * `list_agent_functions`：`take_screenshot` と同じ（引数なし）
  * `call_agent_function`：`{"type": "object", "properties": {"function": {"type": "string", "minLength": 1}, "arguments": {"type": "object"}}, "required": ["function"], "additionalProperties": false}`
* 「手順のツール」の節の、再生中に断るツールの並びに `call_agent_function` を、断らないツールの並びに `list_agent_functions` を足す。エラーの code の表の `procedure_running` の行にも `call_agent_function` を足す
* エラーの code の表に `function_not_found` を足す。`invalid_arguments`・`agent_error` の行に、中継の場合を足す。表の後に、`call_agent_function` は qata-agent の `code` をそのまま返すことがあり、どれがありうるかは qata-agent の契約を正とすることを書く

### `contracts/qata-server/openapi.yaml`

* `GET /api/agent-functions` と `POST /api/agent-calls` を足す（上の「REST のエンドポイント」と「中継のエラー」）。`POST /api/agent-calls` は、Content-Type の確かめ（`415`）と、再生中の `409` を、今の `runProcedure` と同じ書き方で書く
* `POST /api/agent-calls` の `responses` には、qata-server が決めるステータス（上の「中継のエラー」の `400`・`409`・`502`・`504` と、`/api/` の下の今の決まりの `403`・`415`）を並べ、qata-agent のステータスをそのまま返す分は `default` に Problem として書く
* `runProcedure` の説明（`description`）の、再生中に断るものの並び（「MCP の take_screenshot・press_key・tap_screen・run_procedure は procedure_running で断る」）に、MCP の `call_agent_function` と、REST の `POST /api/agent-calls`（`409` で断る）を足す
* `components.schemas` に `AgentFunctionList`・`AgentFunction`・`AgentCallRequest`・`AgentCallResult` を足す。画像は今の `Image` を指す。`arguments`・`result` の中身は機能ごとに違うので、`type: object` だけにする
* `info.description` の確かめの順は、そのまま当てる（足すことはない）

### `contracts/schemas/screen-position.schema.json`

* `description` の座標の基準「take_screenshot（qata-agent の GET /screenshot）の画像の画素の位置」を、「qata-agent の機能 `take_screenshot` の画像の画素の位置」に直す。ほかは変えない

### `contracts/README.md`

* フォルダの図の `<アプリ>/` の下に、`functions.json`（qata-agent の機能の一覧。qata-agent だけ）を足す

## 受け入れ条件

### 対話できるデスクトップの画面がなくても確かめられるもの

番号の順に行う。qata-agent・qata-server は、どれも今の既定のポート（`8000`・`8100`）で、同じ端末で起動する。qata-server は空の保存先（`--db-file` で、まだないファイルの場所）で起動する。MCP は Claude Code（か MCP のクライアント）から、REST と qata-agent は HTTP のクライアント（`curl` など）から呼ぶ。

1. qata-agent に、次を呼ぶと、行ごとに次が返る
   * `GET /screenshot`・`POST /key-press`・`POST /tap`：`404` `not_found`
   * `GET /call`：`405` `method_not_allowed`
   * `POST /call` に、本文が JSON でない・`[]`・`{"function": "take_screenshot", "x": 1}`・`{}`・`{"function": 1}`・`{"function": "take_screenshot", "arguments": []}`：どれも `400` `invalid_request`
   * `POST /call` に `{"function": "no_such_function"}`：`400` `function_not_found`。`detail` に `take_screenshot`・`press_key`・`tap_screen` が入る
   * `POST /call` に `{"function": "press_key", "arguments": {}}`・`{"function": "press_key", "arguments": {"key": "NoSuchKey"}}`・`{"function": "tap_screen", "arguments": {"x": -1, "y": 0}}`・`{"function": "tap_screen", "arguments": {"x": 0, "y": 0, "z": 0}}`・`{"function": "take_screenshot", "arguments": {"a": 1}}`：どれも `400` `invalid_request`。`detail` に、受け付けなかった値（`NoSuchKey`・`-1`）が入らない
2. MCP の `tools/list` に、`list_agent_functions` と `call_agent_function` があり、`inputSchema` が上の「契約」のとおり。今あるツールの `inputSchema` は変わらない
3. qata-agent を止める。`list_agent_functions` が、`take_screenshot`・`press_key`・`tap_screen` の順の一覧を返す。`press_key` の `arguments` の `key` には、キーの名前の一覧（`key-name.schema.json` の `enum`）が `$ref` でなく中身で入っている。`GET /api/agent-functions` が同じ JSON を返す
4. qata-agent を止めたまま、`call_agent_function` を次で呼ぶと、どれも `isError` で、一行目が行ごとに次の `code`。`POST /api/agent-calls` に同じ本文を送ると、同じ `code` と、上の「中継のエラー」の HTTP のステータスが返る
   * `function` を渡さない・`function` を空の文字・`arguments` を `[]`：`invalid_arguments`
   * `function` を `no_such_function`：`function_not_found`（qata-agent を呼ばないので `agent_unreachable` にならない）
   * `function` を `press_key`・`arguments` を `{"key": "NoSuchKey"}`：`invalid_arguments`
   * `function` を `take_screenshot`（`arguments` は省く）：`agent_unreachable`
5. `POST /api/agent-calls` に、`Content-Type` を `text/plain` にして送ると `415` `unsupported_media_type`。`Origin` を `http://example.com` にして送ると `403` `origin_not_allowed`（`/api/` の下の今の決まりが当たる）
6. qata-agent を起動する。手順 L（`wait` 20000 だけ）を保存して `run_procedure` で再生している間に、もう一つのクライアントから `call_agent_function`（`take_screenshot`）を呼ぶと `procedure_running`（二行目は L）、`POST /api/agent-calls` は `409` `procedure_running`。`list_agent_functions` と `GET /api/agent-functions` は断られずに一覧を返す
7. qata-web をビルドし、qata-server が配る画面の入口を開くと、今の手順の一覧の画面が出る。そこから試作の画面に移れる。試作の画面に「試作」であることが出ていて、機能の選択肢が `take_screenshot`・`press_key`・`tap_screen` の順に並ぶ。`press_key` を選ぶとキーの名前を選ぶ入力欄が、`tap_screen` を選ぶと `x`・`y` の整数の入力欄が、`take_screenshot` を選ぶと入力欄がないことが出る
8. 試作の画面で、qata-agent を止めて `take_screenshot` を呼ぶと、`agent_unreachable` と説明が出る。`tap_screen` の `x` を空にして呼ぼうとすると、呼ばずに、その欄が誤りであることが出る
9. 各アプリのテストで、次を確かめている（作業者の PR の説明に、どのテストかを書く）
   * qata-agent：機能の一覧（`functions.json`）の名前・引数の形・結果の形と、qata-agent が呼べる機能が一致する。`POST /call` の確かめる順（上の「断るとき」）。三つの機能の、今のエンドポイントのテストにあった振る舞い（画面の状態・範囲・待つ時間の上限・ログ）が、`POST /call` から同じに出る
   * qata-server：機能の一覧に四つ目の機能（テストだけのもの）を足し、qata-agent をモックにすると、中継のコードを変えずに、`list_agent_functions`・`call_agent_function`・REST の両方でその機能を呼べる（機能ごとのコードがないことの確かめ）。中継のエラーの表の行ごと。中継が、引数の値と結果の中身をエラーの説明とログに出さない。今のツールと手順の再生のテストが、qata-agent のモックを `POST /call` にしても、結果とエラーを変えずに通る
   * qata-web：機能の一覧に、テストだけの機能（文字・選べる文字・整数・真偽の引数と、入力欄を出せない形の引数を持つもの）を足すと、画面のコードを変えずに入力欄が出て呼べる
10. どんなときにどのエラーを返すかの一覧が、qata-agent と qata-server の作業者の PR の説明にある

### 対話できるデスクトップの画面で確かめるもの

qata-agent・qata-server を、対話できるデスクトップの画面のあるセッションで起動する。テストするアプリの代わりに、メモ帳など、キーとタップの結果が画面で分かるアプリを開いておく。

11. qata-agent の `POST /call` に `{"function": "take_screenshot"}` を送ると、`200` で `result` が `{}`、`images` が一つで、PNG にすると、その時の画面が写っている。全部のモニターを合わせた範囲が一枚に写り、画像の幅と高さが、拡大率で縮めない実際の画素の大きさ（全部のモニターを合わせた範囲の大きさ）と同じ。画面をロックして送ると `503` `screenshot_failed`
12. `call_agent_function` で、次が起きる。`POST /api/agent-calls` に同じ本文を送っても同じ
    * `take_screenshot`：`content` が、文字（`{"function": "take_screenshot", "result": {}}`）と画像一つ。REST では `images` が一つ
    * `press_key`（`{"key": "KeyA"}`）：前面のメモ帳に `a` が入り、文字 `{"function": "press_key", "result": {"key": "KeyA"}}` が返る
    * `tap_screen`（メモ帳の中の位置）：その位置がタップされ、`result` がタップした位置
    * `tap_screen`（画面の外の位置）：`position_out_of_screen`（REST は `400`）。説明に受け付ける範囲が入る
    * 画面をロックして `press_key`：`input_failed`（REST は `503`）
13. 今のツール `take_screenshot`・`press_key`・`tap_screen` と `run_procedure` が、今と同じ結果を返す。0002・0004・0005 の受け入れ条件のうち対話できるデスクトップの画面で確かめるものと、0006〜0009 の受け入れ条件のうち qata-agent を呼ぶものを、もう一度通す（手順の形と、撮った画像を結果に入れることも含む）
14. qata-web の試作の画面から、次が起きる。ブラウザとメモ帳を、重ならないように並べておく
    * `take_screenshot` を呼ぶと、撮った画像と `result`（`{}`）が出る
    * `tap_screen` で、14 の一つ目で撮った画像のメモ帳の中の位置を呼ぶと、メモ帳が前面になり、タップした位置の `result` が出る
    * 続けて、ブラウザの試作の画面で `press_key`（`KeyA`）を選んで呼ぶと、前面のブラウザに `a` が届く（試作の画面に出ている注意のとおり。メモ帳には入らない）。`result` に `KeyA` が出る
    * `tap_screen` で画面の外の位置を呼ぶと、`position_out_of_screen` と説明が出る
15. qata-web の今の手順の画面で、手順を再生すると、今と同じ結果（撮った画像・止まった場所）が出る（0010 の受け入れ条件のうち、再生のもの）
