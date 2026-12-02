# 0008 手順の中から、ほかの手順を呼ぶ

## どのアイディアのどのステップか

[アイディア 0001](../../ideas/0001-legacy-app-testing/) の [ステップ 7](../../ideas/0001-legacy-app-testing/steps.md)。

* ステップ 7：手順の中から、ほかの手順を呼べる（共通手順）
  * 新しい軸：操作の種類：手順の呼び出し
* 前提にするもの：要件 [0006](../0006-procedures/)（手順を保存して、名前で再生する）と [0007](../0007-wait-and-busy/)（再生中はほかを断り、手順の中で決めた時間だけ待つ）。どちらも main に入っている

0006・0007 の「決まったこと」（手順の形・操作の書き方・再生の振る舞い・再生中の決まり・取り消し）は書き直さず、その上に足す。手順に書ける操作に、ほかの手順を呼ぶ操作を一つ足す。

## 目的

ログオンする・最初の画面に戻すのような、どの手順でも初めに行う操作の並びを、今は手順ごとに同じ操作を書き写すしかない。写した先が多いと、画面が変わったときにすべてを直すことになる。よく使う操作の並びを一つの手順にしておき、ほかの手順の中からその手順を名前で呼べるようにする。

アイディアの「手順は、ほかの手順やテストケースから呼び出せる。よく使う前準備のように、使い回すための手順を『共通手順』と呼ぶ」のうち、手順から呼ぶところにあたる。テストケースから呼ぶのはステップ 20。アイディアの「手順を並べて、大きな手順にまとめられる」も、ほかの手順を順に呼ぶ手順を作ることで、この要件で受ける。

## 言葉

| 言葉 | 意味 |
| --- | --- |
| 呼び出し | 手順の中の操作 `call_procedure` で、ほかの保存した手順を再生すること |
| 呼ぶ側の手順 | `call_procedure` を中に書いた手順 |
| 呼ばれる手順 | `call_procedure` で名前を書かれた手順 |
| 共通手順 | ほかの手順から呼ばれる手順。特別な種類はなく、保存した手順はどれも呼ばれる手順になれる |
| 入れ子の深さ | 起点の手順（再生するときは再生する手順、保存するときは保存する手順や、それを呼んでいる手順）を 1 段目とし、そこから呼ぶ手順を 2 段目、さらにその中から呼ぶ手順を 3 段目…と数えた、一番深い段 |

## やりたいこと

* 手順の中に、ほかの保存した手順を名前で呼ぶ操作 `call_procedure` を書ける
* 再生で `call_procedure` に来たら、呼ばれる手順の操作を先頭から順に実行し、終わったら呼ぶ側の次の操作に進む。呼ばれる手順の中にも `call_procedure` を書ける（入れ子）
* 保存のときに、呼ぶ手順があること・呼び出しが循環しないこと・入れ子が深すぎないことを確かめる
* ほかの手順から呼ばれている手順は消せない
* 呼ばれる手順の中で止まったときは、どの手順の何番目の操作で止まったかを、呼び出しをたどった道筋で返す

## 対象外

* 呼ぶときに値を渡すこと。ステップ 8
* テストケースから手順を呼ぶこと。ステップ 20
* 呼ばれる手順の中で失敗しても続けること、失敗を呼ぶ側で受けて別の操作をすること（失敗したら、0006 のとおり再生全体を止める）
* 共通手順だけを別に分けて持つこと（共通手順の印・別の一覧・ツールから直接は再生できない手順など）。どの手順も同じに持つ
* 呼ばれる手順が今どの手順から呼ばれているかを一覧するツール。消すときに断る中で名前を返すだけにする
* 呼ばれる手順を消したら、呼ぶ側からも消す・呼ぶ側を一緒に消すこと
* 手順の版（直す前の中身を残すこと）。0006 から引き続き [要件の候補](../candidates.md)
* 再生の全体にかける時間の上限と、再生を止めるツールや手段。0006・0007 から引き続き [要件の候補](../candidates.md)
* qata-web から呼び出しを見る・書くこと。ステップ 9・10

