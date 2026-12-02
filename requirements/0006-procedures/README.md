# 0006 手順を保存して、名前で再生する

## どのアイディアのどのステップか

[アイディア 0001](../../ideas/0001-legacy-app-testing/) の [ステップ 3 と 4](../../ideas/0001-legacy-app-testing/steps.md) を束ねた要件。

* ステップ 3：操作を並べて名前を付けた手順を、Claude Code からツールで、qata-server に保存して持つ（作る・一覧する・読む・直す・消す）。まだ再生はしない
  * 新しい軸：状態：保存された手順
* ステップ 4：保存した手順を名前で呼んで再生する。中の操作を順に実行し、途中で失敗したら止めて、どの操作で止まったかを返す
  * 新しい軸：操作の種類：手順の再生
* 前提にするもの：要件 [0001](../0001-screenshot/)〜[0005](../0005-tap/)（スクリーンショットを撮る `take_screenshot`、キーを一つ押す `press_key`、画面の位置を一つタップする `tap_screen` まで）。どれも main に入っている

二つのステップは、どちらも小さく、受け持つアプリも qata-server だけで同じなので、リードの指示で一つの要件に束ねた。新しい軸は二つになるが、どちらも幅を狭くする（保存は名前で指す一件ずつの作る・一覧する・読む・直す・消すだけ、再生は先頭から順に流して最初の失敗で止まるだけ）。同時に動くときの決め方（ステップ 5）、待つ操作（ステップ 6）、ほかの手順を呼ぶこと（ステップ 7）、値を渡すこと（ステップ 8）は入れない。

## 目的

今の qata は、Claude Code がツールを一つずつ呼んで操作する。同じ操作の並びを何度も実行するには、毎回同じ順にツールを呼ぶしかない。操作の並びに名前を付けて qata-server に保存し、名前一つで再生できるようにする。

アイディアの目標の段階 1「決めた手順どおりに操作を実行する」の中心にあたる。後のステップ（待つ操作・共通手順・値を渡す・qata-web から使う・意味のある指示・テストケース）は、ここで決める手順の形と再生の振る舞いの上に作る。

## やりたいこと

* qata-server が、手順を保存して持つ。qata-server を起動し直しても消えない
* 手順は、名前・説明・操作の並びからなる（下の「手順の形」）。中に書ける操作は、今あるツールと同じ三つ（`take_screenshot`・`press_key`・`tap_screen`）
* qata-server が、手順を扱う MCP のツールを出す
  * `create_procedure`：手順を作る
  * `list_procedures`：保存した手順を一覧する
  * `get_procedure`：名前で指した手順を読む
  * `update_procedure`：名前で指した手順の中身（説明と操作の並び）を置き換える
  * `rename_procedure`：名前で指した手順の名前を直す
  * `delete_procedure`：名前で指した手順を消す
  * `run_procedure`：名前で指した手順を再生する
* 保存するときに、中の操作の名前と引数を、同じ名前のツールと同じ決まりで確かめる。誤りがあれば保存せず、何番目の操作がどう誤っているかを返す
* 再生では、中の操作を先頭から順に一つずつ実行する。どれかが失敗したら、そこで止めて残りは実行せず、何番目のどの操作で、どのエラーで止まったかを返す

## 対象外

* 再生中に、ほかのツールやほかの手順の再生を断ること。ステップ 5
* 決めた時間だけ待つ操作。ステップ 6
* 手順の中から、ほかの手順を呼ぶこと（共通手順）。ステップ 7
* 手順を呼ぶときに値を渡すこと。ステップ 8
* qata-web から手順を見る・作る・再生すること。ステップ 9・10
* 意味のある指示（〇〇ボタンを押す）を手順に書くこと。ステップ 12
* 手順の中に、操作の後の画面の状態を書くこと。ステップ 13
* 再生の結果を残して後から読むこと。テストの結果としてステップ 21
* 再生で撮った画像をエビデンスとして保存すること。ステップ 25
* 失敗したときに元に戻すこと。ステップ 31
* 名前を直したときに、ほかの手順や結果から指しているところを合わせること。ほかの手順から呼ぶのはステップ 7、結果を残すのはステップ 21 で、どちらも中の id で結ぶ（下の「手順の形」の `name`）
* 再生を途中で止める（取り消す）こと、再生の全体にかける時間の上限。[要件の候補](../candidates.md) に入れた
* 手順の版（直す前の中身を残すこと）と、手順のファイルへの書き出し・読み込み。[要件の候補](../candidates.md) に入れた

