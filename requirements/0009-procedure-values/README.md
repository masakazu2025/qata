# 0009 手順を呼ぶときに値を渡して、中の操作を変える

## どのアイディアのどのステップか

[アイディア 0001](../../ideas/0001-legacy-app-testing/) の [ステップ 8](../../ideas/0001-legacy-app-testing/steps.md)。

* ステップ 8：手順を呼ぶときに値を渡して、中の操作を変えられる
  * 新しい軸：状態：手順に渡す値
* 前提にするもの：要件 [0006](../0006-procedures/)（手順を保存して、名前で再生する）・[0007](../0007-wait-and-busy/)（再生中はほかを断り、決めた時間だけ待つ）・[0008](../0008-call-procedure/)（手順の中から、ほかの手順を呼ぶ）。どれも main に入っている

0006〜0008 の「決まったこと」（手順の形・操作の書き方・再生の振る舞い・再生中の決まり・取り消し・呼び出し）は書き直さず、その上に足す。手順に、受け取る値（パラメータ）を決めておく欄を足し、操作の引数にパラメータを書けるようにし、呼ぶとき（`run_procedure` と `call_procedure`）に値を渡せるようにする。

## 目的

今の手順は、中の操作の引数（押すキー・タップする位置・待つ時間）が書いたとおりに決まっている。押すキーやタップする位置だけが違う手順は、別々に作るしかない。共通手順（0008）を作っても、中の値が一つに決まっているので、使い回せる場面が限られる。

手順に「呼ぶときに受け取る値」を決めておき、呼ぶ側が値を渡すと、その値で中の操作を実行できるようにする。アイディアの「手順にまとめて使い回す」の節のうち、呼び出すときに値を渡して中身を変えるところにあたる。

## 言葉

| 言葉 | 意味 |
| --- | --- |
| パラメータ | 手順が、呼ばれるときに受け取ると決めておく値の名前と種類。手順の欄 `parameters` に書く |
| パラメータの種類 | パラメータが受け取る値の種類。`string`（文字）か `integer`（整数）の二つ |
| パラメータの参照 | 操作の引数の値の代わりに書く `{"parameter": <パラメータの名前>}`。再生のときに、渡された値に置き換わる |
| 渡す値 | 手順を呼ぶときに、パラメータごとに渡す値。`run_procedure` と `call_procedure` の引数 `values` に、パラメータの名前をキーにして書く |
| 置き換え | 再生のときに、パラメータの参照を渡す値にすること |

* 「パラメータ」は、用語集（general）にまだないが、IT でふつうに使う言葉なので採った（用語集は更新を止めているので、ここに書く）
* 渡す値の欄を `arguments` でなく `values` にしたのは、操作の欄 `arguments`（0006）と、`call_procedure` の中で名前がぶつからないようにするため

## やりたいこと

* 手順に、パラメータを決めておく欄 `parameters` を足す（省いてよい。省いた手順は今のとおり）
* 操作の引数のうち、`press_key` の `key`・`tap_screen` の `x` と `y`・`wait` の `milliseconds` には、値の代わりにパラメータの参照を書ける
* `run_procedure` に、渡す値 `values` を足す。再生では、パラメータの参照を渡した値に置き換えて実行する
* `call_procedure` に、渡す値 `values` を足す。値には、書いたとおりの値か、呼ぶ側の手順のパラメータの参照を書ける（呼ぶ側が受け取った値を、そのまま呼ばれる手順に渡せる）
* 保存のときと再生を始める前に、渡す値がパラメータと合っているか（足りない・余る・種類が違う）を確かめる

## 対象外

