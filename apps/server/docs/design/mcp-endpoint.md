# MCP の口

`http://127.0.0.1:<ポート>/mcp` で MCP の Streamable HTTP を待ち受ける。同じ端末からだけ受け（`/mcp` の外の `Host`・`Origin` などの確かめは [browser-guard.md](browser-guard.md)）、ツールの呼び出しを、ツールの登録の表（[ADR 0013](../adr/0013-tool-registry.md)）から引いたツール（[take-screenshot.md](take-screenshot.md)・[press-key.md](press-key.md)）に渡す。

関わる要件：0002（requirements/0002-mcp-screenshot/qata-server.md）、0003（requirements/0003-fixes-from-design/qata-server.md）
関わる契約：contracts/qata-server/mcp.md（つなぎ方）、contracts/schemas/problem.schema.json、contracts/README.md（アプリ共通の code）

コード：`src/qata_server/app.py`、`src/qata_server/loopback.py`、`src/qata_server/mcp/server.py` の `create_mcp_server`、`src/qata_server/__main__.py` の `HOST`
テスト：`tests/test_app.py`、`tests/test_loopback.py`、`tests/test_main.py`（待ち受けのアドレス）

## やり取り（シーケンス図）

番号：`EP-SEQ-01`（同じ端末から呼ぶ）、`EP-SEQ-02`（ほかの端末から呼ぶ）、`EP-SEQ-03`（名前を偽って呼ぶ）、`EP-SEQ-04`（`initialize` の握手から始めるクライアント）

部品は、相手を確かめる `LoopbackOnly`（ASGI のミドルウェア）、MCP の SDK の Streamable HTTP の口（`Host` を確かめる）、道具を受け持つ `call_tool`。セッションは持たず、応答は SSE でなく JSON で返す（[ADR 0001](../adr/0001-mcp-lowlevel-server.md)）。

```mermaid
sequenceDiagram
    participant C as MCP クライアント
    participant L as LoopbackOnly
    participant M as MCP の SDK（/mcp）
    participant T as call_tool

    C->>L: POST /mcp（JSON-RPC）
    alt EP-SEQ-01 同じ端末から呼ぶ
        L->>M: そのまま渡す
        M->>T: tools/call
        T-->>M: 道具の結果
        M-->>C: 200 application/json（JSON-RPC の result）
    else EP-SEQ-02 ほかの端末から呼ぶ
        L-->>C: 403 application/problem+json（code: client_not_allowed）
    else EP-SEQ-03 名前を偽って呼ぶ（Host が 127.0.0.1・localhost・[::1] でない）
        L->>M: そのまま渡す
        M-->>C: 421 Invalid Host header
    else EP-SEQ-04 initialize の握手から始めるクライアント
        C->>L: POST /mcp（initialize）
        L->>M: そのまま渡す
        M-->>C: 200（握手の結果）
        C->>L: POST /mcp（tools/call）
        L->>M: そのまま渡す
        M->>T: tools/call
        T-->>M: 道具の結果
        M-->>C: 200 application/json
    end
```

## 相手の確かめ（条件の組み合わせの表）

受けたものの種類（ASGI の `scope["type"]`）と、相手のアドレス（下の EP-ADDR）で決まる。

| 番号 | 種類 | 相手 | `Host` | 結果 |
| --- | --- | --- | --- | --- |
| EP-COMB-01 | http | ループバック | `127.0.0.1`・`localhost`・`[::1]`（ポート付きも） | 通す（EP-SEQ-01） |
| EP-COMB-02 | http | ループバック | ほか | MCP の SDK が `421` で断る（EP-SEQ-03） |
| EP-COMB-03 | http | ループバックでない | 見ない | `403` の Problem（`client_not_allowed`）で断る（EP-SEQ-02） |
| EP-COMB-04 | http | 分からない（`client` がない） | 見ない | `403` の Problem（`client_not_allowed`）で断る |
| EP-COMB-05 | websocket | ループバック | 見ない | 通す（いまは websocket の口がないので、その先で閉じる） |
| EP-COMB-06 | websocket | ループバックでない | 見ない | 受け入れる前に閉じる（close の `1008`。uvicorn は `403` で断る） |
| EP-COMB-07 | websocket | 分からない（`client` がない） | 見ない | 受け入れる前に閉じる（close の `1008`） |
| EP-COMB-08 | http・websocket 以外（lifespan） | 見ない | 見ない | 通す |

## ループバックの見分け（条件の組み合わせの表）

| 番号 | 相手のアドレス | ループバックか |
| --- | --- | --- |
| EP-ADDR-01 | `127.0.0.1` | そう |
| EP-ADDR-02 | `127.0.0.1` 以外の `127.0.0.0/8`（`127.0.0.2` など） | そう |
| EP-ADDR-03 | `::1` | そう |
| EP-ADDR-04 | IPv4 を写した IPv6 の `::ffff:127.0.0.1` | そう |
| EP-ADDR-05 | ほかの IP（`192.0.2.10` など） | そうでない |
| EP-ADDR-06 | IP として読めない文字（`testclient` など） | そうでない |
| EP-ADDR-07 | なし | そうでない |

## 道とメソッド（条件の組み合わせの表）

同じ端末から、正しい `Host` で呼んだとき。