## 手順の形

手順の形は、後のステップの多くが前提にする（ステップ 5〜8・9・10・12・13・20）。この要件では、次の形で仮に進める（PR の説明の「人に決めてほしいこと」に挙げた）。

```json
{
  "name": "メモ帳に a を入れる",
  "description": "メモ帳の本文をタップして、a を入れ、画面を撮る",
  "operations": [
    { "operation": "tap_screen", "arguments": { "x": 200, "y": 300 } },
    { "operation": "press_key", "arguments": { "key": "KeyA" } },
    { "operation": "take_screenshot", "arguments": {} }
  ]
}
```

* `name`：手順の名前。ツールで手順を指すのは名前だけ。`rename_procedure` で直せる（人が決めた。#79）
  * qata-server は、手順ごとに変わらない id を中で持つ。id は手順の形にもツールの引数・返すものにも出さない。名前を直しても id は変わらない。後のステップで、ほかの手順からの呼び出しや結果と手順を結ぶときは、この id で結ぶ（人が決めた。#79）
  * 1〜64 文字。前後に空白を置かない。制御文字と `/` を入れない（仮。`/` は、ステップ 9 で qata-web 向けの URL に名前を入れるときに区切りと紛れないため）
  * 比べるときは、書いたとおりの文字で比べる。大文字と小文字は区別し、Unicode の正規化はしない（仮）
* `description`：手順の説明。省いてよい。0〜500 文字（仮）
* `operations`：操作の並び。1〜100 個（仮）。先頭から順に再生する
  * 操作の一つは `{"operation": <操作の名前>, "arguments": <引数>}`。ほかの欄は置かない
  * 操作の名前と引数は、同じ名前のツールと同じにする（仮）。今書けるのは次の三つ

    | 操作の名前 | 引数 | 引数の決まり |
    | --- | --- | --- |
    | `take_screenshot` | `{}` | ツール `take_screenshot` と同じ（引数なし） |
    | `press_key` | `{"key": <キーの名前>}` | ツール `press_key` と同じ（キーの名前は `contracts/schemas/key-name.schema.json`） |
    | `tap_screen` | `{"x": <整数>, "y": <整数>}` | ツール `tap_screen` と同じ（画面の位置は `contracts/schemas/screen-position.schema.json`） |

* 後のステップで、操作の名前（待つ・ほかの手順を呼ぶなど）と、欄（値を渡す・画面の状態など）を足していく。足すときは、今ある名前と欄の意味を変えない
* 形の正は、契約の一か所（下の「契約」の `contracts/schemas/procedure.schema.json`）に置く

## 再生の振る舞い

* 再生を始めるときに、保存した手順を一度だけ読む。再生の途中で同じ手順が直されたり消されたりしても、その再生は始めに読んだ中身で最後まで流す（仮）。再生中にほかを断るのはステップ 5
* 始める前に、すべての操作の引数を、今の決まり（キーの名前の一覧など）で確かめ直す。保存したあとで契約の一覧が変わり、今は受け付けない操作があれば、一つも実行せずに、その操作で止まったとして返す（仮）
* 操作は、同じ名前のツールを呼んだときと同じ振る舞いで実行する（qata-agent の呼び方・待つ時間の上限・エラーの `code` の分け方が同じ）
* 操作が失敗したら、そこで止める。次の操作は実行しない。呼び直しもしない
* 再生の全体にかける時間の上限は置かない。操作ごとの待つ時間の上限（qata-agent を待つ 15 秒）だけがかかる

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-server | 手順を保存して持ち、手順を扱う七つの MCP のツールを出す。再生では、中の操作を順に実行し、最初の失敗で止める | [qata-server.md](qata-server.md) |