* パラメータの既定の値（渡さなかったときに使う値）。どのパラメータも、呼ぶときに必ず渡す
* 書いたとおりの値と、パラメータの参照を混ぜた引数（文字の一部だけを置き換える、計算するなど）。置き換えるのは、引数の値の丸ごと一つ
* `call_procedure` の `name`（呼ぶ手順の名前）をパラメータにすること。呼ぶ手順は、保存のときに決まっている（0008 の、保存のときの確かめを保つため）
* 手順の `name`・`description` と、パラメータの `name`・`description` を、パラメータにすること
* 呼ぶ側の手順のパラメータを、渡さずに呼ばれる手順から見えるようにすること。呼ばれる手順が受け取るのは、`call_procedure` の `values` で渡したものだけ
* 再生の途中で値を作る・変えること（撮った画像や操作の結果を値にする、など）
* パラメータの種類を `string`・`integer` より細かくすること（キーの名前だけ、0 以上だけ、など）。受け付けるかどうかは、置き換えた後に、置き換えた先の操作の引数の決まりで見る
* `list_procedures` にパラメータを出すこと（中身は `get_procedure` で読む）
* 呼ばれる手順のパラメータを直したときに、呼んでいる手順を合わせて直すこと・直すのを断ること（下の「保存のときの確かめ」）
* テストケースから手順を呼ぶときに値を渡すこと。ステップ 20（そこで、この `values` の形を使えるかを見る）
* qata-web からパラメータを見る・書く・値を入れて再生すること。ステップ 9・10
* 意味のある指示のための画面の状態と構成を、呼ぶ側が渡すこと。ステップ 12（そこで、渡す値として渡すかを決める）
* 文字の入力など、文字のパラメータを今より広く使う操作。[要件の候補](../candidates.md) の「文字列をまとめて入力する」のまま

## パラメータと参照の書き方

```json
{
  "name": "メモ帳にキーを入れる",
  "parameters": [
    { "name": "key", "type": "string", "description": "押すキーの名前" },
    { "name": "x", "type": "integer" },
    { "name": "y", "type": "integer" }
  ],
  "operations": [
    { "operation": "tap_screen", "arguments": { "x": { "parameter": "x" }, "y": { "parameter": "y" } } },
    { "operation": "press_key", "arguments": { "key": { "parameter": "key" } } },
    { "operation": "take_screenshot", "arguments": {} }
  ]
}
```

### パラメータ（仮）

* `parameters`：省いてよい。書くときは 1〜20 個。並びは、書いたとおりに保存して返す
* パラメータの一つは `{"name": <パラメータの名前>, "type": <種類>, "description": <説明>}`。`description` は省いてよい。ほかの欄は置かない
  * `name`：英小文字で始まり、英小文字・数字・`_` だけの、1〜32 文字（`^[a-z][a-z0-9_]{0,31}$`）。一つの手順の中で同じ名前を二つ書かない。比べるときは書いたとおりの文字で比べる
  * `type`：`string` か `integer`
  * `description`：0〜200 文字
* 書いたパラメータを、どの操作からも参照しなくてもよい（呼ぶときには、そのパラメータにも値を渡す）

### パラメータの参照（仮）

* 形は `{"parameter": <パラメータの名前>}`。ほかの欄は置かない
* 書ける場所と、参照できるパラメータの種類は次の表だけ

  | 書ける場所 | 参照できる種類 | 置き換えた後に受け付ける値 |
  | --- | --- | --- |
  | `press_key` の `key` | `string` | ツール `press_key` と同じ（キーの名前の一覧） |
  | `tap_screen` の `x`・`y` | `integer` | ツール `tap_screen` と同じ（0 以上の整数） |
  | `wait` の `milliseconds` | `integer` | 0007 と同じ（1〜60000 の整数） |
  | `call_procedure` の `values` の値 | 呼ばれる手順の、そのパラメータと同じ種類 | 呼ばれる手順の、そのパラメータの種類 |

* 参照できるのは、その操作を書いた手順の `parameters` にあるパラメータだけ

### 渡す値（仮）

* `run_procedure` の引数 `values` と、`call_procedure` の引数 `values` は、同じ形：パラメータの名前をキーにした JSON の object
  * `run_procedure` の値は、`string` のパラメータには文字（0〜500 文字）、`integer` のパラメータには整数
  * `call_procedure` の値は、上と同じく書いたとおりの値か、呼ぶ側の手順のパラメータの参照
* 合っているとは、次のすべてを満たすこと。`values` を省くのは、`{}` を渡すのと同じ
  * 呼ぶ手順のパラメータのすべてに、値がある（足りない値がない）
  * 呼ぶ手順のパラメータにない名前の値がない（余る値がない）
  * 値の種類が、パラメータの種類と同じ（`string` に文字、`integer` に整数。参照なら、参照するパラメータの種類が同じ）
