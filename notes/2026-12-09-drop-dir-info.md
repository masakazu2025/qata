# qata-agent：Python 版から `list_directory`・`get_file_info` を外す（アイディア 0004 の前提）

qata-agent の作業者（`qata-agent`）に頼む。要件のファイルは作らず、このファイルを入口にする。手順は、作業者 → レビュアー 1 人 → リードが `POST /call` を叩いて確かめてマージする。

## なぜ

アイディア [0004](../ideas/0004-agent-go-xp/README.md) で、qata-agent を Go 1.10 で作り直し、機能の数を減らす。`list_directory` と `get_file_info` は外すと決まった（0004 の「人と決めたこと」）。代わりの機能は作らない。要るときは、テストを書く人が `run_command` で `cmd /c dir` などを呼ぶ。

契約から二つを外すのは、Go 版のステップ 1 の前（0004 の「前提」）。Python 版のテストは契約のスキーマを読むので、契約と同じ PR で Python 版からも外す。

## 契約

`contracts/qata-agent/openapi.yaml` から、二つの機能の説明・例・`GetFileInfoArguments`・`GetFileInfoResult`・`ListDirectoryArguments`・`ListDirectoryResult` を、リードがこのブランチで外した。エラーの code は消していない（`directory_not_found`・`file_read_failed` は、ほかの機能が使う）。直したいところがあれば、直さずに報告に書く。

## 追加（2026-12-09）：`read_file`・`write_file` も外す

人が、ファイルの読み書き（`read_file`・`write_file`）も外すと決めた。代わりの機能は作らない。`take_screenshot` の `save_path` は残す。

* 契約から、リードがこのブランチで二つの機能・例・`ReadFileArguments`・`ReadFileResult`・`WriteFileArguments`・`WriteFileResult` と、使わなくなったエラーの code（`file_not_found`・`file_too_large`・`text_decode_failed`・`file_read_failed`・`text_encode_failed`）を外した。`save_path` の書き方と `run_command` の `cwd` の決まりは、`write_file`・`read_file` を指さずに書き直した（振る舞いは変えていない）
* Python 版と仕様書から、上と同じやり方で二つを外す。`save_path` が使う書き込みの部品（一時ファイルに書いてから置き換える）と、パスの確かめは残す。使わなくなったエラーの code は、Python 版からも消す
* 外した四つの名前が `unknown_function` で断られることを、テストで確かめる

## 頼むこと

1. このブランチ（`contract/agent-drop-dir-info`）から作業し、同じブランチに積んで PR を出す
2. Python 版（`apps/agent/`）から、二つの機能のコード・テスト・設計の図や表・manual-checks の項目を外す。外した後は、二つを知らない機能の名前として断る（`unknown_function`）。ほかの機能だけが使う共通の部品（パスの確かめなど）は残す。二つだけが使う部品（`windows/file_info.py` など）は消す
3. 仕様書（`docs/spec/agent/`）から二つを外す。`functions/directory.md` は、中身がなくなるならページごと消し、目次やリンクを直す
4. 外したことのテストは、知らない機能の名前として断られることを一つ確かめる程度でよい。網羅しない
5. PR の説明は人が読む用に書く（PR #172 の形）。仕様書と設計のリンクを入れる
6. 報告は端的に（PR 番号・できたこと・報告したいこと）。10 行以内
