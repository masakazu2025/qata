# rename_procedure

保存した手順の名前を直す。引数は `name`（今の名前）と `new_name`。手順とは何かは、[create_procedure](create_procedure.md) にある。

## よくあるエラー

ない名前を指すと `procedure_not_found` が返る。`new_name` の手順がもうあるときは `procedure_already_exists` が返り、どちらの手順も変わらない。どんなときにどのエラーが返るかは、[仕様書](../../spec/automation-server.md) の qata-server の「エラー」にある。

## 関係するツール

* [create_procedure](create_procedure.md)：手順を保存する
* [update_procedure](update_procedure.md)：説明と操作の並びを置き換える