## 呼び出しの操作

手順の操作に、`call_procedure` を一つ足す。手順の形（0006 の「手順の形」）は変えず、操作の名前と引数の表に一行足す。

```json
{
  "name": "メモ帳に a を入れて撮る",
  "operations": [
    { "operation": "call_procedure", "arguments": { "name": "メモ帳の本文をタップする" } },
    { "operation": "press_key", "arguments": { "key": "KeyA" } },
    { "operation": "take_screenshot", "arguments": {} }
  ]
}
```

| 操作の名前 | 引数 | 引数の決まり |
| --- | --- | --- |
| `call_procedure` | `{"name": <手順の名前>}` | 呼ぶ手順の名前。手順の名前の決まり（0006。1〜64 文字、前後の空白・制御文字・`/` を入れない）と同じ形。ほかの引数は受け付けない |

* `call_procedure` は、`wait` と同じく、同じ名前のツールがない、手順の中だけの操作。`call_procedure` というツールは置かない。ツール `run_procedure` と名前を分けたのは、手順の中から呼ぶときは再生中の断り（`procedure_running`）を通らず、結果も別の形で返すため
* 呼ぶ手順を、保存の中では手順の id で結ぶ（0006 で人が決めた。#79）。名前は、書くときと読むときに使うだけ
  * 呼ばれる手順の名前を `rename_procedure` で直しても、呼び出しは切れない。呼ぶ側を `get_procedure` で読むと、`call_procedure` の `name` は直した後の名前で返る
  * 呼ぶ側の手順を `update_procedure` で直すときは、そのときの名前で書く
* `call_procedure` も、手順の操作の個数（1〜100 個）に数える。保存したとき・直したとき・再生したときの文字「（操作 <個数> 個）」と、`list_procedures` の `operation_count` は、その手順に書いた操作の個数（呼ばれる手順の中の操作は数えない）

## 保存のときの確かめ

`create_procedure` と `update_procedure` は、0006 の確かめ（形と、操作の引数）の後に、次を確かめる。どれかに当たれば保存せず、今ある手順も変えない。

| 確かめること | 当たったときの `code` | 説明に入れるもの |
| --- | --- | --- |
| `call_procedure` の `name` の手順がある | `procedure_not_found` | 何番目の操作か、呼ぼうとした名前 |
| 呼び出しが循環しない（自分を呼ぶ、A が B を呼び B が A を呼ぶ、など。今ある手順をたどって見る） | `procedure_call_cycle` | 何番目の操作か、循環する手順の名前の並び |
| 呼び出しを展開しても大きすぎない：入れ子の深さが 5 段まで、かつ、呼び出しをすべて展開したときに実行する操作（`call_procedure` を除く）が 1000 個まで | `procedure_too_large` | 超えた手順の名前と、深さか個数のどちらを超えたか |

* `update_procedure` では、直した手順を呼んでいる手順（呼び出しをたどって届くものすべて）も、直した後の中身で大きすぎないかを見る。超えるなら、直す手順を保存しない
* `create_procedure` で自分の名前を呼ぶ（まだ保存されていない自分）は、`procedure_not_found` でなく `procedure_call_cycle`
* 確かめる順は、0006 の確かめ（形と操作の引数の `invalid_arguments`、続けて `create_procedure` の `procedure_already_exists`・`update_procedure` の `procedure_not_found`）→ 上の表の上から順。最初に当たったものだけを返す。たとえば、もうある名前 A で A を呼ぶ手順を `create_procedure` すると、`procedure_already_exists`
* 同じ確かめでいくつも当たるときは、操作の番号の小さいものを言う。`procedure_too_large` は手順全体の大きさで当たるので、操作の番号は言わない
* 確かめと保存の間に、ほかの `create_procedure`・`update_procedure`・`delete_procedure` が入って、循環・大きすぎる手順・ない手順への呼び出しができることはない（確かめと保存を、ほかの保存と重ねない）。たとえば、呼ぶ手順を確かめた後、保存するまでの間に、その手順が消されることはない

