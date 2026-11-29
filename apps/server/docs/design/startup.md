# 起動の設定

`uv run qata-server` の引数と環境変数から、待ち受けのポートと qata-agent の場所を決める。使えない値なら、待ち受ける前に止まる。

関わる要件：0002（requirements/0002-mcp-screenshot/qata-server.md）
関わる契約：contracts/qata-server/mcp.md（ポートの既定）、contracts/qata-agent/openapi.yaml（qata-agent の場所の既定）

コード：`src/qata_server/__main__.py`、`src/qata_server/agent.py` の `normalize_agent_url`
テスト：`tests/test_main.py`、`tests/test_agent.py`（`normalize_agent_url`）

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

待ち受けのポートは `--port` だけで決まり、環境変数はない。なければ既定の `8100`。

## 設定の値（値の範囲の表）

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| BOOT-RANGE-01 | `--port` | 整数の 1〜65535。なければ 8100 | 1・65535 は受け付ける。0・65536 は受け付けない | 止まる（BOOT-CAUSE-01・02） |
| BOOT-RANGE-02 | `--port` の書き方の揺れ | Python の `int` が読めるものは受け付ける（`+8100`、`8_100`、前後の空白、全角の数字） | なし | 受け付ける（未決） |
| BOOT-RANGE-03 | qata-agent の場所の方式 | `http`・`https`（大文字でもよい） | なし | 止まる（BOOT-CAUSE-03・04） |
| BOOT-RANGE-04 | qata-agent の場所の名前（ホスト） | 必ず要る（名前でも IP でもよい。IPv6 は `[::1]` の形） | なし | 止まる。いまは入れた URL をそのまま出す（`http://user:secret@` ならパスワードも出る。BOOT-CAUSE-06） |
| BOOT-RANGE-05 | qata-agent の場所のポート | 省くか、1〜65535。`http://h:` のように空でもよい（方式の既定のポートになる） | 1・65535 は受け付ける。0・99999・数字でないものは受け付けない | 止まる |
| BOOT-RANGE-06 | qata-agent の場所の道（パス） | あってもよい。末尾の `/` は除き、後ろに `/screenshot` を付けて呼ぶ | なし | なし |
| BOOT-RANGE-07 | qata-agent の場所のユーザー名・パスワード | 付けない | `user@`（ユーザー名だけ）も受け付けない | 止まる。エラーの文に URL を出さない（BOOT-CAUSE-05） |
| BOOT-RANGE-08 | qata-agent の場所の `?`・`#` | 付けない | なし | 止まる。いまは入れた URL をそのまま出すので、`?`・`#` の後ろ（`?token=secret` など）も出る（BOOT-CAUSE-06） |
| BOOT-RANGE-09 | qata-agent の場所の空白 | 前後の空白は除く。中には入れない | なし | 止まる |

待ち受けるアドレス（`127.0.0.1` に固定）は、MCP の口の表（[mcp-endpoint.md](mcp-endpoint.md) の EP-RANGE-01）にある。

## 起動の失敗

原因ごとの表。

止まるときは、待ち受ける前に止まり、標準エラーに理由を出す。引数の誤りは argparse の形（`usage:` と `error:` の行）で出す。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| BOOT-CAUSE-01 | `--port` が整数でない | 引数を読むとき | 止まる（終了コード 2） | `invalid port value` と、入れた値 |
| BOOT-CAUSE-02 | `--port` が 1〜65535 の外 | 引数を読むとき | 止まる（終了コード 2） | 「ポートは 1〜65535」 |
| BOOT-CAUSE-03 | `--agent-url` が使えない | 引数を読むとき | 止まる（終了コード 2） | どこが誤りか（方式・ポート・`?` など）と、入れた URL（いまはそのまま出す。秘密が入っていても出る。BOOT-CAUSE-06） |
| BOOT-CAUSE-04 | `--agent-url` がなく、`QATA_AGENT_URL` が使えない | 引数を読んだあと | 止まる（終了コード 2） | 「環境変数 QATA_AGENT_URL：」に続けて、どこが誤りか。`--agent-url` の誤りとは書かない |
| BOOT-CAUSE-05 | qata-agent の場所にユーザー名・パスワードが付いていて、ほかは正しい | 引数を読むとき | 止まる（終了コード 2） | 付けないこと。URL もユーザー名もパスワードも出さない |
| BOOT-CAUSE-06 | qata-agent の場所に秘密が入っていて、ほかにも誤りがある。ユーザー名・パスワードが付いていて方式・ホスト・ポートのどれかも誤り（`http://user:secret@127.0.0.1:abc`、`ftp://user:secret@127.0.0.1`、ホストがない `http://user:secret@`）か、`?`・`#` の後ろに秘密がある（`http://127.0.0.1:8000/?token=secret`） | 引数を読むとき | 止まる（終了コード 2）。いまは入れた URL をそのまま出すので、秘密も画面とログに出る | 不具合（未決）。BOOT-CAUSE-05 と同じく、ユーザー名・パスワード・`?`・`#` の後ろは出さないのが正しいと考える |
| BOOT-CAUSE-07 | 知らない引数（`--host` など） | 引数を読むとき | 止まる（終了コード 2） | `unrecognized arguments` と、その引数 |
| BOOT-CAUSE-08 | 待ち受けのポートを、ほかのプログラムが使っている | 待ち受けるとき（uvicorn） | 止まる（終了コード 3） | uvicorn のログの `error while attempting to bind on address` と、アドレスとポート |
| BOOT-CAUSE-09 | qata-agent が起動していない、場所が違う | 起動のときは確かめない | 起動する。道具を呼んだときに `agent_unreachable`（[agent-client.md](agent-client.md) の AGT-CAUSE-01） | 道具の結果で分かる |

BOOT-CAUSE-07・08 は、要件にも契約にもなく、作り方（argparse と uvicorn で起動する）を選んだことで生まれた原因。BOOT-CAUSE-09 は、qata-agent を qata-server のあとから起動してもよいように、起動のときに確かめないと決めたもの。

## 要件の段への提案

* BOOT-CAUSE-06：qata-agent の場所に秘密（ユーザー名・パスワード、`?`・`#` の後ろのトークンなど）を入れ、ほかにも誤りがあると、エラーの文に URL がそのまま出て、秘密が画面とログに残る。ユーザー名・パスワードだけが誤りのとき（BOOT-CAUSE-05）は出さないので、確かめる順番と、文に URL を入れることの問題。エラーの文に URL を出さないか、ユーザー名・パスワード・`?` より後ろを伏せる形にそろえるのがよいと考える。今回は振る舞いを変えないので直していない（テストは `xfail(strict=True, raises=AssertionError)` で、直したら落ちて知らせる）

## 未決

* BOOT-RANGE-02：`--port` に `+8100`・`8_100`・全角の数字を受け付ける。困ることはないが、決めたものではない
* BOOT-CAUSE-06：上の提案のとおり
