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

撮れなかったときは、エラーが返る。どんなときにどのエラーが返るかは、[仕様書](../spec/README.md) の「エラー」にある。

## Claude Code から画面を見る（qata-server）

qata-agent と qata-server を起動し、Claude Code に qata-server を登録しておく（[導入手順書](../install/README.md)）。

1. Claude Code で、「画面を見て、何が表示されているか教えて」のように頼む
2. Claude Code がツール `take_screenshot` を呼び、テスト対象の端末の画面を見て答える

撮れなかったときは、Claude Code にエラーが返る。どんなときにどのエラーが返るかは、[仕様書](../spec/README.md) の qata-server の「エラー」にある。画面がロックされているときは撮れないので、ロックを解いてから頼み直す。「前に撮り始めた処理が、10 秒を過ぎてもまだ終わっていない」というエラーが続くときは、qata-agent を起動し直す。

## キーを一つ押す（qata-agent）

qata-agent を起動しておく（[導入手順書](../install/README.md)）。キーは、そのときキーボードのフォーカスがあるところに届く。名前は [仕様書](../spec/README.md) の「キーの名前」にある。

PowerShell から呼ぶときは、本文をファイルに書いてから送る。

```
'{"key": "KeyA"}' | Set-Content $env:TEMP\key.json
curl.exe -s -i -X POST http://127.0.0.1:8000/key-press -H "Content-Type: application/json" --data-binary "@$env:TEMP\key.json"
```

押せたときは `200` で `{"key": "KeyA"}` が返る。画面がロックされているときは、押さずに `input_failed` を返すので、ロックを解いてから呼び直す。名前が誤っているときは `invalid_request` を返す。どんなときにどのエラーが返るかは、[仕様書](../spec/README.md) の qata-agent の「エラー」にある。

押したあとに画面が変わったかは、「スクリーンショットを撮る」の手順で撮って確かめる。

## Claude Code からキーを押す（qata-server）

qata-agent と qata-server を起動し、Claude Code に qata-server を登録しておく。

1. メモ帳などを前面に出し、Claude Code で「a を入力して」のように頼む
2. Claude Code がツール `press_key` を、`{"key": "KeyA"}` のように呼ぶ
3. 続けて `take_screenshot` を呼び、画面が変わったかを見て答える

押せなかったときは、Claude Code にエラーが返る。画面がロックされているとき（`input_failed`）は、ロックを解いてから頼み直す。`agent_timeout` が返ったときは、キーが押されたか分からない。`take_screenshot` で確かめてから、押し直す。どんなときにどのエラーが返るかは、[仕様書](../spec/README.md) の qata-server の「エラー」にある。
