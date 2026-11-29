# コーディングの決まり

38 段を人がいない間に回し続けても、コードが崩れないための決まり。作業者はスキル worker-flow からこのファイルを読み、レビュアーはこれと突き合わせる。構造（フォルダの分け方・import の向き・設計の型）は [app-structure.md](app-structure.md) にある。リードが持ち主として直す。

* 数（行数・複雑さ・引数・差分の目安）は [.github/rule-limits.json](../../../.github/rule-limits.json) の `code` にだけ書く。ここには写さない
* 機械で確かめられるものは、lint・型チェック・CI（worker-rules）に入れる。ここに書くのは、その考え方と、機械で確かめられないもの

## 命名

一か所（この節）に書き、lint で確かめられるものは lint に入れる。

* 識別子は英語。用語集（[docs/glossary/](../../../docs/glossary/)）の言葉ごとに英語の名前を一つ決め、契約・コード・DB・API・画面のどこでも同じ英語を使う（例：手順 → `procedure`）。用語集に英語がまだない言葉は、仮に決めて PR の説明の「要件の段への提案」に書く
* 言語ごとのふつうの書き方に従う
  * Python：PEP 8（ruff の `N`）
  * TS：typescript-eslint の `naming-convention`。変数・関数は camelCase、型・部品は PascalCase。部品のファイルは `PascalCase.tsx`
* 契約：JSON の欄は snake_case。MCP の道具は `動詞_名詞` の snake_case（`take_screenshot`）。エラーのコードは snake_case（`not_found`）。HTTP の道は kebab-case で、物の集まりを返す REST（qata-server の `rest/`、ステップ 9 から）は複数形の名詞（`/procedures`）、qata-agent の操作の道は操作の名前を単数で（`/screenshot`）
* DB：テーブルは複数形の snake_case、欄は snake_case
* 真偽は `is_`・`has_` で始め、関数は動詞から始める。略語は用語集にあるものだけ
* テストのファイルの名前は `test_<モジュール>.py`、web は `<部品>.test.tsx`（分け方は app-structure.md）
* 今ある名前で外れているものは、一度に直さず、触るときに直す。契約に響くもの（道具・欄・コードの名前）は直さず、報告に書く（止めるかはリードがスキル hold-or-stack で決める）

## lint と型

* Python：ruff の規則の組は `E`・`F`・`W`・`I`・`B`・`UP`・`SIM`・`RUF`・`PT`・`ASYNC`・`S`・`C90`・`PLR`・`N`。pyright は `strict`。複雑さ（`mccabe` の `max-complexity`）と引数（`pylint` の `max-args`）は pyproject に書き、CI の code-size が上限と同じかを確かめる
* web：typescript-eslint の `strictTypeChecked` と `naming-convention`、`complexity`・`max-lines-per-function`・`max-params`。数は eslint の設定が `.github/rule-limits.json` を読んで使う（写さない）
* `S`（セキュリティ）は外さない。とくに `subprocess` の `shell=True`（ステップ 30 でコマンドを実行する）。テストの `assert`（`S101`）のように、場所ごとに外すのは pyproject の `per-file-ignores` に、理由のコメントを添えて書く
* 一行だけ外すときは、規則の番号と理由を書く（`# noqa: PLR0913  契約の引数をそのまま受ける`、`// eslint-disable-next-line max-params -- 理由`）。番号だけ・理由なしの外し方はしない

## 大きさ

* ソースのファイル・テストのファイル・関数の行数、複雑さ、引数の数に上限がある（数は `code`）。空行とコメントも数える。機械で作るファイル（web の型とルートの一覧、DB の移行）は数えない
* 超えたら、[app-structure.md](app-structure.md) の分け方で分ける（機能・操作・道具の組ごと）。行数を収めるためだけに、意味の切れ目のないところで二つに割らない
* どうしても分けられないときは、ファイルの頭（`code.exempt_head_lines` 行の内）にコメントで `size-exempt: <分けられない理由>` と書いて外す。CI の code-size が、外したファイルと、行ごとに外したところの数を出す。レビュアーはその数と理由を見る
* テストは、同じ形の並びをパラメータ（`pytest.mark.parametrize`、`it.each`）で一つにまとめる。設計の表の行を並べるだけのテストを、行ごとの関数にしない
* CI の code-size は、`code.enforce` にあるアプリだけを落とす。手元では、スキル worker-flow の進め方の 3 で `--strict` を付けて回す

## エラー

* エラーのコードは、契約の `code` を正にする。契約にないコードを足すときは、仮に決めて PR の説明に一覧で書く（[contracts/README.md](../../../contracts/README.md)）
* 中身はコードを持つ例外を投げる。アプリに基底の例外を一つ置き、`code` を持たせる。中身は HTTP の状態や MCP の結果の形を知らない
* 口（MCP の道具・REST の道・qata-agent の HTTP の道）で、例外を契約のコードと形に変える。変える表は、アプリに一か所だけ（qata-server は `errors.py`、qata-agent は `problem.py`）。予期しない例外は `internal_error` にし、中の様子を結果に出さない
* 握りつぶさない。捕まえるなら、変えて投げ直すか、ログに残してから決めた値に倒す（倒し方は設計の原因ごとの表）

## ログ

夜に止まった原因を、朝にログだけで追えるようにする。

* Python の `logging` を使い、一件を一行で出す（文の中の改行は `
` の二文字にする。例外のスタックは、その一件の一行目のあとの行に続ける）。アプリのロガーだけでなく、uvicorn や SDK（`mcp` など）のロガーも同じ形にそろえる。形は、時刻・レベル・アプリ・ロガーの名前・文のあとに、分かる文脈を `key=value` で並べる：`operation`（操作の名前）・`procedure`（手順の id）・`step`（手順の何段目か）・`run`（実行の id）・`code`（エラーのコード）
* 文脈は口で `contextvars` に入れ、中身は引数で渡さない。ログの形と文脈の入れ方は、アプリに一つのモジュール（`log.py`）に置く
* 例外のスタックは、口で一回だけ出す（中身で出してから投げ直さない）
* レベル：`error` は人が見ること（実行が止まった）、`warning` は倒して続けたこと、`info` はリクエストを受けたときと応答を返したとき（MCP の道具・HTTP の道の中で出す。uvicorn のアクセスのログには文脈が付かないので、それに頼らない）と実行の段の始まりと終わり、`debug` はそれ以外
* 秘密を出さない（[contracts/README.md](../../../contracts/README.md) の「アプリ共通の決まり」）

## DB の移行（qata-server、ステップ 3 から）

* 移行は Alembic で作る（`alembic revision --autogenerate` のあと、読み直して直す）。置き場所は `code.migrations`
* マージした移行は直さない・消さない。直すときは新しい移行を足す。CI の pr-diff が落とす
* 空の DB から一番新しい形まで上げ、モデルと差がない（autogenerate で差分が出ない）ことを確かめるテストを `tests/db/` に置き、CI で回す。下げる道は確かめない（戻すときも新しい移行を足す）

## PR の大きさ

* 差分の行数に目安がある（数は `code.pr_diff_lines`。ロックファイルと機械で作るファイルは数えない）。超えたら CI の pr-diff が知らせる。落とさない
* PR を出す前に、`origin/main` を取り込んで pr-diff を手元で回す（スキル worker-flow の進め方の 3）。超えていたら、要件の中の振る舞いの区切り（機能要件の項目・口・道具の組）で PR を分ける
* 構造を移すコミットも数に入るが、それを分ける理由にはしない（移すだけの PR は出さない。app-structure.md）
