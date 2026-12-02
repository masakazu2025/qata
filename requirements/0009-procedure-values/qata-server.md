# 0009 手順を呼ぶときに値を渡して、中の操作を変える：qata-server への機能要件

全体は [README.md](README.md) にある。

## 機能要件

* 手順に、パラメータの欄 `parameters` を足す。操作の引数のうち `press_key` の `key`・`tap_screen` の `x`・`y`・`wait` の `milliseconds` に、パラメータの参照 `{"parameter": <名前>}` を書けるようにする
* `call_procedure` と `run_procedure` に、渡す値 `values` を足す。`call_procedure` の値には、呼ぶ側のパラメータの参照も書ける
* `create_procedure`・`update_procedure` で、パラメータと参照の形（`invalid_arguments`）と、`call_procedure` の `values` が呼ぶ手順のパラメータと合っているか（`procedure_values_mismatch`）を確かめる
* `run_procedure` は、`values` が再生する手順のパラメータと合っているかを確かめ、参照を渡した値に置き換えてから、0006〜0008 の始める前の確かめをして、再生する
* 受け渡しの形は [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md)（MCP のインターフェースと、足すエラーの `code`）と [contracts/schemas/procedure.schema.json](../../contracts/schemas/procedure.schema.json)（`parameters`・参照・`values` の形）を正とする（README の「契約」を、先に入れる）

## 設計の範囲

### 決まったこと

作業者が変えてはいけない振る舞い。0006〜0008 の「決まったこと」はそのまま守り、次を足す。

* パラメータ（仮）
  * `parameters` は省いてよい。書くときは 1〜20 個。一つは `{"name", "type", "description"}`（`description` は省いてよい、0〜200 文字）。ほかの欄は置かない
  * `name` は `^[a-z][a-z0-9_]{0,31}$`。一つの手順の中で同じ名前を二つ書かない。書いたとおりの文字で比べる
  * `type` は `string` か `integer`
  * どの操作からも参照しないパラメータを書いてよい
  * `get_procedure` は、保存したとおりの `parameters`（並びも）と参照を返す。`parameters` を省いて保存した手順は `parameters` を出さない。`list_procedures` は変えない
* パラメータの参照（仮）
  * 形は `{"parameter": <名前>}`。ほかの欄は置かない。引数の値の丸ごと一つを置き換える
  * 書けるのは、`press_key` の `key`（`string` のパラメータ）・`tap_screen` の `x`・`y`（`integer`）・`wait` の `milliseconds`（`integer`）・`call_procedure` の `values` の値（呼ばれる手順のそのパラメータと同じ種類）だけ。`call_procedure` の `name` と `take_screenshot` には書けない
  * 参照できるのは、その操作を書いた手順の `parameters` にあるパラメータだけ。呼ぶ側のパラメータは、`call_procedure` の `values` で渡さない限り、呼ばれる手順から見えない
* 渡す値（仮）
  * `run_procedure` と `call_procedure` の `values` は、パラメータの名前をキーにした object。`run_procedure` の値は、文字（0〜500 文字）か整数。`call_procedure` の値は、それに加えて、呼ぶ側のパラメータの参照
  * 合っているとは、足りない値がない・余る値がない・種類が同じ（`string` に文字、`integer` に整数、参照なら参照するパラメータの種類が同じ）の三つを満たすこと。`values` を省くのは `{}` と同じ。パラメータのない手順は、今のとおり `values` なしで呼べる
  * 既定の値は置かない。どのパラメータにも、呼ぶときに必ず値を渡す
* 保存のときの確かめ（仮）
  * パラメータの形の誤り（同じ名前が二つあるなど）は `invalid_arguments`。説明に何番目のパラメータか
  * 参照の誤り（書けない場所に書いた、その手順のパラメータにない、`press_key`・`tap_screen`・`wait` で種類が合わない）は `invalid_arguments`。説明に何番目の操作かと、参照したパラメータの名前
  * `call_procedure` の `values` が呼ぶ手順のパラメータと合わないときは `procedure_values_mismatch`。説明に、何番目の操作か・呼ぶ手順の名前・合わないパラメータの名前・足りない／余る／種類が違うのどれか
  * 順は、0006 の確かめ（形と操作の引数の `invalid_arguments`。パラメータと参照の誤りもここ）→ `procedure_already_exists`（`create_procedure`）・`procedure_not_found`（`update_procedure`）→ 0008 の確かめ（`procedure_not_found`・`procedure_call_cycle`・`procedure_too_large`）→ `procedure_values_mismatch`。最初に当たったものだけを返す。同じ確かめでいくつも当たるときは、番号の小さい操作（パラメータ）を言う
  * 呼ばれる手順を `update_procedure` で直してパラメータを変え、呼んでいる手順と合わなくなっても、断らずに保存する
  * 0008 の「確かめと保存の間に、ほかの保存を入れない」を、この確かめにも広げる
