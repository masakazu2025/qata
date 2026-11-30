# 0005 qata-agent の応答を読む大きさの上限

* 状態：決めた（仮）
* 日付：2026-11-28

## 背景

qata-server は、qata-agent の `GET /screenshot` の応答を全部読んでから、MCP の画像にして返す。いまは qata-agent が同じ端末にあるが、将来は別の端末の qata-agent を指す（`--agent-url`）。指した先が壊れていたり、qata-agent でないものだったりすると、終わらない本文や大きすぎる本文が届くことがある。

## 決めたこと

* 本文はストリームで読み、上限を超えたところで読むのをやめる。`Content-Length` が上限を超えていれば、読み始めない

* 上限は、撮れた PNG（`200`）は 64 MB、エラーの本文（Problem）は 64 KB にする（`src/qata_server/agent/response.py` の `MAX_PNG_BYTES`・`MAX_PROBLEM_BYTES`）

* PNG が上限を超えたら `agent_error`（「応答が大きすぎる（HTTP 200、上限 64 MB）」）にする

* エラーの本文が上限を超えたら、本文は読まずに、HTTP のステータスだけで `agent_error` にする

## 理由

* 4K のモニターを 4 枚つないだ画面（約 3,300 万画素）でも、PNG はふつう数十 MB に収まる。それより大きいものは、qata-agent の応答として考えにくい

* MCP の画像は base64 にして返すので、qata-server の中では本文の 2 倍近くを持つ。上限がないと、qata-server が止まるところまで読んでしまう

* エラーの本文は短い JSON なので、小さく切った

* 全体の時間の上限（[0003](0003-agent-timeout.md)）だけでも止まりはするが、速く大きく届くものは時間では止められない

## 影響

* 画面がこれより大きい端末を扱うときは、上限を見直すか、縮めて返すかを決める