qata-agent と qata-web は変えない。qata-agent は、今ある `GET /screenshot`・`POST /key-press`・`POST /tap` を、再生の中から呼ばれるだけ。

## 契約

担当に振る前に、次を入れる（入れる時期は、リードの決まりの「一回りの流れ」の 3）。どれも足すだけで、今ある項目の名前・形・意味は変えない。qata-server のテストが突き合わせるエラーの `code`（`procedure_not_found`・`procedure_already_exists`・`procedure_step_failed`）を足すので、0004・0005 と同じく、契約のブランチから作業者を切らせる扱いになる。

### `contracts/schemas/procedure.schema.json`（新しく足す）

* 手順の JSON Schema（2020-12）。上の「手順の形」を書く
  * `type` は `object`、`properties` は `name`・`description`・`operations`、`required` は `["name", "operations"]`、`additionalProperties: false`
  * `name`：`type: string`、`minLength: 1`、`maxLength: 64`、`pattern` で前後の空白・制御文字・`/` を断る
  * `description`：`type: string`、`maxLength: 500`
  * `operations`：`type: array`、`minItems: 1`、`maxItems: 100`。要素は、操作の名前ごとの形のどれか一つ（`oneOf`）
    * `take_screenshot`：`{"operation": {"const": "take_screenshot"}, "arguments": {"type": "object", "properties": {}, "additionalProperties": false}}`
    * `press_key`：`arguments` は `{"key": <key-name.schema.json を $ref>}`（`required: ["key"]`、`additionalProperties: false`）
    * `tap_screen`：`arguments` は `screen-position.schema.json` を `$ref`
    * どれも `required: ["operation", "arguments"]`、`additionalProperties: false`
* 説明（`description`）に、ツールで手順を指すのは名前だけで、`rename_procedure` で直せること、操作の名前と引数は同じ名前のツールと同じことを書く
* 後のステップで操作の名前を足すときは、`oneOf` に形を一つ足す

### `contracts/qata-server/mcp.md`（ツールとエラーの code を足す）

`## 道具` の節の後ろに、手順のツールを足す。どれも、失敗したときは今の決まりのとおり `isError` を `true` にし、一行目に `code`、二行目から説明。引数がおかしいときは、手順の保存も再生もせずに `invalid_arguments` で断る。

* `create_procedure`
  * 説明：「名前を付けた操作の並び（手順）を qata-server に保存する」という意味のことと、書ける操作の名前と引数（同じ名前のツールと同じ）
  * `inputSchema`：`procedure.schema.json` と同じ。qata-server は、`$ref` を開いて一つの形にして出す（キーの名前の `enum` も入れる）
  * 保存できたとき：`isError` は `false`。文字「手順 <名前> を保存した（操作 <個数> 個）」
  * 同じ名前の手順がもうあるとき：`procedure_already_exists`。今ある手順は変えない
* `list_procedures`
  * 説明：「保存した手順を一覧する」
  * `inputSchema`：引数なし（`{"type": "object", "properties": {}, "additionalProperties": false}`）
  * 返すもの：`isError` は `false`。文字を一つ入れ、中身は JSON の `{"procedures": [{"name": <名前>, "description": <説明。ないときは空の文字>, "operation_count": <操作の個数>}, ...]}`。並びは名前の Unicode のコードポイントの順。一つもないときは `{"procedures": []}`
* `get_procedure`
  * 説明：「名前で指した手順の中身を返す」
  * `inputSchema`：`{"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"], "additionalProperties": false}`
  * 返すもの：`isError` は `false`。文字を一つ入れ、中身は `procedure.schema.json` の形の JSON（保存したときの `name`・`description`・`operations`。`description` を省いて保存したものは、`description` を出さない）
  * ないとき：`procedure_not_found`
