# 0004 キーを一つ押す：qata-server への機能要件

全体は [README.md](README.md) にある。

## 機能要件

* MCP のツール `press_key` を足す。引数 `key` でキーの名前を受け、qata-agent の `POST /key-press` を呼び、押せたら「キー <名前> を押した」の文字を返す
* 引数を確かめてから qata-agent を呼ぶ。`key` がない・文字でない・一覧（契約の `contracts/schemas/key-name.schema.json`）にない、ほかの引数があるときは、qata-agent を呼ばずに `invalid_arguments` を返す
* qata-agent が `input_failed` を返したときは、`input_failed` を返し、qata-agent の `detail` を説明に入れる
* qata-agent につながらない・待つ時間のうちに応答がない・応答がおかしいときは、`take_screenshot` と同じ `code`（`agent_unreachable`・`agent_timeout`・`agent_error`）を返す
* 受け渡しの形は [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md)（MCP のインターフェース）と [contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml)（qata-agent を呼ぶところ）を正とする（README の「契約」を、リードが先に main に入れる）

## 設計の範囲

### 決まったこと

作業者が変えてはいけない振る舞い。

* キーの名前の形は、W3C の `KeyboardEvent.code` の値（人が決めた。#60）。受け付ける名前の一覧は、[README.md](README.md) の「キーの名前」のとおり（仮）。一覧を足すのは、要件で決めてから
* ツールの名前は `press_key`、引数は `key` 一つだけ。`inputSchema` は契約のとおりにする
* 押せたときの結果は、`isError` が `false` で、`content` に文字を一つ。文字は「キー <名前> を押した」（仮）。画像は付けない（画面を見るのは、呼ぶ側が `take_screenshot` で行う）
* 押せなかったときの結果の形は、今の決まり（`isError` を `true`、一行目に `code`、二行目から説明）のまま
* `code` の分け方（仮）

  | どんなとき | `code` |
  | --- | --- |
  | 引数が誤っている（`key` がない・文字でない・一覧にない、ほかの引数がある） | `invalid_arguments`。qata-agent は呼ばない。説明には、どの引数がどう誤っているかを書き、一覧にない値そのものは載せない |
  | qata-agent が `input_failed` を返した | `input_failed`。説明は qata-agent の `detail` |
  | qata-agent につながらない | `agent_unreachable` |
  | qata-agent が待つ時間（15 秒）のうちに応答しない | `agent_timeout` |
  | qata-agent が `input_failed` 以外のエラー（`invalid_request` も）を返した、`200` の本文が契約の形でない、など | `agent_error` |
  | ほかのどれでもない | `internal_error`（説明なし） |

* qata-agent の場所・待つ時間の上限・秘密を出さない決まりは、`take_screenshot` と同じものを使う
* `take_screenshot` の振る舞いは変えない
* ツールが呼ばれたことと、返した結果の `code` を、今のログの決まりに従って出す。押したキーの名前はログに出してよい（一覧の中の名前だけなので、秘密にならない）

### 任せること

作業者が仮に決めて進め、PR の説明の「要件の段への提案」に書くこと。

* `description` の文面（契約の意味から外れない範囲で）
* qata-agent の `200` の本文を、どこまで確かめるか（`key` が送った名前と同じかを見るか）と、違ったときの `agent_error` の説明の文
* qata-agent の応答の本文の大きさの上限（今の上限の決め方にそろえる）

### 扱わないこと

設計の図や表に出してはいけない状態や操作。

* 修飾キーとの組み合わせ、文字列の入力、押し続けること、一覧にないキー（[要件の候補](../candidates.md)）
* 押したあとに画面を撮って返すこと、画面が変わったかを確かめること（ステップ 15〜17）
* `press_key` を手順の中に書くこと・保存すること（ステップ 3・4）
* 同時に呼ばれたときの順番や断り方。同時に呼ばれても、それぞれ qata-agent を呼ぶ（手順の再生中の決め方はステップ 5）
* qata-agent を何台もつなぐこと・どの端末で押すかを選ぶこと（ステップ 36）