* パラメータのない手順は、今のとおり `values` なしで呼べる。`values` に何か入れると、余る値で合わない

```json
{ "operation": "call_procedure", "arguments": { "name": "メモ帳にキーを入れる", "values": { "key": "KeyA", "x": 200, "y": 300 } } }
```

## 保存のときの確かめ

`create_procedure` と `update_procedure` は、0006・0008 の確かめに、次を足す。どれかに当たれば保存せず、今ある手順も変えない。

| 確かめること | 当たったときの `code` | 説明に入れるもの |
| --- | --- | --- |
| パラメータの形（名前・種類・説明の決まり、同じ名前が二つない） | `invalid_arguments` | 何番目のパラメータか |
| 参照の形と、参照する先（書ける場所か、その手順のパラメータにあるか、`press_key`・`tap_screen`・`wait` では種類が合うか。`call_procedure` の `values` の参照の種類は、次の行で見る） | `invalid_arguments` | 何番目の操作か、参照したパラメータの名前 |
| `call_procedure` の `values` が、呼ぶ手順のパラメータと合っている（上の「渡す値」。参照なら、参照する呼ぶ側のパラメータの種類で見る） | `procedure_values_mismatch`（新しく足す） | 何番目の操作か、呼ぶ手順の名前、合わないパラメータの名前と、足りない・余る・種類が違うのどれか |

* 確かめる順は、0006 の確かめ（形と操作の引数の `invalid_arguments`。上の表の初めの二行はここに入る）→ `create_procedure` の `procedure_already_exists`・`update_procedure` の `procedure_not_found` → 0008 の確かめ（`procedure_not_found`・`procedure_call_cycle`・`procedure_too_large`）→ `procedure_values_mismatch`。最初に当たったものだけを返す。同じ確かめでいくつも当たるときは、番号の小さい操作（パラメータ）を言う
* 呼ばれる手順を `update_procedure` で直して、パラメータを足す・消す・名前や種類を変えたときは、それを呼んでいる手順と合わなくなっても、断らずに保存する（呼ぶ側と呼ばれる側を、どちらからも直せるようにするため）。合わない呼び出しは、再生を始める前の確かめで見つける（下の「再生の振る舞い」）
* 0008 の「確かめと保存の間に、ほかの保存を入れない」は、この確かめにも広げる。呼ぶ手順のパラメータを読んで確かめた後、保存するまでの間に、そのパラメータが変わることはない

## 再生の振る舞い

0006〜0008 の再生の振る舞いに足す。

* `run_procedure` の確かめる順：引数の形（`values` の形。`invalid_arguments`）→ 再生中か（`procedure_running`）→ 手順があるか（`procedure_not_found`）→ `values` が、再生する手順のパラメータと合っているか（`procedure_values_mismatch`。説明に、合わないパラメータの名前と、足りない・余る・種類が違うのどれか）→ 始める前の確かめ（`procedure_step_failed`）→ 再生
  * `procedure_values_mismatch` で断った `run_procedure` は、再生中を作らない（0007 の、引数の誤りと同じ）。断ったときは、操作を一つも実行しない
* 始める前の確かめ（0006・0008）は、すべての参照を渡す値に置き換えた後の操作で行う。呼ばれる手順の中の参照は、`call_procedure` の `values` で渡した値（呼ぶ側の参照なら、呼ぶ側が受け取った値）に置き換える。同じ手順を二回呼べば、それぞれの呼び出しで渡した値で置き換える
  * 置き換えた後の引数が、その操作の決まりに合わない（キーの名前の一覧にない、`wait` が 60000 を超えるなど）：`procedure_step_failed`、元の `code` は `invalid_arguments`
  * `call_procedure` の `values` が、呼ばれる手順のパラメータと合わない（呼ばれる手順が、呼ぶ側を保存した後で直されたなど）：`procedure_step_failed`、元の `code` は `procedure_values_mismatch`。道筋の最後の一段は、その `call_procedure` の操作
  * 一つの `call_procedure` では、0008 の順（ない・循環・深さ）の後に、値が合っているかを見る
  * どれかに当たれば、qata-agent を一度も呼ばずに止める（0006 のまま）
