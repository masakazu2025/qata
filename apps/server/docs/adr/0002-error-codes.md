# 0002 道具のエラーの `code`（契約に足したもの）

* 状態：決めた（仮）
* 日付：2026-11-28

## 背景

契約（ルートの `contracts/qata-server/mcp.md`）の `code` は、`agent_unreachable`・`screenshot_failed`・`internal_error` の三つ。qata-agent が `screenshot_failed` 以外のエラーを返したときと、qata-agent が応答しないときの `code` は、担当が仮に決めることになっている（`requirements/0002-mcp-screenshot/qata-server.md`）。

## 決めたこと

| `code` | どんなとき | 説明（二行目から） |
| --- | --- | --- |
| `agent_unreachable` | qata-agent につながらない（待ち受けていない、場所が違う、つないでいる途中で切れた） | qata-agent の場所 |
| `agent_timeout` | qata-agent につながったが、待つ時間の上限（[0003](0003-agent-timeout.md)）のうちに応答がない | qata-agent の場所と秒数 |
| `screenshot_failed` | qata-agent が `code` が `screenshot_failed` のエラーを返した | qata-agent の `detail`（なければ `title`） |
| `agent_error` | qata-agent がほかのエラー（`client_not_allowed`・`not_found`・`internal_error` など、Problem でない応答も）を返した。`200` でも PNG でない、転送（3xx）された、応答を読めない | qata-agent の場所、HTTP のステータス、qata-agent の `code`、あれば `detail` |
| `invalid_arguments` | `take_screenshot` に引数を渡した（引数は取らない） | 渡された引数の名前 |
| `internal_error` | ほかのどれでもない、予期しないエラー | なし（様子はログに出す） |

ない道具の名前で呼んだときは、道具の結果ではなく、MCP のプロトコルのエラー（`-32602`）にする。

## 理由

* `agent_timeout` を `agent_unreachable` と分けたのは、直し方が違うから。つながらないなら qata-agent を起動するか場所を直す。応答しないなら、qata-agent は動いていて、中で止まっている

* qata-agent のほかのエラーを `internal_error` にしなかったのは、qata-server の中の不具合ではないから。`internal_error` は説明を付けないので、何が起きたか分からなくなる。qata-agent の `code` と `detail` は、同じ端末の qata-agent が人に見せるつもりで書いた文なので、そのまま説明に入れる

* 引数のまちがいを `internal_error` にせず道具の結果で返すのは、MCP の仕様で、引数のまちがいは道具の結果で返し、モデルが直して呼び直せるようにするとされているから

## 影響

* `agent_timeout`・`agent_error`・`invalid_arguments` は、契約の表にない。リードが契約に足すかを決める。足さないと決めたら、この記録を置き換えて `code` を寄せる
