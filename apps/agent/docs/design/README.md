# 設計の図や表

| ファイル | 機能 | 中身 |
| --- | --- | --- |
| [call.md](call.md) | `POST /call` とディスパッチャー | やり取り（シーケンス図）、確かめる順（デシジョンテーブル） |
| [screenshot.md](screenshot.md) | スクリーンショット（`take_screenshot`） | やり取り（シーケンス図）、撮る結果（デシジョンテーブル） |
| [key.md](key.md) | キー入力（`press_key`・`press_keys`） | やり取り（シーケンス図）、キーの名前から送る値（デシジョンテーブル） |
| [tap.md](tap.md) | タップ（`tap_point`） | やり取り（シーケンス図）、位置の判定（デシジョンテーブル） |
| [file.md](file.md) | ファイル（`read_file`・`get_file_info`） | やり取り（シーケンス図）、読んだバイト列の扱い・ファイル情報の結果（デシジョンテーブル） |
| [directory.md](directory.md) | フォルダの一覧（`list_directory`） | やり取り（シーケンス図）、種類・上限（デシジョンテーブル）、並び |
| [write.md](write.md) | ファイルの書き込み（`write_file`） | やり取り（シーケンス図）、書くバイト列（デシジョンテーブル） |
| [command.md](command.md) | コマンドの実行（`run_command`） | やり取り（シーケンス図）、終わり方・出力（デシジョンテーブル） |