`/mcp` の中は MCP の SDK の振る舞いのままにし、MCP の決まりに従う（アプリ共通の code は当てない）。`/mcp` のほかは、アプリ共通の code（contracts/README.md）を Problem Details（`application/problem+json`）で返す。Problem は `type`（`about:blank`）・`title`・`status`・`code` だけで、`detail` は付けない（呼ばれた道を文に入れない）。

| 番号 | 道 | メソッドなど | 結果 |
| --- | --- | --- | --- |
| EP-ROUTE-01 | `/mcp` | `POST`（JSON-RPC） | MCP として受け、`200 application/json` で返す |
| EP-ROUTE-02 | `/mcp` | `POST`。`Accept` を付けない | 受け付けて、`200 application/json` で返す（MCP の SDK が確かめない） |
| EP-ROUTE-03 | `/mcp` | `GET` | `200 text/event-stream` で流れを開いたままにする（MCP の SDK の振る舞いのまま。0003 で決めた） |
| EP-ROUTE-04 | `/mcp` | `DELETE` | `405`。本文は JSON-RPC のエラー（`-32600`。セッションがないため） |
| EP-ROUTE-05 | `/mcp` | `PUT` など、ほかのメソッド | `405`。本文は JSON-RPC のエラー（`-32600`）。MCP の口の中なので Problem にしない（0003 で決めた） |
| EP-ROUTE-06 | `/docs`・`/redoc`・`/openapi.json` | どれでも | 置かない。ないパスとして EP-ROUTE-08 と同じ `404` の `not_found`（0003 で決め、0010 でもそのまま。REST の形は契約を正にする） |
| EP-ROUTE-07 | `/mcp` のほかの、あるパス | 受け付けないメソッド | `405`、`code` は `method_not_allowed`、`title` は `Method Not Allowed`。`Allow` を付ける（[rest-api.md](rest-api.md)・[web-files.md](web-files.md) のパス） |
| EP-ROUTE-08 | ないパス（画面のファイルにも `/api/` にもない） | どれでも（`HEAD` は本文なし） | `404`、`code` は `not_found`、`title` は `Not Found` |
| EP-ROUTE-09 | `/mcp/`（末尾に `/`） | どれでも | 転送（`307`）せず、ない道として EP-ROUTE-08 と同じ `404` の `not_found` |

## 待ち受け（値の範囲の表）

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| EP-RANGE-01 | 待ち受けるアドレス | `127.0.0.1` だけ。起動のときに変えられない（[ADR 0004](../adr/0004-loopback-only.md)） | なし | `--host` などは知らない引数で止まる（[startup.md](startup.md) の BOOT-CAUSE-07） |

ポートは [startup.md](startup.md) の BOOT-RANGE-01。

## HTTP の口の失敗

原因ごとの表。

道具の結果になる失敗は [take-screenshot.md](take-screenshot.md) と [agent-client.md](agent-client.md) にある。ここは、道具に届く前の失敗。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| EP-CAUSE-01 | ほかの端末から HTTP で呼んだ | `LoopbackOnly` | `403`、`application/problem+json`、`code` は `client_not_allowed` | 同じ端末（127.0.0.1）からだけ受けること |
| EP-CAUSE-02 | ほかの端末から websocket でつないだ | `LoopbackOnly` | 受け入れる前に閉じる（close の `1008`。uvicorn は `403`） | 断られたこと |
| EP-CAUSE-03 | `Host` が `127.0.0.1`・`localhost`・`[::1]` でない（DNS リバインディング） | MCP の SDK | `421`、本文は `Invalid Host header` | `Host` が違うこと |
| EP-CAUSE-04 | 本文が JSON として読めない | MCP の SDK | `400`、JSON-RPC のエラー（`-32700`） | 読めなかったところ |
| EP-CAUSE-05 | 知らない JSON-RPC のメソッドを呼んだ | MCP の SDK | `200`、JSON-RPC のエラー（`-32601`、`Method not found`） | メソッドの名前 |
| EP-CAUSE-06 | `/mcp` を受け付けないメソッドで呼んだ | MCP の SDK | EP-ROUTE-04・05 | `Method Not Allowed` |
| EP-CAUSE-07 | ない道を呼んだ（`/docs`・`/mcp/` も） | FastAPI（`app.py` の Problem に置き換える処理） | EP-ROUTE-06・08・09。`404`、`application/problem+json`、`code` は `not_found` | ない道を呼んだこと |
| EP-CAUSE-08 | `/mcp` のほかの道を、受け付けないメソッドで呼んだ | FastAPI（同上） | EP-ROUTE-07。`405`、`application/problem+json`、`code` は `method_not_allowed`、`Allow` | 受け付けないメソッドであることと、受け付けるメソッド |

EP-CAUSE-03〜06 は、要件にも契約にもなく、作り方（MCP の SDK の Streamable HTTP の口を使う）を選んだことで生まれた原因。

404・405 のほかの、フレームワークが出す HTTP のエラー（`/mcp` のほかで起きるもの）は、FastAPI の既定の形のまま。REST のエラーは [rest-api.md](rest-api.md) で自分で Problem にする。

## 要件の段への提案

* EP-ROUTE-09：`/mcp/`（末尾に `/`）は、いままで FastAPI が `/mcp` に転送（`307`）していた。決めずに出ていたので、qata-agent の `/screenshot/` を `404` にしたのとそろえ、転送せずに `404` の `not_found` にすると仮に決めた。`claude mcp add` で末尾に `/` を付けて登録すると、つながらなくなる（`404` と分かる）

## 未決

なし
