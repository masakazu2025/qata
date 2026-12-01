# update_procedure

保存した手順の説明と操作の並びを置き換える。引数は `create_procedure` と同じで、一部だけは直せない。手順とは何かは、[create_procedure](create_procedure.md) にある。

## よくあるエラー

ない名前を指すと `procedure_not_found` が返る。保存するときに形や操作の引数が誤っていると、保存せず `invalid_arguments` が返り、操作の誤りは何番目かが分かる。どんなときにどのエラーが返るかは、[仕様書](../../spec/automation-server.md) の qata-server の「エラー」にある。

## 関係するツール

* [create_procedure](create_procedure.md)：手順を保存する
* [rename_procedure](rename_procedure.md)：名前を直す
* [run_procedure](run_procedure.md)：保存した手順を再生する
