# 起動の設定

`uv run qata-server` の引数と環境変数から、待ち受けのポートと qata-agent の場所を決める。使えない値なら、待ち受ける前に止まる。

関わる要件：0002（requirements/0002-mcp-screenshot/qata-server.md）、0003（requirements/0003-fixes-from-design/qata-server.md）
関わる契約：contracts/qata-server/mcp.md（ポートの既定）、contracts/qata-agent/openapi.yaml（qata-agent の場所の既定）、contracts/README.md（秘密を出さない）

コード：`src/qata_server/__main__.py`、`src/qata_server/agent/url.py` の `normalize_agent_url`
テスト：`tests/test_main.py`、`tests/agent/test_url.py`（`normalize_agent_url`）

## qata-agent の場所の決まり方（条件の組み合わせの表）

`--agent-url` と環境変数 `QATA_AGENT_URL` の組み合わせで、使う場所が決まる。「正しい」「誤り」は、下の値の範囲の表（BOOT-RANGE-03〜09）に合うかどうか。

| 番号 | `--agent-url` | `QATA_AGENT_URL` | 結果 |
| --- | --- | --- | --- |
| BOOT-COMB-01 | なし | ない | 既定の `http://127.0.0.1:8000` |
| BOOT-COMB-02 | なし | 空か、空白だけ | 既定の `http://127.0.0.1:8000`（設定していないものとして扱う） |
| BOOT-COMB-03 | なし | 正しい | 環境変数の場所 |
| BOOT-COMB-04 | なし | 誤り | 止まる（BOOT-CAUSE-04） |
| BOOT-COMB-05 | 正しい | ない | 引数の場所 |
| BOOT-COMB-06 | 正しい | 空か、空白だけ | 引数の場所 |
| BOOT-COMB-07 | 正しい | 正しい | 引数の場所（引数が勝つ） |
| BOOT-COMB-08 | 正しい | 誤り | 引数の場所（環境変数は確かめない） |
| BOOT-COMB-09 | 誤り | ない | 止まる（BOOT-CAUSE-03） |
| BOOT-COMB-10 | 誤り | 空か、空白だけ | 止まる（BOOT-CAUSE-03） |
| BOOT-COMB-11 | 誤り | 正しい | 止まる（BOOT-CAUSE-03） |
| BOOT-COMB-12 | 誤り | 誤り | 止まる（BOOT-CAUSE-03。引数の誤りだけを知らせる） |

手順の保存先（`--db-file`・`QATA_DB_FILE`）の決まり方と止まる原因は [procedure-store.md](procedure-store.md)。

待ち受けのポートは `--port` だけで決まり、環境変数はない。なければ既定の `8100`。

## 設定の値（値の範囲の表）

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| BOOT-RANGE-01 | `--port` | 1〜65535。なければ 8100 | 1・65535 は受け付ける。0・65536 は受け付けない | 止まる（BOOT-CAUSE-01・02） |
| BOOT-RANGE-02 | `--port` の書き方 | 半角の数字（`0`〜`9`）だけ。前の `0` はよい（`08100` は 8100） | `+8100`・`8_100`・前後の空白・全角の数字・`-1` は受け付けない | 止まる（BOOT-CAUSE-01） |
| BOOT-RANGE-03 | qata-agent の場所の方式 | `http`・`https`（大文字でもよい） | なし | 止まる（BOOT-CAUSE-03・04） |
| BOOT-RANGE-04 | qata-agent の場所の名前（ホスト） | 必ず要る（名前でも IP でもよい。IPv6 は `[::1]` の形） | なし | 止まる（BOOT-MSG-05） |
| BOOT-RANGE-05 | qata-agent の場所のポート | 省くか、1〜65535。`http://h:` のように空でもよい（方式の既定のポートになる） | 1・65535 は受け付ける。0・99999・数字でないものは受け付けない | 止まる（数字でなければ BOOT-MSG-04、範囲の外は BOOT-MSG-06） |
| BOOT-RANGE-06 | qata-agent の場所の道（パス） | あってもよい。末尾の `/` は除き、後ろに `/screenshot` を付けて呼ぶ。`@` は入れない（BOOT-RANGE-07） | なし | `@` があれば止まる（BOOT-MSG-02） |
| BOOT-RANGE-07 | qata-agent の場所のユーザー名・パスワード | 付けない。場所のどこにも `@` を入れない（ユーザー名・パスワードに `#`・`?`・`/` が入ると、URL として区切りを見分けられないので、`@` があるだけで断る） | `user@`（ユーザー名だけ）も、`http://h/a@b`（道の `@`）も受け付けない | 止まる（BOOT-MSG-02・03。BOOT-CAUSE-05） |
| BOOT-RANGE-08 | qata-agent の場所の `?`・`#` | 付けない | なし | 止まる（BOOT-MSG-01・03） |
| BOOT-RANGE-09 | qata-agent の場所の空白 | 前後の空白は除く。中には入れない | なし | 止まる（BOOT-MSG-07） |

