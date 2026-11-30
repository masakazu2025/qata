# 0005 画面の位置を一つタップする：qata-server への機能要件

全体は [README.md](README.md) にある。

## 機能要件

* MCP のツール `tap_screen` を足す。引数 `x`・`y` で画面の位置を受け、qata-agent の `POST /tap` を呼び、タップできたら「位置 (<x>, <y>) をタップした」の文字を返す
* 引数を確かめてから qata-agent を呼ぶ。`x` か `y` がない・整数でない・負の数、ほかの引数があるときは、qata-agent を呼ばずに `invalid_arguments` を返す
* qata-agent が `input_failed` を返したときは `input_failed` を、`position_out_of_screen` を返したときは `position_out_of_screen` を返し、qata-agent の `detail` を説明に入れる
* qata-agent につながらない・待つ時間のうちに応答がない・応答がおかしいときは、`take_screenshot`・`press_key` と同じ `code`（`agent_unreachable`・`agent_timeout`・`agent_error`）を返す
* 受け渡しの形は [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md)（MCP のインターフェース）、[contracts/schemas/screen-position.schema.json](../../contracts/schemas/screen-position.schema.json)（画面の位置）、[contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml)（qata-agent を呼ぶところ）を正とする（README の「契約」を、先に入れる）

## 設計の範囲

### 決まったこと

作業者が変えてはいけない振る舞い。

* 座標の基準は、`take_screenshot` の画像の画素の位置。左上が `(0, 0)`、`x` は右・`y` は下（仮。人に決めてもらう。PR の説明の「人に決めてほしいこと」）。qata-server は座標を直さずに、そのまま qata-agent に渡す
* ツールの名前は `tap_screen`、引数は `x`・`y` の二つだけ（仮）。`inputSchema` は契約のとおりにする
* qata-server は、画面の大きさを知らない。上の限り（画像の幅と高さ）は確かめず、範囲の外かどうかは qata-agent に任せる
* タップできたときの結果は、`isError` が `false` で、`content` に文字を一つ。文字は「位置 (<x>, <y>) をタップした」（仮）。画像は付けない（画面を見るのは、呼ぶ側が `take_screenshot` で行う）
* タップできなかったときの結果の形は、今の決まり（`isError` を `true`、一行目に `code`、二行目から説明）のまま
* `code` の分け方（仮）

  | どんなとき | `code` |
  | --- | --- |
  | 引数が誤っている（`x` か `y` がない・整数でない・負の数、ほかの引数がある） | `invalid_arguments`。qata-agent は呼ばない。説明には、どの引数がどう誤っているかを書き、受け付けなかった値そのものは載せない |
  | qata-agent が `input_failed` を返した | `input_failed`。説明は qata-agent の `detail` |
  | qata-agent が `position_out_of_screen` を返した | `position_out_of_screen`。説明は qata-agent の `detail`（受け付ける範囲） |
  | qata-agent につながらない | `agent_unreachable` |
  | qata-agent が待つ時間（15 秒）のうちに応答しない | `agent_timeout` |
  | qata-agent が `input_failed`・`position_out_of_screen` 以外のエラー（`invalid_request` も）を返した、`200` の本文が契約の形でない、など | `agent_error` |
  | ほかのどれでもない | `internal_error`（説明なし） |

* qata-agent の場所・待つ時間の上限・秘密を出さない決まりは、`take_screenshot`・`press_key` と同じものを使う
* `take_screenshot`・`press_key` の振る舞いは変えない
* ツールが呼ばれたことと、返した結果の `code` を、今のログの決まりに従って出す。タップした座標はログに出してよい（整数の組だけなので、秘密にならない）

### 任せること

作業者が仮に決めて進め、PR の説明の「要件の段への提案」に書くこと。

* `description` の文面（契約の意味から外れない範囲で）。`agent_timeout` のときにタップされたか分からないことを書くかも
* 整数でない値の扱いの細かいところ（`1.0` のように小数点の付いた整数、真偽の値、とても大きな数）。JSON Schema の `integer` の意味から外れない範囲で
* 引数がいくつも誤っているときに、先に言う順
* qata-agent の `200` の本文を、どこまで確かめるか（`x`・`y` が送った値と同じかを見るか）と、違ったときの `agent_error` の説明の文
* 画面の位置の形（`screen-position.schema.json`）を、起動のときに契約のファイルから読むか、コードに持ってテストで突き合わせるか
* qata-agent の応答の本文の大きさの上限（今の上限の決め方にそろえる）

### 扱わないこと

設計の図や表に出してはいけない状態や操作。

* 長押し・ダブルタップ・ドラッグ・スワイプ・何本かの指、マウスの操作（[要件の候補](../candidates.md)）
* 縮めた画像の位置から元の画素の位置に直すこと（[要件の候補](../candidates.md)）
* タップしたあとに画面を撮って返すこと、画面が変わったかを確かめること（ステップ 15〜17）
* `tap_screen` を手順の中に書くこと・保存すること（ステップ 3・4）
* 同時に呼ばれたときの順番や断り方。同時に呼ばれても、それぞれ qata-agent を呼ぶ（手順の再生中の決め方はステップ 5）
* qata-agent を何台もつなぐこと・どの端末でタップするかを選ぶこと（ステップ 36）
