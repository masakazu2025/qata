# ブラウザからの呼び出しを守る

同じ端末のブラウザで開いたほかのサイトのページからの呼び出し（クロスサイトの呼び出し）と DNS リバインディングを、`/mcp` の外で断る。接続元がループバックかの確かめ（[mcp-endpoint.md](mcp-endpoint.md)）の後、パスとメソッドの前に行う。`POST` の `Content-Type` は [rest-api.md の REST-TYPE](rest-api.md#content-type値の範囲の表)。

関わる要件：0010（requirements/0010-web-view-run/qata-server.md）
関わる契約：contracts/qata-server/openapi.yaml（`info` の「受け付ける呼び出し」）、contracts/qata-server/mcp.md（`/mcp` の振る舞い）

コード：`src/qata_server/browser_guard.py`（ASGI のミドルウェア）、`src/qata_server/app.py`（並べる順）
テスト：`tests/test_browser_guard.py`

## どこで何を確かめるか（条件の組み合わせの表）

パスは、パーセントデコードした後のもの（ルーティングが見るのと同じ）。

| 番号 | パス | `Host` | `Origin` | `Sec-Fetch-Site` | 結果 |
| --- | --- | --- | --- | --- | --- |
| GUARD-COMB-01 | `/mcp` ちょうど | 問わない | 問わない | 問わない | ここでは確かめずに渡す（MCP の SDK が確かめる。今のまま） |
| GUARD-COMB-02 | `/mcp` のほか | 受け付けない | 問わない | 問わない | `421` `host_not_allowed` |
| GUARD-COMB-03 | `/mcp` のほかで、`/api/` の下でない | 受け付ける | 問わない | 問わない | 通す |
| GUARD-COMB-04 | `/api/` の下 | 受け付ける | ない | ない | 通す（ブラウザでないクライアント） |
| GUARD-COMB-05 | `/api/` の下 | 受け付ける | ないか、受け付ける | ないか、受け付ける | 通す |
| GUARD-COMB-06 | `/api/` の下 | 受け付ける | 受け付けない | 問わない | `403` `origin_not_allowed` |
| GUARD-COMB-07 | `/api/` の下 | 受け付ける | ないか、受け付ける | 受け付けない | `403` `origin_not_allowed` |
| GUARD-COMB-08 | `http` でない（websocket・lifespan） | 見ない | 見ない | 見ない | 通す（websocket のエンドポイントはない） |

## `Host`（値の範囲の表）

`<ポート>` は、その呼び出しを受けた qata-server の待ち受けのポート（[ADR 0021](../adr/0021-browser-guard-and-web-files.md)）。

| 番号 | 値 | 結果 |
| --- | --- | --- |
| GUARD-HOST-01 | `127.0.0.1:<ポート>`・`localhost:<ポート>`・`[::1]:<ポート>` | 受け付ける |
| GUARD-HOST-02 | ポートが違う（`127.0.0.1:9999`） | `421` |
| GUARD-HOST-03 | ポートがない（`127.0.0.1`・`localhost`） | `421` |
| GUARD-HOST-04 | ほかの名前（`evil.example:<ポート>`・`localhost.:<ポート>`） | `421` |
| GUARD-HOST-05 | 大文字がある（`LOCALHOST:<ポート>`） | `421`（書かれたとおりに比べる） |
| GUARD-HOST-06 | ヘッダーがない・空 | `421` |
| GUARD-HOST-07 | ヘッダーが二つ以上 | `421` |

## `Origin`（値の範囲の表）

| 番号 | 値 | 結果 |
| --- | --- | --- |
| GUARD-ORIGIN-01 | `http://127.0.0.1:<ポート>`・`http://localhost:<ポート>`・`http://[::1]:<ポート>` | 受け付ける |
| GUARD-ORIGIN-02 | ほかのサイト（`http://evil.example`） | `403` |
| GUARD-ORIGIN-03 | 同じホストの別のポート（`http://localhost:3000`）・ポートなし | `403` |
| GUARD-ORIGIN-04 | `null` | `403` |
| GUARD-ORIGIN-05 | 方式が違う（`https://127.0.0.1:<ポート>`） | `403` |
| GUARD-ORIGIN-06 | 空・末尾に `/` | `403` |
| GUARD-ORIGIN-07 | ヘッダーが二つ以上で、一つでも受け付けないものがある | `403` |

## `Sec-Fetch-Site`（値の範囲の表）

| 番号 | 値 | 結果 |
| --- | --- | --- |
| GUARD-FETCH-01 | `same-origin`・`none` | 受け付ける |
| GUARD-FETCH-02 | `cross-site`・`same-site` | `403` |
| GUARD-FETCH-03 | ほかの値・空 | `403` |

## 確かめる順（条件の組み合わせの表）

当たった最初のものだけを返す。

| 番号 | 状況 | 結果 |
| --- | --- | --- |
| GUARD-ORDER-01 | 接続元がループバックでなく、`Host` も受け付けない | `403` `client_not_allowed` |
| GUARD-ORDER-02 | `Host` も `Origin` も受け付けない | `421` `host_not_allowed` |
| GUARD-ORDER-03 | `Origin` を受け付けず、`/api/` の下のないパス | `403` `origin_not_allowed`（`404` より先） |
| GUARD-ORDER-04 | `Origin` を受け付けず、受け付けないメソッド（`OPTIONS` も） | `403` `origin_not_allowed`（`405` より先） |
| GUARD-ORDER-05 | `Origin` を受け付けず、`Content-Type` も違う | `403` `origin_not_allowed`。再生を始めない |
| GUARD-ORDER-06 | パスの一部をパーセントエンコードして（`/%61pi/…`）、受け付けない `Origin` | `403` `origin_not_allowed` |
| GUARD-ORDER-07 | 通る呼び出しで、受け付けないメソッドと違う `Content-Type` | `405`（`415` より先） |

## 返すもの（条件の組み合わせの表）

| 番号 | 何 | 決まり |
| --- | --- | --- |
| GUARD-FORM-01 | 断るときの応答 | `application/problem+json`。`code` と、決まった文の `title`・`detail`（呼んだ側が送った値は入れない） |
| GUARD-FORM-02 | CORS | どの応答にも、`Access-Control-Allow-` で始まるヘッダーを付けない |
| GUARD-FORM-03 | ログ | info「ブラウザからの呼び出しの確かめで断った（パス）」と `code`。`Host`・`Origin`・`Sec-Fetch-Site` の値は出さない。パスは 200 文字で切る。問い合わせの文字列は出さない |
| GUARD-FORM-04 | `/mcp` | 今のとおり（MCP の SDK の `Host`・`Origin`・`Content-Type` の確かめと、`OPTIONS` の `405`） |

## 失敗の原因

原因ごとの表。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| GUARD-CAUSE-01 | `Host` が qata-server の名前とポートでない（DNS リバインディング） | `browser_guard.py` | `421` `host_not_allowed` | `127.0.0.1`・`localhost`・`[::1]` と待ち受けのポートで呼ぶこと |
| GUARD-CAUSE-02 | ほかのオリジンのページからの呼び出し | `browser_guard.py` | `403` `origin_not_allowed` | qata-server が配った画面から呼ぶこと |
| GUARD-CAUSE-03 | qata-server をポート 80 で起動した（ブラウザが `Host`・`Origin` にポートを付けない） | `browser_guard.py` | `421`・`403`（制限事項。要件の対象外） | 80 でないポートで起動すること |
| GUARD-CAUSE-04 | 待ち受けのポートが分からない（`scope["server"]` がない。uvicorn の TCP の待ち受けでは起きない） | `browser_guard.py` | `421`（通さない） | なし |

## 要件の段への提案

* GUARD-HOST-05：`Host` は、大文字と小文字も書かれたとおりに比べる（ブラウザは小文字で送る）

## 未決

なし
