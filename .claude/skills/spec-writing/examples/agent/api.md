# API

qata-agent の HTTP API。待ち受けるのは `http://127.0.0.1:8000`（ポートは起動時に変更できる）。

| エンドポイント | 内容 |
| --- | --- |
| `POST /call` | 機能を一つ、1 回実行して結果を返す |
| `POST /scenario`（予定） | シナリオの再生を始める |
| `GET /scenario`（予定） | シナリオの再生の状況と、終わった手順の結果を返す |
| `DELETE /scenario`（予定） | シナリオの再生を止める |

## POST /call

機能名と引数を送ると、その機能を 1 回実行し、終わってから結果を返す。

リクエスト：

```json
{
  "function": "<機能名>",
  "arguments": {
    "<引数名>": "<値>"
  }
}
```

| フィールド | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| function | string | ○ | 機能名 |
| arguments | object | | 機能の引数。省略すると `{}` |

レスポンス（200 OK）：

```json
{
  "function": "<機能名>",
  "result": {
    "<結果の項目>": "<値>"
  },
  "images": [
    {
      "media_type": "image/png",
      "data": "<PNG を base64 にしたもの>"
    }
  ]
}
```

| フィールド | 型 | 説明 |
| --- | --- | --- |
| function | string | 実行した機能名 |
| result | object | 機能の結果 |
| images | array | キャプチャした画像（0 個以上） |

使い方の例は [機能の呼び出し](call.md)、機能名・引数・結果は各機能のページにある。

| 機能 | 機能名 |
| --- | --- |
| [スクリーンショット](functions/screenshot.md) | `take_screenshot` |
| [キー入力](functions/press-key.md) | `press_key` |
| [タップ](functions/tap.md) | `tap_screen` |

## シナリオ（予定）

まだ実装していない。形はすべて仮。`POST /scenario` は、再生の終了を待たずに 202 を返す。`DELETE /scenario` は、再生を止めて `GET /scenario` と同じ形を返す。

`POST /scenario` のリクエスト：

```json
{
  "steps": [
    {
      "function": "<機能名>",
      "arguments": {
        "<引数名>": "<値>"
      }
    }
  ]
}
```

| フィールド | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| steps | array | ○ | 手順の並び。1 個以上 |
| steps[].function | string | ○ | 機能名 |
| steps[].arguments | object | | 機能の引数。省略すると `{}` |

`GET /scenario` のレスポンス：

```json
{
  "status": "<再生の状況>",
  "steps": [
    {
      "function": "<機能名>",
      "status": "<手順の状況>",
      "result": {},
      "images": [],
      "error": {
        "code": "<code>",
        "detail": "<詳細>"
      }
    }
  ]
}
```

| フィールド | 型 | 説明 |
| --- | --- | --- |
| status | string | 再生の状況 |
| steps[].status | string | 手順の状況 |
| steps[].result・images | | 成功した手順の結果。`POST /call` のレスポンスと同じ |
| steps[].error | object | 失敗した手順のエラー |

状況の値、リクエストとレスポンスの例、再生の振る舞いは [シナリオ](scenario.md) にある。

## エラー

エラーは `application/problem+json`（RFC 9457 に `code` を追加した形）で返る。`code` で判別する。

```json
{
  "type": "about:blank",
  "title": "Function not found",
  "status": 400,
  "code": "function_not_found",
  "detail": "呼び出せる機能: take_screenshot, press_key, tap_screen"
}
```

どの機能にも共通の `code`：

| `code` | HTTP | 意味 |
| --- | --- | --- |
| `invalid_request` | 400 | リクエストや引数が不正 |
| `function_not_found` | 400 | 存在しない機能名 |
| `client_not_allowed` | 403 | 別の端末から呼んだ |
| `not_found` | 404 | 存在しないパス |
| `method_not_allowed` | 405 | 受け付けないメソッド |
| `scenario_running`（予定） | 409 | シナリオの再生中に、`POST /call`・`POST /scenario` を呼んだ |
| `internal_error` | 500 | 予期しないエラー |

機能ごとの `code` は、各機能のページにある。

## 例外処理

機能やシナリオを実行する前に、上から順に検証する。シナリオでは、手順のどれか一つでも当たれば拒否する。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| 別の端末から呼んだ | 拒否する | `client_not_allowed` | |
| `/call` 以外のパスを呼んだ | 拒否する | `not_found` | 廃止した `/screenshot`・`/key-press`・`/tap` も |
| `/call` を `POST` 以外で呼んだ | 拒否する | `method_not_allowed` | |
| リクエストボディが不正（JSON でない、`function` がない、未定義のフィールドがある など） | 拒否する | `invalid_request` | `detail` に誤りの内容。送った値は載せない |
| 機能名が存在しない | 拒否する | `function_not_found` | `detail` に呼び出せる機能名 |
| 引数が、その機能の引数の形に合わない | 拒否する | `invalid_request` | `detail` にどのフィールドが誤っているか。送った値は載せない |
| シナリオの再生中（予定） | 拒否する | `scenario_running` | |

機能を実行してからのエラーは、各機能のページにある。

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| 画像を base64 で JSON に入れるため、PNG より約 1.33 倍のサイズになる | 要件 0013（どの機能も同じ形で返すため） | なし | レスポンスは圧縮しない |

厳密な定義は契約にある：[openapi.yaml](../../../contracts/qata-agent/openapi.yaml)・[functions.json](../../../contracts/qata-agent/functions.json)。

