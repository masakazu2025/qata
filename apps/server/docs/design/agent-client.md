# qata-agent の呼び出し

qata-agent の `GET /screenshot` を呼び、撮れた PNG を返すか、失敗を `ToolFailure`（道具のエラーの `code` と説明）にして投げる。待つ時間と、読む大きさに上限を置く。

関わる要件：0002（requirements/0002-mcp-screenshot/qata-server.md）
関わる契約：contracts/qata-agent/openapi.yaml、contracts/schemas/problem.schema.json、contracts/qata-server/mcp.md（エラーの code）

コード：`src/qata_server/agent.py` の `AgentClient`
テスト：`tests/test_agent.py`

## やり取り（シーケンス図）

番号：`AGT-SEQ-01`（撮れる）、`AGT-SEQ-02`（qata-agent がエラーを返す）、`AGT-SEQ-03`（つながらない・切れる・遅い）

呼ぶたびに httpx のクライアントを作り、終わったら閉じる。転送（3xx）には付いていかない。

```mermaid
sequenceDiagram
    participant G as AgentClient
    participant A as qata-agent

    G->>A: GET <場所>/screenshot（Accept: image/png）
    alt AGT-SEQ-01 撮れる
        A-->>G: 200 image/png
        Note over G: 64 MB まで読む。content-type と PNG の印を確かめる
        G-->>G: PNG を返す
    else AGT-SEQ-02 qata-agent がエラーを返す
        A-->>G: 200 以外（Problem）
        Note over G: 64 KB まで読み、Problem として読む
        G-->>G: ToolFailure（screenshot_failed か agent_error）
    else AGT-SEQ-03 つながらない・切れる・遅い
        A--xG: つながらない・途中で切れる・応答がない
        G-->>G: ToolFailure（agent_unreachable か agent_timeout）
    end
```

## 応答の見分け

条件の組み合わせの表。

応答を受けたあとの見分け。「本文」は、上限（AGT-RANGE-01・02）の内側で読めたかどうか。説明の文は、どれも「qata-agent（〈場所〉）」で始まる（`screenshot_failed` を除く）。