* 再生の振る舞い（仮）
  * `run_procedure` の順：引数の形（`invalid_arguments`）→ 再生中か（`procedure_running`）→ 手順があるか（`procedure_not_found`）→ `values` が再生する手順のパラメータと合うか（`procedure_values_mismatch`。説明に、合わないパラメータの名前と、足りない／余る／種類が違うのどれか）→ 始める前の確かめ（`procedure_step_failed`）→ 再生。`procedure_values_mismatch` で断ったときは、再生中を作らず、操作を一つも実行しない
  * 始める前の確かめ（0006・0008）は、すべての参照を渡す値に置き換えた後の操作で行う。呼ばれる手順の中の参照は、その呼び出しの `values` で渡した値（呼ぶ側の参照なら、呼ぶ側が受け取った値）に置き換える。同じ手順を何度呼んでも、呼び出しごとに渡した値で置き換える
  * 置き換えた後の引数が操作の決まりに合わないときは、`procedure_step_failed`、元の `code` は `invalid_arguments`。`call_procedure` の `values` が呼ばれる手順のパラメータと合わないとき（呼ばれる手順が後で直されたなど）は、`procedure_step_failed`、元の `code` は `procedure_values_mismatch`、道筋の最後の一段はその `call_procedure`。一つの `call_procedure` では、0008 の順（ない・循環・深さ）の後に、値が合うかを見る。どれに当たっても、qata-agent を一度も呼ばない
  * 置き換えた後の操作は、書いたとおりの値を書いた操作と同じ振る舞いで実行する。渡す値は再生の始めに一度だけ決まり、途中で変わらない
  * 最後まで実行できたときの文字は 0006 のまま。渡した値は入れない
* 渡した値の出し方（仮）
  * 渡した値と置き換えた後の値は、エラーの説明とログに出さない。出すのはパラメータの名前だけ
  * ログには、今の決まりに従って、保存のときの確かめで断ったこと（`code` と手順の名前）と、`run_procedure` で `procedure_values_mismatch` で断ったこと（手順の名前とパラメータの名前）を出す

* 実装で足した決め（仮。PR #98 の作業者が決めた）
  * 足りない・種類が違う・余るがいくつも当たるときは、全部を言う（名前はそれぞれ 20 個まで）
  * 置き換えた後の値が合わないときは、値を置き換えた欄と、そのパラメータの名前を説明に足す（誤っていない欄も並ぶことがある）
  * 値を一つでも置き換えた操作では、その操作の引数の値をどれも出さない。予期しない例外は、例外の文とスタックをログに出さず、型の名前だけにする
  * qata-agent の説明（`detail`）は、そのまま通す
  * 保存先の `parameters` が壊れた手順は、読めない手順（0008）と同じに扱う
  * ない名前の `run_procedure` は、再生中を作らない（再生中か・手順があるか・値が合うかを、再生中にする前に、間を空けずに確かめる。ADR 0019）

### 任せること

作業者が仮に決めて進め、PR の説明の「要件の段への提案」に書くこと。

* パラメータと参照を保存に持つ作り（今の操作の並びの JSON の中に持つか、表を分けるか、移行のしかた）。ADR 0014・0017 に足すか、新しい ADR に残す
* 置き換えをいつ・どこで行うか（始めに展開した並びを作るときに置き換えるか、実行の直前に置き換えるか）。始める前にすべてを確かめること・途中で値が変わらないことを守る範囲で
* `invalid_arguments`・`procedure_values_mismatch` の説明の文面と、足りない・余る・種類が違うがいくつも当たるときに、どれを言うか・いくつ言うか
* 置き換えた後の値が合わないときの、`invalid_arguments` の説明で、どのパラメータから来た値かを言うかどうか（値そのものは出さない範囲で）
* 各ツールの `description` の文面に、パラメータと `values` を書く書き方（契約の意味から外れない範囲で）
* ログの出来事の番号とレベル

### 扱わないこと

設計の図や表に出してはいけない状態や操作。

* パラメータの既定の値、渡さなくてよいパラメータ
* 引数の一部だけの置き換え・計算・文字をつなぐこと
* `call_procedure` の `name`、手順やパラメータの `name`・`description` をパラメータにすること
* 呼ぶ側のパラメータを、渡さずに呼ばれる手順から見えるようにすること
* 再生の途中で値を作る・変えること（操作の結果や画像を値にする）
* `string`・`integer` より細かいパラメータの種類
* `list_procedures` にパラメータを出すこと
* 呼ばれる手順のパラメータを直したときに、呼んでいる手順を合わせて直すこと・直すのを断ること
* テストケースから値を渡して呼ぶこと（ステップ 20）
* qata-web 向けの REST のインターフェース（ステップ 9・10）
* 意味のある指示のための画面の状態と構成（ステップ 12）
* 0006〜0008 の対象外のまま：手順の版、再生の全体にかける時間の上限、再生を止めるツール、断らずに待たせること、複数の端末
