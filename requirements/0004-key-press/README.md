# 0004 キーを一つ押す

## どのアイディアのどのステップか

[アイディア 0001](../../ideas/0001-legacy-app-testing/) の [ステップ 1](../../ideas/0001-legacy-app-testing/steps.md)：キーを一つ押す操作を、qata-agent で実行でき、Claude Code からツールで呼べる。

* 新しい軸：操作の種類：キー
* 前提にするもの：要件 [0001](../0001-screenshot/)〜[0003](../0003-fixes-from-design/)（スクリーンショットを撮って、MCP のツール `take_screenshot` で返すところまで）。どれも main に入っている

## 目的

テスト対象の端末で、qata が初めて画面に働きかけられるようにする。今の qata は画面を撮ることしかできない。キーを一つ押す操作を足し、Claude Code から押して、`take_screenshot` で画面が変わったことを確かめられるようにする。

アイディアの「操作を実行する」の最初の一つで、後のステップ（タッチ・手順の保存と再生など）は、この操作を土台にする。

## やりたいこと

* qata-agent が、テスト対象の端末の上で、名前で指したキーを一つ押す（押して、すぐ離す）
* qata-server が、キーを押す MCP のツール `press_key` を出す。呼ばれたら qata-agent に押させ、押せたか、押せなかった理由を返す
* 画面がロックされているときなど、押した入力が狙ったウィンドウに届かないときは、押さずに、押せなかったエラーを返す
* 受け付けるキーの名前を一覧で決め、qata-agent と qata-server が同じ一覧を使う（下の「キーの名前」）

## 対象外

* 修飾キー（Shift・Ctrl・Alt・Windows キー）との組み合わせ（Ctrl+C など）。いまはステップにないので、[要件の候補](../candidates.md) に入れた
* 文字列をまとめて入力すること。同じく [要件の候補](../candidates.md) に入れた
* キーを押し続けること・押す時間を決めること。押して、すぐ離すだけにする
* 下の「キーの名前」の一覧にないキー（修飾キーそのもの、記号のキー（`Minus`・`Equal`・`Comma`・`Period`・`Slash`・`Semicolon`・`Quote`・`Backquote`・`Backslash`・`BracketLeft`・`BracketRight`・`IntlRo`・`IntlYen`）、`ContextMenu`、CapsLock・NumLock などの切り替えのキー、IME のキー、PrintScreen など）。要るものは [要件の候補](../candidates.md) から足す
* どのウィンドウに送るかを選ぶこと。キーは、そのときキーボードのフォーカスがあるところに届く
* 押したあとに画面が思った形に変わったかを確かめること。呼ぶ側が `take_screenshot` で見る。画面の状態で確かめるのは、ステップ 15〜17
* 意味のある指示（〇〇ボタンを押す）からキーに変えること。ステップ 12
* 手順の中にキーを押す操作を書くこと。ステップ 3・4
* ほかの操作と同時に呼ばれたときの決め方。手順の再生中について、ステップ 5 で決める
* 別の端末から qata-agent を呼ぶこと。ステップ 35

## キーの名前

キーは、W3C の UI Events の `KeyboardEvent.code` の値（キーボードの上の、物の位置としてのキーの名前）で指す。キーボードの配列や IME の状態で変わらない名前で、テスト自動化のツールでも広く使われているため（人が決めた。#60）。

受け付けるのは、次の名前だけ（仮）。大文字と小文字は区別し、この形のまま受ける。

| まとまり | 名前 |
| --- | --- |
| 英字 | `KeyA`〜`KeyZ` |
| 数字 | `Digit0`〜`Digit9` |
| ファンクションキー | `F1`〜`F24` |
| テンキー | `Numpad0`〜`Numpad9`、`NumpadAdd`、`NumpadSubtract`、`NumpadMultiply`、`NumpadDivide`、`NumpadDecimal`、`NumpadEnter` |
| 入力と移動 | `Enter`、`Tab`、`Space`、`Backspace`、`Delete`、`Insert`、`Escape`、`Home`、`End`、`PageUp`、`PageDown`、`ArrowUp`、`ArrowDown`、`ArrowLeft`、`ArrowRight` |

* 一覧は、契約の一か所（下の「契約」の `contracts/schemas/key-name.schema.json`）に置き、qata-agent と qata-server はそこを正にする
* 名前の形は、後のステップ（手順の保存・位置の表・意味のある指示など）が前提にするので、人に決めてもらう（PR の説明の「人に決めてほしいこと」）。決まるまでは、この形で作り始めてよい

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-agent | キーを一つ押すエンドポイント `POST /key-press` を足す。押せない状態のときは押さずにエラーを返す | [qata-agent.md](qata-agent.md) |
| qata-server | MCP のツール `press_key` を足す。引数を確かめ、qata-agent を呼び、結果かエラーを返す | [qata-server.md](qata-server.md) |

二人の作業者には、契約が main に入ったあと、同時に振ってよい。qata-server は、契約のとおりに qata-agent のモックを立てて作れる。

## 契約

担当に振る前に、リードが次を main に入れる。どれも足すだけで、今ある項目の名前・形・意味は変えない。

### `contracts/schemas/key-name.schema.json`（新しく足す）