待ち受けるアドレス（`127.0.0.1` に固定）は、MCP の口の表（[mcp-endpoint.md](mcp-endpoint.md) の EP-RANGE-01）にある。

## 場所の誤りの文（条件の組み合わせの表）

`--agent-url` と `QATA_AGENT_URL` の確かめで止まるときの文。どの文にも、入れた URL を一部も出さない（秘密がどこに入っていても漏らさないため。0003 でリードが決めた。[ADR 0008](../adr/0008-no-url-in-startup-errors.md)）。文は、何が誤りかだけを書き、前にどの設定から来たか（`argument --agent-url:` か「環境変数 QATA_AGENT_URL：」）が付く（BOOT-CAUSE-03・04）。

秘密の区切り（`@`・`?`・`#`）は、URL として読む前に、入れた文字にあるかどうかだけで見る。そのあとで URL として読んで確かめる。表の上から順に見て、最初に当たった行の文を出す（並びは見る順で、番号の順ではない）。

| 番号 | 入れた場所 | 文 |
| --- | --- | --- |
| BOOT-MSG-01 | `?` か `#` があり、`@` はない（`http://h/?token=secret`、`http://h/#secret`） | 「qata-agent の場所に ? や # は付けない」 |
| BOOT-MSG-02 | `@` があり、`?`・`#` はない（`http://user:secret@h`、`user@h`、道の `@` の `http://h/a@b`、方式のない `user:pw@h/x://y`、`user://secret@h:8000`） | 「qata-agent の場所に、ユーザー名やパスワード（…@）は付けない」 |
| BOOT-MSG-03 | `@` と、`?` か `#` の両方がある（`http://user:pa#ss@h:8000`、`http://h/?token=abc@SECRETTAIL`、`http://h/#k=v@SECRETTAIL`、`http://u:p@h/?q=a@b`） | 「qata-agent の場所に、ユーザー名やパスワード（…@）や、? や # は付けない」。どちらが秘密の区切りかは見分けない |
| BOOT-MSG-04 | URL として分けられない（`[` が閉じていない `http://[::1`、`ftp://[::1`） | 「qata-agent の場所を URL として読めない（ポートは数字、IPv6 は [ ] で囲む）」 |
| BOOT-MSG-05 | 方式が `http`・`https` でない、方式がない、ホストがない（`ftp://h`、`127.0.0.1:8000`、`http://`、空。ポートが誤っていても方式を先に見る：`ftp://h:99999`、`ftp://h:abc`） | 「qata-agent の場所は、http:// か https:// で始まり、名前（ホスト）のある URL にする」 |
| BOOT-MSG-08 | ポートが数字でない（`http://h:abc`）。空白を確かめたあとで httpx が読めないときも、同じ文 | 「qata-agent の場所を URL として読めない（ポートは数字、IPv6 は [ ] で囲む）」 |
| BOOT-MSG-06 | ポートが 1〜65535 の外（`http://h:0`、`http://h:99999`） | 「qata-agent の場所のポートは 1〜65535 にする」 |
| BOOT-MSG-07 | 中に空白がある（`http://a b/`） | 「qata-agent の場所に空白は入れない」 |

起動のあと（道具の結果とログ）では、場所をそのまま書く。起動のときに、ユーザー名・パスワード（`@`）・`?`・`#` のある場所を断るので、秘密は入らない（[agent-client.md](agent-client.md)）。