* 置き換えた後の操作は、書いたとおりの値を書いた操作と同じ振る舞いで実行する
* 最後まで実行できたときの文字は、0006 のまま「手順 <名前> を再生した（操作 <個数> 個）」。渡した値は文字に入れない
* 渡す値は、始めに読んだ手順の中身（0008 の「一度だけ読む」）と一緒に、再生の始めに一度だけ決まる。再生の途中で変わらない

## 渡した値の出し方（仮）

* 渡した値と、置き換えた後の値は、エラーの説明とログに出さない。出すのは、パラメータの名前だけ（今は文字の値はキーの名前だけだが、後で文字の入力のような操作に広げても、入れた文字が残らないようにするため。0006 の「受け付けなかった値は載せない」と同じ考え）
* `get_procedure` は、保存したとおりの `parameters` と、参照を返す（参照を値に置き換えない）。`parameters` を省いて保存した手順は、`parameters` を出さない

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-server | 手順に `parameters` と参照を足し、保存のときに確かめる。`run_procedure` と `call_procedure` に `values` を足し、再生で参照を渡した値に置き換えてから確かめ、実行する | [qata-server.md](qata-server.md) |

qata-agent と qata-web は変えない。qata-agent は、置き換えた後の値で、今のとおり呼ばれるだけ。

## 契約

担当に振る前に、次を入れる（入れる時期は、リードの決まりの「一回りの流れ」の 3）。どれも足すだけで、今ある項目の名前・形・意味は変えない。

* 手順の形は、欄 `parameters` を足し、`press_key` の `key`・`tap_screen` の `x`・`y`・`wait` の `milliseconds`・`call_procedure` の引数に、受け付ける形を足す。今の手順（書いたとおりの値だけのもの）は、そのまま正しい形で、意味も変わらない
* `tap_screen` の引数は、今は `screen-position.schema.json` を `$ref` している。参照を受け付けるために、`x`・`y` ごとに「`screen-position.schema.json` の `x`（`y`）か、参照」の形に書き直す。受け付ける書いたとおりの値は今と同じ（ツール `tap_screen` の `inputSchema` は、`screen-position.schema.json` のままで変えない）
* `run_procedure` の引数に `values` を足す（省いてよい）。省けば今と同じ
* エラーの `code` に `procedure_values_mismatch` を足す。`invalid_arguments` と `procedure_step_failed` は、意味のまま使う先を足す

qata-server のテストが突き合わせる手順の形（`parameters`・参照・`values`）とエラーの `code`（`procedure_values_mismatch`）を足すので、0006〜0008 と同じく、契約のブランチから作業者を切らせる扱いになる。

### `contracts/schemas/procedure.schema.json`

* `$defs` を足す
  * `parameterName`：`{"type": "string", "pattern": "^[a-z][a-z0-9_]{0,31}$"}`
  * `parameterReference`：`{"type": "object", "properties": {"parameter": {"$ref": "#/$defs/parameterName"}}, "required": ["parameter"], "additionalProperties": false}`
  * `values`：`{"type": "object", "propertyNames": {"$ref": "#/$defs/parameterName"}, "additionalProperties": {"oneOf": [{"type": "string", "maxLength": 500}, {"type": "integer"}, {"$ref": "#/$defs/parameterReference"}]}}`
* `properties` に `parameters` を足す（`required` には入れない）
  * `{"type": "array", "minItems": 1, "maxItems": 20, "items": {"type": "object", "properties": {"name": {"$ref": "#/$defs/parameterName"}, "type": {"enum": ["string", "integer"]}, "description": {"type": "string", "maxLength": 200}}, "required": ["name", "type"], "additionalProperties": false}}`
