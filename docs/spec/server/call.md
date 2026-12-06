# 機能の呼び出し

MCP のツール `call_agent` で、qata-agent の機能を一つ指定して 1 回実行する。qata-server は、機能の名前と引数の中身を見ずに、そのまま qata-agent の `POST /call` に渡す。機能の名前が qata-agent にあるか、引数が機能に合うかは、qata-agent が決める。

## ユースケース

| 操作 | 呼び出し |
| --- | --- |
| 今の画面を確認する | `function` に `take_screenshot` を渡す（[スクリーンショット](../agent/functions/screenshot.md)） |
| 呼べる機能を確かめる | MCP の `tools/list` で `call_agent` の `description` を読む（機能と、機能ごとの引数が書いてある） |

## リクエストとレスポンス

リクエスト（`tools/call`）：

```json
{
  "name": "call_agent",
  "arguments": {
    "function": "take_screenshot",
    "arguments": {}
  }
}
```

成功のレスポンス（結果の `content`）：

```json
[
  {
    "type": "image",
    "mimeType": "image/png",
    "data": "<PNG を base64 にしたもの>"
  }
]
```

失敗のレスポンス（`isError` が `true`）：

```json
{
  "isError": true,
  "content": [
    {
      "type": "text",
      "text": "screen_unavailable\n画面がロックされている"
    }
  ]
}
```

## 結果の変え方

qata-agent の成功の `result` の形だけで決める。機能の名前は見ない。

| `result` の形 | `content` |
| --- | --- |
| 画像（`type` が `image`） | MCP の画像（`ImageContent`）一つ |
| 画像でない JSON の値（文字・数・真偽・`null`・object） | JSON の文字（`TextContent`）一つ。object の中に画像があっても、画像にはしない |
| 配列 | 要素ごとに上の二つを当てて並べる。空の配列は、`content` が空 |

スクリーンショットは画像一つなので、MCP の画像一つが返る。

失敗の `code` は、[MCP のインターフェースのエラー](mcp.md#エラー)にある。

## 例外処理

`call_agent` の引数が受け付けられてから、上から順に確かめる。最初に当たった行だけを返す。qata-agent への要求は一回だけ送り、失敗しても再送しない。引数の形の誤りと `Origin` の拒否は、[MCP のインターフェースの例外処理](mcp.md#例外処理)にある。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| qata-agent につながらない・応答の途中で切れた | `isError` で返す | `agent_unreachable` | つなぐのは 10 秒まで待つ。`--agent-url` が応答しないホストを指すと、60 秒でなく 10 秒でこの行になる。説明に、つなぎに行った URL と、qata-agent が動いているか・`--agent-url` を見るように書く |
| qata-agent の応答を 60 秒待っても返らない | 待つのをやめて、`isError` で返す | `agent_timeout` | qata-agent の側の実行は止めない（制約事項を参照） |
| qata-agent の応答が HTTP として読めない・契約の形に合わない | `isError` で返す | `agent_bad_response` | 契約の形に合わない：状態コードが 200 でも 400 以上でもない／200 で本文が `result` だけの object でない（JSON でない・欄が足りない・余る）／画像の形が違う／400 以上で本文が `code` を持つ object でない |
| qata-agent が Problem Details（状態コード 400 以上）を返した | `isError` で返す | qata-agent の `code` | 説明は qata-agent の `detail`（なければ空） |
| 予期しない例外 | `isError` で返す | `internal_error` | スタック・ファイルの場所は結果に出さず、ログに残す |

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| `agent_timeout` を返しても、qata-agent の側の実行は止まらない。呼び直すと、返らない呼び出しが qata-agent に溜まりうる | 要件 0014 の「決まったこと」。[qata-agent の制約事項](../agent/call.md#制約事項とリスク)（時間切れで止める仕組みがない） | 呼び直す前に qata-agent の状態を見る。応答しなくなったら qata-agent を起動し直す | 待つ時間（60 秒）は変えられない |
| 1 回の呼び出しで実行できるのは一つの機能だけ | [qata-agent の制約事項](../agent/call.md#制約事項とリスク) | 順に呼ぶ | |
| 画像は base64 のまま MCP の結果に載るので、PNG より約 1.33 倍の大きさになる | [qata-agent の API](../agent/api.md#制約事項とリスク) | なし | |
| qata-agent の応答の大きさに上限がなく、全部をメモリに読んでから MCP の結果に変える。仮想画面が大きいと、MCP のクライアントが画像の大きさで断ることがある | [qata-agent の API](../agent/api.md#制約事項とリスク) | なし | |
