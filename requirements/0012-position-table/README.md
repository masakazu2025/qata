# 0012 位置の表を、構成ごとに版をつけて読み込み、持ち、引く

## どのアイディアのどのステップか

[アイディア 0001](../../ideas/0001-legacy-app-testing/) の [ステップ 11](../../ideas/0001-legacy-app-testing/steps.md)：変換ルールのうち位置の表を、構成ごとに版をつけて qata-server に読み込み、持つ。引くとボタンの位置やキーが返る。

* 新しい軸：状態：位置の表
* 前提にするもの：要件 [0006](../0006-procedures/)（qata-server の保存先と、手順のツールの形）・[0007](../0007-wait-and-busy/)（再生中の断り）。キーの名前（[0004](../0004-key-press/)）と画面の位置（[0005](../0005-tap/)）の形を、位置の表の中で使う。どれも main に入っていて、作業者の PR もマージ済み

0004〜0011 の「決まったこと」は書き直さない。qata-server に、位置の表を読み込んで版ごとに持ち、一覧し、引くツールを足す。引いた結果を操作に変えて実行するのは、ステップ 12 で足す。

## 目的

アイディアの「意味のある指示を、具体の操作に変える」の節のうち、位置の表を qata-server が持つところにあたる。テストするアプリでは、画面の状態によって同じ名前のボタンの位置が変わり、機種や設定（構成）によってキーの割り当ても変わる。そこで、利用者が自分の変換モジュールで作った位置の表を、構成ごとに版をつけて qata-server に読み込み、画面の状態と UI 要素の名前で引けるようにする。

この段では、読み込んで持ち、引いて返すところまでにする。引くところを独り立ちで確かめられるようにしておくと、ステップ 12（引いて操作に変える）を、表の持ち方と切り離して作れる。

## 言葉

| 言葉 | 意味 |
| --- | --- |
| 位置の表 | 変換ルールのうち、「画面の状態 × 構成」から、UI 要素ごとの画面の位置やキーの名前を引ける JSON のファイル。形は qata が決め（下の「位置の表の形」）、中身は利用者が変換モジュールで作る。英語の名前は `position_table` |
| 構成 | テストするアプリの、機種・キーの割り当て・設定の組み合わせ。qata は中身を読まず、利用者が付けた名前だけで区別する。一つの位置の表は、一つの構成のもの。英語の名前は `configuration` |
| 画面の状態 | テストするアプリの、画面の状態（どの画面が出ていて、どのボタンが使えるか）。qata は中身を読まず、利用者が付けた名前だけで区別する。qata-agent の「画面の状態」（ロック中・ログオフ中など）とは別のもの。英語の名前は `screen_state` |
| UI 要素 | 用語集（domain）のとおり、画面の上の、操作したり読んだりするもの（ボタンなど）。位置の表では、画面の状態ごとに名前で指す。英語の名前は `element` |
| 版 | 同じ構成の位置の表を読み込むたびに、qata-server が付ける番号。構成ごとに 1 から数える。英語の名前は `version` |
| 読み込む | 利用者が置いた位置の表のファイルを、qata-server が読んで確かめ、新しい版として保存すること |
| 引く | 構成・画面の状態・UI 要素の名前（と、省けば一番新しい版）を指して、位置の表から、その UI 要素の画面の位置とキーの名前を得ること |

* 「位置の表」「構成」「画面の状態」はアイディアの言葉で、用語集にはまだない（用語集は更新を止めているので、ここに書く）。用語集の「変換ルール」の行は、UI 要素の名前だけで変える書き方のままで、画面の状態と構成を入れていない（アイディアの「今の qata との関係」のとおり、用語集は後で合わせる）
* 位置の表は、用語集（domain）の「オブジェクトリポジトリ」（アプリごとの UI 要素の名前の一覧）の UI 要素ごとに、画面の状態と構成で画面の位置とキーの名前を持つもの。UI 自動化ツールでいうオブジェクトリポジトリ（オブジェクトマップ）に近いが、qata の用語集ではオブジェクトリポジトリに探し方を持たせないので、アイディアの言葉の「位置の表」のまま使う。用語集の更新を再開したときに、言葉を選び直す
* アイディアとステップの「ボタン」は、この要件では UI 要素と書く。位置の表に書けるのはボタンに限らないため（キーで操作するものも入る）

## やりたいこと

