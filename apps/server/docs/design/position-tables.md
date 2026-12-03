# 位置の表（読み込む・一覧する・引く）

利用者が作った位置の表（画面の状態ごとの UI 要素の画面の位置とキーの名前）を、ファイルから読み込んで構成ごとに版をつけて持ち、一覧し、引く。ツールは `import_position_table`・`list_position_tables`・`look_up_position_table`。どれも qata-agent を呼ばない。

関わる要件：0012（requirements/0012-position-table/qata-server.md）
関わる契約：contracts/qata-server/mcp.md（位置の表のツール）、contracts/schemas/position-table.schema.json

コード：`src/qata_server/translation/`（`model.py` 値、`check.py` 形の確かめ、`arguments.py` 引数の確かめ、`file.py` ファイルを読む、`schema.py` `inputSchema`、`service.py` 振る舞い、`storage.py`・`store.py` 保存）、`src/qata_server/mcp/tools/position_tables.py`、`src/qata_server/db/`（移行 0003、`lock.py`）
テスト：`tests/translation/`、`tests/mcp/test_position_tables.py`、`tests/test_contract_position_tables.py`、`tests/db/`

## 読み込む順（シーケンス図）

```mermaid
sequenceDiagram
    participant C as MCP のクライアント
    participant T as ツール（mcp/tools）
    participant S as service（translation）
    participant F as ファイル
    participant D as 保存先（SQLite）
    C->>T: import_position_table(path)
    T->>T: PTBL-ORDER-01 引数の形
    T->>S: path
    S->>F: PTBL-ORDER-02 読む（10 MiB まで、UTF-8）
    F-->>S: 文字
    S->>S: PTBL-ORDER-03 形に合うか
    S->>D: PTBL-ORDER-04 一つのトランザクションで、次の版として保存
    D-->>S: 版の番号
    S-->>T: 構成・版の番号・個数
    T-->>C: 読み込んだ文字
    Note over T,C: どこで失敗しても、isError の結果を返し、何も保存しない
```

| 番号 | 順 | 外れたときの `code` |
| --- | --- | --- |
| PTBL-ORDER-01 | 引数の形（PTBL-ARGS） | `invalid_arguments`。ファイルは読まない |
| PTBL-ORDER-02 | ファイルを読めるか（PTBL-FILE） | `position_table_file_unreadable`。形は見ない |
| PTBL-ORDER-03 | 形に合うか（PTBL-CHECK） | `invalid_position_table`。保存しない |
| PTBL-ORDER-04 | 保存（PTBL-VER） | `internal_error`（PTBL-CAUSE-09） |

## 引数（条件の組み合わせの表）

上の行から順に見る。どれも `invalid_arguments` で、渡した値（場所・名前）は説明に載せない。