* 操作の形を、次のように広げる（ほかの欄・`required`・`additionalProperties` は今のまま）
  * `press_key` の `key`：`{"oneOf": [{"$ref": "key-name.schema.json"}, {"$ref": "#/$defs/parameterReference"}]}`
  * `tap_screen` の `arguments`：`{"type": "object", "properties": {"x": {"oneOf": [{"$ref": "screen-position.schema.json#/properties/x"}, {"$ref": "#/$defs/parameterReference"}]}, "y": {"oneOf": [{"$ref": "screen-position.schema.json#/properties/y"}, {"$ref": "#/$defs/parameterReference"}]}}, "required": ["x", "y"], "additionalProperties": false}`
  * `wait` の `milliseconds`：`{"oneOf": [{"type": "integer", "minimum": 1, "maximum": 60000}, {"$ref": "#/$defs/parameterReference"}]}`
  * `call_procedure` の `arguments` の `properties` に `"values": {"$ref": "#/$defs/values"}` を足す（`required` は `["name"]` のまま）
* 説明（`description`）の今の文「操作の名前と引数は、同じ名前の MCP のツールと同じ」を、「参照を書けるところを除いて、同じ名前の MCP のツールと同じ」の意味に直す
* 説明（`description`）に足す：手順は `parameters` で受け取る値を決められる。`press_key` の `key`・`tap_screen` の `x`・`y`・`wait` の `milliseconds`・`call_procedure` の `values` の値には、値の代わりに `{"parameter": <名前>}` を書け、再生のときに渡した値に置き換わる
* 形では書けないこと（パラメータの名前が二つない、参照する先があり種類が合う、`values` がパラメータと合う）は、スキーマには入れない（`mcp.md` に書く）

### `contracts/qata-server/mcp.md`

* 「手順のツール」の節の初めの段落の今の文「操作の名前と引数は、同じ名前のツールがあるものはそのツールと同じ」を、「参照を書けるところを除いて」の意味に直す（`create_procedure` の説明の「書ける操作の名前と引数（同じ名前のツールと同じ）」も同じ）
* 「手順のツール」の節に、上の「パラメータと参照の書き方」（パラメータ・参照・渡す値と、合っていることの決まり）と、「保存のときの確かめ」に足すもの（確かめる順を含む）を書く。呼ばれる手順のパラメータを直しても、呼んでいる手順があることでは断らないことも書く
* `get_procedure` の節に、`parameters` と参照を、保存したとおりに返すこと（`parameters` を省いた手順は出さない）を足す
* `run_procedure` の節
  * 引数：`name`（必須）と `values`（省いてよい）。`inputSchema` は `{"type": "object", "properties": {"name": {"type": "string"}, "values": {"type": "object", "propertyNames": <procedure.schema.json の parameterName と同じ形>, "additionalProperties": {"oneOf": [{"type": "string", "maxLength": 500}, {"type": "integer"}]}}}, "required": ["name"], "additionalProperties": false}`（「`get_procedure` と同じ」を書き直す。`name` は今のまま）
  * 説明（`description`）に、パラメータのある手順は `values` で値を渡すことを足す
  * 上の「再生の振る舞い」の確かめる順と、置き換えてから始める前の確かめを行うこと、始める前の確かめで止まったときの元の `code` に `procedure_values_mismatch` を足す
* 渡した値と置き換えた後の値を、エラーの説明に出さないことを書く
* エラーの code の表に足す・直す

  | `code` | どんなとき |
  | --- | --- |
  | `procedure_values_mismatch` | （新しく足す）`create_procedure`・`update_procedure` で、`call_procedure` の `values` が、呼ぶ手順のパラメータと合わない。`run_procedure` で、`values` が再生する手順のパラメータと合わない。説明に、合わないパラメータの名前と、足りない・余る・種類が違うのどれかを書く（保存のときは、何番目の操作かと呼ぶ手順の名前も）。渡した値は書かない |
  | `invalid_arguments` | （今の行に足す）手順のツールで、パラメータの形の誤り（同じ名前が二つあるなど）と、参照の誤り（その手順のパラメータにない名前を参照する、種類が合わない）も、ここに入る。説明に、何番目のパラメータか・何番目の操作かを書く |

## 受け入れ条件

### 対話できるデスクトップの画面がなくても確かめられるもの

qata-server を起動し、Claude Code（か MCP のクライアント）からツールを呼んで確かめる。どれも、qata-agent を止めた状態で確かめられる（テスト対象の画面に働きかけない）。再生中に別に呼ぶところは、0007 と同じく MCP のクライアントを二つ使う。

