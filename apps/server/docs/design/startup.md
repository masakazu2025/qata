# 起動の設定

`uv run qata-server` の引数と環境変数から、待ち受けのポートと qata-agent の場所を決める。使えない値なら、待ち受ける前に止まる。

関わる要件：0002（requirements/0002-mcp-screenshot/qata-server.md）、0003（requirements/0003-fixes-from-design/qata-server.md）
関わる契約：contracts/qata-server/mcp.md（ポートの既定）、contracts/qata-agent/openapi.yaml（qata-agent の場所の既定）、contracts/README.md（秘密を出さない）

コード：`src/qata_server/__main__.py`、`src/qata_server/agent.py` の `normalize_agent_url`・`redact_url`
テスト：`tests/test_main.py`、`tests/test_agent.py`（`normalize_agent_url`・`redact_url`）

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
| BOOT-RANGE-01 | `--port` | 1〜65535。なければ 8100 | 1・65535 は受け付ける。0・65536 は受け付けない | 止まる（BOOT-CAUSE-01・02） |
| BOOT-RANGE-02 | `--port` の書き方 | 半角の数字（`0`〜`9`）だけ。前の `0` はよい（`08100` は 8100） | `+8100`・`8_100`・前後の空白・全角の数字・`-1` は受け付けない | 止まる（BOOT-CAUSE-01） |
| BOOT-RANGE-03 | qata-agent の場所の方式 | `http`・`https`（大文字でもよい） | なし | 止まる（BOOT-CAUSE-03・04） |
| BOOT-RANGE-04 | qata-agent の場所の名前（ホスト） | 必ず要る（名前でも IP でもよい。IPv6 は `[::1]` の形） | なし | 止まる。エラーの文の URL は伏せる（BOOT-CAUSE-06） |
| BOOT-RANGE-05 | qata-agent の場所のポート | 省くか、1〜65535。`http://h:` のように空でもよい（方式の既定のポートになる） | 1・65535 は受け付ける。0・99999・数字でないものは受け付けない | 止まる |
| BOOT-RANGE-06 | qata-agent の場所の道（パス） | あってもよい。末尾の `/` は除き、後ろに `/screenshot` を付けて呼ぶ | なし | なし |
| BOOT-RANGE-07 | qata-agent の場所のユーザー名・パスワード | 付けない | `user@`（ユーザー名だけ）も受け付けない | 止まる。エラーの文に URL を出さない（BOOT-CAUSE-05） |
| BOOT-RANGE-08 | qata-agent の場所の `?`・`#` | 付けない | なし | 止まる。エラーの文の URL は、`?`・`#` から後ろを外す（BOOT-CAUSE-06） |
| BOOT-RANGE-09 | qata-agent の場所の空白 | 前後の空白は除く。中には入れない | なし | 止まる |

待ち受けるアドレス（`127.0.0.1` に固定）は、MCP の口の表（[mcp-endpoint.md](mcp-endpoint.md) の EP-RANGE-01）にある。

## URL の伏せ方（条件の組み合わせの表）

エラーの文と道具の結果に qata-agent の場所の URL を入れるときは、いつも `redact_url` を通す。起動のときの確かめの順番によらず、どの文も同じ形にする。URL として読めない文字でも、文字のまま伏せる（読めないことで秘密が漏れないように）。

伏せ方は二つだけ。

1. 最初の `?` か `#` から後ろを外す（`?`・`#` も残さない）
2. 残りに `@` があれば、方式の `://` の後ろ（`://` がなければ先頭）から最後の `@` の前までを `***` にする

| 番号 | 入れた場所 | 文に出す形 | 理由 |
| --- | --- | --- | --- |
| BOOT-MASK-01 | `http://user:secret@127.0.0.1:abc` | `http://***@127.0.0.1:abc` | ユーザー名とパスワードを伏せる。どこが誤りか（ホスト・ポート）は残す |
| BOOT-MASK-02 | `http://user@127.0.0.1:8000` | `http://***@127.0.0.1:8000` | ユーザー名だけでも伏せる |
| BOOT-MASK-03 | `http://127.0.0.1:8000/?token=secret` | `http://127.0.0.1:8000/` | `?` から後ろを外す |
| BOOT-MASK-04 | `http://127.0.0.1:8000/#secret` | `http://127.0.0.1:8000/` | `#` から後ろを外す |
| BOOT-MASK-05 | `http://u:p@ss@h:8000`（パスワードに `@`） | `http://***@h:8000` | 最後の `@` までを伏せる |
| BOOT-MASK-06 | `user:secret@h:8000`（方式がない） | `***@h:8000` | 先頭から伏せる |
| BOOT-MASK-07 | `http://h/a@b`（道に `@`） | `http://***@b` | 道の `@` か、ユーザー名の `@` かを見分けずに伏せる（伏せすぎるほうに倒す） |
| BOOT-MASK-08 | `http://u:p@h/?q=a@b`（`?` の後ろにも `@`） | `http://***@h/` | 先に `?` から後ろを外してから伏せる |
| BOOT-MASK-09 | `http://127.0.0.1:8000`（秘密がない） | `http://127.0.0.1:8000` | そのまま |
| BOOT-MASK-10 | `http://[::1`（URL として読めない） | `http://[::1` | 読めなくても、文字のまま伏せる（伏せるものがなければそのまま） |

