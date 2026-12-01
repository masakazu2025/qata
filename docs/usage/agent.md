# qata-agent を直に呼ぶ

Claude Code を使わずに、qata-agent を直に呼んで試すための使い方。どれも、qata-agent を起動しておく（[導入手順書](../install/README.md)）。どんなときにどのエラーが返るかは、[仕様書](../spec/automation.md) の qata-agent の「エラー」にある。

## スクリーンショットを撮る

### ブラウザで撮る

1. qata-agent と同じ端末のブラウザで、`http://127.0.0.1:8000/docs` を開く
2. `GET /screenshot` を開き、「Try it out」を押す
3. 「Execute」を押す。撮ったスクリーンショットが表示される

### コマンドで撮る

```
curl -o screenshot.png http://127.0.0.1:8000/screenshot
```

撮れなかったときは、エラーが返る。

## キーを一つ押す

キーは、そのときキーボードのフォーカスがあるところに届く。名前は [仕様書](../spec/automation.md) の「キーの名前」にある。

PowerShell から呼ぶときは、本文をファイルに書いてから送る。

```
'{"key": "KeyA"}' | Set-Content $env:TEMP\key.json
curl.exe -s -i -X POST http://127.0.0.1:8000/key-press -H "Content-Type: application/json" --data-binary "@$env:TEMP\key.json"
```

押せたときは `200` で `{"key": "KeyA"}` が返る。画面がロックされているときは、押さずに `input_failed` を返すので、ロックを解いてから呼び直す。名前が誤っているときは `invalid_request` を返す。

押したあとに画面が変わったかは、「スクリーンショットを撮る」の手順で撮って確かめる。

## 画面の位置を一つタップする

タップは、その位置に表示されているものに届く。位置は、「スクリーンショットを撮る」の手順で撮った画像の画素の位置で指す。左上が `(0, 0)`、`x` は右・`y` は下。画像を縮めずに、実際の画素で数える。

PowerShell から呼ぶときは、本文をファイルに書いてから送る。

```
'{"x": 120, "y": 45}' | Set-Content $env:TEMP\tap.json
curl.exe -s -i -X POST http://127.0.0.1:8000/tap -H "Content-Type: application/json" --data-binary "@$env:TEMP\tap.json"
```

タップできたときは `200` で `{"x": 120, "y": 45}` が返る。画面がロックされているときは、タップせずに `input_failed` を返すので、ロックを解いてから呼び直す。位置が画像の外のときは `position_out_of_screen` を返し、受け付ける範囲が `detail` に入る。本文が誤っているときは `invalid_request` を返す。

タップしたあとに画面が変わったかは、「スクリーンショットを撮る」の手順で撮って確かめる。
