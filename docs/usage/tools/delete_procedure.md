# delete_procedure

保存した手順を消す。引数は `name`。手順とは何かは、[create_procedure](create_procedure.md) にある。

## よくあるエラー

ない名前を指すと `procedure_not_found` が返る。どんなときにどのエラーが返るかは、[仕様書](../../spec/automation-server.md) の qata-server の「エラー」にある。

## 関係するツール

* [create_procedure](create_procedure.md)：手順を保存する
* [list_procedures](list_procedures.md)：保存した手順を一覧する