* MCP のツールを三つ足す
  * `import_position_table`：qata-server と同じ端末にある位置の表のファイルを、場所を指して読み込み、その構成の新しい版として保存する
  * `list_position_tables`：読み込んだ位置の表を、構成ごとに、版の一覧として返す
  * `look_up_position_table`：構成・画面の状態・UI 要素の名前（と版）を指して引き、画面の位置とキーの名前を返す
* 読み込んだ位置の表は、qata-server を起動し直しても残る（手順と同じ保存先に持つ）
* どのツールも、テストする端末を操作しないので、手順の再生中でも断らない

## 対象外

* 引いた結果を操作に変えて実行すること・手順の中に意味のある指示を書くこと。ステップ 12
* 手順の側に、操作の後の画面の状態を書くこと。ステップ 13
* 画面の状態を見分ける手がかり（読み込む・持つ・使う）。ステップ 14・15。位置の表の形には、手がかりの入る場所を空けない（steps.md の「決まったこと」）
* 位置の表にない UI 要素を、文字を読んで・見た目で探すこと。ステップ 18・19
* 画面の位置とキーの両方がある UI 要素で、どちらを使って操作するかを決めること。ステップ 12（ここでは、書いてあるとおり両方を返す）
* 版を消す・読み込んだ版の中身を丸ごと読み出す・版に名前を付ける。[要件の候補](../candidates.md) に足した
* qata-web で位置の表を見ること（下の「qata-web の画面を足すか」）。[要件の候補](../candidates.md) に足した
* 位置の表の中身を、ファイルの場所でなく、ツールの引数に直接入れて渡すこと
* qata-web 向けの REST のインターフェース
* 変換モジュール（テストするアプリの定義ファイルから位置の表を作るもの）。アイディアのとおり、利用者が作り、qata には含めない
* キーを組み合わせて押す（Ctrl+C など）・続けて押す・画面の位置とキーのほかの操作（文字の入力など）を、位置の表に書くこと

## 位置の表の形（仮）

利用者の変換モジュールが書き出すファイルの形。正は契約の `contracts/schemas/position-table.schema.json`（下の「契約」で足す）。

```json
{
  "configuration": "sample-config-a",
  "description": "見本の構成 A（標準のキーの割り当て）",
  "screen_states": [
    {
      "name": "menu",
      "elements": [
        { "name": "ok", "position": { "x": 100, "y": 200 }, "key": "Enter" },
        { "name": "cancel", "key": "Escape" }
      ]
    },
    {
      "name": "input",
      "elements": [
        { "name": "ok", "position": { "x": 300, "y": 400 } }
      ]
    }
  ]
}
```

* ファイル：UTF-8 の JSON。先頭の BOM はあってもよい。大きさは 10 MiB まで
* 一番外の欄は `configuration`（必須）・`description`（省いてよい、0〜500 文字）・`screen_states`（必須）だけ。ほかの欄は置かない（画面の状態を見分ける手がかりの欄も置かない）
* `screen_states`：1 個以上の並び。一つは `{"name", "elements"}`（どちらも必須、ほかの欄は置かない）。一つのファイルの中で、同じ名前の画面の状態を二つ書かない
* `elements`：1 個以上の並び。一つは `{"name", "position", "key"}`。`name` は必須、`position` と `key` は、少なくともどちらか一つを書く。ほかの欄は置かない。一つの画面の状態の中で、同じ名前の UI 要素を二つ書かない。別の画面の状態には、同じ名前の UI 要素を書いてよい（位置が違ってよい）
  * `position`：画面の位置。形は `contracts/schemas/screen-position.schema.json` と同じ（`x`・`y` は 0 以上の整数）
  * `key`：キーの名前。受け付ける名前は `contracts/schemas/key-name.schema.json` と同じ（ツール `press_key` と同じ一覧）
* 名前（構成・画面の状態・UI 要素）の決まりは、どれも手順の名前（`procedure.schema.json` の `name`）と同じ：1〜64 文字、制御文字と `/` を含まない、先頭と末尾が空白でない。比べるときは、書いたとおりの文字で比べる（大文字と小文字を区別し、正規化しない）
* 画面の状態と UI 要素の並びの順には、意味を持たせない
* 画面の位置が画面の中にあるかは、読み込むときには見ない（画面の大きさは、そのときの端末で変わるため）

選んだ理由：