* `update_procedure`
  * 説明：「名前で指した手順の説明と操作の並びを、渡したもので置き換える。名前は変えない」
  * `inputSchema`：`procedure.schema.json` と同じ。`name` で直す手順を指す
  * 直せたとき：`isError` は `false`。文字「手順 <名前> を直した（操作 <個数> 個）」。`description` を省くと、説明のない手順になる（今の説明は残さない）
  * ないとき：`procedure_not_found`
* `rename_procedure`
  * 説明：「名前で指した手順の名前を直す。中身は変えない」
  * `inputSchema`：`{"type": "object", "properties": {"name": {"type": "string"}, "new_name": <procedure.schema.json の name と同じ形>}, "required": ["name", "new_name"], "additionalProperties": false}`
  * 直せたとき：`isError` は `false`。文字「手順 <名前> の名前を <新しい名前> に直した」。`new_name` が `name` と同じときは、何も変えずに同じ文字を返す
  * ないとき：`procedure_not_found`
  * `new_name` の手順がもうあるとき：`procedure_already_exists`。どちらの手順も変えない
* `delete_procedure`
  * 説明：「名前で指した手順を消す」
  * `inputSchema`：`get_procedure` と同じ
  * 消せたとき：`isError` は `false`。文字「手順 <名前> を消した」
  * ないとき：`procedure_not_found`
* `run_procedure`
  * 説明：「名前で指した手順を再生する。中の操作を先頭から順に実行し、失敗したらそこで止める」という意味のことと、途中で止まったときはそれまでの操作は実行済みで、元に戻さないこと
  * `inputSchema`：`get_procedure` と同じ
  * 最後まで実行できたとき：`isError` は `false`。`content` の先頭に文字「手順 <名前> を再生した（操作 <個数> 個）」。その後ろに、手順の中の `take_screenshot` で撮った画像を、撮った順に一つずつ入れる（形は `take_screenshot` と同じ `image/png`）
  * ないとき：`procedure_not_found`
  * 途中で止まったとき：`procedure_step_failed`。`content` は文字一つだけで、画像は入れない。文字は次の形

    ```
    procedure_step_failed
    手順 <名前> の <番号> 番目の操作（<操作の名前>）で止まった：<元の code>
    <元の説明（あれば）>
    ```

    `<番号>` は 1 から数える。`<元の code>` は、その操作を同じ名前のツールで呼んだときに返る `code`（`agent_unreachable`・`input_failed` など）。始める前の確かめで止まったときは、`<元の code>` が `invalid_arguments` で、操作は一つも実行していない
* エラーの code の表に足す

  | `code` | どんなとき |
  | --- | --- |
  | `procedure_not_found` | `get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`・`run_procedure` で、その名前の手順がない |
  | `procedure_already_exists` | `create_procedure` で同じ名前の手順がもうある。`rename_procedure` で `new_name` の手順がもうある |
  | `procedure_step_failed` | `run_procedure` で、中の操作が失敗して止まった。二行目に、何番目のどの操作で、どの `code` で止まったかを書く |

* エラーの code の表の `invalid_arguments` の行は、意味を変えずに「手順のツールで、引数が `procedure.schema.json` などの形に合わないとき。手順の中の操作の誤りは、何番目の操作かを説明に書く」と分かるようにする

## 受け入れ条件

### 対話できるデスクトップの画面がなくても確かめられるもの

qata-server を起動し、Claude Code（か MCP のクライアント）からツールを呼んで確かめる。どれも、qata-agent を止めた状態で確かめられる（テスト対象の画面に働きかけない）。

