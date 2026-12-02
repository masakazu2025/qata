# 要件の候補

次の要件を決めるときに、ここから拾う。要件に入れたら、入れた先を書いて残す。

## 要件に入れたもの

| 候補 | 出どころ | 入れた先 |
| --- | --- | --- |
| 画面がロックされているときや、ログオフしているときは、黒い画像を返さず、エラー（`screenshot_failed`）を返す | [0001 の質問2](0001-screenshot/delivery.md#まとめた質問) | [0002](0002-mcp-screenshot/README.md) |
| ideas/0001-legacy-app-testing/steps.md の残りの「道具」を「ツール」に、新しい軸の「口：」を「インターフェース：」に直す。アイディアの README の「今の qata との関係」の表の「道具」も | #59 のレビューの「軽い」の 5 | [0005](0005-tap/README.md) の PR で直した |

## まだ入れる先を決めていない

| 候補 | 出どころ |
| --- | --- |
| ほかの端末から agent を呼べるようにする（認証と一緒に） | [0001](0001-screenshot/README.md) のやらないこと |
| 一つのウィンドウや、一部の範囲だけを撮る | [0001](0001-screenshot/README.md) のやらないこと |
| agent の README の契約へのリンクを、パッケージとして配っても切れない形にする（今は `../../contracts/` の相対パス） | #16 のレビュー AI の指摘 |
| `apps/agent` だけを取り出してテストを回したとき、契約が見つからないことが分かるエラーで落とす | #16 のレビュー AI の指摘 |
| 同時に呼ぶ数の上限。qata-agent の撮る処理は、呼ばれるたびに新しいスレッドで撮るので、今は同時に呼ばれたときのスレッドの数に上限がない（qata-server の `take_screenshot` も数を絞らない） | #38 のレビュアーの「振り返りに回す」 |
| 修飾キー（Shift・Ctrl・Alt・Windows キー）と組み合わせて押す（Ctrl+C など） | [0004](0004-key-press/README.md) の対象外 |
| 文字列をまとめて入力する | [0004](0004-key-press/README.md) の対象外 |
| キーを押し続ける・押す時間を決める | [0004](0004-key-press/README.md) の対象外 |
| 押せるキーの一覧に足す（記号のキー：`Minus`・`Equal`・`Comma`・`Period`・`Slash`・`Semicolon`・`Quote`・`Backquote`・`Backslash`・`BracketLeft`・`BracketRight`・`IntlRo`・`IntlYen`、`ContextMenu`、CapsLock・NumLock などの切り替えのキー、IME のキー、PrintScreen など） | [0004](0004-key-press/README.md) の対象外 |
| 長押し・ダブルタップ・ドラッグ・スワイプ・何本かの指で同時に触れる | [0005](0005-tap/README.md) の対象外 |
| マウスの操作（クリック・右クリック・ホイール・カーソルを動かすだけ） | [0005](0005-tap/README.md) の対象外 |
| `take_screenshot` の画像を縮めて見る呼ぶ側（Claude Code など）のために、縮めた画像の位置から元の画素の位置に直す（縮めた画像と倍率を返す、など） | [0005](0005-tap/README.md) の対象外 |
| 再生を途中で止める（取り消す）。再生の全体にかける時間の上限 | [0006](0006-procedures/README.md) の対象外 |
| 手順の版（直す前の中身を残す）。手順をファイルに書き出す・読み込む | [0006](0006-procedures/README.md) の対象外 |
| 一つずつのツール（`take_screenshot`・`press_key`・`tap_screen`）が動いている間に、ほかのツールや手順の再生を断る（今は、断るのは手順の再生中だけ） | [0007](0007-wait-and-busy/README.md) の対象外 |
| 手順で渡した値（キー・位置）を、qata-agent の側のログにも残さない（今は qata-server の説明とログだけに出さない。文字の入力のような操作に広げる前に決める。qata-agent と契約の話） | [0009](0009-procedure-values/README.md) の PR #98 のレビューの「振り返りに回す」 |
| 同時の保存の確かめのテストを、確かめと保存の間に別の直しが入る順番を作る形にする（VAL-SAVE-04。今は順番待ちを外しても通ることがある） | PR #98 のレビューの「軽い」 |
| テストの、同じ行に理由のない lint の外しに、理由を書く（`apps/agent/tests/` の 2 件と `apps/server/tests/` の 14 件。CI の code-size の知らせで行が出る） | PR #99 の決まりのレビュー |
| `apps/agent/pyproject.toml` の markers の説明と `apps/agent/README.md` の「本物の画面」「印」を、用語集の言い方（対話できるデスクトップの画面・マーカー）にする | PR #99 の決まりのレビュー |
| 今どの手順を再生しているか（MCP の再生も含めて）を、qata-web の画面に出し続ける（今は、断られたときの `procedure_running` の説明で分かるだけ） | [0010](0010-web-view-run/README.md) の対象外 |
| 手順の再生が途中で止まったときに、それまでに撮った画像も返す（今は MCP も REST も、止まったときは画像を返さない） | [0010](0010-web-view-run/README.md) の対象外 |
| qata-web で、撮った画像を実寸で見る・拡大する・画像の上の位置を読む | [0010](0010-web-view-run/README.md) の対象外 |
| テストするアプリのウィンドウを前面に出す操作、または画面から再生を始める前に待つ時間を置くこと（今は、ブラウザと同じ端末で再生すると、キーが前面のブラウザに届きうる。手順の初めにタップを置いて避ける） | [0010](0010-web-view-run/README.md) の対象外 |
| 名前が `.`・`..` の手順を、qata-web と REST で扱えるようにする（URL のパスで読み替えられるため。名前の決まりで断るか、パスで名前を指さない形にするか） | [0010](0010-web-view-run/README.md) の対象外 |