* キーの名前の JSON Schema（2020-12）。`type` は `string`、`enum` に上の「キーの名前」の一覧をすべて並べる
* qata-agent の `openapi.yaml` から `$ref` で指す。qata-server の `mcp.md` も、名前を写さずにこのファイルを指す（一覧を二か所に置かないため）

### `contracts/qata-agent/openapi.yaml`（パスを足す）

* `POST /key-press`（`operationId`：`pressKey`）
  * 説明：名前で指したキーを一つ押して、すぐ離す。キーは、そのときキーボードのフォーカスがあるところに届く
  * 要求の本文：`application/json`。`{"key": "<キーの名前>"}`。`key` は必須で、`key-name.schema.json` を指す。ほかの欄は受け付けない（`additionalProperties: false`）
  * `200`：押した。本文は `application/json` の `{"key": "<押したキーの名前>"}`
  * `400`：`code` が `invalid_request`。本文が JSON でない・オブジェクトでない、`key` がない・文字でない・一覧にない、ほかの欄がある
  * `503`：`code` が `input_failed`。画面がロックされている、UAC の確認の画面が出ている、ログオフしている、このセッションが画面に出ていない、Windows が入力を受け付けなかった。どれかは `detail` で分かる
  * エラーは、どれも Problem Details（`../schemas/problem.schema.json`）

### `contracts/qata-server/mcp.md`（ツールとエラーの code を足す）

* ツール `press_key` を足す
  * 説明（`description`）：「テスト対象の端末で、名前で指したキーを一つ押す」という意味のことと、キーの名前の書き方（`KeyboardEvent.code` の値）を書く
  * `inputSchema`：

    ```json
    {
      "type": "object",
      "properties": { "key": { "type": "string", "enum": ["<key-name.schema.json の enum>"] } },
      "required": ["key"],
      "additionalProperties": false
    }
    ```

    `mcp.md` には名前の一覧を写さず、「`key` の `enum` は `contracts/schemas/key-name.schema.json` の `enum` と同じ」と書いて、そのファイルを指す。qata-server がツールの一覧で返す `inputSchema` には、その `enum` が入る
  * 押せたとき：`isError` は `false`。`content` に文字を一つ入れる。文字は「キー <名前> を押した」
  * 押せなかったとき：今の決まりのとおり、`isError` を `true` にし、一行目に `code`、二行目から説明
* エラーの code の表に一行足す

  | `code` | どんなとき |
  | --- | --- |
  | `input_failed` | qata-agent が `input_failed` を返した（ロック中・ログオフ中など）。qata-agent の `detail` を説明に入れる |

* エラーの code の表の `agent_error` の行の後ろに、「`press_key` では、qata-agent が `input_failed` 以外のエラーを返した、応答の形が契約と違う、など」と一文足す。`take_screenshot` での意味は変えない
* `invalid_arguments` は今の意味のまま、`press_key` で `key` がない・一覧にない・ほかの引数があるときにも使う

## 受け入れ条件

### 対話できるデスクトップの画面がなくても確かめられるもの

qata-agent と qata-server を同じ端末で起動し、Claude Code（か MCP のクライアント）からツールを呼んで確かめる。qata-agent は `curl` などで直接呼んで確かめる。

1. ツールの一覧（`tools/list`）に `press_key` があり、`inputSchema` が契約のとおり（`key` が必須で、`enum` が `key-name.schema.json` と同じ一覧）。`take_screenshot` もそのままある
2. `press_key` を、`key` なし・一覧にない名前（`Ctrl`・`keya` など）・ほかの引数つきで呼ぶと、`isError` で一行目が `invalid_arguments` の結果が返る。qata-agent を止めた状態でも同じ結果になる（qata-agent を呼ばずに断る）
3. qata-agent を止めた状態で、`press_key` を一覧にある名前で呼ぶと、`isError` で一行目が `agent_unreachable` の結果が返る
4. qata-agent の `POST /key-press` を、JSON でない本文・`key` なし・一覧にない名前・ほかの欄つきで呼ぶと、`400` の `invalid_request` が Problem Details で返る
5. qata-agent の `GET /key-press` は `405` の `method_not_allowed`、`/key-press/` は `404` の `not_found` が返る
6. どんなときにどのエラーを返すかの一覧が、それぞれの作業者の PR の説明にある

### 対話できるデスクトップの画面で確かめるもの（人がいない間は実行せず、人が戻ってから実行する）

ロックしていないデスクトップ（実機でも VM でもよい）で、人が確かめる。リードは、人がいない間はこの確かめを実行せず、手順を `local/pending-checks.md` に残す。

7. メモ帳を前面に出して、Claude Code から `press_key` を `KeyA`・`Digit1`・`Space`・`Enter` の順に呼ぶと、それぞれ押せた結果が返り、`take_screenshot` で見ると、メモ帳に `a1 ` と改行が入っている（IME を切った状態で）
8. 同じくメモ帳で、`ArrowLeft`・`Backspace`・`F5` を呼ぶと、カーソルが動く・一文字消える・日時が入る（メモ帳の F5）ことが、`take_screenshot` で見て分かる
9. 画面をロックした状態で `press_key` を呼ぶと、`isError` で一行目が `input_failed`、説明に「画面がロックされている」が入った結果が返る。サインインし直したとき、ロック画面のパスワードの欄に文字が入っていない。qata-agent の `POST /key-press` を直接呼んだときも、`503` の `input_failed` が返る
