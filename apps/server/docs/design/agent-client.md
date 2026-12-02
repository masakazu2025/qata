# qata-agent の呼び出し

qata-agent の `GET /screenshot` を呼び、撮れた PNG を返すか、`POST /key-press` を呼び、キーを押させるか、`POST /tap` を呼び、画面の位置をタップさせる。失敗は `QataError`（ツールのエラーの `code` と説明）にして投げる。待つ時間と、読む大きさに上限を置く。つなぐ・読むときの失敗（AGT-CAUSE）と上限（AGT-RANGE）は、どの呼び出しでも同じ。

関わる要件：0002（requirements/0002-mcp-screenshot/qata-server.md）、0003（requirements/0003-fixes-from-design/qata-server.md）、0004（requirements/0004-key-press/qata-server.md）、0005（requirements/0005-tap/qata-server.md）
関わる契約：contracts/qata-agent/openapi.yaml、contracts/schemas/screen-position.schema.json、contracts/schemas/problem.schema.json、contracts/qata-server/mcp.md（エラーの code）、contracts/README.md（秘密を出さない）

コード：`src/qata_server/agent/`（`client.py` の `AgentClient`、応答の見分けは `response.py`、キーを押した応答の見分けは `key_press.py`、タップした応答の見分けは `tap.py`）
テスト：`tests/agent/test_client.py`、`tests/agent/test_response.py`、`tests/agent/test_key_press.py`、`tests/agent/test_tap.py`

手順の中で渡した値に置き換えた操作では、下の表で送ったキー・位置を載せるところは「（渡した値）」になる（[procedure-values.md](procedure-values.md) の VAL-HIDE-03・04）。

## やり取り（シーケンス図）

番号：`AGT-SEQ-01`（撮れる）、`AGT-SEQ-02`（qata-agent がエラーを返す）、`AGT-SEQ-03`（つながらない・切れる・遅い）、`AGT-SEQ-04`（キーを押せる。下の「キーを押す応答の見分け」）、`AGT-SEQ-05`（タップできる。下の「タップする応答の見分け」）

呼ぶたびに httpx のクライアントを作り、終わったら閉じる。転送（3xx）には付いていかない。圧縮を受けないことを `Accept-Encoding: identity` で知らせ、圧縮した応答が来ても展開しない（AGT-COMB-18。[ADR 0007](../adr/0007-agent-response-not-compressed.md)）。

```mermaid
sequenceDiagram
    participant G as AgentClient
    participant A as qata-agent

    G->>A: GET <場所>/screenshot（Accept: image/png、Accept-Encoding: identity）
    alt AGT-SEQ-01 撮れる
        A-->>G: 200 image/png
        Note over G: 64 MB まで読む。content-type と PNG の印を確かめる
        G-->>G: PNG を返す
    else AGT-SEQ-02 qata-agent がエラーを返す
        A-->>G: 2xx 以外（Problem）
        Note over G: 64 KB まで読み、Problem として読む
        G-->>G: QataError（screenshot_failed か agent_error）
    else AGT-SEQ-03 つながらない・切れる・遅い
        A--xG: つながらない・途中で切れる・応答がない
        G-->>G: QataError（agent_unreachable か agent_timeout）
    end
```

キーを押すときは、送るものと、`200` の見分けだけが違う。エラー（2xx 以外）・つなぐ・読むときの失敗の扱いは同じ。

```mermaid
sequenceDiagram
    participant G as AgentClient
    participant A as qata-agent

    G->>A: POST <場所>/key-press（{"key": "<名前>"}、Accept: application/json、Accept-Encoding: identity）
    alt AGT-SEQ-04 キーを押せる
        A-->>G: 200 application/json {"key": "<名前>"}
        Note over G: 64 KB まで読む。形と、送った名前と同じかを確かめる
        G-->>G: 押せた（返す値はない）
    end
```

タップするときも、送るものと、`200` の見分けだけが違う。

```mermaid
sequenceDiagram
    participant G as AgentClient
    participant A as qata-agent

    G->>A: POST <場所>/tap（{"x": <x>, "y": <y>}、Accept: application/json、Accept-Encoding: identity）
    alt AGT-SEQ-05 タップできる
        A-->>G: 200 application/json {"x": <x>, "y": <y>}
        Note over G: 64 KB まで読む。形と、送った位置と同じかを確かめる
        G-->>G: タップできた（返す値はない）
    end
```

