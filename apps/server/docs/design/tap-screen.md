# tap_screen

MCP のツール `tap_screen`。テストする端末で、座標で指した画面の位置を一つタップする（触れて、すぐ離す）。引数を確かめてから、qata-agent を呼ぶ部品（[agent-client.md](agent-client.md)）にタップさせ、タップしたことを文字で返すか、`isError` のエラーを返す。

関わる要件：0005（requirements/0005-tap/qata-server.md）
関わる契約：contracts/qata-server/mcp.md（ツールの形とエラーの code）、contracts/schemas/screen-position.schema.json（画面の位置）

コード：`src/qata_server/mcp/tools/operations.py`（ツール）、`src/qata_server/operations/model.py`（画面の位置と、引数を確かめる規則）、`src/qata_server/mcp/server.py`（呼び出しとエラーの結果）
テスト：`tests/mcp/test_operations.py`、`tests/operations/test_model.py`、`tests/test_app.py`（Streamable HTTP を通したもの）、`tests/test_contract.py`

手順の再生中は、引数を確かめたあとで、qata-agent を呼ばずに `procedure_running` で断る（[playback.md](playback.md) の PLAY-STATE-05）。

## 画面の位置

座標は、`take_screenshot` の画像の画素の位置。左上が `(0, 0)`、`x` は右・`y` は下に増える（契約の `screen-position.schema.json`）。qata-server は画面の大きさを知らないので、上限は確かめない。座標を直さずに、そのまま qata-agent に渡し、画面の外かどうかは qata-agent に任せる。

## やり取り（シーケンス図）

番号：`TAP-SEQ-01`（タップできる）、`TAP-SEQ-02`（qata-agent の呼び出しが失敗する）、`TAP-SEQ-03`（引数が誤っている）、`TAP-SEQ-04`（予期しない例外）

```mermaid
sequenceDiagram
    participant C as MCP クライアント
    participant T as tap_screen
    participant G as AgentClient
    participant A as qata-agent

    C->>T: tools/call tap_screen {"x": 120, "y": 45}
    T->>T: 引数を確かめる（TAP-ARGS）
    alt TAP-SEQ-01 タップできる
        T->>G: tap(ScreenPosition(120, 45))
        G->>A: POST /tap {"x": 120, "y": 45}
        A-->>G: 200 {"x": 120, "y": 45}
        G-->>T: タップできた
        T-->>C: content: [text「位置 (120, 45) をタップした」]
    else TAP-SEQ-02 qata-agent の呼び出しが失敗する
        T->>G: tap(ScreenPosition(120, 45))
        G->>A: POST /tap
        A--xG: input_failed・position_out_of_screen・ほかのエラー・つながらない・遅い・形が違う
        G-->>T: QataError（code、説明）
        T-->>C: isError, "<code>\n<説明>"
    else TAP-SEQ-03 引数が誤っている
        T-->>C: isError, "invalid_arguments\n..."（qata-agent は呼ばない）
    else TAP-SEQ-04 予期しない例外
        T->>G: tap(ScreenPosition(120, 45))
        G-->>T: 例外（QataError でない）
        T-->>C: isError, "internal_error"（説明なし。様子はログに出す）
    end
```

## ツールの一覧（tools/list）

| 番号 | 項目 | 返すもの |
| --- | --- | --- |
| TAP-LIST-01 | ツール | `tap_screen` が、`take_screenshot`・`press_key` と並んである |
| TAP-LIST-02 | `inputSchema` | 契約の `screen-position.schema.json` から `$schema`・`$id`・`title`・`description` を除いたものと同じ（`x`・`y` が必須の 0 以上の整数で、ほかの引数を受け付けない）。コードに持ち、テストで契約のファイルと突き合わせる |
| TAP-LIST-03 | `description` | テストする端末で、座標で指した画面の位置を一つタップする（触れて、すぐ離す）こと。座標の基準（`take_screenshot` の画像の画素で、左上が `(0, 0)`、`x` は右・`y` は下。縮めない実際の画素）。画面の外は `position_out_of_screen` になること。タップできなかったときの文字の書き方。`agent_timeout` のときは、タップされたか分からず、呼び直すと二回タップすることがあること |

## 引数（条件の組み合わせの表）

MCP の SDK は、引数を `inputSchema` で確かめないので、ツールの中で確かめる。上の行から順に見て、最初に当たった行で決める。同じ行に当たる引数がいくつもあるときは、名前の順に並べて `, ` でつなぐ。どの `invalid_arguments` でも qata-agent は呼ばず、渡した値は説明に載せない（名前と誤り方だけ）。

| 番号 | `x`・`y` のほかの引数 | `x`・`y` | 結果（`invalid_arguments` の二行目） |
| --- | --- | --- | --- |
| TAP-ARGS-01 | ある | 問わない | 「tap_screen が取らない引数：」に、ほかの引数の名前を並べたもの。名前の長さと数は TAP-RANGE-01・02 で切る |
| TAP-ARGS-02 | ない（`arguments` を省く・`null`・`{}` も） | どちらか、または両方がない | 「tap_screen には引数 〈名前〉 が要る」 |
| TAP-ARGS-03 | ない | 両方あるが、どちらかが整数でない（小数の部分がある数 `1.5`・文字 `"10"`・`null`・真偽・並び・オブジェクト） | 「〈名前〉 は、整数で渡す（take_screenshot の画像の画素の位置）」 |
| TAP-ARGS-04 | ない | 両方整数だが、どちらかが負の数 | 「〈名前〉 は、0 以上で渡す（画像の左上が 0）」 |
| TAP-ARGS-05 | ない | 両方 0 以上の整数（`1.0` のように小数の部分が 0 の数も、JSON Schema の `integer` のとおり整数として受け、`1` にする。とても大きな数も、上限を確かめずにそのまま） | タップする（TAP-SEQ-01・02・04） |