1. ツールの一覧（`tools/list`）で、`create_procedure`・`update_procedure` の `inputSchema` に `parameters` と、参照の形（`press_key` の `key`・`tap_screen` の `x`・`y`・`wait` の `milliseconds`・`call_procedure` の `values`）が入っている。`run_procedure` の `inputSchema` に `values` がある。`take_screenshot`・`press_key`・`tap_screen`・`list_procedures`・`get_procedure`・`rename_procedure`・`delete_procedure` の `inputSchema` は変わらない
2. 手順 W（パラメータ `ms`（`integer`）、操作は `wait` の `milliseconds` に `ms` の参照）を `create_procedure` で保存すると「手順 W を保存した（操作 1 個）」が返り、`get_procedure` W で、保存したとおりの `parameters` と参照が返る。`list_procedures` の W は今の形（`name`・`description`・`operation_count`）のまま。qata-server を起動し直しても、`get_procedure` W で同じ中身が返る
3. `run_procedure` W を `values` `{"ms": 1000}` で呼ぶと、1 秒より後に「手順 W を再生した（操作 1 個）」が返る。`{"ms": 3000}` で呼ぶと、3 秒より後に返る
4. `run_procedure` W を、次の `values` で呼ぶと、どれも `isError` で一行目が `procedure_values_mismatch` の結果がすぐ返る。説明に入る、合わないパラメータの名前は行ごとに次のとおり
   * `values` を省く（足りない）：説明に `ms` が入る
   * `{"ms": "1000"}`（種類が違う）：説明に `ms` が入る
   * `{"ms": 1000, "other": 1}`（余る）：説明に `other` が入る
5. `run_procedure` W を `{"ms": 0}` で呼ぶと、`procedure_step_failed` で、二行目が「手順 W の 1 番目の操作（wait）で止まった：invalid_arguments」
6. 手順 K（パラメータ `key`（`string`）、操作は `press_key` の `key` に `key` の参照）を保存し、`run_procedure` K を `{"key": "KeyA"}` で呼ぶと、二行目が「手順 K の 1 番目の操作（press_key）で止まった：agent_unreachable」（置き換えた値が確かめを通り、qata-agent を呼びに行った）。`{"key": "NoSuchKey"}` で呼ぶと、二行目の元の `code` が `invalid_arguments` で、結果の文字のどこにも `NoSuchKey` が入らない。同じく、手順 T（パラメータ `x`・`y`（どちらも `integer`）、操作は `tap_screen` の `x`・`y` にそれぞれの参照）を保存し、`run_procedure` T を `{"x": 10, "y": 20}` で呼ぶと、二行目が「手順 T の 1 番目の操作（tap_screen）で止まった：agent_unreachable」。`{"x": -1, "y": 20}` で呼ぶと、元の `code` が `invalid_arguments`
7. `create_procedure` を、次の手順で呼ぶと、どれも `isError` で一行目が `invalid_arguments` の結果が返り、保存されない
   * `parameters` にないパラメータを参照する（説明に、何番目の操作かと、参照した名前が入る）
   * `string` のパラメータを `wait` の `milliseconds` で参照する
   * 同じ名前のパラメータを二つ書く
   * パラメータの名前が `Key`・`1a`・33 文字・空
   * パラメータの種類が `string`・`integer` のどちらでもない、`parameters` が空の並び・21 個
   * `call_procedure` の `name` に参照を書く、`take_screenshot` の引数に参照を書く、参照に `parameter` のほかの欄がある
