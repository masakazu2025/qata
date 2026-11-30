# 0005 画面の位置を一つタップする

## どのアイディアのどのステップか

[アイディア 0001](../../ideas/0001-legacy-app-testing/) の [ステップ 2](../../ideas/0001-legacy-app-testing/steps.md)：画面の位置を一つタッチする操作を、qata-agent で実行でき、Claude Code からツールで呼べる。

* 新しい軸：操作の種類：タッチ
* 前提にするもの：要件 [0001](../0001-screenshot/)〜[0004](../0004-key-press/)（スクリーンショットを撮って返すところと、キーを一つ押すところまで）。どれも main に入っている

この要件では、タッチの操作のうち、画面の一点に触れてすぐ離すもの（タップ）だけを扱う。

## 目的

テスト対象のアプリは、画面のタッチとキーで操作し、部品の名前を外から取れないので、画面の位置で操作するしかない。キー（0004）に続けて、画面の位置を一つタップする操作を足す。Claude Code が `take_screenshot` で画面を見て、押したいボタンの位置をタップし、もう一度撮って変わったことを確かめられるようにする。

後のステップ（手順の保存と再生、位置の表、意味のある指示、画像から文字や見た目で探すこと）は、ここで決める「画面の位置」の書き方と基準の上に乗る。

## やりたいこと

* qata-agent が、テスト対象の端末の上で、座標で指した画面の位置を一つタップする（触れて、すぐ離す）。Windows のタッチの入力として送る
* qata-server が、タップする MCP のツール `tap_screen` を出す。呼ばれたら qata-agent にタップさせ、タップできたか、できなかった理由を返す
* 座標は、`take_screenshot` が返す画像の画素の位置で指す（下の「画面の位置」）
* 画面がロックされているときなど、入力が狙ったウィンドウに届かないときは、タップせずに、できなかったエラーを返す（0004 のキーと同じ）
* 位置が画面の外のときは、タップせずに、画面の外であることが分かるエラーを返す

## 対象外

* 長押し・ダブルタップ・ドラッグ・スワイプ・何本かの指で同時に触れること。[要件の候補](../candidates.md) に入れた
* マウスの操作（クリック・右クリック・ホイール・カーソルを動かすだけ）。テスト対象のアプリはタッチで操作するので、今はステップにない。[要件の候補](../candidates.md) に入れた
* `take_screenshot` の画像を縮めて見る呼ぶ側のために、縮めた画像の位置から元の画素の位置に直すこと。[要件の候補](../candidates.md) に入れた
* どのウィンドウに送るかを選ぶこと・ウィンドウを前面に出すこと。タップは、その位置に表示されているものに届く
* タップしたあとに画面が思った形に変わったかを確かめること。呼ぶ側が `take_screenshot` で見る。画面の状態で確かめるのは、ステップ 15〜17
* 意味のある指示（〇〇ボタンを押す）から座標に変えること。ステップ 12
* 手順の中にタップする操作を書くこと。ステップ 3・4
* ほかの操作と同時に呼ばれたときの決め方。手順の再生中について、ステップ 5 で決める
* 別の端末から qata-agent を呼ぶこと。ステップ 35

## 画面の位置

位置は、`take_screenshot`（qata-agent の `GET /screenshot`）が返す画像の画素の座標で指す（仮。人に決めてもらう）。

* 原点は画像の左上で `(0, 0)`。`x` は右へ、`y` は下へ増える。単位は画像の画素（拡大率で縮めない、実際の画素）
* `x`・`y` は 0 以上の整数
* 画像は全モニターを合わせた範囲（仮想画面）を一枚にしたものなので、モニターが2枚以上あっても、拡大率がモニターごとに違っても、画像の上の位置がそのまま画面の位置になる。Windows の座標（プライマリモニター（メインのモニター）の左上が原点で、負の値もある）への直しは、qata-agent が受け持つ
* 受け付ける範囲は、呼ばれたときの画面で撮った画像の幅と高さの内側（`0 ≤ x < 幅`、`0 ≤ y < 高さ`）。範囲の外は、タップせずにエラーにする
* 位置の形（`{"x": <整数>, "y": <整数>}`）は、契約の一か所（下の「契約」の `contracts/schemas/screen-position.schema.json`）に置き、qata-agent と qata-server はそこを正にする
* 位置の書き方と基準は、後のステップ（手順の保存・位置の表・意味のある指示・文字や見た目で探すこと）が前提にするので、人に決めてもらう（PR の説明の「人に決めてほしいこと」）。決まるまでは、この形で作り始めてよい

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-agent | 画面の位置を一つタップするエンドポイント `POST /tap` を足す。タップできない状態のときと、位置が画面の外のときは、タップせずにエラーを返す | [qata-agent.md](qata-agent.md) |
| qata-server | MCP のツール `tap_screen` を足す。引数を確かめ、qata-agent を呼び、結果かエラーを返す | [qata-server.md](qata-server.md) |