## 説明に載せる引数の名前（値の範囲の表）

ほかの引数の名前（TAP-ARGS-01・KEY-ARGS-01）は呼ぶ側が決める文字なので、説明が長くならないように切る。`press_key` も同じ決まり（共通の関数）。

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| TAP-RANGE-01 | 名前一つの長さ（`MAX_NAME_CHARS`） | 40 文字まではそのまま | 40 文字ちょうどはそのまま。41 文字から切る | 先頭の 40 文字に `…` を付ける |
| TAP-RANGE-02 | 並べる名前の数（`MAX_NAMES`） | 5 個まではすべて | 5 個ちょうどはすべて。6 個から切る | 名前の順で先頭の 5 個を並べ、後ろに「ほか 〈残りの数〉 個」を付ける |

## 結果の形（条件の組み合わせの表）

| 番号 | どんなとき | `isError` | `content` |
| --- | --- | --- | --- |
| TAP-FORM-01 | タップできた | `false` | 文字を一つだけ。「位置 (〈x〉, 〈y〉) をタップした」。〈x〉〈y〉は送った整数。画像は付けない |
| TAP-FORM-02 | タップできなかった。説明がある | `true` | 文字を一つだけ。一行目に `code`、二行目から説明。説明が何行あってもそのまま |
| TAP-FORM-03 | タップできなかった。説明がない（`internal_error`） | `true` | 文字を一つだけ。`code` の一行だけ |

## 失敗の原因

原因ごとの表。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| TAP-CAUSE-01 | 引数が誤っている | 呼ばれたとき | `invalid_arguments`（TAP-ARGS-01〜04 の各行） | どの引数がどう誤っているか。渡した値そのものは分からない（長い文字などを載せない） |
| TAP-CAUSE-02 | qata-agent がタップできなかった（`input_failed`。ロック中・UAC の確認の画面・ログオフ中など） | `AgentClient` | `input_failed`。説明は qata-agent の `detail`（[agent-client.md](agent-client.md) の AGT-TAP-06・07・08） | qata-agent が書いた理由 |
| TAP-CAUSE-03 | 位置が画面の外（画像の幅と高さの外、またはモニターのない所） | `AgentClient`（判断は qata-agent） | `position_out_of_screen`。説明は qata-agent の `detail`（受け付ける範囲）（AGT-TAP-09・10・11） | 受け付ける範囲。モニターのない所のときは、そのこと |
| TAP-CAUSE-04 | qata-agent の呼び出しがほかの形で失敗した | `AgentClient` | [agent-client.md](agent-client.md) の AGT-TAP・AGT-CAUSE で決まる `code`（`agent_unreachable`・`agent_timeout`・`agent_error`）と説明を、そのまま | 同表。`agent_timeout` のときは、qata-agent がタップしたかどうかは分からない（待つのをやめただけ）。呼び直すと二回タップすることがある（`description` と README に書く） |
| TAP-CAUSE-05 | ほかのどれでもない例外 | どこでも | `internal_error`（TAP-FORM-03） | なし（様子はログに出す） |

ログ：ツールが呼ばれたこと・返した `code` は [logging.md](logging.md) の LOG-EVENT-01〜04。タップさせる座標は LOG-EVENT-08（`debug`）。座標は確かめたあとの整数の組だけなので、秘密は入らない。

## 要件の段への提案

* TAP-ARGS-01〜04：引数の誤りの説明の文と、いくつも誤っているときに先に言う順（ほかの引数 → ない → 整数でない → 負の数）を仮に決めた
* TAP-ARGS-05：`1.0` のように小数の部分が 0 の数は、JSON Schema の `integer` のとおり整数として受けると仮に決めた。真偽の値は整数として受けない。とても大きな数は上限を確かめずに qata-agent に渡す（画面の外なら qata-agent が `position_out_of_screen` を返す）
* TAP-RANGE-01・02：取らない引数の名前は、一つ 40 文字・5 個までを説明に載せ、超えた分は切ると仮に決めた（`press_key` の KEY-ARGS-01 も同じにした）
* TAP-LIST-02：`inputSchema` は、起動のときに契約のファイルから読まず、コードに持ってテストで契約のファイルと突き合わせると仮に決めた（形が小さく、変わりにくいため。キーの名前の一覧のように長くない）
* TAP-LIST-03：`description` の文面を仮に決めた（画面の外のときの `code` と、`agent_timeout` のときはタップされたか分からないことも書く）
* AGT-TAP-01・03・04（[agent-client.md](agent-client.md)）：qata-agent の `200` の本文は、契約の形（`x`・`y` だけ）で、送った位置と同じときだけタップできたとする。違えば `agent_error` と仮に決めた

## 未決

なし
