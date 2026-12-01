# 0014 手順は SQLite に保存し、同期の保存を別のスレッドで呼ぶ

* 状態：決めた（仮）
* 日付：2026-12-02

## 背景

要件 0006 で、qata-server は初めて、起動し直しても残るデータ（手順）を持つ。アプリの構造の目指す形（`app-structure.md`）では、保存は `store.py`（リポジトリ）、トランザクションの区切りは `service.py`、DB は `db/`（エンジン・移行）に置く。

## 決めたこと

* 保存先は SQLite のファイル。SQLAlchemy（同期）で読み書きし、移行は Alembic で作る。表は `procedures`（`id` が主キーで、手順ごとに変わらず、ツールには出さない。`name` は一意。`description` は NULL 可、`operations` は JSON）。名前は `rename_procedure` で直せるので、後のステップで手順どうしや結果を結ぶ相手は id にする
* 手順の操作の並びは、一つの JSON の欄に入れる。操作ごとの表にはしない。手順は一件ずつまとめて読み書きし、後のステップで操作の種類が増えても表を変えずに済むため
* 同じ名前の同時の保存と、名前を直すときの重なりは、`name` の一意の制約で防ぐ（先に入ったほうだけが残る）。一回の呼び出しを一つのトランザクションにし、失敗したら書きかけを残さない
* ファイルの場所は、`--db-file`・環境変数 `QATA_DB_FILE`・既定の `~/.qata/qata-server.db`（リポジトリの外。手順に画面の位置などが入るため）。起動のときに開き、移行で最新の形にしてから待ち受ける。開けなければ待ち受ける前に止まる（`docs/design/procedure-store.md`）
* 同期の保存の関数は、`service.py` が `anyio.to_thread.run_sync` で呼ぶ。MCP のツールの関数と中身は `async def` のまま（[ADR 0011](0011-async.md)）。メモリの SQLite（接続が一つ）をスレッドで同時に使わないよう、`store.py` の読み書きは一つのロックで一度に一つにする
* `procedures/service.py` は、保存の作り（`store.py`・SQLAlchemy）を import せず、`ProcedureStore` の Protocol で受ける。`procedures/model.py` と `operations/execute.py` は I/O を import しない（`pyproject.toml` の import-linter）

## 理由

* 要件が求めるのは、起動し直しても消えない・外のファイルに持つ・一件ずつの作る／読む／直す／消すだけ。一つのファイルで足りる SQLite が、動かす手間（別のサーバーが要らない）で合う
* 非同期の SQLite のドライバーを足すと依存が増える。呼び出しは短い一件ずつの読み書きなので、スレッドで呼べば足りる

## 影響

* 後のステップで保存するもの（テストケース・結果）も、同じ `db/` と Alembic に表を足す。`db/migrations/env.py` に、その `store.py` を足す
* 手順を複数の端末から同時に書く使い方は、SQLite のファイルのロックに頼るため、このステップでは扱わない