二人の作業者には、契約が入ったあと、同時に振ってよい。qata-server は、契約のとおりに qata-agent のモックを立てて作れる。

## 契約

担当に振る前に、次を入れる（入れる時期は、リードの決まりの「一回りの流れ」の 3）。どれも足すだけで、今ある項目の名前・形・意味は変えない。qata-server のテストが突き合わせるエラーの `code`（`position_out_of_screen`）を足すので、0004 と同じく「一回りの流れ」の 3 の、契約のブランチから作業者を切らせる扱いになる。

### `contracts/schemas/screen-position.schema.json`（新しく足す）

* 画面の位置の JSON Schema（2020-12）。`type` は `object`、`properties` は `x`・`y`（どちらも `type: integer`、`minimum: 0`）、`required` は `["x", "y"]`、`additionalProperties: false`
* 説明（`description`）に、上の「画面の位置」の基準（`take_screenshot` の画像の画素で、左上が原点、`x` は右・`y` は下）を書く
* 上限（画像の幅と高さ）は、画面で変わるので、ここには書かない
* qata-agent の `openapi.yaml` から `$ref` で指す。qata-server の `mcp.md` も、形を写さずにこのファイルを指す

### `contracts/qata-agent/openapi.yaml`（パスを足す）

* `POST /tap`（`operationId`：`tap`）
  * 説明：座標で指した画面の位置を一つタップする（触れて、すぐ離す）。Windows のタッチの入力として送る。座標は `GET /screenshot` の画像の画素の位置。画面がロックされているときなど、入力が狙ったウィンドウに届かないときと、位置が画面の外のときは、タップせずにエラーにする
  * 要求の本文：`application/json`。`screen-position.schema.json` を指す（`{"x": <整数>, "y": <整数>}`）
  * `200`：タップした。本文は `application/json` の `{"x": <タップした x>, "y": <タップした y>}`（`screen-position.schema.json`）
  * `400`：`code` が `invalid_request`。本文が JSON でない・オブジェクトでない、`x` か `y` がない・整数でない・負の数、ほかの欄がある
  * `400`：`code` が `position_out_of_screen`。位置が、呼ばれたときの画面の外（画像の幅と高さの外、またはモニターのない所）。`detail` に、受け付ける範囲（画像の幅と高さ）を書く。モニターのない所のときは、その位置にモニターがないことも書く
  * `503`：`code` が `input_failed`。画面がロックされている、UAC の確認の画面が出ている、ログオフしている、このセッションが画面に出ていない、Windows がタッチの入力を受け付けなかった、タップする処理が待つ時間の上限までに終わらない。どれかは `detail` で分かる
  * エラーは、どれも Problem Details（`../schemas/problem.schema.json`）

### `contracts/qata-server/mcp.md`（ツールとエラーの code を足す）

* ツール `tap_screen` を足す
  * 説明（`description`）：「テスト対象の端末で、座標で指した画面の位置を一つタップする」という意味のことと、座標の基準（`take_screenshot` の画像の画素で、左上が `(0, 0)`、`x` は右・`y` は下）を書く
  * `inputSchema`：

    ```json
    {
      "type": "object",
      "properties": {
        "x": { "type": "integer", "minimum": 0 },
        "y": { "type": "integer", "minimum": 0 }
      },
      "required": ["x", "y"],
      "additionalProperties": false
    }
    ```

    `mcp.md` には「`inputSchema` は `contracts/schemas/screen-position.schema.json` と同じ」と書いて、そのファイルを指す
  * タップできたとき：`isError` は `false`。`content` に文字を一つ入れる。文字は「位置 (<x>, <y>) をタップした」
  * タップできなかったとき：今の決まりのとおり、`isError` を `true` にし、一行目に `code`、二行目から説明
