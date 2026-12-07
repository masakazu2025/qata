# qata-agent の導入

テスト対象の Windows 端末に qata-agent を入れて起動し、スクリーンショットを撮れるところまで確かめる。

## 動作環境

| 項目 | 内容 |
| --- | --- |
| OS | Windows 8・Windows Server 2012 以降（制約事項は [仕様書](../spec/agent/README.md#制約事項とリスク)） |
| 画面 | 対話ログオンしたセッションのデスクトップ（サービスとしては動かない） |
| Python | 3.12 以降 |
| ツール | [uv](https://docs.astral.sh/uv/) |

## 導入

リポジトリの `apps/agent/` で、依存を入れる。

```
uv sync
```

## 起動

テストに使うユーザーでログオンし、ロックしていないデスクトップで起動する。引数と終了コードは [仕様書](../spec/agent/README.md#ワークフロー) にある。

```
uv run qata-agent
```

## 確かめ

別のターミナルから、同じ端末で `POST /call` を送る。応答の `result.data` に PNG が入っていれば導入できている。

```
curl.exe -s -X POST http://127.0.0.1:8101/call -H "Content-Type: application/json" -d "{\"function\":\"take_screenshot\"}"
```

失敗したときの `code` は [API](../spec/agent/api.md#エラー) と [スクリーンショット](../spec/agent/functions/screenshot.md#例外処理) にある。
