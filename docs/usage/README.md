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