* エラーの code の表に一行足す

  | `code` | どんなとき |
  | --- | --- |
  | `position_out_of_screen` | qata-agent が `position_out_of_screen` を返した（位置が画面の外）。qata-agent の `detail`（受け付ける範囲）を説明に入れる |

* エラーの code の表の `input_failed` の行は、意味を変えずに「`tap_screen` でも、qata-agent が `input_failed` を返したとき」と分かるようにする
* `agent_error` の行の後ろに、「`tap_screen` では、qata-agent が `input_failed`・`position_out_of_screen` 以外のエラーを返した、応答の形が契約と違う、など」と一文足す。`take_screenshot`・`press_key` での意味は変えない
* `invalid_arguments` は今の意味のまま、`tap_screen` で `x` か `y` がない・整数でない・負の数、ほかの引数があるときにも使う

## 受け入れ条件

### 対話できるデスクトップの画面がなくても確かめられるもの

qata-agent と qata-server を同じ端末で起動し、Claude Code（か MCP のクライアント）からツールを呼んで確かめる。qata-agent は `curl` などで直接呼んで確かめる。どれも、タップが起きない呼び出し（引数・本文の誤りと、qata-agent を止めた状態）だけで確かめる。人の前面のウィンドウに働きかけないため、正しい座標で qata-agent の `POST /tap` を呼ぶこと、qata-agent が動いている状態で `tap_screen` を正しい引数で呼ぶことはしない。

1. ツールの一覧（`tools/list`）に `tap_screen` があり、`inputSchema` が契約のとおり（`x`・`y` が必須の 0 以上の整数で、ほかの引数を受け付けない）。`take_screenshot`・`press_key` もそのままある
2. `tap_screen` を、`x` なし・`y` なし・負の数（`-1`）・整数でない値（`1.5`・`"10"`）・ほかの引数つきで呼ぶと、`isError` で一行目が `invalid_arguments` の結果が返る。qata-agent を止めた状態でも同じ結果になる（qata-agent を呼ばずに断る）
3. qata-agent を止めた状態で、`tap_screen` を正しい引数（`x: 0`・`y: 0`）で呼ぶと、`isError` で一行目が `agent_unreachable` の結果が返る
4. qata-agent の `POST /tap` を、JSON でない本文・`x` なし・負の数・整数でない値・ほかの欄つきで呼ぶと、`400` の `invalid_request` が Problem Details で返る
5. qata-agent の `GET /tap` は `405` の `method_not_allowed`、`/tap/` は `404` の `not_found` が返る
6. どんなときにどのエラーを返すかの一覧が、それぞれの作業者の PR の説明にある

### 対話できるデスクトップの画面で確かめるもの（人がいない間は実行せず、人が戻ってから実行する）

ロックしていないデスクトップ（実機でも VM でもよい）で、人が確かめる。リードは、人がいない間はこの確かめを実行せず、手順を `local/pending-checks.md` に残す。

7. メモ帳を開き、Claude Code から `take_screenshot` で撮り、画像の上でメモ帳のメニューの「ファイル」の位置を読んで `tap_screen` で呼ぶと、タップできた結果が返り、もう一度 `take_screenshot` で見ると「ファイル」のメニューが開いている
8. 同じくメモ帳で、本文の中の文字の間の位置をタップしてから `press_key` で `KeyA` を押すと、タップした位置に `a` が入る（IME を切った状態で）
9. `take_screenshot` の画像の幅と高さ以上の座標（`x` が幅と同じ、など）で `tap_screen` を呼ぶと、`isError` で一行目が `position_out_of_screen`、説明に受け付ける範囲が入った結果が返り、画面は何も変わらない
10. 画面をロックした状態で `tap_screen` を呼ぶと、`isError` で一行目が `input_failed`、説明に「画面がロックされている」が入った結果が返る。qata-agent の `POST /tap` を直接呼んだときも、`503` の `input_failed` が返る
11. （モニターを2枚以上つなげるとき）モニターごとに拡大率を変え（例：100% と 150%）、プライマリモニターでないモニターに置いたメモ帳で 7 と同じことをすると、同じく「ファイル」のメニューが開く。大きさの違うモニターを並べて、全モニターを合わせた四角の中でもどのモニターにも入らない所（隙間）があるときは、その位置で `tap_screen` を呼ぶと、`isError` で一行目が `position_out_of_screen`、説明に「その位置にモニターがない」ことが入った結果が返り、画面は何も変わらない
