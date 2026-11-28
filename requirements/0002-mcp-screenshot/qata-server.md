# 0002 Claude Code から MCP でスクリーンショットを見る：qata-server への機能要件

全体は [README.md](README.md) にある。

## 機能要件

* MCP の口を、Streamable HTTP で `http://127.0.0.1:8100/mcp` に置く。`127.0.0.1` だけで待ち受ける。ポートは既定で `8100` とし、起動のときに変えられる

* 道具 `take_screenshot` を置く。呼ばれたら qata-agent の `GET /screenshot` を呼び、撮れた PNG を MCP の画像として返す

* 撮れなかったときは、道具の結果を `isError` にし、一行目にエラーの `code` を書いて返す。qata-agent につながらないときは `agent_unreachable`、qata-agent が `screenshot_failed` を返したときは `screenshot_failed` にする

* qata-agent の場所（URL）は、既定を `http://127.0.0.1:8000` にし、起動のときに変えられる。将来、qata-agent を別の端末に置いたときに、場所を変えるだけで指せるようにする

* qata-agent を待つ時間に上限を置き、応答がないときもエラーを返す。道具を呼んだまま止まらないようにする

* 受け渡しの形は [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md)（MCP の口）と [contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml)（qata-agent を呼ぶ口）を正とする

## 仮に決めて、PR の説明に書くこと

* 起動のしかた（コマンドと、ポートと qata-agent の場所の変え方）

* Claude Code への登録のしかた（コマンド）

* qata-agent を待つ時間の上限と、応答がないときに返す `code`

* qata-agent が `screenshot_failed` 以外のエラーを返したときに、どの `code` にするか

* 契約に項目を足したときは、その内容