## 応答の見分け

条件の組み合わせの表。

応答を受けたあとの見分け。「本文」は、上限（AGT-RANGE-01・02）の内側で読めたかどうか。説明の文は、どれも「qata-agent（〈場所〉）」で始まる（`screenshot_failed` を除く）。〈場所〉は、起動のときに確かめた場所をそのまま書く（下の表のあとの注）。

見る順番は、`Content-Encoding`（AGT-COMB-18）、HTTP のステータス、本文の大きさ、content-type・中身。

| 番号 | HTTP | 本文 | content-type・中身 | 返すもの |
| --- | --- | --- | --- | --- |
| AGT-COMB-01 | 200 | 64 MB まで | `image/png`（`; ...` の引数が付いてもよい）で、先頭が PNG の印 | PNG を返す |
| AGT-COMB-02 | 200 | 64 MB まで | `image/png` だが、先頭が PNG の印でない | `agent_error`「の応答が PNG でない（HTTP 200、content-type image/png）」 |
| AGT-COMB-03 | 200 | 64 MB まで | `image/png` でない | `agent_error`「の応答が PNG でない（HTTP 200、content-type 〈型〉）」 |
| AGT-COMB-04 | 200 | 64 MB まで | content-type がない | `agent_error`「の応答が PNG でない（HTTP 200、content-type なし）」 |
| AGT-COMB-05 | 200 | 64 MB まで | `IMAGE/PNG`・`Image/Png` など大文字が混じり、先頭が PNG の印 | PNG を返す（型の名前は大文字・小文字を区別せずに比べる） |
| AGT-COMB-06 | 200 | `Content-Length` が 64 MB を超える | 見ない | `agent_error`「の応答が大きすぎる（HTTP 200、上限 64 MB）」。本文を読み始めない |
| AGT-COMB-07 | 200 | 読むうちに 64 MB を超える | 見ない | `agent_error`（AGT-COMB-06 と同じ文）。超えたところで読むのをやめる |
| AGT-COMB-08 | 2xx 以外（ステータスは問わない） | 64 KB まで | Problem で、`code` が `screenshot_failed`、`detail` がある | `screenshot_failed`。説明は qata-agent の `detail` そのまま |
| AGT-COMB-09 | 2xx 以外 | 64 KB まで | Problem で、`code` が `screenshot_failed`、`detail` がなく `title` がある | `screenshot_failed`。説明は qata-agent の `title` |
| AGT-COMB-10 | 2xx 以外 | 64 KB まで | Problem で、`code` が `screenshot_failed`、`detail` も `title` もない | `screenshot_failed`「qata-agent が画面を撮れなかった」 |
| AGT-COMB-11 | 2xx 以外 | 64 KB まで | Problem で、`code` がほか（`client_not_allowed`・`not_found`・`method_not_allowed`・`internal_error` など）、`detail` か `title` がある | `agent_error`「がエラーを返した（HTTP 〈ステータス〉、code 〈code〉）」。次の行に `detail`（なければ `title`） |
| AGT-COMB-12 | 2xx 以外 | 64 KB まで | Problem で、`code` がほか、`detail` も `title` もない | `agent_error`「がエラーを返した（HTTP 〈ステータス〉、code 〈code〉）」の一行 |
| AGT-COMB-13 | 2xx 以外 | 64 KB まで | JSON でない、または JSON のオブジェクトでない | `agent_error`「がエラーを返した（HTTP 〈ステータス〉）」 |
| AGT-COMB-14 | 2xx 以外 | 64 KB まで | JSON のオブジェクトだが、`code` が文字でない | `agent_error`「がエラーを返した（HTTP 〈ステータス〉）」。`detail` か `title` があれば次の行に |
| AGT-COMB-15 | 2xx 以外 | 64 KB を超える | 見ない（`screenshot_failed` でも） | `agent_error`「がエラーを返した（HTTP 〈ステータス〉）」。本文を読まない |
| AGT-COMB-16 | 3xx（転送） | 64 KB まで | どれでも | 付いていかない。AGT-COMB-08〜14 のどれか（ふつうは `agent_error`「がエラーを返した（HTTP 302）」） |
| AGT-COMB-17 | 200 以外の 2xx（`201`・`204` など） | 読まない | 見ない（Problem でも） | `agent_error`「が思っていない応答を返した（HTTP 〈ステータス〉）」。本文を読まない |
| AGT-COMB-18 | どれでも | 読まない | `Content-Encoding` があり、`identity` でない（`gzip` など。大文字・小文字は区別しない） | `agent_error`「の応答が圧縮されている（Content-Encoding 〈値〉）」。〈値〉は先頭の 40 文字までで、長ければ後ろに `…` を付ける（ログも同じ）。本文を読まず、展開しない（契約では qata-agent は圧縮しない） |

