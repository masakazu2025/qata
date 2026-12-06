# キー入力

人がキーボードのキーを 1 回押して離すのと同じ入力を、テスト対象の端末に送る。

* 入力は、そのとき操作中のウィンドウ（キーボードフォーカスのあるウィンドウ）に届く。qata-agent は、どのウィンドウに送るかを選ばない
* キーは、キーボード上の位置で指定する。入力される文字は、人がその位置のキーを押したときと同じく、端末のキーボードの配列・IME・NumLock で決まる

## ユースケース

| 操作 | 送るキー |
| --- | --- |
| ダイアログを確定する | `Enter` |
| 次の入力欄に移る | `Tab` |
| 画面を再読み込みする | `F5` |
| 英数字を 1 文字入力する（IME オフ） | `KeyA`・`Digit1` など |

## リクエストとレスポンス

[POST /call](../api.md) に、次のリクエストを送る。

```json
{
  "function": "press_key",
  "arguments": {
    "key": "Enter"
  }
}
```

押せたら、押したキー名が返る。

```json
{
  "function": "press_key",
  "result": {
    "key": "Enter"
  },
  "images": []
}
```

## 指定できるキー

`key` に、次のキー名を大文字・小文字を区別して渡す。名前は Web 標準の `KeyboardEvent.code` で、US 配列での位置を指す（厳密な一覧は [key-name.schema.json](../../../../contracts/schemas/key-name.schema.json)）。

| 種類 | キー名 |
| --- | --- |
| 英字 | `KeyA`〜`KeyZ` |
| 数字（上段） | `Digit0`〜`Digit9` |
| ファンクション | `F1`〜`F24` |
| テンキー | `Numpad0`〜`Numpad9`、`NumpadDecimal`・`NumpadAdd`・`NumpadSubtract`・`NumpadMultiply`・`NumpadDivide`・`NumpadEnter` |
| 編集 | `Enter`・`Tab`・`Space`・`Backspace`・`Escape`・`Insert`・`Delete` |
| 移動 | `Home`・`End`・`PageUp`・`PageDown`・`ArrowUp`・`ArrowDown`・`ArrowLeft`・`ArrowRight` |

## 例外処理

キー入力に固有のエラーは `input_failed`（HTTP 503）。リクエストの誤りなど、どの機能にも共通のエラーは [API](../api.md#エラー) にある。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| 画面がロックされている（UAC の確認画面を含む）、ログオフしている、別のユーザーに切り替わっている、RDP が切断されている | 入力しない | `input_failed` | どれに当たったかは `detail` で分かる |
| 前回のキー入力が、タイムアウトしたまま終わっていない | 入力しない | `input_failed` | |
| 入力が 5 秒以内に終わらない | 待つのをやめる | `input_failed` | |
| Windows が入力を受け付けなかった | 離す入力を送り直す | `input_failed` | |
| 画面の状態を確認できなかった | そのまま入力する | （成功） | ログに警告を出す |

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| 管理者権限で動いているウィンドウには、入力が届かないのに成功が返る | OS の仕様（UIPI） | 入力後にスクリーンショットで確認する | |
| タイムアウトで `input_failed` が返ったあと、入力が遅れて発生することがある | [ADR 0011](../../../../apps/agent/docs/adr/0011-sync-and-async.md)（実行中の入力は中断できない） | 次の操作の前にスクリーンショットで確認する | |
| Windows が入力を受け付けず `input_failed` が返ったとき、送り直しも失敗すると、キーが押されたままになる。以降の入力が意図と違う結果になる | OS の仕様 | 次の操作の前にスクリーンショットで確認する | |
| タイムアウトした入力がいつまでも終わらないと、qata-agent を再起動するまでキー入力が使えない | [ADR 0011](../../../../apps/agent/docs/adr/0011-sync-and-async.md) | qata-agent を再起動する | ほかの機能は使える |
| 入力される文字が、キーボードの配列・IME・NumLock で変わる。US 配列でない端末では、`KeyA` で `a` が入るとは限らない。NumLock オフでは、`Numpad1` が End になる | [ADR 0013](../../../../apps/agent/docs/adr/0013-key-scan-codes.md)（キーの位置で送る） | テスト端末を US 配列・NumLock オン・IME オフにそろえる | |
| `Enter` と `NumpadEnter` は同じ文字が入る。上段の数字とテンキーの数字も、入る文字は同じ | [ADR 0013](../../../../apps/agent/docs/adr/0013-key-scan-codes.md) | なし | キーそのものを見るアプリでは、別のキーとして区別される |
| 修飾キーとの同時押し（Ctrl+C など）、長押し、文字列の一括入力、表にないキー（記号・IME の切り替えなど）は送れない | 要件 0004 のやらないこと | なし | |
