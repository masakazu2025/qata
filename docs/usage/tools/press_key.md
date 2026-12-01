# press_key

キーを一つ押す。キーは、そのときキーボードのフォーカスがあるところに届く。キーの名前は [仕様書](../../spec/automation.md) の「キーの名前」にある。

## Claude Code への頼み方と呼ばれ方

1. メモ帳などを前面に出し、Claude Code で「a を入力して」のように頼む
2. Claude Code がツール `press_key` を、`{"key": "KeyA"}` のように呼ぶ
3. 続けて `take_screenshot` を呼び、画面が変わったかを見て答える

## よくあるエラー

押せなかったときは、Claude Code にエラーが返る。画面がロックされているとき（`input_failed`）は、ロックを解いてから頼み直す。`agent_timeout` が返ったときは、キーが押されたか分からない。`take_screenshot` で確かめてから、押し直す。どんなときにどのエラーが返るかは、[仕様書](../../spec/automation-server.md) の qata-server の「エラー」にある。

## 関係するツール

* [take_screenshot](take_screenshot.md)：押したあとに画面が変わったかを確かめる
* [create_procedure](create_procedure.md)：このツールを操作の一つとして、手順に並べられる
