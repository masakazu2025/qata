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
| `agent_error` | qata-agent の応答が使えない。下の表のどれか | qata-agent の場所と、下の表の文 |
| `invalid_arguments` | `take_screenshot` に引数を渡した（引数は取らない） | 渡された引数の名前 |
| `internal_error` | ほかのどれでもない、予期しないエラー | なし（様子はログに出す） |

`agent_error` の説明は、どんなときかで次のようにする。HTTP のステータスが分かるときは必ず入れる。

| どんなとき | 説明の文 |
| --- | --- |
| qata-agent がエラー（`200` 以外。`client_not_allowed`・`not_found`・`internal_error`、Problem でない本文、転送の 3xx も）を返した | 「エラーを返した（HTTP 〈ステータス〉、code 〈qata-agent の code〉）」。code がなければ HTTP だけ。次の行から、あれば qata-agent の `detail` |
| `200` だが PNG でない | 「応答が PNG でない（HTTP 200、content-type 〈型〉）」 |
| `200` だが大きすぎる（[0005](0005-agent-response-limit.md)） | 「応答が大きすぎる（HTTP 200、上限 64 MB）」 |
| 応答を HTTP として読めない（ステータスが分からない） | 「応答を読めない（〈httpx の例外の種類〉）」 |
| 場所を URL として使えない（起動のときに確かめているので、ふつうは起きない） | 「場所を URL として使えない（InvalidURL）」 |

ない道具の名前で呼んだときは、道具の結果ではなく、MCP のプロトコルのエラー（`-32602`）にする。

## 理由

* `agent_timeout` を `agent_unreachable` と分けたのは、直し方が違うから。つながらないなら qata-agent を起動するか場所を直す。応答しないなら、qata-agent は動いていて、中で止まっている

* qata-agent のほかのエラーを `internal_error` にしなかったのは、qata-server の中の不具合ではないから。`internal_error` は説明を付けないので、何が起きたか分からなくなる。qata-agent の `code` と `detail` は、同じ端末の qata-agent が人に見せるつもりで書いた文なので、そのまま説明に入れる

* 引数のまちがいを `internal_error` にせず道具の結果で返すのは、MCP の仕様で、引数のまちがいは道具の結果で返し、モデルが直して呼び直せるようにするとされているから

## 影響

* `agent_timeout`・`agent_error`・`invalid_arguments` と、HTTP の口の `client_not_allowed`（[0004](0004-loopback-only.md)）は、リードが契約（`contracts/qata-server/mcp.md`）に足すと決めた。テスト（`tests/test_contract.py`）は、契約にある `code` がすべて `Code` にあることだけを確かめるので、契約に足されても落ちない