## キーを押す応答の見分け

条件の組み合わせの表。`POST /key-press` の応答を受けたあとの見分け。見る順番と説明の文の頭は、上の「応答の見分け」と同じ。

| 番号 | HTTP | 本文 | content-type・中身 | 返すもの |
| --- | --- | --- | --- | --- |
| AGT-PRESS-01 | 200 | 64 KB まで | `application/json`（`; ...` の引数が付いてもよい。大文字・小文字は区別しない）で、`{"key": <送った名前>}`（ほかの欄はない） | 押せた |
| AGT-PRESS-02 | 200 | 64 KB まで | `application/json` でない、または content-type がない | `agent_error`「の応答が契約の形でない（HTTP 200、content-type 〈型〉）」。ないときは〈型〉を「なし」 |
| AGT-PRESS-03 | 200 | 64 KB まで | `application/json` だが、JSON でない・オブジェクトでない・`key` がない・`key` が文字でない・ほかの欄がある | `agent_error`「の応答が契約の形でない（HTTP 200）」 |
| AGT-PRESS-04 | 200 | 64 KB まで | 形は合うが、`key` が送った名前と違う | `agent_error`「が、送ったキー（〈送った名前〉）と違うキーを押したと返した」。qata-agent の返した値は載せない |
| AGT-PRESS-05 | 200 | `Content-Length` が 64 KB を超える、または読むうちに超える | 見ない | `agent_error`「の応答が大きすぎる（HTTP 200、上限 64 KB）」。読むのをやめる |
| AGT-PRESS-06 | 2xx 以外（ステータスは問わない） | 64 KB まで | Problem で、`code` が `input_failed`、`detail` がある | `input_failed`。説明は qata-agent の `detail` そのまま |
| AGT-PRESS-07 | 2xx 以外 | 64 KB まで | Problem で、`code` が `input_failed`、`detail` がなく `title` がある | `input_failed`。説明は qata-agent の `title` |
| AGT-PRESS-08 | 2xx 以外 | 64 KB まで | Problem で、`code` が `input_failed`、`detail` も `title` もない | `input_failed`「qata-agent がキーを押せなかった」 |
| AGT-PRESS-09 | 2xx 以外 | 64 KB まで | Problem で、`code` がほか（`invalid_request`・`screenshot_failed`・`not_found` など） | `agent_error`。文は AGT-COMB-11・12 と同じ |
| AGT-PRESS-10 | 2xx 以外・3xx・200 以外の 2xx・圧縮した応答・64 KB を超えるエラーの本文 | — | Problem でない、`code` が文字でない、など | AGT-COMB-13・14・15・16・17・18 と同じ（`input_failed` でも、本文を読まないときは `agent_error`） |

AGT-PRESS-02〜05・09・10 は、要件の「`input_failed` 以外のエラー、`200` の本文が契約の形でない」を、どこまで確かめるかとして仮に決めたもの。

## タップする応答の見分け

条件の組み合わせの表。`POST /tap` の応答を受けたあとの見分け。見る順番と説明の文の頭は、上の「応答の見分け」と同じ。qata-agent のエラーのうち、`input_failed` と `position_out_of_screen` の二つを、そのまま通す。