## 起動の失敗

原因ごとの表。

止まるときは、待ち受ける前に止まり、標準エラーに理由を出す。引数の誤りは argparse の形（`usage:` と `error:` の行）で出す。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| BOOT-CAUSE-01 | `--port` が半角の数字だけでない（BOOT-RANGE-02） | 引数を読むとき | 止まる（終了コード 2） | `invalid port value` と、入れた値 |
| BOOT-CAUSE-02 | `--port` が 1〜65535 の外 | 引数を読むとき | 止まる（終了コード 2） | 「ポートは 1〜65535」 |
| BOOT-CAUSE-03 | `--agent-url` が使えない | 引数を読むとき | 止まる（終了コード 2） | `argument --agent-url:` に続けて、どこが誤りか（BOOT-MSG）。入れた URL は出さない（BOOT-CAUSE-06） |
| BOOT-CAUSE-04 | `--agent-url` がなく、`QATA_AGENT_URL` が使えない | 引数を読んだあと | 止まる（終了コード 2） | 「環境変数 QATA_AGENT_URL：」に続けて、どこが誤りか（BOOT-MSG）。`--agent-url` の誤りとは書かない。入れた URL は出さない（BOOT-CAUSE-06） |
| BOOT-CAUSE-05 | qata-agent の場所に `@` がある（ユーザー名・パスワード。秘密に `#`・`?`・`://` が入っていても。道の `@` も。方式・ホスト・ポートがほかに誤っていても） | 引数を読むとき。URL として読む前に確かめる | 止まる（終了コード 2） | 「ユーザー名やパスワード（…@）は付けない」（BOOT-MSG-02・03）。ユーザー名もパスワードも、場所のほかの部分も出さない |
| BOOT-CAUSE-06 | qata-agent の場所に秘密（ユーザー名・パスワード、`?`・`#` の後ろ）が入っている。どの誤りで止まるときも | 引数を読むとき | 止まる（終了コード 2）。文には入れた URL を一部も出さない（場所の誤りの文の表） | どこが誤りかと、どの設定から来たか。秘密も、場所のほかの部分も出さない |
| BOOT-CAUSE-07 | 知らない引数（`--host` など） | 引数を読むとき | 止まる（終了コード 2） | `unrecognized arguments` と、その引数 |
| BOOT-CAUSE-08 | 待ち受けのポートを、ほかのプログラムが使っている | 待ち受けるとき（uvicorn） | 止まる（終了コード 3） | uvicorn のログの `error while attempting to bind on address` と、アドレスとポート |
| BOOT-CAUSE-09 | qata-agent が起動していない、場所が違う | 起動のときは確かめない | 起動する。道具を呼んだときに `agent_unreachable`（[agent-client.md](agent-client.md) の AGT-CAUSE-01） | 道具の結果で分かる |

キーの名前の一覧を読めないときも、待ち受ける前に止まる（[press-key.md](press-key.md) の KEY-CAUSE-05）。

BOOT-CAUSE-07・08 は、要件にも契約にもなく、作り方（argparse と uvicorn で起動する）を選んだことで生まれた原因。BOOT-CAUSE-09 は、qata-agent を qata-server のあとから起動してもよいように、起動のときに確かめないと決めたもの。

## 要件の段への提案

* BOOT-CAUSE-06・BOOT-MSG：0003 の要件は「URL を入れるときは伏せる」だったが、伏せる手順を直すたびに別の形で秘密が出る道ができたので、リードが「起動のときのエラーには、入れた URL を一部も出さない」と決めた。表はこの形に書き直した（伏せ方の表 BOOT-MASK は消した）。要件の文（伏せた URL を出す）を、この形に合わせて直してほしい
* BOOT-MSG-01〜03：`@`・`?`・`#` は URL として読む前に、文字にあるかどうかだけで見る。両方あるときは、どちらが秘密の区切りかを見分けず、両方を書く（BOOT-MSG-03）
* BOOT-RANGE-07・BOOT-CAUSE-05：場所のどこかに `@` があれば断る。道に `@` を入れた場所（`http://h/a@b`）も断ることになるが、qata-agent の場所の道に `@` は要らないと考える

## 未決

なし
