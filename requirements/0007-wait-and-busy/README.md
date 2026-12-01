# 0007 再生中はほかを断り、手順の中で決めた時間だけ待つ

## どのアイディアのどのステップか

[アイディア 0001](../../ideas/0001-legacy-app-testing/) の [ステップ 5 と 6](../../ideas/0001-legacy-app-testing/steps.md) を束ねた要件。

* ステップ 5：手順の再生中は、ほかの操作と、ほかの手順の再生を断る
  * 新しい軸：ルール：同時に動くときの決め方（一番単純な形）
* ステップ 6：手順の中に、決めた時間だけ待つ操作を書ける
  * 新しい軸：操作の種類：決めた時間だけ待つ
* 前提にするもの：要件 [0006](../0006-procedures/)（手順を保存して、名前で再生する）と、その前の [0001](../0001-screenshot/)〜[0005](../0005-tap/)。どれも main に入っている

二つのステップは、どちらも小さく、受け持つアプリも qata-server だけで同じなので、リードの指示で一つの要件に束ねた。新しい軸は二つになるが、どちらも幅を狭くする（断るのは「再生中かどうか」だけで決め、待たせたり順番に並べたりしない。待つ操作は、決めた時間だけ待つ一つだけで、画面の状態を見て待つことはしない）。二つは「待っている間も再生中なので断る」ところで結びつく。

0006 の「決まったこと」（手順の形・操作の書き方・再生の振る舞い）は書き直さず、その上に足す。0006 で「手順に書ける操作は三つだけ」としたところに、待つ操作を一つ足す。

## 目的

* 0006 では、再生中にほかのツールが呼ばれると、同じ qata-agent に操作が混ざる（キーやタップが手順の途中に割り込む）。再生中は、テストする端末を手順だけが使うようにする
* 0006 の手順は、操作を間を置かずに続けて実行する。テストするアプリは、タップの後に画面が切り替わるまで時間がかかることがあり、切り替わる前に次の操作をすると、狙いと違うところに届く。手順の中に「ここで決めた時間だけ待つ」を書けるようにする

## やりたいこと

* 手順を再生している間（`run_procedure` が再生を始めてから終わるまで）、テストする端末を操作するツール（`take_screenshot`・`press_key`・`tap_screen`）と、ほかの `run_procedure` を、qata-agent を呼ばずにすぐ断る（エラーの `code` は `procedure_running`）
* 手順を保存・一覧・読む・直す・名前を直す・消すツールは、再生中も断らない（テストする端末を操作しないため）
* 手順の中に、決めた時間だけ待つ操作 `wait` を書ける。引数は待つ時間（ミリ秒の整数）。再生で `wait` に来たら、その時間だけ待ってから次の操作に進む。待っている間も再生中なので、ほかは断る

## 対象外

* 断らずに待たせる・順番に並べること。断るだけにする。広げるのは、何台かで同時に流すステップ 37 で見る
* 一つずつのツール（`take_screenshot` など）が動いている間に、ほかのツールや `run_procedure` を断ること。ツール同士は今のとおり断らない。[要件の候補](../candidates.md) に入れた
* 再生を止めるツールや手段を足すこと、再生の全体にかける時間の上限（0006 から引き続き [要件の候補](../candidates.md)）。呼ぶ側が切れた・取り消したときに止めることは、下の「再生中の決まり」で扱う
* 決めた時間だけ待つことを、手順の外で一つのツールとして呼ぶこと（`wait` というツールは置かない）
* 画面の状態になるまで待つこと。ステップ 16
* 手順の中から、ほかの手順を呼ぶこと（ステップ 7）、手順を呼ぶときに値を渡すこと（ステップ 8）
* 何台かの端末で、それぞれ別に再生すること。ステップ 36・37
* qata-web から呼んだときの断り方。ステップ 9 で、qata-web 向けのインターフェースを足すときに合わせる

## 再生中の決まり