| 番号 | HTTP | 本文 | content-type・中身 | 返すもの |
| --- | --- | --- | --- | --- |
| AGT-TAP-01 | 200 | 64 KB まで | `application/json`（`; ...` の引数が付いてもよい。大文字・小文字は区別しない）で、`{"x": <送った x>, "y": <送った y>}`（ほかの欄はない。`x`・`y` は JSON の整数で、`1.0` のような小数点の付いた数と真偽は、契約の形でないとする） | タップできた |
| AGT-TAP-02 | 200 | 64 KB まで | `application/json` でない、または content-type がない | `agent_error`「の応答が契約の形でない（HTTP 200、content-type 〈型〉）」。ないときは〈型〉を「なし」 |
| AGT-TAP-03 | 200 | 64 KB まで | `application/json` だが、JSON でない・オブジェクトでない・`x` か `y` がない・整数でない（`1.0`・真偽も）・ほかの欄がある | `agent_error`「の応答が契約の形でない（HTTP 200）」 |
| AGT-TAP-04 | 200 | 64 KB まで | 形は合うが、位置が送った位置と違う | `agent_error`「が、送った位置（(〈x〉, 〈y〉)）と違う位置をタップしたと返した」。〈x〉〈y〉は送った値。qata-agent の返した値は載せない |
| AGT-TAP-05 | 200 | `Content-Length` が 64 KB を超える、または読むうちに超える | 見ない | `agent_error`「の応答が大きすぎる（HTTP 200、上限 64 KB）」。読むのをやめる |
| AGT-TAP-06 | 2xx 以外（ステータスは問わない） | 64 KB まで | Problem で、`code` が `input_failed`、`detail` がある | `input_failed`。説明は qata-agent の `detail` そのまま |
| AGT-TAP-07 | 2xx 以外 | 64 KB まで | Problem で、`code` が `input_failed`、`detail` がなく `title` がある | `input_failed`。説明は qata-agent の `title` |
| AGT-TAP-08 | 2xx 以外 | 64 KB まで | Problem で、`code` が `input_failed`、`detail` も `title` もない | `input_failed`「qata-agent がタップできなかった」 |
| AGT-TAP-09 | 2xx 以外 | 64 KB まで | Problem で、`code` が `position_out_of_screen`、`detail` がある | `position_out_of_screen`。説明は qata-agent の `detail`（受け付ける範囲）そのまま |
| AGT-TAP-10 | 2xx 以外 | 64 KB まで | Problem で、`code` が `position_out_of_screen`、`detail` がなく `title` がある | `position_out_of_screen`。説明は qata-agent の `title` |
| AGT-TAP-11 | 2xx 以外 | 64 KB まで | Problem で、`code` が `position_out_of_screen`、`detail` も `title` もない | `position_out_of_screen`「位置が画面の外」 |
| AGT-TAP-12 | 2xx 以外 | 64 KB まで | Problem で、`code` がほか（`invalid_request`・`screenshot_failed`・`not_found` など） | `agent_error`。文は AGT-COMB-11・12 と同じ |
| AGT-TAP-13 | 2xx 以外・3xx・200 以外の 2xx・圧縮した応答・64 KB を超えるエラーの本文 | — | Problem でない、`code` が文字でない、など | AGT-COMB-13・14・15・16・17・18 と同じ（`input_failed`・`position_out_of_screen` でも、本文を読まないときは `agent_error`） |

AGT-TAP-02〜05・12・13 は、要件の「`input_failed`・`position_out_of_screen` 以外のエラー、`200` の本文が契約の形でない」を、どこまで確かめるかとして仮に決めたもの。AGT-PRESS と同じ決め方にそろえた。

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
| AGT-CAUSE-10 | qata-agent が、断っても圧縮して返した（`Content-Encoding` が `identity` でない） | 応答を受けたとき | AGT-COMB-18。展開しないので、展開の失敗（`DecodingError`）も、少ないバイトで大きく展開される本文も受けない | 圧縮の方式 |

説明の文の〈場所〉は、そのまま書く。起動のときにユーザー名・パスワード（`@`）・`?`・`#` のある場所を断る（[startup.md](startup.md) の BOOT-RANGE-07・08）ので、秘密は入らない。ログには場所を出さず、例外の種類と文（`repr`）を `debug` で出す（[logging.md](logging.md) の LOG-EVENT-06）。httpx の例外の文には、場所の URL が入らない。

