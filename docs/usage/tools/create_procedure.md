# create_procedure

手順を保存する。手順は、操作を並べて名前を付けたもので、qata-server に保存され、起動し直しても残る。手順の形は [仕様書](../../spec/automation-server.md) の「手順の形」にある。

手順のツールは七つある（`create_procedure`・[list_procedures](list_procedures.md)・[get_procedure](get_procedure.md)・[update_procedure](update_procedure.md)・[rename_procedure](rename_procedure.md)・[delete_procedure](delete_procedure.md)・[run_procedure](run_procedure.md)）。手順についての共通の説明は、このファイルにある。

## Claude Code への頼み方と呼ばれ方

メモ帳を開き、Claude Code で「メモ帳の本文をタップして a を入れ、画面を撮る手順を、『メモ帳に a を入れる』という名前で保存して」のように頼む。Claude Code が画面の位置を `take_screenshot` で読み、ツール `create_procedure` を、次のように呼ぶ。

```json
{
  "name": "メモ帳に a を入れる",
  "operations": [
    { "operation": "tap_screen", "arguments": { "x": 200, "y": 300 } },
    { "operation": "press_key", "arguments": { "key": "KeyA" } },
    { "operation": "take_screenshot", "arguments": {} }
  ]
}
```

## よくあるエラー

同じ名前の手順は作れない（`procedure_already_exists`）。保存するときに形や操作の引数が誤っていると、保存せず `invalid_arguments` が返り、操作の誤りは何番目かが分かる。どんなときにどのエラーが返るかは、[仕様書](../../spec/automation-server.md) の qata-server の「エラー」にある。

## 関係するツール

* [run_procedure](run_procedure.md)：保存した手順を再生する
* [list_procedures](list_procedures.md)・[get_procedure](get_procedure.md)・[update_procedure](update_procedure.md)・[rename_procedure](rename_procedure.md)・[delete_procedure](delete_procedure.md)：保存した手順を扱う
* [take_screenshot](take_screenshot.md)・[press_key](press_key.md)・[tap_screen](tap_screen.md)：手順に並べられる操作