* 「再生中」は、`run_procedure` が引数を確かめた後に再生中かどうかを見て、再生中でなければその場で再生中にしてから（見ることと再生中にすることの間に、ほかの呼び出しは入らない）、再生が終わるまで。引数の誤りや `procedure_running` で断られた `run_procedure` は、再生中を作らない。最後まで実行できたとき・途中で止まったとき（`procedure_step_failed`）・予期しないエラーで終わったとき・呼ぶ側が切れた・取り消したとき（下）のどれでも、終わったら再生中を解く
* 再生中かどうかは、qata-server 全体で一つ。どの MCP クライアントから呼んでも、同じく断る
* 再生中に呼ばれると断るもの：`take_screenshot`・`press_key`・`tap_screen`・`run_procedure`（同じ名前の手順でも、ほかの名前でも）
* 再生中も断らないもの：`create_procedure`・`list_procedures`・`get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`。再生中に直されたり消されたりしても、その再生は始めに読んだ中身で最後まで流す（0006 のまま）
* 断るときは、qata-agent を呼ばず、待たずにすぐ返す。断ったツールは何もしていない
* 引数の確かめは、再生中かどうかより先にする。引数がおかしいときは、再生中でも `invalid_arguments` を返す。`run_procedure` は、引数を確かめた後、手順を読む前に再生中かどうかを見る（再生中なら、ない名前でも `procedure_running` を返す）
* `run_procedure` が同時に二つ呼ばれたときは、一つだけが再生を始め、もう一つは `procedure_running` で断られる（どちらが始めるかは決めない）
* 一つずつのツールが動いている間に `run_procedure` が呼ばれたときは、断らずに再生を始める。動いていたツールは、そのまま終わる（対象外の 2 つ目）
* 呼ぶ側が再生の返りを待たずに切れたとき、または取り消しの通知（MCP の `notifications/cancelled`）を送ってきたときは、それが分かった時点で再生を止め、次の操作に進まない。`wait` の途中なら、待つのをやめる。qata-agent を呼んでいる途中の操作は、途中で切らずに、その呼び出しが終わるのを待ってから止める（端末に届いたか分からなくしないため）。止めたら再生中を解く。結果は呼ぶ側に届かないので返さず、ログに、何番目の操作の後で取り消しにより止めたかを出す。最後まで流すと、だれも結果を受け取らないまま端末を使い続け、ほかのツールが長く断られるため

## 待つ操作

手順の操作に、`wait` を一つ足す。手順の形（0006 の「手順の形」）は変えず、操作の名前と引数の表に一行足す。

```json
{
  "name": "メモ帳に a を入れて待つ",
  "operations": [
    { "operation": "tap_screen", "arguments": { "x": 200, "y": 300 } },
    { "operation": "wait", "arguments": { "milliseconds": 1500 } },
    { "operation": "press_key", "arguments": { "key": "KeyA" } }
  ]
}
```

| 操作の名前 | 引数 | 引数の決まり |
| --- | --- | --- |
| `wait` | `{"milliseconds": <整数>}` | 待つ時間。ミリ秒の整数で、1〜60000（60 秒）。ほかの引数は受け付けない |

* `wait` は、同じ名前のツールがない、手順の中だけの操作。0006 の「操作の名前と引数は、同じ名前のツールと同じ」は、同じ名前のツールがある操作に当てる
* 60 秒より長く待つときは、`wait` を続けて書く
* 再生で `wait` に来たら、その時間だけ待ってから次の操作に進む。qata-agent は呼ばない。`wait` は失敗しない（予期しないエラーのときだけ、0006 のとおり `internal_error` を元の `code` にして `procedure_step_failed`）
* 待つ時間は「少なくとも決めた時間」。決めた時間より短くは待たず、qata-server の都合で少し長くなるのは構わない
* `milliseconds` が決まりに合わないときは、ほかの操作と同じく扱う。保存のときは `invalid_arguments` で、何番目の操作かを説明に入れる。再生を始める前の確かめでは、0006 のとおり `procedure_step_failed`（元の code は `invalid_arguments`）で、一つも実行しない
* `wait` も、手順の操作の個数（1〜100 個）に数える。成功したときの文字「手順 <名前> を再生した（操作 <個数> 個）」の個数にも入る

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-server | 再生中かどうかを持ち、再生中はテストする端末を操作するツールとほかの再生を断る。手順の操作に `wait` を足し、保存のときに確かめ、再生で待つ | [qata-server.md](qata-server.md) |