| 番号 | HTTP | 本文 | content-type・中身 | 返すもの |
| --- | --- | --- | --- | --- |
| AGT-COMB-01 | 200 | 64 MB まで | `image/png`（`; ...` の引数が付いてもよい）で、先頭が PNG の印 | PNG を返す |
| AGT-COMB-02 | 200 | 64 MB まで | `image/png` だが、先頭が PNG の印でない | `agent_error`「の応答が PNG でない（HTTP 200、content-type image/png）」 |
| AGT-COMB-03 | 200 | 64 MB まで | `image/png` でない | `agent_error`「の応答が PNG でない（HTTP 200、content-type 〈型〉）」 |
| AGT-COMB-04 | 200 | 64 MB まで | content-type がない | `agent_error`「の応答が PNG でない（HTTP 200、content-type なし）」 |
| AGT-COMB-05 | 200 | 64 MB まで | `IMAGE/PNG` など大文字で、先頭が PNG の印 | いまは `agent_error`（AGT-COMB-03 と同じ）。型の名前は大文字・小文字を区別しないので、PNG として受けるのが正しいと考える（不具合。未決） |
| AGT-COMB-06 | 200 | `Content-Length` が 64 MB を超える | 見ない | `agent_error`「の応答が大きすぎる（HTTP 200、上限 64 MB）」。本文を読み始めない |
| AGT-COMB-07 | 200 | 読むうちに 64 MB を超える | 見ない | `agent_error`（AGT-COMB-06 と同じ文）。超えたところで読むのをやめる |
| AGT-COMB-08 | 200 以外（ステータスは問わない） | 64 KB まで | Problem で、`code` が `screenshot_failed`、`detail` がある | `screenshot_failed`。説明は qata-agent の `detail` そのまま |
| AGT-COMB-09 | 200 以外 | 64 KB まで | Problem で、`code` が `screenshot_failed`、`detail` がなく `title` がある | `screenshot_failed`。説明は qata-agent の `title` |
| AGT-COMB-10 | 200 以外 | 64 KB まで | Problem で、`code` が `screenshot_failed`、`detail` も `title` もない | `screenshot_failed`「qata-agent が画面を撮れなかった」 |
| AGT-COMB-11 | 200 以外 | 64 KB まで | Problem で、`code` がほか（`client_not_allowed`・`not_found`・`method_not_allowed`・`internal_error` など）、`detail` か `title` がある | `agent_error`「がエラーを返した（HTTP 〈ステータス〉、code 〈code〉）」。次の行に `detail`（なければ `title`） |
| AGT-COMB-12 | 200 以外 | 64 KB まで | Problem で、`code` がほか、`detail` も `title` もない | `agent_error`「がエラーを返した（HTTP 〈ステータス〉、code 〈code〉）」の一行 |
| AGT-COMB-13 | 200 以外 | 64 KB まで | JSON でない、または JSON のオブジェクトでない | `agent_error`「がエラーを返した（HTTP 〈ステータス〉）」 |
| AGT-COMB-14 | 200 以外 | 64 KB まで | JSON のオブジェクトだが、`code` が文字でない | `agent_error`「がエラーを返した（HTTP 〈ステータス〉）」。`detail` か `title` があれば次の行に |
| AGT-COMB-15 | 200 以外 | 64 KB を超える | 見ない（`screenshot_failed` でも） | `agent_error`「がエラーを返した（HTTP 〈ステータス〉）」。本文を読まない |
| AGT-COMB-16 | 3xx（転送） | 64 KB まで | どれでも | 付いていかない。AGT-COMB-08〜14 のどれか（ふつうは `agent_error`「がエラーを返した（HTTP 302）」） |
| AGT-COMB-17 | 200 以外の 2xx（`204` など） | 64 KB まで | どれでも | AGT-COMB-08〜14 のどれか（ふつうは `agent_error`「がエラーを返した（HTTP 204）」）。「エラー」と書くのが合うかは未決 |

## つなぐ・読むときの失敗

原因ごとの表。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| AGT-CAUSE-01 | qata-agent が待ち受けていない、名前が引けない、場所が違う（`ConnectError`） | つなぐとき | `agent_unreachable`「qata-agent（〈場所〉）につながらない」 | どこにつなごうとしたか |
| AGT-CAUSE-02 | つなぐまでに 5 秒かかった（`ConnectTimeout`） | つなぐとき | `agent_unreachable`（AGT-CAUSE-01 と同じ文） | 同上 |
| AGT-CAUSE-03 | つないだあとで切れた（`ReadError`・`WriteError` など） | 送る・読むとき | `agent_unreachable`「qata-agent（〈場所〉）とのつながりが途中で切れた」 | 同上と、途中で切れたこと |
| AGT-CAUSE-04 | 一回の読み書きが 15 秒を超えた（`ReadTimeout`・`WriteTimeout`・`PoolTimeout`） | 送る・読むとき | `agent_timeout`「qata-agent（〈場所〉）が 15 秒のうちに応答しない」 | 上限の秒数 |
| AGT-CAUSE-05 | 呼び出しの全体が 15 秒を超えた（少しずつ届くなど） | どこでも（`anyio.fail_after`） | `agent_timeout`（AGT-CAUSE-04 と同じ文） | 同上 |
| AGT-CAUSE-06 | 応答が HTTP として読めない（`RemoteProtocolError` など、ほかの httpx の失敗） | 読むとき | `agent_error`「qata-agent（〈場所〉）の応答を読めない（〈httpx の例外の種類〉）」 | 例外の種類 |
| AGT-CAUSE-07 | 場所を URL として使えない（`InvalidURL`。起動のときに確かめているので、ふつうは起きない） | つなぐ前 | `agent_error`「qata-agent（〈場所〉）の場所を URL として使えない（InvalidURL）」 | 同上 |
| AGT-CAUSE-08 | 応答が大きすぎる | 読むとき | AGT-COMB-06・07・15 | 上限の大きさ |
| AGT-CAUSE-09 | httpx のものでない例外 | どこでも | 受けずにそのまま投げる。道具は `internal_error`（[take-screenshot.md](take-screenshot.md) の SHOT-CAUSE-04） | なし |
| AGT-CAUSE-10 | 圧縮した本文を展開できない（`DecodingError`。`Content-Encoding` と中身が合わない） | 読むとき | `agent_error`「qata-agent（〈場所〉）の応答を読めない（DecodingError）」（AGT-CAUSE-06 と同じ扱い） | 例外の種類 |