8. `parameters` を省いて保存した手順 N（`wait` 1000 だけ）は、`get_procedure` N の結果に `parameters` が出ない。`run_procedure` N を `values` なしで呼ぶと、今のとおり再生される。`values` `{}` でも同じ。`{"a": 1}` で呼ぶと `procedure_values_mismatch`
9. 呼び出しと値
   * 手順 C1（パラメータなし、操作は `call_procedure` W、`values` `{"ms": 1000}`）を保存して `run_procedure` C1 を呼ぶと、1 秒より後に「手順 C1 を再生した（操作 1 個）」が返る
   * 手順 C2（パラメータ `t`（`integer`）、操作は `call_procedure` W、`values` `{"ms": {"parameter": "t"}}`）を保存して `run_procedure` C2 を `{"t": 2000}` で呼ぶと、2 秒より後に「手順 C2 を再生した（操作 1 個）」が返る
   * 手順 C3（`call_procedure` W を、`values` `{"ms": 1000}` で一回、`{"ms": 2000}` で一回）を再生すると、3 秒より後に返る（呼び出しごとに渡した値で置き換わる）
10. `create_procedure` で、W を呼ぶ `call_procedure` の `values` を次にすると、どれも `procedure_values_mismatch` が返り、保存されない。説明に、何番目の操作か・`W` と、合わないパラメータの名前（行ごとに次のとおり）が入る
    * `values` を省く（足りない）：`ms`
    * `{"ms": "a"}`（種類が違う）：`ms`
    * 呼ぶ側の `string` のパラメータの参照を `ms` に渡す（種類が違う）：`ms`
    * `{"ms": 1000, "x": 1}`（余る）：`x`
11. 呼ばれる手順を直したとき：W を `update_procedure` で、パラメータを `delay`（`integer`）に変え、`wait` の参照も `delay` に直すと、断られずに直る。続けて `run_procedure` C1 を呼ぶと、`procedure_step_failed` で、二行目が「手順 C1 の 1 番目の操作（call_procedure）で止まった：procedure_values_mismatch」。C1 を `values` `{"delay": 1000}` に直すと、また再生できる
12. 手順 L（`wait` 20000）を再生している間に、もう一つのクライアントから `run_procedure` W を値の合わない `values` で呼ぶと、`procedure_running` が返る（再生中かどうかを、値の確かめより先に見る）
13. qata-server のテストで、次を確かめている（作業者の PR の説明に、どのテストかを書く）
    * `press_key` の `key`・`tap_screen` の `x`・`y`・`wait` の `milliseconds` の参照が、渡した値に置き換わって qata-agent に渡る（qata-agent をモックにして、渡った値を見る）
    * 呼ぶ側のパラメータを、二段・三段の呼び出しで渡していくと、一番内側の操作に、一番外で渡した値が届く
    * 置き換えた後の値が操作の決まりに合わないとき、qata-agent を一度も呼ばずに、道筋の形で `procedure_step_failed`（元の code は `invalid_arguments`）が返る。説明とログに、渡した値が出ない
    * `run_procedure` の確かめる順（形 → 再生中 → 手順があるか → 値が合うか → 始める前の確かめ）と、`procedure_values_mismatch` で断ったときに再生中を作らないこと
    * 保存のときの確かめ（パラメータの形・参照・`call_procedure` の `values`）と、確かめる順
14. どんなときにどのエラーを返すかの一覧が、作業者の PR の説明にある（`procedure_values_mismatch` と、`invalid_arguments`・`procedure_step_failed` の使う先を足したもの）

### 対話できるデスクトップの画面で確かめるもの（人がいない間は実行せず、人が戻ってから実行する）

ロックしていないデスクトップ（実機でも VM でもよい）で、qata-agent と qata-server を同じ端末で起動し、人が確かめる。リードは、人がいない間はこの確かめを実行せず、手順を `local/pending-checks.md` に残す。

15. メモ帳を開き、`take_screenshot` で本文の位置を読む。上の「パラメータと参照の書き方」の例の手順を保存し、`run_procedure` を `values` `{"key": "KeyA", "x": <本文の x>, "y": <本文の y>}` で呼ぶと、再生した結果と画像が一つ返り、画像の本文に `a` が入っている（IME を切った状態で）
16. メモ帳を保存せずに閉じて開き直し、15 の手順を `{"key": "KeyB", ...}`（位置は同じ）で呼ぶと、画像の本文に `b` が入っている
17. 15 の手順を `call_procedure` で、`values` `{"key": "KeyA", "x": <本文の x>, "y": <本文の y>}` を渡して呼ぶ手順を保存し、メモ帳を開き直してから再生すると、画像の本文に `a` が入っている