* 名前の並びに、名前の欄を持たせる形（`[{"name": ...}]`）にしたのは、JSON の object のキーにすると、同じ名前が二つあっても読む側が黙って後ろを採り、誤りに気づけないため
* 名前の決まりを手順の名前とそろえたのは、テストするアプリの定義ファイルにある名前（日本語も）をそのまま使え、後で REST のパスに入れても `/` で切れないため

## 版と構成（仮）

* 一つの位置の表のファイルは、一つの構成のもの。構成の名前は、ファイルの `configuration` で決まる（ツールの引数では渡さない）
* 読み込めたら、qata-server が、その構成の新しい版の番号を付けて保存する。番号は、その構成で一番大きい番号の次（初めては 1）。構成が違えば、番号は別に数える
* 中身が前の版と同じでも、読み込むたびに新しい版にする
* 読み込めなかったときは、何も保存せず、版の番号も使わない（次に読み込めたものが、続きの番号になる）
* 前の版は消さずに残す。引くときに版を省けば、その構成で一番大きい番号の版を引く
* 同じ構成を同時に読み込んでも、版の番号は重ならず、抜けない
* 読み込んだ中身は、手順と同じ保存先（`--db-file`）に持ち、qata-server を起動し直しても残る。読み込んだ後に元のファイルを直したり消したりしても、保存した版は変わらない

## ツール（仮）

どのツールも、0006 の手順のツールと同じく、失敗したときは `isError` を `true` にし、一行目にエラーの `code`、二行目から説明にする。テストする端末を操作しないので、手順の再生中でも `procedure_running` で断らない。

### `import_position_table`

* 引数：`path`（必須）。位置の表のファイルの場所。qata-server が動く端末の、絶対の場所
  * 絶対の場所とみなすのは、ドライブ文字と `:\` か `:/` で始まる場所だけ（`C:\...`・`C:/...`。区切りの `\` と `/` はまぜてよい）（仮）
  * `\\` か `//` で始まるネットワークの場所、`\` か `/` で始まるドライブのない場所、`C:a.json` のようなドライブ文字の後に区切りのない場所は、絶対の場所とみなさず `invalid_arguments` で断る（仮）。ネットワークの場所は、読むのに長く待つことがあり、同じ端末のファイルを読むというツールの範囲を越えるため
* 確かめる順：引数の形（`invalid_arguments`。`path` がない・空・絶対の場所でない、ほかの引数がある）→ ファイルを読めるか（`position_table_file_unreadable`。ない・フォルダ・読む権限がない・10 MiB を超える・UTF-8 として読めない）→ 位置の表の形に合うか（`invalid_position_table`。JSON として読めない・上の「位置の表の形」に合わない・同じ名前が二つある）→ 保存。最初に当たったものだけを返す
* 読み込めたとき：文字「位置の表 <構成> の版 <番号> を読み込んだ（画面の状態 <個数> 個、UI 要素 <個数> 個）」。UI 要素の個数は、すべての画面の状態の `elements` の数を足したもの
* `invalid_position_table` の説明には、どこが合わないか（何番目の画面の状態の、何番目の UI 要素か、どの欄か。JSON として読めないときは何行目か）と、どの決まりに外れたかを書く。同じ名前が二つあるときは、二つ目が何番目かを書く。番号は 1 から数える
* ファイルの場所とファイルの中身（名前・位置・キーの値）は、エラーの説明とログに出さない（場所に利用者の名前が入りうるため。0006 の保存先の場所を出さないのと同じ考え）

### `list_position_tables`

* 引数：なし
* 返すもの：文字一つ。中身は JSON の `{"position_tables": [{"configuration": <構成>, "versions": [{"version": <番号>, "description": <説明。ないときは空の文字>, "screen_state_count": <個数>, "element_count": <個数>}, ...]}, ...]}`
* 並び：構成は名前の Unicode のコードポイントの順、版は番号の小さい順。一つもないときは `{"position_tables": []}`

### `look_up_position_table`