## 起動の失敗

原因ごとの表。

止まるときは、待ち受ける前に止まり、標準エラーに理由を出す。引数の誤りは argparse の形（`usage:` と `error:` の行）で出す。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| BOOT-CAUSE-01 | `--port` が半角の数字だけでない（BOOT-RANGE-02） | 引数を読むとき | 止まる（終了コード 2） | `invalid port value` と、入れた値 |
| BOOT-CAUSE-02 | `--port` が 1〜65535 の外 | 引数を読むとき | 止まる（終了コード 2） | 「ポートは 1〜65535」 |
| BOOT-CAUSE-03 | `--agent-url` が使えない | 引数を読むとき | 止まる（終了コード 2） | どこが誤りか（方式・ポート・`?` など）と、伏せた URL（BOOT-CAUSE-06） |
| BOOT-CAUSE-04 | `--agent-url` がなく、`QATA_AGENT_URL` が使えない | 引数を読んだあと | 止まる（終了コード 2） | 「環境変数 QATA_AGENT_URL：」に続けて、どこが誤りか。`--agent-url` の誤りとは書かない |
| BOOT-CAUSE-05 | qata-agent の場所にユーザー名・パスワードが付いていて、ほかは正しい | 引数を読むとき | 止まる（終了コード 2） | 付けないことと、伏せた URL（BOOT-MASK-01・02）。ユーザー名もパスワードも出さない |
| BOOT-CAUSE-06 | qata-agent の場所に秘密が入っていて、ほかにも誤りがある。ユーザー名・パスワードが付いていて方式・ホスト・ポートのどれかも誤り（`http://user:secret@127.0.0.1:abc`、`ftp://user:secret@127.0.0.1`、ホストがない `http://user:secret@`）か、`?`・`#` の後ろに秘密がある（`http://127.0.0.1:8000/?token=secret`） | 引数を読むとき | 止まる（終了コード 2）。どこが誤りかと、伏せた URL を出す | どこが誤りか。ユーザー名・パスワード・`?`・`#` の後ろは出さない（URL の伏せ方の表） |
| BOOT-CAUSE-07 | 知らない引数（`--host` など） | 引数を読むとき | 止まる（終了コード 2） | `unrecognized arguments` と、その引数 |
| BOOT-CAUSE-08 | 待ち受けのポートを、ほかのプログラムが使っている | 待ち受けるとき（uvicorn） | 止まる（終了コード 3） | uvicorn のログの `error while attempting to bind on address` と、アドレスとポート |
| BOOT-CAUSE-09 | qata-agent が起動していない、場所が違う | 起動のときは確かめない | 起動する。道具を呼んだときに `agent_unreachable`（[agent-client.md](agent-client.md) の AGT-CAUSE-01） | 道具の結果で分かる |

BOOT-CAUSE-07・08 は、要件にも契約にもなく、作り方（argparse と uvicorn で起動する）を選んだことで生まれた原因。BOOT-CAUSE-09 は、qata-agent を qata-server のあとから起動してもよいように、起動のときに確かめないと決めたもの。

## 要件の段への提案

* BOOT-MASK：伏せた URL の見せ方は仮に決めた。ユーザー名もパスワードも `***` 一つにまとめ（ユーザー名だけでも伏せる）、`?`・`#` は印も残さずに外す。道に `@` があるときも、ユーザー名と見分けずに伏せる（BOOT-MASK-07）。伏せすぎても、どこが誤りか（方式・ホスト・ポート）は分かる
* BOOT-CAUSE-05：ユーザー名・パスワードだけが誤りのときも、伏せた URL を文に出すようにした（ほかの誤りの文とそろえた）

## 未決

なし