## 消すとき

* `delete_procedure` で、ほかの手順から呼ばれている手順を消そうとすると、消さずに `procedure_in_use` を返す。説明に、呼んでいる手順の名前（直接呼んでいるものだけ。名前の Unicode のコードポイントの順）を入れる
* 自分の中で自分を呼ぶ手順はない（保存のときに断る）ので、自分しか呼んでいない、ということはない

## 再生の振る舞い

0006・0007 の再生の振る舞いに足す。

* 再生を始めるときに、再生する手順と、そこから呼び出しをたどって届く手順を、すべて一度だけ読む。再生の途中で直されたり、名前を直されたりしても、その再生は始めに読んだ中身で最後まで流す（0006 の「一度だけ読む」を、呼ばれる手順にも広げる）
* 始める前の確かめ（0006）を、呼ばれる手順の中の操作にも広げる。すべての操作の引数を今の決まりで確かめ、呼ばれる手順があること・循環しないこと・大きすぎないことも確かめる。どれかに当たれば一つも実行せずに `procedure_step_failed` で返す。元の `code` は、保存のときの確かめで返る `code`（`invalid_arguments`・`procedure_not_found`・`procedure_call_cycle`・`procedure_too_large`）。保存のときに確かめているので、ふつうは当たらない（キーの名前の一覧が変わったときなど）
* 再生で `call_procedure` に来たら、呼ばれる手順の操作を先頭から順に実行する。終わったら、呼ぶ側の次の操作に進む。qata-agent は、呼ばれる手順の中の操作を実行するときに、今のとおり呼ぶ
* 呼ばれる手順の中で操作が失敗したら、そこで再生全体を止める。呼ぶ側の残りの操作も実行しない（0006 のとおり）
* 呼ばれる手順の中の `take_screenshot` で撮った画像も、最後まで実行できたときの結果に、撮った順に入れる（呼ばれる手順の中で撮ったかどうかの区別はしない）
* 最後まで実行できたときの文字は、0006 のまま「手順 <名前> を再生した（操作 <個数> 個）」。名前と個数は、`run_procedure` で指した手順のもの

### 止まったところの返し方

途中で止まったときの `procedure_step_failed` の二行目に、`run_procedure` で指した手順から、止まった操作までの呼び出しの道筋を書く。

```
procedure_step_failed
手順 <名前1> の <番号1> 番目の操作（call_procedure）→ 手順 <名前2> の <番号2> 番目の操作（<操作の名前>）で止まった：<元の code>
<元の説明（あれば）>
```

* 一段ごとに「手順 <名前> の <番号> 番目の操作（<操作の名前>）」を書き、` → ` でつなぐ。最後の一段が、止まった操作
* 呼び出しのない手順で止まったときは、一段だけになり、0006 の形と同じ
* 名前は、再生を始めたときに読んだ名前
* 例：手順 A の 2 番目が手順 B の呼び出しで、B の 3 番目の `press_key` が `input_failed` で止まった

  ```
  procedure_step_failed
  手順 A の 2 番目の操作（call_procedure）→ 手順 B の 3 番目の操作（press_key）で止まった：input_failed
  <qata-agent の detail>
  ```

* 始める前の確かめで止まったときも、同じく、当たった操作までの道筋を書く。呼ばれる手順がないときの最後の一段は、ない手順を呼んだ `call_procedure` の操作

## 再生中の決まりとの関係

0007 の「再生中の決まり」は変えない。

