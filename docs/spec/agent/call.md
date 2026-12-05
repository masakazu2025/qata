# 機能の呼び出し

機能を一つ指定して、1 回実行する。実行が終わってから結果が返る。

## ユースケース

| 操作 | 呼び出し |
| --- | --- |
| 今の画面を確認する | `GET /screenshot` |
| 画面を確認しながら、一つずつ操作を進める | `GET /screenshot` → `POST /key-press` か `POST /tap` → `GET /screenshot` を、結果を見ながら順に呼ぶ |

## 呼び出し方

機能ごとのエンドポイントを呼び、引数があれば本文で送る。次は Enter キーを押す例。

リクエスト：

```
POST http://127.0.0.1:8000/key-press
```

```json
{
  "key": "Enter"
}
```

レスポンス（200 OK）：

```json
{
  "key": "Enter"
}
```

PowerShell では、本文をファイルに書いてから送る（PowerShell の版によって、引数の中の `"` の渡り方が違うため）。

```
'{"key": "Enter"}' | Set-Content $env:TEMP\key.json
curl.exe -s -i -X POST http://127.0.0.1:8000/key-press -H "Content-Type: application/json" --data-binary "@$env:TEMP\key.json"
```

| 機能 | エンドポイント | 仕様書 |
| --- | --- | --- |
| スクリーンショット | `GET /screenshot` | [リンク](functions/screenshot.md) |
| キー入力 | `POST /key-press` | [リンク](functions/press-key.md) |
| タップ | `POST /tap` | [リンク](functions/tap.md) |

## 例外処理

リクエストの誤りは [API の例外処理](api.md#例外処理)、機能を実行してからの失敗は各機能のページにある。

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| 呼び出す側が応答を待つのをやめても、始まった操作は中断しない | [ADR 0011](../../../apps/agent/docs/adr/0011-sync-and-async.md) | 次の操作の前にスクリーンショットで確認する | |
