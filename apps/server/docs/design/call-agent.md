# MCP のツール call_agent

MCP のクライアントから `call_agent` を受け、機能の名前と引数を中身を見ずに qata-agent の `POST /call` に渡し、応答を MCP の結果に変えて返す。

仕様書：docs/spec/server/mcp.md、docs/spec/server/call.md
関わる契約：contracts/qata-server/mcp.md、contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`CALL-SEQ-01`（成功）、`CALL-SEQ-02`（qata-agent が Problem Details で断る）、`CALL-SEQ-03`（つながらない）、`CALL-SEQ-04`（時間切れ）、`CALL-SEQ-05`（応答の形が契約に合わない）、`CALL-SEQ-06`（ツールの引数の形の誤り）、`CALL-SEQ-07`（予期しない例外）

```mermaid
sequenceDiagram
    participant C as MCP クライアント
    participant S as qata-server
    participant A as qata-agent

    C->>S: tools/call call_agent（function, arguments）
    alt CALL-SEQ-01 成功
        S->>A: POST /call {function, arguments}
        A-->>S: 200 {result}
        S-->>C: 画像は ImageContent、それ以外は TextContent
    else CALL-SEQ-02 qata-agent が Problem Details で断る
        S->>A: POST /call
        A-->>S: 4xx/5xx problem（code, detail）
        S-->>C: isError, "<code>\n<detail>"
    else CALL-SEQ-03 つながらない
        S-xA: POST /call
        S-->>C: isError, "agent_unreachable\n..."
    else CALL-SEQ-04 時間切れ（60 秒）
        S->>A: POST /call
        Note over S,A: 応答が返らない。待つのをやめるだけで qata-agent の実行は止めない
        S-->>C: isError, "agent_timeout\n..."
    else CALL-SEQ-05 応答の形が契約に合わない
        S->>A: POST /call
        A-->>S: 契約に合わない応答
        S-->>C: isError, "agent_bad_response\n..."
    else CALL-SEQ-06 ツールの引数の形の誤り
        Note over S: qata-agent を呼ばない
        S-->>C: isError（ライブラリの検証の文）
    else CALL-SEQ-07 予期しない例外
        S-->>C: isError, "internal_error\n..."（中の様子は出さず、ログに残す）
    end
```

* qata-agent への要求は一回だけ送る。失敗しても再送しない
* 一回の `call_agent` で、ログを「受けた」と「結果を返す／エラーを返す」の二行出す。エラーの行には `code` を付ける

## qata-agent の応答の読み分け（デシジョンテーブル）

条件は二つ。上の層（HTTP の受け付け・Origin）で決まったことは持ち込まない。

| 番号 | 状態コード | 本文 | 結果 |
| --- | --- | --- | --- |
| RESP-RULE-01 | 200 | 契約の成功の形（`result` だけの object。画像は契約の Image の形） | `result` の値を返す |
| RESP-RULE-02 | 200 | 上に合わない（JSON でない・`result` がない・ほかの欄がある・画像の形が違う） | `agent_bad_response` |
| RESP-RULE-03 | 400 以上 | Problem Details（object で、`code` が snake_case の文字、`detail` があれば文字） | qata-agent の `code` と `detail` をそのまま返す |
| RESP-RULE-04 | 400 以上 | 上に合わない | `agent_bad_response` |
| RESP-RULE-05 | 200 でも 400 以上でもない（1xx・200 以外の 2xx・3xx） | 見ない | `agent_bad_response` |

## 結果の変え方（デシジョンテーブル）

成功した `result` の値の形だけで決まる。機能の名前は見ない。

| 番号 | `result` の形 | MCP の結果の `content` |
| --- | --- | --- |
| CONV-RULE-01 | 画像（契約の Image） | `ImageContent` 一つ |
| CONV-RULE-02 | 画像でない JSON の値（文字・数・真偽・null・object。object の中に画像があっても変えない） | JSON の文字の `TextContent` 一つ |
| CONV-RULE-03 | 配列 | 要素ごとに CONV-RULE-01 か 02 を当てて並べる |
| CONV-RULE-04 | 空の配列 | 空 |

## 起動（デシジョンテーブル）

条件は二つ。引数は argparse が先に確かめ、誤りならポートは見ない。待ち受けはライブラリ（uvicorn）が OS のソケットを開く。

| 番号 | 引数（`--port`・`--agent-url`） | ポート | 結果 |
| --- | --- | --- | --- |
| STA-RULE-01 | 正しい | 空いている | `127.0.0.1` だけで待ち受ける。qata-agent にはつなぎに行かない |
| STA-RULE-02 | 正しい | 使用中 | uvicorn のエラーを出し、終了コード 3 で終わる |
| STA-RULE-03 | 誤り | （見ない） | 入れた値を表示せず理由だけを出し、終了コード 2 で終わる |

## 未決

なし
