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
