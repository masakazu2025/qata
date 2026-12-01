# 利用手順書

機能ごとの使い方。

## スクリーンショットを撮る（qata-agent）

qata-agent を起動しておく（[導入手順書](../install/README.md)）。

### ブラウザで撮る

1. qata-agent と同じ端末のブラウザで、`http://127.0.0.1:8000/docs` を開く
2. `GET /screenshot` を開き、「Try it out」を押す
3. 「Execute」を押す。撮ったスクリーンショットが表示される

### コマンドで撮る

```
curl -o screenshot.png http://127.0.0.1:8000/screenshot
```

撮れなかったときは、エラーが返る。どんなときにどのエラーが返るかは、[仕様書](../spec/automation.md) の qata-agent の「エラー」にある。

## Claude Code から画面を見る（qata-server）

qata-agent と qata-server を起動し、Claude Code に qata-server を登録しておく（[導入手順書](../install/README.md)）。

1. Claude Code で、「画面を見て、何が表示されているか教えて」のように頼む
2. Claude Code がツール `take_screenshot` を呼び、テスト対象の端末の画面を見て答える

撮れなかったときは、Claude Code にエラーが返る。どんなときにどのエラーが返るかは、[仕様書](../spec/automation-server.md) の qata-server の「エラー」にある。画面がロックされているときは撮れないので、ロックを解いてから頼み直す。「前に撮り始めた処理が、10 秒を過ぎてもまだ終わっていない」というエラーが続くときは、qata-agent を起動し直す。

## キーを一つ押す（qata-agent）

qata-agent を起動しておく（[導入手順書](../install/README.md)）。キーは、そのときキーボードのフォーカスがあるところに届く。名前は [仕様書](../spec/automation.md) の「キーの名前」にある。

PowerShell から呼ぶときは、本文をファイルに書いてから送る。

```
'{"key": "KeyA"}' | Set-Content $env:TEMP\key.json
curl.exe -s -i -X POST http://127.0.0.1:8000/key-press -H "Content-Type: application/json" --data-binary "@$env:TEMP\key.json"
```

押せたときは `200` で `{"key": "KeyA"}` が返る。画面がロックされているときは、押さずに `input_failed` を返すので、ロックを解いてから呼び直す。名前が誤っているときは `invalid_request` を返す。どんなときにどのエラーが返るかは、[仕様書](../spec/automation.md) の qata-agent の「エラー」にある。

押したあとに画面が変わったかは、「スクリーンショットを撮る」の手順で撮って確かめる。

## Claude Code からキーを押す（qata-server）

qata-agent と qata-server を起動し、Claude Code に qata-server を登録しておく。

1. メモ帳などを前面に出し、Claude Code で「a を入力して」のように頼む
2. Claude Code がツール `press_key` を、`{"key": "KeyA"}` のように呼ぶ
3. 続けて `take_screenshot` を呼び、画面が変わったかを見て答える

押せなかったときは、Claude Code にエラーが返る。画面がロックされているとき（`input_failed`）は、ロックを解いてから頼み直す。`agent_timeout` が返ったときは、キーが押されたか分からない。`take_screenshot` で確かめてから、押し直す。どんなときにどのエラーが返るかは、[仕様書](../spec/automation-server.md) の qata-server の「エラー」にある。

## 画面の位置を一つタップする（qata-agent）

qata-agent を起動しておく（[導入手順書](../install/README.md)）。タップは、その位置に表示されているものに届く。位置は、「スクリーンショットを撮る」の手順で撮った画像の画素の位置で指す。左上が `(0, 0)`、`x` は右・`y` は下。画像を縮めずに、実際の画素で数える。

PowerShell から呼ぶときは、本文をファイルに書いてから送る。

```
'{"x": 120, "y": 45}' | Set-Content $env:TEMP\tap.json
curl.exe -s -i -X POST http://127.0.0.1:8000/tap -H "Content-Type: application/json" --data-binary "@$env:TEMP\tap.json"
```

