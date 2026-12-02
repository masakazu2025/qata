# take_screenshot

MCP の道具 `take_screenshot`。呼ばれたら、qata-agent を呼ぶ部品（[agent-client.md](agent-client.md)）に撮らせ、MCP の画像か、`isError` のエラーを返す。

関わる要件：0002（requirements/0002-mcp-screenshot/qata-server.md）、0003（requirements/0003-fixes-from-design/qata-server.md。説明の文の秘密）
関わる契約：contracts/qata-server/mcp.md（道具の形とエラーの code）

コード：`src/qata_server/mcp/tools/screenshot.py`（ツール）、`src/qata_server/mcp/server.py`（呼び出しとエラーの結果）、`src/qata_server/errors.py`
テスト：`tests/mcp/test_screenshot.py`、`tests/test_app.py`（Streamable HTTP を通したもの）、`tests/test_contract.py`

手順の再生中は、引数を確かめたあとで、qata-agent を呼ばずに `procedure_running` で断る（[playback.md](playback.md) の PLAY-STATE-05）。

## やり取り（シーケンス図）

番号：`SHOT-SEQ-01`（撮れる）、`SHOT-SEQ-02`（qata-agent の呼び出しが失敗する）、`SHOT-SEQ-03`（引数を渡した）、`SHOT-SEQ-04`（予期しない例外）

```mermaid
sequenceDiagram
    participant C as MCP クライアント
    participant T as take_screenshot
    participant G as AgentClient
    participant A as qata-agent

    C->>T: tools/call take_screenshot
    alt SHOT-SEQ-01 撮れる
        T->>G: get_screenshot()
        G->>A: GET /screenshot
        A-->>G: 200 image/png
        G-->>T: PNG
        T-->>C: content: [image/png（base64）]
    else SHOT-SEQ-02 qata-agent の呼び出しが失敗する
        T->>G: get_screenshot()
        G->>A: GET /screenshot
        A--xG: エラー・つながらない・遅い・形が違う
        G-->>T: QataError（code、説明）
        T-->>C: isError, "<code>\n<説明>"
    else SHOT-SEQ-03 引数を渡した
        T-->>C: isError, "invalid_arguments\n..."（qata-agent は呼ばない）
    else SHOT-SEQ-04 予期しない例外
        T->>G: get_screenshot()
        G-->>T: 例外（QataError でない）
        T-->>C: isError, "internal_error"（説明なし。様子はログに出す）
    end
```

## 道具の一覧（tools/list）

| 番号 | 項目 | 返すもの |
| --- | --- | --- |
| SHOT-LIST-01 | ツール | `take_screenshot` がある。ほかのツール（[press-key.md](press-key.md) の `press_key`）と並ぶ。並びの順はツールの名前の順 |
| SHOT-LIST-02 | `inputSchema` | 契約のとおり `{"type": "object", "properties": {}, "additionalProperties": false}`。ほかの項目（`title` など）は足さない |
| SHOT-LIST-03 | `description` | 「テストする端末の、全モニターを一枚に撮ったスクリーンショットを返す」と、撮れなかったときの文字の書き方 |

## 引数（条件の組み合わせの表）

MCP の SDK は、引数を `inputSchema` で確かめないので、道具の中で確かめる。

| 番号 | `arguments` | 結果 |
| --- | --- | --- |
| SHOT-ARGS-01 | 省く・`null` | 撮る（SHOT-SEQ-01・02・04） |
| SHOT-ARGS-02 | `{}` | 撮る |
| SHOT-ARGS-03 | 一つ以上 | `invalid_arguments`。二行目は「take_screenshot は引数を取らない：」に、渡した引数の名前を並べ替えて `, ` でつないだもの。名前の長さと数は [tap-screen.md](tap-screen.md) の TAP-RANGE-01・02 で切る（一つ 40 文字・5 個まで）。qata-agent は呼ばない（SHOT-SEQ-03） |

## 結果の形（条件の組み合わせの表）

| 番号 | どんなとき | `isError` | `content` |
| --- | --- | --- | --- |
| SHOT-FORM-01 | 撮れた | `false` | 画像を一つだけ。`{"type": "image", "mimeType": "image/png", "data": <PNG の base64>}`。PNG は qata-agent から受けたまま、作り直さない |
| SHOT-FORM-02 | 撮れなかった。説明がある | `true` | 文字を一つだけ。一行目に `code`、二行目から説明。説明が何行あってもそのまま |
| SHOT-FORM-03 | 撮れなかった。説明がない（`internal_error`） | `true` | 文字を一つだけ。`code` の一行だけ（改行も付けない） |

## 失敗の原因

原因ごとの表。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| SHOT-CAUSE-01 | 道具に引数を渡した | 呼ばれたとき | `invalid_arguments`（SHOT-ARGS-03） | 引数は取らないことと、渡した引数の名前 |
| SHOT-CAUSE-02 | ない道具の名前で呼んだ | 呼ばれたとき（`call_tool`） | 道具の結果でなく、MCP のプロトコルのエラー（`-32602`、`Unknown tool: <名前>`） | 道具の名前 |
| SHOT-CAUSE-03 | qata-agent の呼び出しが失敗した | `AgentClient` | [agent-client.md](agent-client.md) の AGT-COMB・AGT-CAUSE で決まる `code`（`agent_unreachable`・`agent_timeout`・`screenshot_failed`・`agent_error`）と説明を、そのまま。説明の中の qata-agent の場所には秘密が入らない（起動のときに断る。[startup.md](startup.md) の BOOT-RANGE-07・08） | 同表 |
| SHOT-CAUSE-04 | ほかのどれでもない例外 | どこでも | `internal_error`（SHOT-FORM-03） | なし（中の様子を漏らさない。様子はログに出す） |

`code` の一覧は契約（contracts/qata-server/mcp.md の「エラーの code」）を正とし、`Code`（`src/qata_server/errors.py`）が契約の `code` をすべて持つ。決めた理由は [ADR 0002](../adr/0002-error-codes.md)。

## 要件の段への提案

なし

## 未決

* 道具が同時に何回も呼ばれたときは、それぞれが qata-agent を呼ぶ（数を絞らない）。いまは困っていないので、表に起こしていない。qata-agent を何台もつなぐときや、重い道具を足すときに決める
