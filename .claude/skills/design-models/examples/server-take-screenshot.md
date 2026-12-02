# take_screenshot（見本）

MCP のツール `take_screenshot` が呼ばれたら、qata-agent にスクリーンショットを撮らせ、MCP の画像かエラーを返す。

関わる要件：0002（requirements/0002-mcp-screenshot/qata-server.md）
関わる契約：contracts/qata-server/mcp.md、contracts/qata-agent/openapi.yaml

> この見本は、0002 で実際に作られたものを、あとから図や表に起こしたもの。書式の見本として置く。

## やり取り（シーケンス図）

番号：`SHOT-SEQ-01`（撮れる）、`SHOT-SEQ-02`（qata-agent が撮れない）、`SHOT-SEQ-03`（qata-agent に届かない）

```mermaid
sequenceDiagram
    participant C as MCP クライアント
    participant S as qata-server
    participant A as qata-agent

    C->>S: tools/call take_screenshot（引数なし）
    alt SHOT-SEQ-01 撮れる
        S->>A: GET /screenshot
        A-->>S: 200 image/png
        S-->>C: content: [image/png]
    else SHOT-SEQ-02 qata-agent が撮れない
        S->>A: GET /screenshot
        A-->>S: 503 problem（code: screenshot_failed）
        S-->>C: isError, "screenshot_failed\n<qata-agent の detail>"
    else SHOT-SEQ-03 qata-agent に届かない
        S-xA: GET /screenshot
        S-->>C: isError, "agent_unreachable\n..."
    end
```

## 失敗の原因（原因ごとの表）

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| SHOT-CAUSE-01 | qata-agent が起動していない、場所が違う | つなぐとき | `agent_unreachable` | どこにつなごうとしたか |
| SHOT-CAUSE-02 | つないだあとで切れた | 応答を読むとき | `agent_unreachable` | 同上 |
| SHOT-CAUSE-03 | qata-agent が待つ時間の上限までに応答しない | 応答を待つとき | `agent_timeout` | 上限の秒数 |
| SHOT-CAUSE-04 | qata-agent が `screenshot_failed` を返した（ロック中など） | 応答を読んだあと | `screenshot_failed` | qata-agent の `detail` |
| SHOT-CAUSE-05 | qata-agent がほかのエラーを返した | 応答を読んだあと | `agent_error` | HTTP のステータスと qata-agent の `code` |
| SHOT-CAUSE-06 | 応答が `200` なのに PNG でない | 応答を読んだあと | `agent_error` | HTTP のステータスと content-type |
| SHOT-CAUSE-07 | 応答が大きさの上限を超えた | 応答を読むとき | `agent_error` | 上限の大きさ |
| SHOT-CAUSE-08 | 応答が HTTP として読めない | 応答を読むとき | `agent_error` | 例外の種類 |
| SHOT-CAUSE-09 | qata-agent の場所の URL が、呼ぶときに使えない | つなぐとき | `agent_error` | 例外の種類 |
| SHOT-CAUSE-10 | ツールに引数を渡した | 呼ばれたとき | `invalid_arguments` | 引数は取らないこと |
| SHOT-CAUSE-11 | ほかのどれでもない | どこでも | `internal_error` | なし（中の様子を漏らさない） |

SHOT-CAUSE-03・07・08・09 は、要件にも契約にもなく、作り方（httpx で呼ぶ、待つ時間と大きさに上限を置く）を選んだことで生まれた原因。

## 設定の値（値の範囲の表）

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| SHOT-RANGE-01 | 待ち受けのポート | 1〜65535 | 1、65535 | 起動で止まる |
| SHOT-RANGE-02 | qata-agent の場所 | `http://`・`https://` の URL。ポートは 1〜65535。ユーザー名・パスワード・`?`・`#`・空白はなし | ポートの 1、65535 | 起動で止まる |
| SHOT-RANGE-03 | 応答の大きさ（PNG） | 64 MB まで | 64 MB ちょうど、64 MB を 1 バイト超える | `agent_error`（SHOT-CAUSE-07） |
| SHOT-RANGE-04 | 待つ時間 | つなぐまで 5 秒、全体で 15 秒 | 15 秒ちょうど | `agent_timeout`（SHOT-CAUSE-03） |

## 要件の段への提案

* SHOT-CAUSE-03・05〜09 のエラーの `code`（`agent_timeout`・`agent_error`・`invalid_arguments`）は、契約になかったので仮に足した。契約に入れてほしい

## 未決

なし
