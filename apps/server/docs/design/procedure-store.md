# 手順の保存先

手順と位置の表を、qata-server の外のファイル（SQLite）に持つ。位置の表の表と版は [position-tables.md](position-tables.md)。起動のときに保存先を決めて開き、形を最新にしてから待ち受ける。手順のツールの振る舞いは [procedures.md](procedures.md)。

関わる要件：0006（requirements/0006-procedures/qata-server.md の「保存先」）
関わる契約：なし（保存先の形は qata-server の中のもの。外へ出る形は contracts/schemas/procedure.schema.json）

コード：`src/qata_server/__main__.py`（`--db-file`・`QATA_DB_FILE`）、`src/qata_server/db/`（`engine.py` 開く・形を上げる、`migrations/` Alembic の移行）、`src/qata_server/procedures/store.py`（表と読み書き）
テスト：`tests/test_main_db.py`（保存先の決まり方・止まる）、`tests/db/`（移行）、`tests/procedures/test_service.py`

## 保存先の決まり方（条件の組み合わせの表）

`--db-file` と環境変数 `QATA_DB_FILE` の組み合わせで、保存先のファイルが決まる。`--agent-url` と同じ決め方（[startup.md](startup.md) の BOOT-COMB）。

| 番号 | `--db-file` | `QATA_DB_FILE` | 結果 |
| --- | --- | --- | --- |
| STORE-PATH-01 | なし | ない | 既定の場所：利用者のホームの下の `.qata/qata-server.db`。リポジトリの中ではない（手順に、テスト対象の画面の位置などが入るため）。フォルダがなければ作る |
| STORE-PATH-02 | なし | 空か、空白だけ | 既定の場所（設定していないものとして扱う） |
| STORE-PATH-03 | なし | ある | 環境変数の場所 |
| STORE-PATH-04 | ある | ある・ない・空 | 引数の場所（引数が勝つ） |
| STORE-PATH-05 | 空か、空白だけ | 問わない | 止まる（argparse の誤り。`--db-file` の値が空） |

場所の文字の前後の空白は除く。相対の場所は、起動した場所を基準にする。場所の先のフォルダがなければ作る。

## 起動の失敗

原因ごとの表。止まるときは、待ち受ける前に止まり、標準エラーに「qata-server: 手順の保存先（〈設定の名前〉）を開けない：〈理由〉」を出す。終了コードは 2。文には、場所の文字を出さない（`--agent-url` と同じに、入れた値を出さない）。設定の名前は `--db-file`・環境変数 `QATA_DB_FILE`・既定の場所のどれか。

| 番号 | 原因 | どこで起きるか | 理由の文 | 利用者が分かること |
| --- | --- | --- | --- | --- |
| STORE-CAUSE-01 | フォルダを作れない・ファイルを開けない・書けない（場所がフォルダ、権限がない、など） | 起動のとき（`open_database`） | 「フォルダやファイルを作れない、または書けない」 | どの設定の場所か |
| STORE-CAUSE-02 | SQLite のファイルでない、壊れている、qata-server のものでない表がある | 起動のとき | 「SQLite のファイルでない、または壊れている」 | 同上 |
| STORE-CAUSE-03 | 今の qata-server より新しい形のファイル（知らない移行の番号がある） | 起動のとき | 「新しい版の形で、この版では扱えない（または移行の記録が壊れている）」 | 同上 |

STORE-CAUSE は、要件にも契約にもなく、保存先に SQLite を選んだことで生まれた原因。起動の途中の失敗（形の上げ直し）は、待ち受ける前なので、書きかけは取り消す。

## 保存の形と振る舞い

| 番号 | 項目 | 決まり |
| --- | --- | --- |
| STORE-DATA-01 | 移行 | 空のファイルから最新の形まで上げて、モデル（表の定義）と差がない。確かめるのは上げる道だけ（下げない。戻すときは新しい移行を足す） |
| STORE-DATA-02 | 表 | `procedures`。欄は `id`（文字、主キー。手順ごとに変わらず、ツールには出さない。作るときに UUID を振る）・`name`（文字、一意）・`description`（文字、ないときは NULL）・`operations`（JSON の文字）・`parameters`（JSON の文字、ないときは NULL。要件 0009 の移行で足した）。名前の比べ方は、書いたとおり（大文字小文字を区別し、正規化しない） |
| STORE-DATA-03 | 操作の並び | 順を保って JSON にして保存し、読んだときに同じ順・同じ中身で戻る。`description` を省いたもの（NULL）と空の文字は区別して戻る |
| STORE-DATA-04 | 起動し直し | 手順を保存して閉じ、同じ場所を開き直すと、一覧・読むが前と同じ |
| STORE-DATA-05 | 同じ名前の同時の保存 | `name` の一意の制約で防ぐ。先に入ったほうだけが保存され、あとから入れようとしたほうは `procedure_already_exists`。`rename_procedure` で新しい名前が重なるときも、同じ制約で `procedure_already_exists` |
| STORE-DATA-06 | 保存の失敗 | 書きかけを残さない（一回の保存を一つのトランザクションにする）。`internal_error` |
| STORE-DATA-08 | id | 名前を直しても、`update_procedure` で中身を置き換えても、id は変わらない。消して同じ名前で作り直すと、別の id になる |
| STORE-DATA-09 | 前の形からの移行 | `parameters` の欄のない形の保存先は、起動のときに欄を足す。今ある手順は、パラメータのない手順としてそのまま使える |
| STORE-DATA-07 | 一覧の並び | 名前のコードポイントの順（保存先の並びに頼らず、読んだあとで並べる） |

## 要件の段への提案

* STORE-PATH-01：既定の場所を `~/.qata/qata-server.db` と仮に決めた。引数と環境変数の名前は `--db-file`・`QATA_DB_FILE`
* STORE-CAUSE-01〜03：保存先を開けないときの文は、場所を出さず、どの設定から来たかと理由だけにすると仮に決めた
* STORE-DATA-02・08：id は、後のステップで、ほかの手順からの呼び出しや結果と結ぶために中で持つ（#79 の人の判断）。形は UUID の文字と仮に決めた。
* STORE-DATA-02：保存の作り（表の分け方）は仮に決めた。操作の並びは一つの JSON の欄に入れ、操作ごとの表にはしない（後のステップで操作の種類が増えても表を変えずに済む。一つの手順をまとめて読み書きするため、操作を引いて探す要は今ない）

## 未決

なし