* 引数：`configuration`・`screen_state`・`element`（どれも必須。名前の決まりは上と同じ）と、`version`（省いてよい。1 以上の整数）
* 確かめる順：引数の形（`invalid_arguments`）→ 構成と版があるか（`position_table_not_found`。その構成を読み込んでいない、`version` の版がない）→ その版に画面の状態があるか（`screen_state_not_found`）→ その画面の状態に UI 要素があるか（`element_not_found`）。最初に当たったものだけを返す
* 引けたとき：文字一つ。中身は JSON の `{"configuration": <構成>, "version": <引いた版の番号>, "screen_state": <画面の状態>, "element": <UI 要素>, "position": {"x": <x>, "y": <y>}, "key": <キーの名前>}`。`position` と `key` は、位置の表に書いたものだけを出す（書いていないほうは欄ごと出さない）。`version` を省いたときも、引いた版の番号を出す
* 引けないときの説明には、構成・版の番号（省いたときは、一番新しい版の番号）・画面の状態・UI 要素の名前のうち、当たったところまでを書く

## エラーの code（足すもの）

| `code` | どんなとき |
| --- | --- |
| `position_table_file_unreadable` | `import_position_table` で、ファイルがない・フォルダ・読む権限がない・10 MiB を超える・UTF-8 として読めない。説明に理由を書き、場所は書かない |
| `invalid_position_table` | `import_position_table` で、ファイルが JSON として読めない、位置の表の形に合わない、同じ名前の画面の状態や UI 要素が二つある。説明に、どこがどの決まりに外れたかを書く |
| `position_table_not_found` | `look_up_position_table` で、その構成の位置の表を読み込んでいない、または `version` の版がない |
| `screen_state_not_found` | `look_up_position_table` で、引く版に、その画面の状態がない |
| `element_not_found` | `look_up_position_table` で、その画面の状態に、その UI 要素がない（別の画面の状態にあっても） |

`invalid_arguments` は、意味のまま、三つのツールの引数の誤りにも使う。

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-server | 位置の表を読み込んで確かめ、構成ごとに版をつけて保存する。一覧し、引く。三つの MCP のツールを足す | [qata-server.md](qata-server.md) |

qata-agent と qata-web は変えない。

## qata-web の画面を足すか

steps.md の「並べた理由」で、位置の表を qata-web で見る段は今は足さず、要るかはこの要件で見るとしていた。この要件では足さないことにした（仮）。

* 位置の表を作るのは利用者の変換モジュールで、読み込むのは、それを流す人が Claude Code（MCP のツール）から行う。読み込んだものは `list_position_tables` で確かめられ、元のファイルは利用者の端末にある
* 画面から位置の表を見たくなるのは、意味のある指示を手順に書くとき（ステップ 12・13）に、使える画面の状態と UI 要素の名前を知りたい場面と見込む。そのときに、qata-web の手順の画面と一緒に見るのがよいかを決められるよう、[要件の候補](../candidates.md) に足した

## 契約

担当に振る前に、次を入れる（入れる時期は、リードの決まりの「一回りの流れ」の 3）。どれも足すだけで、今ある項目の名前・形・意味は変えない。

qata-server のテストが突き合わせる形（位置の表のスキーマ・ツールの引数・エラーの `code`）を足すので、0006〜0009 と同じく、契約のブランチから作業者を切らせる扱いになる。

### `contracts/schemas/position-table.schema.json`（新しく足す）

* 上の「位置の表の形」を JSON Schema（2020-12）で書く
  * 名前の形は `procedure.schema.json` の `name` と同じ形（`minLength` 1・`maxLength` 64・同じ `pattern`）。`$defs` に `name` として置き、構成・画面の状態・UI 要素の名前で指す
  * `position` は `screen-position.schema.json` を `$ref`、`key` は `key-name.schema.json` を `$ref`
  * UI 要素は `anyOf` で、`position` か `key` の少なくともどちらかを `required` にする
  * どの object も `additionalProperties: false`
* 説明（`description`）に書く：位置の表は、一つの構成の、画面の状態ごとの UI 要素の画面の位置とキーの名前。利用者の変換モジュールが作る。ファイルは UTF-8（BOM はあってもよい）で 10 MiB まで。一つのファイルの中で同じ名前の画面の状態を二つ、一つの画面の状態の中で同じ名前の UI 要素を二つ書かない（形では書けないので、ここに文で書く）。名前は書いたとおりの文字で比べる。画面の状態を見分ける手がかりは、このファイルには入れない。アプリ共通
* `$id` は今のスキーマと同じ並び（`.../contracts/schemas/position-table.schema.json`）

### `contracts/qata-server/mcp.md`

