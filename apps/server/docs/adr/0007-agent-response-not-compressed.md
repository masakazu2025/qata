# 0007 qata-agent の応答の圧縮を受けない

* 状態：決めた（仮）
* 日付：2026-11-29

## 背景

httpx は既定で `Accept-Encoding: gzip, deflate` を送り、圧縮した応答を展開して返す。qata-server は応答の大きさに上限を置いている（[0005](0005-agent-response-limit.md)）が、展開したあとで数えるので、少ないバイトで大きく展開される本文を受けると、展開する手間がかかり、展開の失敗（`DecodingError`）という原因も増える。

PNG はもう圧縮されているので、もう一度圧縮しても小さくならない。0003 で、qata-server は圧縮を受けないこと（`Accept-Encoding: identity` を送る）、契約（contracts/qata-agent/openapi.yaml）で qata-agent は圧縮しないことが決まった。

## 決めたこと

* qata-agent を呼ぶときは `Accept-Encoding: identity` を送る

* それでも `Content-Encoding` が `identity` でない応答が来たら、本文を読まず、展開もせずに `agent_error`「の応答が圧縮されている（Content-Encoding 〈値〉）」にする。ステータスによらない（エラーの応答でも）

## 理由

* 送るだけにすると、契約に従わない相手からの圧縮した応答は、いままでどおり展開して受けてしまう。展開の道を残さないほうが、上限の数え方（届いたバイトそのもの）が一つになり、考えることが減る

* 契約に従う qata-agent は圧縮しないので、断っても困らない

## 影響

* qata-agent と qata-server の間に、勝手に圧縮する中継（プロキシなど）を挟むと、撮れなくなる（`agent_error` で分かる）。そうした使い方をするときに決め直す
