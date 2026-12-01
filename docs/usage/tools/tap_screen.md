# tap_screen

画面の位置を一つタップする。タップは、その位置に表示されているものに届く。位置は、`take_screenshot` で撮った画像の画素の位置で指す。左上が `(0, 0)`、`x` は右・`y` は下。画像を縮めずに、実際の画素で数える。

## Claude Code への頼み方と呼ばれ方

1. Claude Code で、「画面を見て、〇〇のボタンを押して」のように頼む
2. Claude Code がツール `take_screenshot` で画面を撮り、押したいところの位置を画像から読む
3. Claude Code がツール `tap_screen` を、`{"x": 120, "y": 45}` のように呼ぶ
4. 続けて `take_screenshot` を呼び、画面が変わったかを見て答える

## よくあるエラー

タップできなかったときは、Claude Code にエラーが返る。画面がロックされているとき（`input_failed`）は、ロックを解いてから頼み直す。位置が画面の外のとき（`position_out_of_screen`）は、撮った画像の幅と高さの内側の位置で頼み直す。`agent_timeout` が返ったときは、タップされたか分からない。`take_screenshot` で確かめてから、タップし直す。どんなときにどのエラーが返るかは、[仕様書](../../spec/automation-server.md) の qata-server の「エラー」にある。

## 関係するツール

* [take_screenshot](take_screenshot.md)：位置を読む画像を撮り、タップしたあとに画面が変わったかを確かめる
* [create_procedure](create_procedure.md)：このツールを操作の一つとして、手順に並べられる
