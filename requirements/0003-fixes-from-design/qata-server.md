# 0003 設計の図や表で見つかった抜けを直す：qata-server への機能要件

全体は [README.md](README.md) にある。番号は [apps/server/docs/design/](../../apps/server/docs/design/) の図や表のもの。

## 機能要件

* 秘密を出さない（BOOT-CAUSE-06・BOOT-RANGE-04・08 ほか）：エラーの文・ログ・道具の結果に、qata-agent の場所の URL の秘密（ユーザー名・パスワード、`?` と `#` から後ろ）を出さない

* HTTP の口を共通の code にそろえる（EP-ROUTE-07・08）：`/mcp` のほかの道で、ない道は `404` の `not_found`、受け付けないメソッドは `405` の `method_not_allowed` を、Problem Details（`application/problem+json`）で返す。`/mcp` の中（EP-ROUTE-05）は、MCP の SDK の振る舞いのままにする

* 説明の画面を消す（EP-ROUTE-06）：`/docs`・`/redoc`・`/openapi.json` を出さない。HTTP の口（web とのやり取り）を足すときに、もう一度決める

* qata-agent の応答の圧縮を受けない（AGT-RANGE-01・AGT-CAUSE-10）：qata-agent を呼ぶときに `Accept-Encoding: identity` を送る

* 細かい直し
  * content-type の型の名前は、大文字と小文字を区別せずに比べる（AGT-COMB-05）
  * `200` 以外の 2xx は、「エラーを返した」ではなく「思っていない応答を返した」と書く。`code` は `agent_error` のまま（AGT-COMB-17）
  * `--port` は、半角の数字だけを受け付ける（BOOT-RANGE-02）

## 決まったこと

* MCP の口の中（`/mcp`）のエラーは、MCP の決まりに従う。アプリ共通の code は当てない

* 秘密は伏せずに、出さない形にする（#37 のレビューで、伏せ方を直すたびに別の抜け道が見つかったため、リードが決めた）。起動のときのエラーには、入れた URL を一部も載せず、何が誤りかだけを書く。起動のときにユーザー名・パスワード・`?`・`#` のある場所は断るので、起動のあとの道具の結果やログに入る場所には秘密が入らない

* 場所のどこかに `@` があれば断る。道に `@` が入った場所も断る（qata-agent の場所の道に `@` は要らないため）

* `/mcp/`（末尾に `/`）は、送り直さずに `404` の `not_found` を返す

## 仮に決めて、PR の説明に書くこと

* 伏せた URL の見せ方の細部（どこまで残すか）

* 契約に項目を足したときは、その内容