* 「手順のツール」の節の後に、「位置の表のツール」の節を足し、上の「版と構成」と「ツール」（三つのツールの説明・引数・確かめる順・返すもの）を書く。各ツールの説明（クライアントに見せる `description`）は、次の意味のことを書く
  * `import_position_table`：「qata-server と同じ端末にある位置の表のファイル（JSON）を、場所を指して読み込み、構成の新しい版として保存する」と、形は `position-table.schema.json` であること
  * `list_position_tables`：「読み込んだ位置の表を、構成ごとに版の一覧で返す」
  * `look_up_position_table`：「構成・画面の状態・UI 要素の名前で位置の表を引き、画面の位置とキーの名前を返す。版を省けば一番新しい版を引く」
* `inputSchema`
  * `import_position_table`：`{"type": "object", "properties": {"path": {"type": "string", "minLength": 1}}, "required": ["path"], "additionalProperties": false}`。絶対の場所かは、形では書けないので文で書く
  * `list_position_tables`：`take_screenshot` と同じ（引数なし）
  * `look_up_position_table`：`{"type": "object", "properties": {"configuration": <名前の形>, "screen_state": <名前の形>, "element": <名前の形>, "version": {"type": "integer", "minimum": 1}}, "required": ["configuration", "screen_state", "element"], "additionalProperties": false}`。名前の形は `position-table.schema.json` の `$defs.name` と同じ（qata-server は `$ref` を開いて出す）
* 「つなぎ方」の節の再生中の決まりに、位置の表のツールは再生中でも断らないことを足す（「手順のツール」の節の、断らないツールの並びに足す形でもよい）
* エラーの code の表に、上の「エラーの code（足すもの）」の五行を足す。`invalid_arguments` の行に、位置の表のツールの引数の誤りも入ることを足す

## 受け入れ条件

### 対話できるデスクトップの画面がなくても確かめられるもの

qata-server を、空の保存先（`--db-file` で、まだないファイルの場所）で起動し、Claude Code（か MCP のクライアント）からツールを呼んで確かめる。どれも qata-agent を止めた状態で確かめられる（テストする端末の画面に働きかけない）。位置の表のファイルは、確かめる人が、上の「位置の表の形」の例をもとに、どこか一つのフォルダ（以下「置き場」。リポジトリの外か `local/` の下）に置く。番号の順に行い、前の番号で読み込んだ版は残っているものとする。

1. ツールの一覧（`tools/list`）に、`import_position_table`・`list_position_tables`・`look_up_position_table` があり、`inputSchema` が上の「契約」のとおり。今あるツールの `inputSchema` は変わらない
2. 何も読み込む前は、`list_position_tables` が `{"position_tables": []}` を返し、`look_up_position_table`（`configuration` `sample-config-a`・`screen_state` `menu`・`element` `ok`）が `isError` で一行目が `position_table_not_found` の結果を返す
3. 置き場に、上の「位置の表の形」の例のとおりのファイル A を置き、`import_position_table` で A の絶対の場所を渡すと「位置の表 sample-config-a の版 1 を読み込んだ（画面の状態 2 個、UI 要素 3 個）」が返る
4. `look_up_position_table`（`version` は省く）で、次が返る（どれも `configuration` は `sample-config-a`・`version` は 1）
   * `menu`・`ok`：`position` `{"x": 100, "y": 200}` と `key` `Enter`
   * `input`・`ok`：`position` `{"x": 300, "y": 400}` だけ（`key` の欄がない）
   * `menu`・`cancel`：`key` `Escape` だけ（`position` の欄がない）
