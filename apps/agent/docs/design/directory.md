# フォルダの一覧（list_directory）

機能 `list_directory` が、パスが絶対パスかを確かめ、`windows/` の部品（`FindFirstFileExW`）でフォルダの直下を全部読み、名前の順に並べて上限で切る。部品は、リンク（シンボリックリンク・ジャンクション）をたどらずに属性から種類を決める。引数の形の検証は、ディスパッチャー（`CALL-RULE-06`）が機能の前に済ませる。

仕様書：docs/spec/agent/functions/directory.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`LIST-SEQ-01`（一覧できる）、`LIST-SEQ-02`（絶対パスでない・NUL）、`LIST-SEQ-03`（ない・ファイル）、`LIST-SEQ-04`（権限がない）、`LIST-SEQ-05`（ほかの理由）。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant F as list_directory
    participant W as フォルダ（windows/）

    D->>F: 検証済みの path
    alt LIST-SEQ-02 絶対パスでない・NUL
        F-->>D: invalid_path（開かない）
    else 絶対パス
        F->>W: scan（path）
        alt LIST-SEQ-03 ない・ファイル
            W-->>F: 見つからない
            F-->>D: directory_not_found
        else LIST-SEQ-04 権限がない
            W-->>F: 権限がない
            F-->>D: file_access_denied
        else LIST-SEQ-05 ほかの理由
            W-->>F: 入出力の誤り
            F-->>D: file_read_failed
        else LIST-SEQ-01 一覧できた
            W-->>F: 直下の全部（. と .. は除く）
            F->>F: 並べて上限で切る（LIST-ORD・LIST-LIM）
            F-->>D: entries と truncated
        end
    end
```

## 一つのものの種類（デシジョンテーブル）

| 番号 | リンク（シンボリックリンク・ジャンクション） | フォルダの属性 | 結果 |
| --- | --- | --- | --- |
| LIST-DEC-01 | いいえ | いいえ | `file`。`size` は大きさ |
| LIST-DEC-02 | いいえ | はい | `directory`。`size` は null。下には降りない |
| LIST-DEC-03 | はい | （見ない） | `link`。`size` は null。たどらない（ジャンクションの先の中身も返さない） |
| LIST-DEC-04 | いいえ | いいえ（隠し・システムの属性） | `file`。属性で落とさず含める |

## 並び（LIST-ORD）

| 番号 | 条件 | 結果 |
| --- | --- | --- |
| LIST-ORD-01 | 名前を、大文字と小文字を区別せず UTF-16 の符号単位の順（序数）で比べる | その順。大文字と小文字だけが違う名前は、名前そのものの順 |

## 上限（デシジョンテーブル）

| 番号 | 件数が 10000 を超える | 結果 |
| --- | --- | --- |
| LIST-LIM-01 | いいえ（ちょうど 10000 を含む） | 全部。`truncated` は false |
| LIST-LIM-02 | はい | 並べた先頭から 10000 件。`truncated` は true |

## 未決

なし