1. ツールの一覧（`tools/list`）に、`create_procedure`・`list_procedures`・`get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`・`run_procedure` があり、`inputSchema` が契約のとおり。`take_screenshot`・`press_key`・`tap_screen` もそのままある
2. 上の「手順の形」の例を `create_procedure` で保存すると、保存できた結果が返る。`list_procedures` で、その名前・説明・操作の個数 3 が返り、`get_procedure` で、保存したものと同じ中身の JSON が返る
3. 同じ名前でもう一度 `create_procedure` を呼ぶと、`isError` で一行目が `procedure_already_exists` の結果が返り、`get_procedure` で読むと前の中身のまま
4. `create_procedure` を、次のどれかで呼ぶと、`isError` で一行目が `invalid_arguments` の結果が返り、保存されない（`list_procedures` に出ない）。名前がない・空・65 文字・前後に空白・`/` を含む、`operations` がない・空・101 個、操作の名前が三つのどれでもない、`press_key` の `key` が一覧にない、`tap_screen` の `x` が負の数、`take_screenshot` に引数がある、操作にほかの欄がある。操作の誤りのときは、説明に何番目の操作かが入る
5. `update_procedure` で操作の並びを変えると、直せた結果が返り、`get_procedure` で直した中身が返る。ない名前で呼ぶと `procedure_not_found` が返る
   * `rename_procedure` で名前を直すと、直せた結果が返り、`get_procedure` で新しい名前から同じ中身が返り、古い名前では `procedure_not_found` が返る。qata-server を起動し直しても新しい名前のまま。`new_name` にもうある名前を渡すと `procedure_already_exists` が返り、どちらの手順も変わらない。`new_name` が名前の決まりに合わないと `invalid_arguments` が返る
6. `delete_procedure` で消すと、消せた結果が返り、`list_procedures` に出なくなり、`get_procedure` で `procedure_not_found` が返る。ない名前で呼ぶと `procedure_not_found` が返る
7. 手順を保存してから qata-server を止めて起動し直すと、`list_procedures` と `get_procedure` で前と同じものが返る
8. `run_procedure` を、ない名前で呼ぶと `procedure_not_found` が返る
9. qata-agent を止めた状態で、保存した手順を `run_procedure` で呼ぶと、`isError` で一行目が `procedure_step_failed`、二行目が「手順 <名前> の 1 番目の操作（<先頭の操作の名前>）で止まった：agent_unreachable」の結果が返る
10. qata-server のテストで、qata-agent をモックにして、次を確かめている（作業者の PR の説明に、どのテストかを書く）
    * 三つの操作がどれも成功すると、最後まで実行した結果が返り、qata-agent が手順の順に三回呼ばれ、`take_screenshot` の画像が結果に入る
    * 2 番目の操作で qata-agent がエラー（`input_failed` など）を返すと、`procedure_step_failed` で「2 番目」が返り、3 番目の操作では qata-agent が呼ばれない
    * 保存したあとで受け付けなくなった操作がある手順を再生すると、qata-agent を一度も呼ばずに `procedure_step_failed`（元の code は `invalid_arguments`）が返る
11. どんなときにどのエラーを返すかの一覧が、作業者の PR の説明にある

### 対話できるデスクトップの画面で確かめるもの（人がいない間は実行せず、人が戻ってから実行する）

ロックしていないデスクトップ（実機でも VM でもよい）で、qata-agent と qata-server を同じ端末で起動し、人が確かめる。リードは、人がいない間はこの確かめを実行せず、手順を `local/pending-checks.md` に残す。

12. メモ帳を開き、`take_screenshot` で本文の位置を読んで、`tap_screen`（本文の位置）→ `press_key`（`KeyA`）→ `take_screenshot` の手順を保存する。`run_procedure` で呼ぶと、再生した結果と画像が一つ返り、画像の本文に `a` が入っている（IME を切った状態で）
13. `take_screenshot` を二つ入れ、その間に `press_key`（`KeyA`）を置いた手順を再生すると、画像が二つ撮った順に返り、一つ目には `a` がなく、二つ目には `a` が入っている
14. 画面をロックした状態で、`press_key` を含む手順を再生すると、`isError` で一行目が `procedure_step_failed`、二行目の元の code が `input_failed` の結果が返る