タップできたときは `200` で `{"x": 120, "y": 45}` が返る。画面がロックされているときは、タップせずに `input_failed` を返すので、ロックを解いてから呼び直す。位置が画像の外のときは `position_out_of_screen` を返し、受け付ける範囲が `detail` に入る。本文が誤っているときは `invalid_request` を返す。どんなときにどのエラーが返るかは、[仕様書](../spec/automation.md) の qata-agent の「エラー」にある。

タップしたあとに画面が変わったかは、「スクリーンショットを撮る」の手順で撮って確かめる。

## Claude Code から画面の位置をタップする（qata-server）

qata-agent と qata-server を起動し、Claude Code に qata-server を登録しておく。

1. Claude Code で、「画面を見て、〇〇のボタンを押して」のように頼む
2. Claude Code がツール `take_screenshot` で画面を撮り、押したいところの位置を画像から読む
3. Claude Code がツール `tap_screen` を、`{"x": 120, "y": 45}` のように呼ぶ
4. 続けて `take_screenshot` を呼び、画面が変わったかを見て答える

タップできなかったときは、Claude Code にエラーが返る。画面がロックされているとき（`input_failed`）は、ロックを解いてから頼み直す。位置が画面の外のとき（`position_out_of_screen`）は、撮った画像の幅と高さの内側の位置で頼み直す。`agent_timeout` が返ったときは、タップされたか分からない。`take_screenshot` で確かめてから、タップし直す。どんなときにどのエラーが返るかは、[仕様書](../spec/automation-server.md) の qata-server の「エラー」にある。

## 手順を保存して再生する（qata-server）

qata-agent と qata-server を起動し、Claude Code に qata-server を登録しておく（[導入手順書](../install/README.md)）。手順は、操作を並べて名前を付けたもので、qata-server に保存され、起動し直しても残る。手順の形は [仕様書](../spec/automation-server.md) の「手順の形」にある。

1. メモ帳を開き、Claude Code で「メモ帳の本文をタップして a を入れ、画面を撮る手順を、『メモ帳に a を入れる』という名前で保存して」のように頼む。Claude Code が画面の位置を `take_screenshot` で読み、ツール `create_procedure` を、次のように呼ぶ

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

2. 「『メモ帳に a を入れる』を再生して」と頼む。Claude Code がツール `run_procedure` を、`{"name": "メモ帳に a を入れる"}` で呼ぶ。中の操作が先頭から順に実行され、「手順 メモ帳に a を入れる を再生した（操作 3 個）」と、手順の中で撮った画像が撮った順に返る

そのほかのツールで、保存した手順を扱える。

| したいこと | ツール |
| --- | --- |
| 保存した手順を一覧する | `list_procedures` |
| 中身を読む | `get_procedure`（`name`） |
| 説明と操作の並びを置き換える | `update_procedure`（`create_procedure` と同じ引数。一部だけは直せない） |
| 名前を直す | `rename_procedure`（`name`・`new_name`） |
| 消す | `delete_procedure`（`name`） |

同じ名前の手順は作れない（`procedure_already_exists`）。ない名前を指すと `procedure_not_found` が返る。保存するときに形や操作の引数が誤っていると、保存せず `invalid_arguments` が返り、操作の誤りは何番目かが分かる。

再生の途中で操作が失敗すると、そこで止まり、残りは実行しない。`procedure_step_failed` が返り、何番目のどの操作で、どの `code` で止まったかが分かる（画像は返らない）。実行済みの操作は元に戻らない。画面がロックされているとき（元の `code` が `input_failed`）は、ロックを解いてから再生し直す。`agent_timeout` で止まったときは、その操作が実行されたか分からない。`take_screenshot` で確かめてから、再生し直す。再生している間は、ほかの呼び出しをしない（操作が混ざる）。どんなときにどのエラーが返るかは、[仕様書](../spec/automation-server.md) の qata-server の「エラー」にある。
