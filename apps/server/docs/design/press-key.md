# press_key

MCP のツール `press_key`。テストする端末で、名前で指したキーを一つ押して、すぐ離す。引数を確かめてから、qata-agent を呼ぶ部品（[agent-client.md](agent-client.md)）に押させ、押したことを文字で返すか、`isError` のエラーを返す。

関わる要件：0004（requirements/0004-key-press/qata-server.md）
関わる契約：contracts/qata-server/mcp.md（ツールの形とエラーの code）、contracts/schemas/key-name.schema.json（受け付けるキーの名前の一覧）

コード：`src/qata_server/mcp/tools/operations.py`（ツール）、`src/qata_server/operations/`（キーの名前の一覧を読む `key_names.py`、引数を確かめる `model.py`）、`src/qata_server/mcp/server.py`（呼び出しとエラーの結果）
テスト：`tests/mcp/test_operations.py`、`tests/operations/`、`tests/test_app.py`（Streamable HTTP を通したもの）、`tests/test_contract.py`、`tests/test_main.py`（起動のときに一覧を読む）

手順の再生中は、引数を確かめたあとで、qata-agent を呼ばずに `procedure_running` で断る（[playback.md](playback.md) の PLAY-STATE-05）。

## やり取り（シーケンス図）

番号：`KEY-SEQ-01`（押せる）、`KEY-SEQ-02`（qata-agent の呼び出しが失敗する）、`KEY-SEQ-03`（引数が誤っている）、`KEY-SEQ-04`（予期しない例外）

```mermaid
sequenceDiagram
    participant C as MCP クライアント
    participant T as press_key
    participant G as AgentClient
    participant A as qata-agent

    C->>T: tools/call press_key {"key": "KeyA"}
    T->>T: 引数を確かめる（KEY-ARGS）
    alt KEY-SEQ-01 押せる
        T->>G: press_key("KeyA")
        G->>A: POST /key-press {"key": "KeyA"}
        A-->>G: 200 {"key": "KeyA"}
        G-->>T: 押せた
        T-->>C: content: [text「キー KeyA を押した」]
    else KEY-SEQ-02 qata-agent の呼び出しが失敗する
        T->>G: press_key("KeyA")
        G->>A: POST /key-press
        A--xG: input_failed・ほかのエラー・つながらない・遅い・形が違う
        G-->>T: QataError（code、説明）
        T-->>C: isError, "<code>\n<説明>"
    else KEY-SEQ-03 引数が誤っている
        T-->>C: isError, "invalid_arguments\n..."（qata-agent は呼ばない）
    else KEY-SEQ-04 予期しない例外
        T->>G: press_key("KeyA")
        G-->>T: 例外（QataError でない）
        T-->>C: isError, "internal_error"（説明なし。様子はログに出す）
    end
```

## ツールの一覧（tools/list）

| 番号 | 項目 | 返すもの |
| --- | --- | --- |
| KEY-LIST-01 | ツール | `press_key` が、`take_screenshot` と並んである |
| KEY-LIST-02 | `inputSchema` | 契約のとおり `{"type": "object", "properties": {"key": {"type": "string", "enum": [...]}}, "required": ["key"], "additionalProperties": false}`。`enum` は `key-name.schema.json` の `enum` と同じ名前を同じ順で。ほかの項目は足さない |
| KEY-LIST-03 | `description` | テストする端末で、名前で指したキーを一つ押して、すぐ離すこと。キーはキーボードのフォーカスがあるところに届くこと。キーの名前は W3C の `KeyboardEvent.code` の値（`KeyA`・`Digit1`・`Enter`・`F5` など）で、大文字と小文字を区別すること。押せなかったときの文字の書き方。`agent_timeout` のときは、キーが押されたか分からないこと |

## 引数（条件の組み合わせの表）

MCP の SDK は、引数を `inputSchema` で確かめないので、ツールの中で確かめる。上の行から順に見て、最初に当たった行で決める。どの `invalid_arguments` でも qata-agent は呼ばない（KEY-SEQ-03）。