qata-agent と qata-web は変えない。

## 契約

担当に振る前に、次を入れる（入れる時期は、リードの決まりの「一回りの流れ」の 3）。どれも足すだけで、今ある項目の名前・形・意味は変えない。qata-server のテストが突き合わせるエラーの `code`（`procedure_running`）と、手順の形（`wait`）を足すので、0006 と同じく、契約のブランチから作業者を切らせる扱いになる。

### `contracts/schemas/procedure.schema.json`（操作の形を一つ足す）

* `operations` の `items` の `oneOf` に、`wait` の形を一つ足す
  * `{"type": "object", "properties": {"operation": {"const": "wait"}, "arguments": {"type": "object", "properties": {"milliseconds": {"type": "integer", "minimum": 1, "maximum": 60000}}, "required": ["milliseconds"], "additionalProperties": false}}, "required": ["operation", "arguments"], "additionalProperties": false}`
* 説明（`description`）の「操作の名前と引数は、同じ名前の MCP のツールと同じ」に、「`wait` は同じ名前のツールのない、手順の中だけの操作で、決めた時間（ミリ秒）だけ待つ」ことを足す

### `contracts/qata-server/mcp.md`（エラーの code と、手順の中の操作を足す）

* `take_screenshot`・`press_key`・`tap_screen` の節に、「手順の再生中は、qata-agent を呼ばずに `procedure_running` で断る」ことを足す
* 「手順のツール」の節の初めの段落の、中に書ける操作に `wait` を足す（同じ名前のツールのない、手順の中だけの操作で、決めた時間だけ待つ。qata-agent は呼ばない）
* `run_procedure` の節に足す
  * 再生中に呼ぶと `procedure_running`。引数の確かめの後、手順を読む前に見るので、ない名前でも `procedure_running` になる
  * 再生の振る舞いに、「`wait` に来たら、決めた時間だけ待ってから次の操作に進む。待っている間も再生中」を足す
* `create_procedure`・`list_procedures`・`get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure` は、再生中も断らないことを、「手順のツール」の節に一文で書く
* エラーの code の表に足す

  | `code` | どんなとき |
  | --- | --- |
  | `procedure_running` | 手順の再生中に、`take_screenshot`・`press_key`・`tap_screen`・`run_procedure` を呼んだ。何もせずに断る。二行目に、どの手順を再生しているかを書く |

* `procedure_running` の文字は次の形

  ```
  procedure_running
  手順 <再生中の手順の名前> を再生している。再生が終わってから呼び直す
  ```

## 受け入れ条件

### 対話できるデスクトップの画面がなくても確かめられるもの

qata-server を起動し、Claude Code（か MCP のクライアント）からツールを呼んで確かめる。どれも、qata-agent を止めた状態で確かめられる（テスト対象の画面に働きかけない）。再生中に別に呼ぶところは、MCP のクライアントを二つ使う（片方で `run_procedure` を呼んで返りを待つ間に、もう片方で呼ぶ）。`run_procedure` を呼ぶクライアントは、ツールの返りを待つ時間の上限を 60 秒より長くしておく（短いと、返る前に時間切れで取り消しになる）。

