# 0012 キーの名前の一覧は、契約のファイルを起動のときに読む

* 状態：決めた（仮）
* 日付：2026-11-30

## 背景

要件 0004 で、`press_key` が受け付けるキーの名前の一覧は、契約の `contracts/schemas/key-name.schema.json` の `enum` だけを正とし、ほかに写さないと決まった。qata-server は、その一覧を `press_key` の `inputSchema` の `enum` に入れて出し、引数を確かめるときにも使う。名前の形（`KeyboardEvent.code`）は仮で、人の判断で変わることがある。

これまで qata-server は、契約のファイルをテストからだけ読み、動くときには読まなかった（README の「契約」）。

## 決めたこと

* `src/qata_server/operations/key_names.py` が、リポジトリの根の `contracts/schemas/key-name.schema.json` を、このファイルの場所から辿って読む。`enum` の文字の並びを、そのままの順で使う
* 起動のとき（`__main__.main`、待ち受ける前）に一度読み、読めなければ止まる（[press-key.md](../design/press-key.md) の KEY-CAUSE-05）。読んだ一覧は、プロセスの間は持ち続ける
* 一覧を写したもの（コードの中の並び、パッケージに入れた写し）は置かない

## 理由

* 名前の形と一覧は、人の判断で変わることがある。写しを置くと、契約だけ直して写しが残る道ができる。契約を直せば、qata-server を起動し直すだけでそろう
* 起動のときに読めば、ファイルがない・壊れているときに、ツールを呼ぶ前に分かる。ツールを呼ぶたびに読み直すと、壊れたときに夜中の途中で失敗する

## 影響

* qata-server は、リポジトリを checkout した中（`apps/server/` で `uv run qata-server`）から起動する前提になる。パッケージだけを別の場所に入れて動かす形（wheel を配るなど）にするときは、一覧をどう届けるかを決め直す
* 契約の `enum` を直したら、qata-server を起動し直す