* 呼ばれる手順を再生している間も、再生中のまま（`run_procedure` が再生を始めてから終わるまでが再生中）。呼び出しは `run_procedure` でないので、再生中の断り（`procedure_running`）を通らない
* `procedure_running` の二行目の名前は、`run_procedure` で指した手順の名前（呼ばれている途中の手順の名前ではない）
* 呼ぶ側が切れた・取り消したときは、呼ばれる手順の中でも、0007 のとおり止める（`wait` の途中なら待つのをやめ、qata-agent を呼んでいる途中なら、その呼び出しが終わってから止める）。ログに、どの手順の何番目の操作の後で止めたかを、上の道筋の形で出す
* 再生中に、呼ばれる手順が直された・名前を直された・消されようとしたときも、0007 のとおり保存のツールは断らない。消すのは、呼ばれている手順なら `procedure_in_use` で断る（再生中かどうかと関係なく）

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-server | 手順の操作に `call_procedure` を足し、保存のときに呼ぶ手順・循環・大きさを確かめる。呼ばれている手順を消すのを断る。再生で呼ばれる手順を実行し、止まったところを道筋で返す | [qata-server.md](qata-server.md) |

qata-agent と qata-web は変えない。

## 契約

担当に振る前に、次を入れる（入れる時期は、リードの決まりの「一回りの流れ」の 3）。どれも足すだけで、今ある項目の名前・形・意味は変えない（`procedure_not_found` を返すツールに `create_procedure`・`update_procedure` を足すのは、「その名前の手順がない」の意味のまま使う先を足すもの。`procedure_step_failed` の二行目は、呼び出しのない手順では今の形のまま）。qata-server のテストが突き合わせるエラーの `code`（`procedure_call_cycle`・`procedure_too_large`・`procedure_in_use`）と、手順の形（`call_procedure`）を足すので、0006・0007 と同じく、契約のブランチから作業者を切らせる扱いになる。

### `contracts/schemas/procedure.schema.json`（操作の形を一つ足す）

* `operations` の `items` の `oneOf` に、`call_procedure` の形を一つ足す
  * `{"type": "object", "properties": {"operation": {"const": "call_procedure"}, "arguments": {"type": "object", "properties": {"name": {"$ref": "#/properties/name"}}, "required": ["name"], "additionalProperties": false}}, "required": ["operation", "arguments"], "additionalProperties": false}`
* 説明（`description`）に、「`call_procedure` は同じ名前のツールのない、手順の中だけの操作で、保存したほかの手順を名前で呼ぶ。保存の中では手順の id で結び、名前を直しても切れない」ことを足す
* 呼ぶ手順があること・循環しないこと・大きすぎないことは、形では書けないので、スキーマには入れない（`mcp.md` に書く）

### `contracts/qata-server/mcp.md`（手順の中の操作と、エラーの code を足す）

* 「手順のツール」の節の初めの段落の、中に書ける操作に `call_procedure` を足す（同じ名前のツールのない、手順の中だけの操作で、保存したほかの手順を名前で呼ぶ。再生中の断りを通らない）
* 「手順のツール」の節に、上の「保存のときの確かめ」を書く（確かめること・`code`・説明に入れるもの・入れ子の深さ 5 段・実行する操作 1000 個）
* `create_procedure`・`update_procedure`・`run_procedure` の文字「（操作 <個数> 個）」と、`list_procedures` の `operation_count` は、その手順に書いた操作の個数（`call_procedure` も一つと数え、呼ばれる手順の中の操作は数えない）であることを、それぞれの節に足す
* `get_procedure` の節に、`call_procedure` の `name` は、呼ばれる手順の今の名前で返ることを足す
* `delete_procedure` の節に、ほかの手順から呼ばれているときは `procedure_in_use` で消さないことを足す
* `run_procedure` の節に足す
  * 再生の振る舞いに、「始めに、呼び出しをたどって届く手順もすべて一度だけ読む。`call_procedure` に来たら、呼ばれる手順の操作を先頭から順に実行し、終わったら次の操作に進む。呼ばれる手順の中で撮った画像も、撮った順に結果に入れる」を足す
  * 途中で止まったときの二行目を、上の「止まったところの返し方」の形にする（一段だけなら今の形と同じ）
  * 始める前の確かめで止まったときの元の `code` に、`procedure_not_found`・`procedure_call_cycle`・`procedure_too_large` を足す
