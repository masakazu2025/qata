# 設計判断記録（ADR）

コードから読めない判断の理由を残す。一つの判断につき一つのファイルにし、番号を振る。

決め直したときは、古い記録は消さずに「状態」を「置き換えた（新しい記録へのリンク）」にする。

| 番号 | 判断 | 状態 |
| --- | --- | --- |
| [0001](0001-mcp-lowlevel-server.md) | MCP の口を、SDK の低い層の `Server` で、セッションなしに置く | 決めた |
| [0002](0002-error-codes.md) | 道具のエラーの `code`（契約に足したもの） | 決めた（仮） |
| [0003](0003-agent-timeout.md) | qata-agent を待つ時間の上限 | 決めた（仮） |
| [0004](0004-loopback-only.md) | 同じ端末からだけ受ける | 決めた |
| [0005](0005-agent-response-limit.md) | qata-agent の応答を読む大きさの上限 | 決めた（仮） |
| [0006](0006-design-ids-in-tests.md) | 設計の図や表の番号を、テストから指す形 | 決めた |
| [0007](0007-agent-response-not-compressed.md) | qata-agent の応答の圧縮を受けない | 決めた（仮） |
| [0008](0008-no-url-in-startup-errors.md) | 起動のときのエラーに、入れた URL を出さない | 決めた |
| [0009](0009-errors-at-the-edge.md) | エラーは、中身が `QataError` を投げ、口が `errors.py` の表で契約の code と形に変える | 決めた |
| [0010](0010-assembly.md) | 組み立ては `__main__` と `create_app` で一度にし、口には型で渡す | 決めた |
| [0011](0011-async.md) | 口も中身も `async def` で書く | 決めた |
| [0012](0012-key-names-from-contract.md) | キーの名前の一覧は、契約のファイルを起動のときに読む | 決めた（仮） |
| [0013](0013-tool-registry.md) | MCP のツールは、登録の表に各ファイルが自分を登録する | 決めた |
| [0014](0014-procedure-storage.md) | 手順は SQLite に保存し、同期の保存を別のスレッドで呼ぶ | 決めた（仮） |
| [0015](0015-backend-for-tools.md) | ツールに渡す中身を Backend にまとめる | 決めた（仮） |
| [0016](0016-playback-state-and-cancel.md) | 再生中かどうかは Playback に持ち、取り消しは run_procedure の POST を ASGI で見る | 決めた（仮） |
| [0017](0017-call-storage.md) | 手順の中の呼び出しは、操作の並びの中に手順の id で持ち、確かめと保存を一つの順番待ちで重ねない | 決めた（仮） |
| [0018](0018-parameters-and-values.md) | パラメータは別の欄に保存し、再生の前に置き換え、置き換えた操作の値は文脈で伏せる | 決めた（仮） |
| [0019](0019-check-before-playing.md) | 再生の前の読み出しは、別のスレッドで行わず、再生中にするまで間を空けない | 決めた（仮） |
| [0020](0020-rest-interface.md) | REST は rest/ に置き、MCP と同じ ProcedureService を呼ぶ。切断は REST の側で見る | 決めた（仮） |
| [0021](0021-browser-guard-and-web-files.md) | ブラウザの確かめは ASGI のミドルウェアにし、画面のファイルは名前を一覧して探すパスで配る | 決めた（仮） |
| [0022](0022-rest-writes.md) | REST の保存は MCP と同じ中身を呼び、HTTP の状態・名前を直す応答・405 の違いだけを足す | 決めた（仮） |
| [0023](0023-position-table-storage.md) | 位置の表は、版と UI 要素の二つの表に持ち、版の番号は入れる文の中で決める | 決めた（仮） |
