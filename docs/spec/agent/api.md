# API

qata-agent の HTTP API。待ち受けるのは `http://127.0.0.1:8101`（ポートは起動の引数で変えられる）。厳密な定義は契約にある：[openapi.yaml](../../../contracts/qata-agent/openapi.yaml)。

| エンドポイント | 内容 |
| --- | --- |
| `POST /call` | 機能を一つ、1 回実行して結果を返す |

`POST /call` のほかのパスとメソッドは、何も実行せずに 404 か 405 を返す（本文の形は決めない）。

## POST /call

機能の名前と引数を送ると、その機能を 1 回実行し、終わってから結果を返す。`Content-Type` は `application/json`。

リクエスト：

```json
{
  "function": "<機能の名前>",
  "arguments": {
    "<引数名>": "<値>"
  }
}
```

| フィールド | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| function | string | ○ | 機能の名前 |
| arguments | object | | 機能の引数。省くと `{}` と同じ。形は機能ごと |

ほかのフィールドは置けない。本文は 16 MiB まで。

レスポンス（200 OK）：

```json
{
  "result": "<機能の結果>"
}
```

| フィールド | 型 | 説明 |
| --- | --- | --- |
| result | 機能による | 機能の結果。どの機能も、この同じ形に入れる |

結果の中の画像は、`result` そのもの、または `result` の配列の要素として、次の形で入る。

```json
{
  "type": "image",
  "mime_type": "image/png",
  "data": "<PNG を base64 にしたもの>"
}
```

機能の名前・引数・結果は、機能のページにある（[スクリーンショット](functions/screenshot.md)・[キー入力](functions/key.md)・[キー同時押し](functions/keys.md)・[タップ](functions/tap.md)・[ファイル](functions/file.md)・[フォルダの一覧](functions/directory.md)・[ファイルの書き込み](functions/write.md)・[コマンドの実行](functions/command.md)）。使い方は [機能の呼び出し](call.md) にある。

## エラー

エラーは `application/problem+json`（RFC 9457 の Problem Details に `code` を足した形）で返る。`code` で判別する。

```json
{
  "type": "about:blank",
  "title": "Unknown function",
  "status": 404,
  "code": "unknown_function",
  "detail": "知らない機能の名前: 呼べる機能は get_file_info, list_directory, press_key, press_keys, read_file, run_command, take_screenshot, tap_point, write_file"
}
```

どの機能にも共通の `code`：

| `code` | HTTP | 意味 |
| --- | --- | --- |
| `origin_not_allowed` | 403 | `Origin` のヘッダーが付いている |
| `unsupported_media_type` | 415 | `Content-Type` が `application/json` でない |
| `invalid_request` | 400 | 本文が呼び出しの形に合わない |
| `unknown_function` | 404 | 機能の名前を知らない |
| `invalid_arguments` | 400 | 引数が、その機能の引数の形に合わない |
| `internal_error` | 500 | 予期しない例外 |

機能ごとの `code` は、機能のページにある。

## 例外処理

機能を実行する前に、上から順に確かめる。最初に当たった行だけを返し、機能は実行しない。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| `Origin` のヘッダーが付いている | 断る | `origin_not_allowed` | 値は見ない（`http://127.0.0.1` などの同じ端末の値も断る）。本文を読まない |
| `Content-Type` のメディアタイプが `application/json` でない（ヘッダーがないときも） | 断る | `unsupported_media_type` | 大文字小文字は区別せず、`charset` などのパラメーターは見ない。本文を読まない |
| 本文が 16 MiB を超える | 断る | `invalid_request` | |
| 本文が JSON として読めない・object でない・`function` がない・`function` が文字でない・`arguments` が object でない・ほかの欄がある | 断る | `invalid_request` | `detail` に誤った欄の名前と種類。送られた値は載せない |
| `function` が、知らない名前 | 断る | `unknown_function` | `detail` に呼べる機能の名前 |
| `arguments` が、その機能の引数の形に合わない | 断る | `invalid_arguments` | `detail` に誤った欄の名前と種類。送られた値は載せない |
| 機能の実行で、予期しない例外が起きた | 断る | `internal_error` | スタック・ファイルの場所は応答に出さず、ログに残す |

機能を実行してからのエラーは、機能のページにある。

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| ブラウザから呼べない（`Origin` が付くため） | 要件 0014 の「決まったこと」（ほかのサイトからの呼び出しを断る） | ブラウザ以外の呼び出し元（curl など）から呼ぶ | |
| 画像を base64 で JSON に入れるため、PNG より約 1.33 倍の大きさになる | 契約（どの機能も同じ形で返す） | なし | 応答は圧縮しない |