* エラーの code の表を直す・足す

  | `code` | どんなとき |
  | --- | --- |
  | `procedure_not_found` | （今の行に足す）`create_procedure`・`update_procedure` で、`call_procedure` の `name` の手順がない。説明に、何番目の操作かと、呼ぼうとした名前を書く |
  | `procedure_call_cycle` | `create_procedure`・`update_procedure` で、呼び出しが循環する（自分を呼ぶものも）。説明に、何番目の操作かと、循環する手順の名前の並びを書く |
  | `procedure_too_large` | `create_procedure`・`update_procedure` で、呼び出しを展開すると、入れ子の深さが 5 段を超える、または実行する操作（`call_procedure` を除く）が 1000 個を超える手順ができる。説明に、超えた手順の名前と、どちらを超えたかを書く |
  | `procedure_in_use` | `delete_procedure` で、その手順がほかの手順から呼ばれている。消さない。説明に、呼んでいる手順の名前を書く |

## 受け入れ条件

### 対話できるデスクトップの画面がなくても確かめられるもの

qata-server を起動し、Claude Code（か MCP のクライアント）からツールを呼んで確かめる。どれも、qata-agent を止めた状態で確かめられる（テスト対象の画面に働きかけない）。再生中に別に呼ぶところは、0007 と同じく MCP のクライアントを二つ使う。

1. ツールの一覧（`tools/list`）の `create_procedure`・`update_procedure` の `inputSchema` に、`call_procedure` の形（`name` が手順の名前の形）が入っている。ほかのツールの `inputSchema` は変わらない
2. 手順 B（`wait` 1000 だけ）を保存し、手順 A（`call_procedure` B → `wait` 1000）を `create_procedure` で保存すると「手順 A を保存した（操作 2 個）」が返り、`get_procedure` A で同じ中身が返る。`list_procedures` の A の `operation_count` は 2
3. B を `rename_procedure` で B2 に直してから `get_procedure` A を呼ぶと、`call_procedure` の `name` が B2 で返る。続けて `run_procedure` A を呼ぶと、2 秒より後に「手順 A を再生した（操作 2 個）」が返る
4. `create_procedure` を、次の手順で呼ぶと、どれも `isError` で、それぞれ次の `code` が返り、保存されない
   * ない名前を `call_procedure` で呼ぶ：`procedure_not_found`。説明に何番目の操作かと名前が入る
   * 保存する自分の名前を呼ぶ：`procedure_call_cycle`
   * `call_procedure` の `name` がない・空の文字・65 文字・`/` を含む・ほかの引数がある：`invalid_arguments`
