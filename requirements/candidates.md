# 要件の候補

次の要件を決めるときに、ここから拾う。要件に入れたら、入れた先を書いて残す。

## 次の要件（0002）に入れる

0002 は「Claude Code から qata-server の MCP を通してスクリーンショットを見る」にする。0001 の受け入れを終えてから書く。

| 候補 | 出どころ | 受け持つアプリ |
| --- | --- | --- |
| 画面がロックされているときや、ログオフしているときは、黒い画像を返さず、エラー（`screenshot_failed`）を返す | [qata-agent#2](https://github.com/masakazu2025/qata-agent/issues/2) の質問2 | qata-agent |
| qata-agent の契約の写しを、アプリ共通の `code` を足した版に写し直す | 0001 の受け入れで、[contracts/README.md](../contracts/README.md) に共通の `code` を決めた | qata-agent |

## まだ入れる先を決めていない

| 候補 | 出どころ |
| --- | --- |
| ほかの端末から agent を呼べるようにする（認証と一緒に） | [0001](0001-screenshot/README.md) のやらないこと |
| 一つのウィンドウや、一部の範囲だけを撮る | [0001](0001-screenshot/README.md) のやらないこと |