説明の文の〈場所〉には、ユーザー名・パスワードは入らない（起動のときに断る。[startup.md](startup.md) の BOOT-RANGE-07）。ログには、例外の種類と文（`repr`）を出す。

AGT-CAUSE-02・04〜08・10 と AGT-COMB-04〜07・13〜17 は、要件にも契約にもなく、作り方（httpx で呼ぶ、待つ時間と大きさに上限を置く、転送に付いていかない）を選んだことで生まれた原因。

## 上限の値（値の範囲の表）

どれも起動のときには変えられない（[ADR 0003](../adr/0003-agent-timeout.md)・[ADR 0005](../adr/0005-agent-response-limit.md)）。

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| AGT-RANGE-01 | 撮れた PNG の大きさ（`MAX_PNG_BYTES`） | 64 MB（67,108,864 バイト）まで。数えるのは、圧縮（`Content-Encoding`）を展開したあとの大きさ。httpx の既定で `Accept-Encoding: gzip, deflate` を送るので、qata-agent が圧縮して返せば展開して受ける。先に見る `Content-Length` は展開する前の大きさなので、圧縮した本文は `Content-Length` が上限の内でも、展開しながら数えて超えたところでやめる | ちょうどは受ける。1 バイト超えると受けない | `agent_error`（AGT-COMB-06・07） |
| AGT-RANGE-02 | エラーの本文の大きさ（`MAX_PROBLEM_BYTES`） | 64 KB（65,536 バイト）まで。数え方は AGT-RANGE-01 と同じ（展開したあと） | ちょうどは読む。1 バイト超えると読まない | 本文を読まず、ステータスだけで `agent_error`（AGT-COMB-15） |
| AGT-RANGE-03 | 呼び出しの全体の時間（`DEFAULT_TIMEOUT`） | 15 秒まで。一回の読み書きの上限も 15 秒 | 15 秒を過ぎたら | `agent_timeout`（AGT-CAUSE-04・05） |
| AGT-RANGE-04 | つなぐまでの時間（`CONNECT_TIMEOUT`） | 5 秒まで。全体の上限が 5 秒より短いときは、全体の上限 | 5 秒を過ぎたら | `agent_unreachable`（AGT-CAUSE-02） |

## 要件の段への提案

* AGT-RANGE-01・AGT-CAUSE-10：qata-agent の応答の圧縮を受けるかを決めてほしい。いまは httpx の既定で `Accept-Encoding: gzip, deflate` を送り、圧縮して返されれば展開して受ける（上限は展開したあとの大きさで数える）。qata-agent はいまは圧縮しないので困らない。PNG はもう圧縮されているので、圧縮しても小さくならず、展開の失敗（AGT-CAUSE-10）と、少ないバイトで大きく展開される本文を受ける道が増えるだけになる。`Accept-Encoding: identity` を送って、圧縮を受けないと決めるのがよいと考える。契約（contracts/qata-agent/openapi.yaml）に書くなら、qata-agent が圧縮しないことも一緒に決める

## 未決

* AGT-COMB-05：content-type が大文字の `IMAGE/PNG` だと、PNG でないとして断る。qata-agent は小文字で返すので、いまは困らない。直すなら型の名前を小文字にしてから比べる（テストは `xfail(strict=True, raises=AssertionError)` で、直したら落ちて知らせる）
* AGT-RANGE-01・AGT-CAUSE-10：上の提案のとおり
* AGT-COMB-17：`200` 以外の 2xx を「エラーを返した」と書く。2xx を返す qata-agent はないので、いまは困らない
