# run_procedure

保存した手順を再生する。中の操作が先頭から順に実行される。手順とは何かは、[create_procedure](create_procedure.md) にある。

## Claude Code への頼み方と呼ばれ方

「『メモ帳に a を入れる』を再生して」と頼む。Claude Code がツール `run_procedure` を、`{"name": "メモ帳に a を入れる"}` で呼ぶ。

## 返るもの

「手順 メモ帳に a を入れる を再生した（操作 3 個）」と、手順の中で撮った画像が撮った順に返る。

## よくあるエラー

ない名前を指すと `procedure_not_found` が返る。再生の途中で操作が失敗すると、そこで止まり、残りは実行しない。`procedure_step_failed` が返り、何番目のどの操作で、どの `code` で止まったかが分かる（画像は返らない）。実行済みの操作は元に戻らない。画面がロックされているとき（元の `code` が `input_failed`）は、ロックを解いてから再生し直す。`agent_timeout` で止まったときは、その操作が実行されたか分からない。`take_screenshot` で確かめてから、再生し直す。再生している間は、ほかの呼び出しをしない（操作が混ざる）。どんなときにどのエラーが返るかは、[仕様書](../../spec/automation-server.md) の qata-server の「エラー」にある。

## 関係するツール

* [create_procedure](create_procedure.md)：再生する手順を保存する