1. ツールの一覧（`tools/list`）の `create_procedure`・`update_procedure` の `inputSchema` に、`wait` の形（`milliseconds` が 1〜60000 の整数）が入っている。ほかのツールの `inputSchema` は変わらない
2. `wait`（`milliseconds` が 1500）を入れた上の例の手順を `create_procedure` で保存すると、保存できた結果「（操作 3 個）」が返り、`get_procedure` で同じ中身が返る
3. `create_procedure` を、`wait` の `milliseconds` が次のどれかで呼ぶと、`isError` で一行目が `invalid_arguments` の結果が返り、説明に何番目の操作かが入り、保存されない。ない・0・60001・負の数・`1.5`・文字の `"1000"`。`wait` にほかの引数（`seconds` など）がある
4. `wait`（`milliseconds` が 3000）だけの手順を `run_procedure` で呼ぶと、3 秒より後に、`isError` が `false` で「手順 <名前> を再生した（操作 1 個）」が返る（qata-agent を止めたままでよい）
5. `wait`（`milliseconds` が 20000）だけの手順を再生している間に、もう一つのクライアントから次を呼ぶ
   * `take_screenshot`・`press_key`（`KeyA`）・`tap_screen`（`x` が 0、`y` が 0）・`run_procedure`（同じ手順と、ほかの保存した手順と、ない名前）：どれもすぐ、`isError` で一行目が `procedure_running`、二行目に再生中の手順の名前が入った結果が返る（`agent_unreachable` にならない）
   * `press_key` を一覧にないキーで呼ぶと、`invalid_arguments` が返る
   * `list_procedures`・`get_procedure`・`create_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`：再生中でないときと同じ結果が返る
6. 5 の再生が終わって結果が返った後に `take_screenshot` を呼ぶと、`procedure_running` でなく `agent_unreachable` が返る（再生中が解けている）
7. 先頭が `press_key` の手順を、qata-agent を止めた状態で `run_procedure` で呼ぶと `procedure_step_failed` が返り、その後すぐ `take_screenshot` を呼ぶと `agent_unreachable` が返る（途中で止まったときも再生中が解けている）
8. `wait`（`milliseconds` が 60000）→ `take_screenshot` の手順を再生し、10 秒ほどで呼ぶ側から取り消す（Claude Code なら呼び出しを止める）と、すぐ後に `take_screenshot` を呼んで `procedure_running` でなく `agent_unreachable` が返る（取り消しで再生中が解けている）
9. qata-server のテストで、次を確かめている（作業者の PR の説明に、どのテストかを書く）
   * `wait` を再生すると、qata-agent を呼ばず、決めた時間より短くは待たずに次の操作に進む（時計をモックにしてよい）
   * 再生中は、`take_screenshot`・`press_key`・`tap_screen`・`run_procedure` が qata-agent を呼ばずに `procedure_running` を返し、手順を保存するツールは断られない
   * 二つの `run_procedure` を同時に呼ぶと、一つだけが再生され、もう一つは `procedure_running` になる
   * 再生が、最後まで実行できたとき・`procedure_step_failed` で止まったとき・予期しないエラーで終わったときのどれでも、その後に呼んだツールは断られない
   * 再生が取り消されたら、次の操作に進まず（`wait` の途中なら待つのをやめ、qata-agent を呼んでいる途中なら、その呼び出しの後で止まり）、再生中が解ける
10. どんなときにどのエラーを返すかの一覧が、作業者の PR の説明にある（`procedure_running` と `wait` の引数の誤りを足したもの）

### 対話できるデスクトップの画面で確かめるもの（人がいない間は実行せず、人が戻ってから実行する）

ロックしていないデスクトップ（実機でも VM でもよい）で、qata-agent と qata-server を同じ端末で起動し、人が確かめる。リードは、人がいない間はこの確かめを実行せず、手順を `local/pending-checks.md` に残す。

11. メモ帳を開き、本文をタップ → `wait`（2000）→ `press_key`（`KeyA`）→ `take_screenshot` の手順を再生する。タップの後、2 秒ほど間があいてから `a` が入り、返った画像の本文に `a` が入っている（IME を切った状態で）
12. `wait`（10000）→ `press_key`（`KeyA`）の手順を再生している間に、もう一つのクライアントから `press_key`（`KeyB`）を呼ぶと `procedure_running` が返り、再生が終わった後の本文には `a` だけが入っていて `b` は入っていない