5. A が B2 を呼んでいる状態で、B2 を `update_procedure` で A を呼ぶように直すと `procedure_call_cycle` が返り、B2 の中身は変わらない
6. 6 段の入れ子（P1 が P2 を、P2 が P3 を…P5 が P6 を呼び、P6 は `wait` だけ。P6 から順に保存する）で、P1 を保存すると `procedure_too_large` が返る（P2 までは保存できる）。100 個の `wait` を書いた手順 Q と、Q を 11 回呼ぶ手順 R で、R を保存すると `procedure_too_large` が返る（10 回なら保存できる）
7. 6 の P2〜P6 がある状態で、P6 を `update_procedure` で、P6 の中から別の手順（`wait` だけ）を呼ぶように直すと、P2 から数えて 6 段になるので `procedure_too_large` が返り、P6 は変わらない
8. A から呼ばれている B2 を `delete_procedure` で消そうとすると、`procedure_in_use` が返り、説明に A が入る。B2 は消えていない。A を消した後なら、B2 を消せる
9. qata-agent を止めた状態で、手順 C（`press_key` `KeyA` だけ）と、手順 D（`wait` 1000 → `call_procedure` C）を保存し、`run_procedure` D を呼ぶと、`procedure_step_failed` が返り、二行目が「手順 D の 2 番目の操作（call_procedure）→ 手順 C の 1 番目の操作（press_key）で止まった：agent_unreachable」
10. 手順 E（`wait` 20000）と、E を呼ぶ手順 F を保存し、`run_procedure` F の再生中に、もう一つのクライアントから `take_screenshot` を呼ぶと `procedure_running` が返り、二行目の名前は F。`update_procedure` で E を `press_key`（`KeyA`）だけに直すと断られずに直り、`delete_procedure` E は `procedure_in_use` が返る。F は、再生を始めてから 20 秒より後に「手順 F を再生した（操作 1 個）」を返し、`procedure_step_failed`（`agent_unreachable`）にならない（始めに読んだ E の中身、`wait` 20000 で流れた）
11. F を再生して 5 秒ほどで呼ぶ側から取り消すと、すぐ後に `take_screenshot` を呼んで `procedure_running` でなく `agent_unreachable` が返る（呼ばれる手順の `wait` の途中でも、取り消しで再生中が解けている）
12. qata-server のテストで、次を確かめている（作業者の PR の説明に、どのテストかを書く）
    * 呼ばれる手順の操作が、呼ぶ側の操作の間に、順に実行される（qata-agent をモックにして、呼ばれる順を見る。入れ子が 3 段のものも）
    * 呼ばれる手順の中の `take_screenshot` の画像が、撮った順に結果に入る
    * 呼ばれる手順の中で止まると、呼ぶ側の残りの操作は実行されず、二行目が道筋の形で返る
    * 始める前の確かめで、呼ばれる手順の中に受け付けない操作があると、qata-agent を一度も呼ばずに、道筋の形で `procedure_step_failed`（元の code は `invalid_arguments`）が返る
    * 再生の途中で、呼ばれる手順が直されても、始めに読んだ中身で流れる
    * 保存のときの確かめ（ない手順・循環・深さ・個数・直したときに呼ぶ側が大きすぎる）と、呼ばれている手順を消すのを断ること
    * 二つの `update_procedure` を同時に呼んで循環ができそうなとき（A を B を呼ぶように、B を A を呼ぶように）、どちらか一つだけが保存され、もう一つは `procedure_call_cycle`
    * 呼ばれる手順の中で取り消されると、次の操作に進まずに止まり、再生中が解ける
13. どんなときにどのエラーを返すかの一覧が、作業者の PR の説明にある（`procedure_call_cycle`・`procedure_too_large`・`procedure_in_use`、`procedure_not_found` の使う先と、道筋の形を足したもの）

### 対話できるデスクトップの画面で確かめるもの（人がいない間は実行せず、人が戻ってから実行する）

ロックしていないデスクトップ（実機でも VM でもよい）で、qata-agent と qata-server を同じ端末で起動し、人が確かめる。リードは、人がいない間はこの確かめを実行せず、手順を `local/pending-checks.md` に残す。

14. メモ帳を開き、本文をタップする手順（`tap_screen` 本文の位置 → `wait` 1000）を「メモ帳の本文をタップする」として保存し、上の「呼び出しの操作」の例の手順を保存して再生する。再生した結果と画像が一つ返り、画像の本文に `a` が入っている（IME を切った状態で）
15. メモ帳を保存せずに閉じて開き直し、本文を空にしてから、14 の呼ばれる手順の最後に `take_screenshot` を足して再生すると、画像が二つ撮った順に返り、一つ目には `a` がなく、二つ目には `a` が入っている
16. 画面をロックした状態で 14 の手順を再生すると、`procedure_step_failed` で、二行目が「手順 メモ帳に a を入れて撮る の 1 番目の操作（call_procedure）→ 手順 メモ帳の本文をタップする の 1 番目の操作（tap_screen）で止まった：input_failed」