| 番号 | `key` のほかの引数 | `key` | 結果（`invalid_arguments` の二行目） |
| --- | --- | --- | --- |
| KEY-ARGS-01 | ある | 問わない | 「press_key が取らない引数：」に、`key` のほかの引数の名前を並べ替えて `, ` でつないだもの。名前の長さと数は [tap-screen.md](tap-screen.md) の TAP-RANGE-01・02 で切る |
| KEY-ARGS-02 | ない（`arguments` を省く・`null`・`{}` も） | ない | 「press_key には引数 key が要る」 |
| KEY-ARGS-03 | ない | 文字でない（数・`null`・真偽・並び・オブジェクト） | 「key は、キーの名前を文字で渡す」 |
| KEY-ARGS-04 | ない | 文字だが一覧にない（`Ctrl`、大文字と小文字の違う `keya`、空の文字、前後に空白、長い文字など） | 「key が、受け付けるキーの名前でない。KeyboardEvent.code の値（KeyA・Digit1・Enter など）で渡す」。渡した値は載せない |
| KEY-ARGS-05 | ない | 一覧にある | 押す（KEY-SEQ-01・02・04） |

## 結果の形（条件の組み合わせの表）

| 番号 | どんなとき | `isError` | `content` |
| --- | --- | --- | --- |
| KEY-FORM-01 | 押せた | `false` | 文字を一つだけ。「キー 〈名前〉 を押した」。〈名前〉は送った名前（一覧の中の名前だけ）。画像は付けない |
| KEY-FORM-02 | 押せなかった。説明がある | `true` | 文字を一つだけ。一行目に `code`、二行目から説明。説明が何行あってもそのまま |
| KEY-FORM-03 | 押せなかった。説明がない（`internal_error`） | `true` | 文字を一つだけ。`code` の一行だけ |

## 失敗の原因

原因ごとの表。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| KEY-CAUSE-01 | 引数が誤っている | 呼ばれたとき | `invalid_arguments`（KEY-ARGS-01〜04 の各行） | どの引数がどう誤っているか。一覧にない値そのものは分からない（秘密や長い文字を載せない） |
| KEY-CAUSE-02 | qata-agent がキーを押せなかった（`input_failed`。ロック中・UAC の確認の画面・ログオフ中など） | `AgentClient` | `input_failed`。説明は qata-agent の `detail`（[agent-client.md](agent-client.md) の AGT-PRESS-06・07・08） | qata-agent が書いた理由 |
| KEY-CAUSE-03 | qata-agent の呼び出しがほかの形で失敗した | `AgentClient` | [agent-client.md](agent-client.md) の AGT-PRESS・AGT-CAUSE で決まる `code`（`agent_unreachable`・`agent_timeout`・`agent_error`）と説明を、そのまま | 同表。`agent_timeout` のときは、qata-agent がキーを押したかどうかは分からない（待つのをやめただけで、押す処理は止めていない）。呼び直すと二回押すことがある（`description` と README に書く） |
| KEY-CAUSE-04 | ほかのどれでもない例外 | どこでも | `internal_error`（KEY-FORM-03） | なし（様子はログに出す） |
| KEY-CAUSE-05 | キーの名前の一覧を読めない（`contracts/schemas/key-name.schema.json` がない・読めない・JSON でない・`enum` が文字の並びでない・空） | 起動のとき（`__main__`。[ADR 0012](../adr/0012-key-names-from-contract.md)） | 起動せずに止まる。標準エラーに「qata-server: キーの名前の一覧（contracts/schemas/key-name.schema.json）を読めない：〈理由〉」。終わりの値は 2 | どのファイルの、何が読めないか |

KEY-CAUSE-05 は、要件にも契約にもなく、一覧を契約のファイルから動くときに読むと選んだことで生まれた原因。〈理由〉は、ない・JSON でない・`enum` の形が違う、のどれかで、ファイルの中身は載せない。

## 要件の段への提案

* KEY-ARGS-01〜04：引数の誤りの説明の文と、いくつも誤っているときにどれを先に言うか（ほかの引数 → `key` がない → 文字でない → 一覧にない）を仮に決めた
* KEY-LIST-03：`description` の文面を仮に決めた（大文字と小文字を区別することと、`agent_timeout` のときは押されたか分からないことも書く）
* KEY-CAUSE-05：キーの名前の一覧は、契約のファイルを起動のときに読む。読めなければ起動しない。qata-server は、リポジトリの中（`apps/server/`）から起動する前提になる（[ADR 0012](../adr/0012-key-names-from-contract.md)）

## 未決

なし