AGT-CAUSE-02・04〜08・10 と AGT-COMB-04〜07・13〜18 は、要件にも契約にもなく、作り方（httpx で呼ぶ、待つ時間と大きさに上限を置く、転送に付いていかない、圧縮を断る）を選んだことで生まれた原因。

## 上限の値（値の範囲の表）

どれも起動のときには変えられない（[ADR 0003](../adr/0003-agent-timeout.md)・[ADR 0005](../adr/0005-agent-response-limit.md)）。

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| AGT-RANGE-01 | 撮れた PNG の大きさ（`MAX_PNG_BYTES`） | 64 MB（67,108,864 バイト）まで。`Accept-Encoding: identity` を送り、圧縮した応答は読まずに断る（AGT-COMB-18）ので、数えるのは届いたバイトそのもの | ちょうどは受ける。1 バイト超えると受けない | `agent_error`（AGT-COMB-06・07） |
| AGT-RANGE-02 | エラーの本文の大きさ（`MAX_PROBLEM_BYTES`） | 64 KB（65,536 バイト）まで。数え方は AGT-RANGE-01 と同じ | ちょうどは読む。1 バイト超えると読まない | 本文を読まず、ステータスだけで `agent_error`（AGT-COMB-15） |
| AGT-RANGE-03 | 呼び出しの全体の時間（`DEFAULT_TIMEOUT`） | 15 秒まで。一回の読み書きの上限も 15 秒 | 15 秒を過ぎたら | `agent_timeout`（AGT-CAUSE-04・05） |
| AGT-RANGE-04 | つなぐまでの時間（`CONNECT_TIMEOUT`） | 5 秒まで。全体の上限が 5 秒より短いときは、全体の上限 | 5 秒を過ぎたら | `agent_unreachable`（AGT-CAUSE-02） |
| AGT-RANGE-05 | キーを押せた応答（`200`）の本文の大きさ（`MAX_KEY_PRESS_BYTES`） | 64 KB（65,536 バイト）まで。エラーの本文（AGT-RANGE-02）と同じ数え方・同じ大きさ | ちょうどは受ける。1 バイト超えると受けない | `agent_error`（AGT-PRESS-05） |
| AGT-RANGE-06 | タップできた応答（`200`）の本文の大きさ（`MAX_TAP_BYTES`） | 64 KB（65,536 バイト）まで。エラーの本文（AGT-RANGE-02）と同じ数え方・同じ大きさ | ちょうどは受ける。1 バイト超えると受けない | `agent_error`（AGT-TAP-05） |

## 要件の段への提案

* AGT-PRESS-01・03・04：qata-agent の `200` の本文は、契約の形（`key` だけ）で、送った名前と同じ `key` のときだけ押せたとする。違えば `agent_error` と仮に決めた
* AGT-RANGE-05：キーを押せた応答の本文の上限は、エラーの本文と同じ 64 KB と仮に決めた
* AGT-TAP-01・03・04：qata-agent の `200` の本文は、契約の形（`x`・`y` だけ）で、送った位置と同じときだけタップできたとする。違えば `agent_error` と仮に決めた。AGT-RANGE-06：その本文の上限も 64 KB と仮に決めた
* AGT-TAP-11：`position_out_of_screen` に `detail` も `title` もないときの説明を「位置が画面の外」と仮に決めた
* AGT-COMB-18・AGT-CAUSE-10：0003 で「圧縮を受けない（`Accept-Encoding: identity` を送る）」と決まった。送っても qata-agent が圧縮して返したときは、展開して受けず、`agent_error`「の応答が圧縮されている」で断ると仮に決めた（[ADR 0007](../adr/0007-agent-response-not-compressed.md)）。契約では qata-agent は圧縮しないので、契約に従う qata-agent では起きない
* AGT-COMB-17：`200` 以外の 2xx は、本文を読まずに「思っていない応答を返した」とだけ書くと仮に決めた。2xx の本文は Problem ではないと考え、`code` や `detail` を読まない

## 未決

なし