5. A の `menu` の `ok` の `position` を `{"x": 110, "y": 210}` に直したファイル A2 を読み込むと「位置の表 sample-config-a の版 2 を読み込んだ（画面の状態 2 個、UI 要素 3 個）」が返る。`look_up_position_table`（`menu`・`ok`、`version` を省く）は `version` 2・`{"x": 110, "y": 210}`、`version` 1 を指すと `version` 1・`{"x": 100, "y": 200}` が返る
6. `configuration` を `sample-config-b` にし、`description` を書かず、画面の状態 `menu` に UI 要素 `ok`（`key` `F1` だけ）を一つ書いたファイル B を読み込むと「位置の表 sample-config-b の版 1 を読み込んだ（画面の状態 1 個、UI 要素 1 個）」が返る（版の番号は構成ごと）。`look_up_position_table`（`sample-config-b`・`menu`・`ok`）は `key` `F1` だけを返す
7. `list_position_tables` が、`sample-config-a`（版 1・2。どちらも `description` は例の文、`screen_state_count` 2・`element_count` 3）、`sample-config-b`（版 1。`description` は空の文字、`screen_state_count` 1・`element_count` 1）の順で返す
8. 置き場のファイル A2 の `menu` の `ok` の `position` を `{"x": 999, "y": 999}` に書き換え、qata-server を起動し直しても、`list_position_tables` が 7 と同じものを返し、`look_up_position_table`（`sample-config-a`・`menu`・`ok`）が `version` 2・`{"x": 110, "y": 210}` を返す
9. `look_up_position_table` を次で呼ぶと、どれも `isError` で、一行目が行ごとに次の `code` の結果が返る
   行には、基本の引数（`configuration` `sample-config-a`・`screen_state` `menu`・`element` `ok`。`version` は省く）から変えるものだけを書く。行に書いていない引数は、基本の値のまま渡す
   * `configuration` を `no-such-config`：`position_table_not_found`
   * `version` を 3：`position_table_not_found`
   * `screen_state` を `no-such-screen`：`screen_state_not_found`
   * `element` を `no-such-element`：`element_not_found`
   * `screen_state` を `input`・`element` を `cancel`（`menu` にだけある UI 要素）：`element_not_found`
   * `version` を 0：`invalid_arguments`
   * `element` を渡さない：`invalid_arguments`
   * `element` を空の文字：`invalid_arguments`
10. `import_position_table` を次で呼ぶと、どれも `isError` で、一行目が行ごとに次の `code` の結果が返る。どの結果の文字にも、渡した場所が入らない
    * `path` が空の文字・`local\a.json` のような絶対でない場所・`\a.json`（ドライブのない場所）・`\\server\share\a.json`（ネットワークの場所）：`invalid_arguments`
    * 置き場の、ないファイルの場所・置き場のフォルダそのもの・10 MiB を超えるファイル・Shift_JIS で書いた（UTF-8 として読めない）ファイル：`position_table_file_unreadable`
    * JSON として読めないファイル：`invalid_position_table`（説明に何行目か）
    * A を次のように変えたファイル：どれも `invalid_position_table`（説明に、何番目の画面の状態の、何番目の UI 要素か、どの欄か）
      * `menu` の `cancel` の `key` を消す（`position` も `key` もない）
      * `menu` の `ok` の `position` の `x` を -1 にする
      * `menu` の `cancel` の `key` を `NoSuchKey` にする
      * `input` の名前を `menu` にする（同じ名前の画面の状態が二つ。説明に 2 番目の画面の状態）
      * `menu` の `cancel` の名前を `ok` にする（同じ名前の UI 要素が二つ。説明に 2 番目の UI 要素）
      * 一番外に欄 `hints` を足す
      * `screen_states` を空の並びにする
11. 10 の後、`list_position_tables` は 7 と同じものを返す（読み込めなかったものは保存されない）。続けて A を読み込むと、`sample-config-a` の版 3 になる
12. 次のどちらも、読み込める
    * 先頭に BOM の付いた UTF-8 で書いた A：版 4 になる
    * A の場所を、区切りを `/` にして（`C:/.../a.json` の形で）渡す：版 5 になる
13. 手順 L（`wait` 20000 だけ）を保存して再生している間に、もう一つのクライアントから `import_position_table`（A）・`list_position_tables`・`look_up_position_table` を呼ぶと、どれも `procedure_running` で断られず、すぐに結果が返る（0007 と同じく、MCP のクライアントを二つ使う）
14. qata-server のテストで、次を確かめている（作業者の PR の説明に、どのテストかを書く）
    * 同じ構成を同時に何度か読み込んでも、版の番号が重ならず、抜けない
    * 読み込んでいる途中で失敗した（保存のところで失敗した）ときに、書きかけが残らず、版の番号も使わない
    * 読み込んでいる間に引いても、前の版か新しい版のどちらか一方だけが見える（書きかけの版は見えない）
    * 上の「位置の表の形」の決まり（名前の形・欄・`position` と `key`・同じ名前）と、確かめる順
    * エラーの説明とログに、ファイルの場所と中身が出ない
15. どんなときにどのエラーを返すかの一覧が、作業者の PR の説明にある（足した五つの `code` と、`invalid_arguments` の使う先を足したもの）

### 対話できるデスクトップの画面で確かめるもの

なし。この要件のツールは、テストする端末を操作しない。