| 番号 | ツール | 条件 | 結果 |
| --- | --- | --- | --- |
| PTBL-ARGS-01 | `import_position_table` | `path` のほかの引数がある | 「〈ツール名〉 が取らない引数：」に名前を並べたもの |
| PTBL-ARGS-02 | 同上 | `path` がない | 「〈ツール名〉 には引数 path が要る」 |
| PTBL-ARGS-03 | 同上 | `path` が文字でない・空の文字 | 「path は、空でない文字で渡す」 |
| PTBL-ARGS-04 | 同上 | 絶対の場所でない（相対、`\a.json`・`/a.json`、`\\server\share\a.json`・`//server/share/a.json`、`C:a.json`、`C:`） | 「path は、ドライブ文字と :\ か :/ で始まる絶対の場所で渡す」 |
| PTBL-ARGS-05 | 同上 | 半角の英字一字のドライブ文字と `:\` か `:/` で始まる（区切りはまぜてよい） | 受け付けて、ファイルを読む |
| PTBL-ARGS-06 | `list_position_tables` | 引数がある | 「list_position_tables は引数を取らない：〈名前〉」。引数がなければ一覧を返す |
| PTBL-ARGS-07 | `look_up_position_table` | `configuration`・`screen_state`・`element`・`version` のほかの引数がある | 「〈ツール名〉 が取らない引数：…」 |
| PTBL-ARGS-08 | 同上 | 必須の引数のどれかがない | 「〈ツール名〉 には引数 〈ないものの名前〉 が要る」 |
| PTBL-ARGS-09 | 同上 | 名前が、文字でない・名前の決まりに合わない（PTBL-RANGE-01） | 「〈欄〉 は、1〜64 文字で、前後に空白を置かず、制御文字と / を入れない」 |
| PTBL-ARGS-10 | 同上 | `version` が整数でない（文字・真偽・`null`・`1.5`） | 「version は、1 以上の整数で渡す」 |
| PTBL-ARGS-11 | 同上 | `version` が 0 以下 | 同上 |
| PTBL-ARGS-12 | 同上 | すべて正しい（`version` は省ける。`1.0` は整数として受ける） | 引く（PTBL-FIND） |

## ファイル（値の範囲の表）

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| PTBL-FILE-01 | 大きさ（BOM も数える） | 10 MiB（10485760 バイト）まで | ちょうどは読む。1 バイト多いと読まない | `position_table_file_unreadable`。上限より 1 バイト多くまでしか読まない |
| PTBL-FILE-02 | 文字の符号化 | UTF-8 | Shift_JIS や UTF-16 は読めない | `position_table_file_unreadable` |
| PTBL-FILE-03 | 先頭の BOM | あってもなくてもよい。一つだけ除く | 二つ目の BOM は中身で、JSON として読めない | `invalid_position_table` |
| PTBL-FILE-04 | 場所の区切り | `\`・`/`・まぜたもの | `C:/a/b.json` も読む | なし |

## 値の範囲の表

| 番号 | 値 | 受け付ける範囲 | 境界 | 範囲の外のとき |
| --- | --- | --- | --- | --- |
| PTBL-RANGE-01 | 名前（構成・画面の状態・UI 要素） | 手順の名前と同じ（1〜64 文字、制御文字と `/` なし、前後に空白なし）。組になっていないサロゲート（`\ud800`）もなし | 1・64 文字は受ける。0・65 文字は受けない | ファイルでは `invalid_position_table`、引数では `invalid_arguments` |
| PTBL-RANGE-02 | `description` | 省くか、0〜500 文字の文字。組になっていないサロゲートはなし | 500 文字は受ける。501 文字・`null` は受けない | `invalid_position_table` |
| PTBL-RANGE-03 | `screen_states`・`elements` の個数 | 1 個以上（上の限りはファイルの大きさだけ） | 0 個は受けない | `invalid_position_table` |
| PTBL-RANGE-04 | `position` | `x`・`y` だけを持つ。どちらも 0 以上の整数（`1.0` は整数）。画面の中かは見ない | 0 は受ける。-1・`1.5`・真偽・文字は受けない | `invalid_position_table` |
| PTBL-RANGE-05 | `key` | 契約の `key-name.schema.json` の一覧。大文字と小文字を区別する | `Enter` は受ける。`enter` は受けない | `invalid_position_table` |
| PTBL-RANGE-06 | 引数の `version` | 1 以上の整数。上の限りはない | 保存できないほど大きい数は、ない版 | `position_table_not_found` |

## 形の確かめ（条件の組み合わせの表）

上の行から順に見て、最初に当たった一つだけを言う（`invalid_position_table`）。画面の状態と UI 要素は、番号の小さいものから見る。説明は「〈どこ〉：〈外れた決まり〉」。番号は 1 から数える。ファイルの中の名前・値・置けない欄の名前は書かない。

| 番号 | 条件 | 説明の「どこ」 |
| --- | --- | --- |
| PTBL-CHECK-01 | JSON として読めない | 「JSON として読めない（〈行〉 行目）」。行は `\n` で数える |
| PTBL-CHECK-02 | JSON として扱えない（入れ子が深すぎる、桁の多すぎる数） | 「JSON として扱えない」（行は分からない） |
| PTBL-CHECK-03 | 一番外がオブジェクトでない | 一番外 |
| PTBL-CHECK-04 | どれかのオブジェクトに、同じ欄が二つある | そのオブジェクト |
| PTBL-CHECK-05 | 一番外に、置けない欄がある（`hints` など） | 一番外 |
| PTBL-CHECK-06 | `configuration` がない・名前の決まりに合わない | 欄 `configuration` |
| PTBL-CHECK-07 | `description` が PTBL-RANGE-02 に合わない | 欄 `description` |
| PTBL-CHECK-08 | `screen_states` がない・並びでない・空 | 欄 `screen_states` |
| PTBL-CHECK-09 | 画面の状態がオブジェクトでない・置けない欄がある・`name` か `elements` がない | 〈番号〉 番目の画面の状態 |
| PTBL-CHECK-10 | 画面の状態の `name` が決まりに合わない | 〈番号〉 番目の画面の状態の欄 `name` |
| PTBL-CHECK-11 | 同じ名前の画面の状態が前にある | 二つ目の画面の状態の欄 `name` |
| PTBL-CHECK-12 | `elements` が並びでない・空 | 画面の状態の欄 `elements` |
| PTBL-CHECK-13 | UI 要素がオブジェクトでない・置けない欄がある・`name` がない | 〈番号〉 番目の画面の状態の 〈番号〉 番目の UI 要素 |
| PTBL-CHECK-14 | UI 要素の `name` が決まりに合わない | UI 要素の欄 `name` |
| PTBL-CHECK-15 | 同じ画面の状態に、同じ名前の UI 要素が前にある | 二つ目の UI 要素の欄 `name` |
| PTBL-CHECK-16 | `position` も `key` もない | UI 要素の欄 `position`・`key` |
| PTBL-CHECK-17 | `position` が PTBL-RANGE-04 に合わない | UI 要素の欄 `position`・`position.x`・`position.y` |
| PTBL-CHECK-18 | `key` が一覧にない・文字でない | UI 要素の欄 `key` |
| PTBL-CHECK-19 | すべて合う（別の画面の状態に同じ名前の UI 要素がある、大文字と小文字だけが違う名前がある、も合う） | 保存する |

## 版と保存

| 番号 | 状況 | 結果 |
| --- | --- | --- |
| PTBL-VER-01 | その構成を初めて読み込む | 版 1 |
| PTBL-VER-02 | その構成をもう読み込んでいる（中身が同じでも） | 一番大きい番号の次の版。前の版は残る |
| PTBL-VER-03 | 別の構成を読み込む | 番号は構成ごとに別に数える |
| PTBL-VER-04 | 読み込めなかった（引数・ファイル・形） | 何も保存せず、番号も使わない |
| PTBL-VER-05 | 保存の途中で失敗した | 書きかけを残さず、番号も使わない（版と UI 要素を一つのトランザクションで入れる） |
| PTBL-VER-06 | 同じ構成を同時に何度も読み込む | 番号は重ならず、抜けない |
| PTBL-VER-07 | 保存している間に引く・一覧する | 前の版か新しい版のどちらか一方だけが見える。書きかけは見えない |
| PTBL-VER-08 | 起動し直した | 読み込んだ版はそのまま残る |
| PTBL-VER-09 | 読み込んだ後に、元のファイルを直した・消した | 保存した版は変わらない |
| PTBL-VER-10 | 位置の表がない形の保存先（要件 0009 まで）で起動した | 起動のときに表を足す。今ある手順はそのまま |

保存の形：表 `position_table_versions`（版ごとに一行。構成・番号・説明・個数。構成と番号の組は一意）と `position_table_elements`（UI 要素ごとに一行。版・画面の状態・UI 要素の名前が主キー）。理由は [ADR 0023](../adr/0023-position-table-storage.md)。

## 引く（条件の組み合わせの表）

上の行から順に見る。説明には、当たったところまでの、呼んだ側が渡した名前（と版の番号）を書く。

| 番号 | 状況 | 結果 |
| --- | --- | --- |
| PTBL-FIND-01 | その構成を読み込んでいない | `position_table_not_found`「構成 〈構成〉 の位置の表がない」（`version` を指したときは「構成 〈構成〉 の版 〈番号〉 の位置の表がない」） |
| PTBL-FIND-02 | 構成はあるが、`version` の版がない | `position_table_not_found`「構成 〈構成〉 の版 〈番号〉 の位置の表がない」 |
| PTBL-FIND-03 | 引く版に、画面の状態がない | `screen_state_not_found`「構成 〈構成〉 の版 〈番号〉 に、画面の状態 〈名前〉 がない」 |
| PTBL-FIND-04 | その画面の状態に、UI 要素がない（別の画面の状態にだけあっても） | `element_not_found`「構成 〈構成〉 の版 〈番号〉 の画面の状態 〈名前〉 に、UI 要素 〈名前〉 がない」 |
| PTBL-FIND-05 | `position` と `key` の両方がある | 両方を返す |
| PTBL-FIND-06 | `position` だけ | `key` の欄を出さない |
| PTBL-FIND-07 | `key` だけ | `position` の欄を出さない |
| PTBL-FIND-08 | `version` を省いた | 一番大きい番号の版を引き、結果にその番号を出す |
| PTBL-FIND-09 | `version` を指した | その版を引く |
| PTBL-FIND-10 | 大文字と小文字、合成と分解の違う名前で引いた | 別の名前（書いたとおりに比べる） |

## ツールと結果の形

| 番号 | 項目 | 決まり |
| --- | --- | --- |
| PTBL-LIST-01 | `tools/list` | 三つのツールがあり、`inputSchema` は契約のとおり（名前の形は `position-table.schema.json` の `$defs.name` を開いたもの） |
| PTBL-LIST-02 | 今あるツール | `inputSchema` を変えない |
| PTBL-FORM-01 | 読み込めた | 文字一つ「位置の表 〈構成〉 の版 〈番号〉 を読み込んだ（画面の状態 〈個数〉 個、UI 要素 〈個数〉 個）」 |
| PTBL-FORM-02 | `list_position_tables` | JSON `{"position_tables": [{"configuration", "versions": [{"version", "description", "screen_state_count", "element_count"}]}]}`。構成はコードポイントの順、版は番号の小さい順。説明のない版は空の文字 |
| PTBL-FORM-03 | 一つも読み込んでいない | `{"position_tables": []}` |
| PTBL-FORM-04 | 引けた | JSON `{"configuration", "version", "screen_state", "element", "position", "key"}`（欄はこの順） |
| PTBL-FORM-05 | 失敗した | `isError`。一行目に `code`、二行目から説明 |
| PTBL-BUSY-01 | 手順の再生中に三つのツールを呼んだ | `procedure_running` で断らない |

## ログ

| 番号 | 出来事 | 出すもの |
| --- | --- | --- |
| PTBL-LOG-01 | 読み込んだ | info「位置の表を読み込んだ（構成 〈構成〉 の版 〈番号〉）」、`operation` |
| PTBL-LOG-02 | 断った | ツールのインターフェースの LOG-EVENT-03（`operation` と `code`）だけ。構成の名前も説明の文も出さない |
| PTBL-LOG-03 | どの出来事でも | ファイルの場所と中身を、ログにもエラーの説明にも出さない。予期しない例外のスタックにも、SQL へ渡した値を入れない（`hide_parameters`） |

引けた・一覧できたときは、[logging.md](logging.md) の LOG-EVENT-01・02 だけ。

## 失敗の原因

原因ごとの表。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| PTBL-CAUSE-01 | 引数が誤っている | 三つのツール | `invalid_arguments`（PTBL-ARGS） | どの引数がどう誤っているか |
| PTBL-CAUSE-02 | ファイルがない（途中のフォルダがないときも） | `import_position_table` | `position_table_file_unreadable`「ファイルがない」 | 理由。場所は書かない |
| PTBL-CAUSE-03 | フォルダ、または通常のファイルでない（`NUL` などのデバイス） | 同上 | 同じ `code`「フォルダか、通常のファイルでない」。開かない | 同上 |
| PTBL-CAUSE-04 | 読む権限がない（ほかのプロセスが排他で開いているときも） | 同上 | 同じ `code`「ファイルを読む権限がない」 | 同上 |
| PTBL-CAUSE-05 | 10 MiB を超える | 同上 | 同じ `code`「ファイルが 10 MiB を超える」 | 同上 |
| PTBL-CAUSE-06 | UTF-8 として読めない | 同上 | 同じ `code`「ファイルを UTF-8 として読めない」 | 同上 |
| PTBL-CAUSE-07 | ほかの理由で読めない（OS が受け付けない文字を含む場所、読み出しの失敗など） | 同上 | 同じ `code`「ファイルを読めない」。OS の文は載せない（場所が入るため） | 同上 |
| PTBL-CAUSE-08 | 形に合わない | 同上 | `invalid_position_table`（PTBL-CHECK） | どこがどの決まりに外れたか |
| PTBL-CAUSE-09 | 保存先の読み書きに失敗した（壊れている、ディスクがいっぱい、ロックを待ちきれないなど） | 三つのツール | `internal_error`（説明なし）。書きかけは残さない | なし |
| PTBL-CAUSE-10 | 構成か版・画面の状態・UI 要素がない | `look_up_position_table` | `position_table_not_found`・`screen_state_not_found`・`element_not_found`（PTBL-FIND） | どこまで当たったか |
| PTBL-CAUSE-11 | ほかのどれでもない例外 | どこでも | `internal_error` | なし |

キーの名前の一覧を読めないときは、起動のときに止まる（[press-key.md](press-key.md) の KEY-CAUSE-05）。

## 要件の段への提案

* PTBL-CHECK-04：一つのオブジェクトに同じ欄を二つ書いたファイル（`"x"` が二つなど）は、後ろを黙って採らずに `invalid_position_table` で断ると仮に決めた
* PTBL-RANGE-01・02：組になっていないサロゲート（`\ud800`）を含む名前と説明は、保存できないので、決まりに合わないものとして断ると仮に決めた
* PTBL-CHECK-05：置けない欄の名前は、ファイルの中身なので説明に書かないと仮に決めた（どのオブジェクトにあるかは書く）
* PTBL-CHECK-01〜18：いくつも当たるときは、最初の一つだけを言うと仮に決めた
* PTBL-CAUSE-03・07：通常のファイルでないもの（デバイスなど）は開かずに断る
* PTBL-ARGS-05：ドライブ文字が割り当てられたネットワークのドライブは、場所の形では見分けないので、受け付ける

## 未決

なし
