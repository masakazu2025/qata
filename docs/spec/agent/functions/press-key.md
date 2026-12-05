# キー入力

人がキーボードのキーを 1 回押して離すのと同じ入力を、テスト対象の端末に送る。

* 入力は、そのとき操作中のウィンドウ（キーボードフォーカスのあるウィンドウ）に届く。qata-agent は、どのウィンドウに送るかを選ばず、前面にも出さない
* キーは、キーボード上の位置で指定する。入力される文字は、人がその位置のキーを押したときと同じく、端末のキーボードの配列・IME・NumLock で決まる

## ユースケース

| 操作 | 送るキー |
| --- | --- |
| ダイアログを確定する | `Enter` |
| 次の入力欄に移る | `Tab` |
| 画面を再読み込みする | `F5` |
| 英数字を 1 文字入力する（IME オフ） | `KeyA`・`Digit1` など |

## 呼び出し方

```
POST http://127.0.0.1:8000/key-press
```

```json
{
  "key": "Enter"
}
```

押せたら `200` と、押したキー名が返る。

```json
{
  "key": "Enter"
}
```

## 引数の詳細

| 引数 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| `key` | 文字列 | ○ | 次のキー名のどれか。大文字と小文字を区別する |

名前は Web 標準の `KeyboardEvent.code` で、US 配列での位置を指す（厳密な一覧は [key-name.schema.json](../../../../contracts/schemas/key-name.schema.json)）。

| 種類 | キー名 |
| --- | --- |
| 英字 | `KeyA`〜`KeyZ` |
| 数字（上段） | `Digit0`〜`Digit9` |
| ファンクション | `F1`〜`F24` |
| テンキー | `Numpad0`〜`Numpad9`、`NumpadDecimal`・`NumpadAdd`・`NumpadSubtract`・`NumpadMultiply`・`NumpadDivide`・`NumpadEnter` |
| 編集 | `Enter`・`Tab`・`Space`・`Backspace`・`Escape`・`Insert`・`Delete` |
| 移動 | `Home`・`End`・`PageUp`・`PageDown`・`ArrowUp`・`ArrowDown`・`ArrowLeft`・`ArrowRight` |

## 例外処理

本文の誤りは [API の例外処理](../api.md#例外処理)にあり、次の二つがこの機能の `invalid_request`。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| `key` がない、文字列でない | 入力しない | `invalid_request` | |
| `key` が上の一覧にない（`Ctrl`、`keya`、空の文字列など） | 入力しない | `invalid_request` | |

本文が正しければ、次を上から順に確認する。失敗は `input_failed`（HTTP 503）で、`detail` は「キーを押せなかった: 」で始まる。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| 前のキー入力が、タイムアウトしたまま終わっていない | 入力せず、すぐ返す | `input_failed` | `detail` は「前に押し始めた処理が、5 秒を過ぎてもまだ終わっていない」 |
| 入力が 5 秒以内に終わらない | 待つのをやめる | `input_failed` | `detail` は「押す処理が 5 秒のうちに終わらなかった（あとで押されることがある）」 |
| ログオフしている | 入力しない | `input_failed` | `detail` に「ログオフしている」 |
| このセッションが画面に出ていない（ユーザーの切り替え、リモートデスクトップの切断） | 入力しない | `input_failed` | `detail` に「このセッションが画面に出ていない」 |
| 画面がロックされている（ロック画面・サインイン画面） | 入力しない | `input_failed` | `detail` に「画面がロックされている」 |
| 画面の状態を確認できなかった | 失敗にせず、次に進む | （成功） | ログに警告を出す |
| Windows でない | 入力しない | `input_failed` | |
| Windows が入力を一つも受け付けなかった | 送り直さない | `input_failed` | `detail` に受け付けた件数と Windows のエラー番号 |
| 押す入力だけが受け付けられた | 離す入力をもう一度送る | `input_failed` | 同上。キーは一度押されている |
| 入力を送る呼び出しが失敗した | 入力できたとは扱わず、離す入力は送らない | `input_failed` | `detail` に OS の側の失敗の内容 |

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| 管理者権限で動いているウィンドウには、入力が届かないのに成功が返る | OS の仕様（[キー入力の送信](../../../../apps/agent/docs/os-boundary.md#sendinput)） | 入力後にスクリーンショットで確認する | |
| タイムアウトで `input_failed` が返ったあと、入力が遅れて発生することがある | [ADR 0011](../../../../apps/agent/docs/adr/0011-sync-and-async.md)（実行中の入力は中断できない） | 次の操作の前にスクリーンショットで確認する | |
| `input_failed` が返っても、キーが一度押されていることがある（押す入力だけが受け付けられた場合）。呼び直すと 2 回押される | OS の仕様（[キー入力の送信](../../../../apps/agent/docs/os-boundary.md#sendinput)） | 呼び直す前にスクリーンショットで確認する | |
| 離す入力の送り直しも失敗すると、キーが押されたままになる。以降の入力が意図と違う結果になる | OS の仕様（[キー入力の送信](../../../../apps/agent/docs/os-boundary.md#sendinput)） | 端末のキーボードで、そのキーを一度押して離す | ログに警告を出す |
| すでに押されているキー（Shift・Ctrl など）は離さずに送るので、組み合わせの入力になる | OS の仕様（[キー入力の送信](../../../../apps/agent/docs/os-boundary.md#sendinput)） | テストの間は、端末のキーボードに触れない | |
| タイムアウトした入力がいつまでも終わらないと、qata-agent を再起動するまでキー入力が使えない | [ADR 0011](../../../../apps/agent/docs/adr/0011-sync-and-async.md) | qata-agent を再起動する | ほかの機能は使える |
| 入力される文字が、キーボードの配列・IME・NumLock で変わる。US 配列でない端末では、`KeyA` で `a` が入るとは限らない。NumLock オフでは、`Numpad1` が End になる | [ADR 0013](../../../../apps/agent/docs/adr/0013-key-scan-codes.md)（キーの位置で送る） | テストの端末の配列・NumLock・IME の状態をそろえる | |
| `Enter` と `NumpadEnter` は同じ文字が入る。上段の数字とテンキーの数字も、入る文字は同じ | [ADR 0013](../../../../apps/agent/docs/adr/0013-key-scan-codes.md) | なし | キーそのものを見るアプリでは、別のキーとして区別される |
| `F13`〜`F24` は、送れても扱わないアプリが多い | [ADR 0013](../../../../apps/agent/docs/adr/0013-key-scan-codes.md) | なし | |
| 修飾キーとの同時押し（Ctrl+C など）、長押し、文字列の一括入力、一覧にないキー（記号、IME の切り替えなど）は送れない | [要件 0004 の対象外](../../../../requirements/0004-key-press/qata-agent.md) | なし | |
