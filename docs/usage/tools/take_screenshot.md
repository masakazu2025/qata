# take_screenshot

テスト対象の端末の画面を撮り、Claude Code に画像で返す。

## Claude Code への頼み方と呼ばれ方

1. Claude Code で、「画面を見て、何が表示されているか教えて」のように頼む
2. Claude Code がツール `take_screenshot` を呼び、テスト対象の端末の画面を見て答える

## よくあるエラー

撮れなかったときは、Claude Code にエラーが返る。どんなときにどのエラーが返るかは、[仕様書](../../spec/automation-server.md) の qata-server の「エラー」にある。画面がロックされているときは撮れないので、ロックを解いてから頼み直す。「前に撮り始めた処理が、10 秒を過ぎてもまだ終わっていない」というエラーが続くときは、qata-agent を起動し直す。

## 関係するツール

* [press_key](press_key.md)・[tap_screen](tap_screen.md)：操作したあとに画面が変わったかを、このツールで撮って確かめる
