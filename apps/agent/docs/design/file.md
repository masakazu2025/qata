# ファイル読み取り（read_file）

機能 `read_file` が、パスが絶対パスかを確かめ、`windows/` の部品（`CreateFileW`・`ReadFile`）でファイルを読み、文字コードで文字列にする。部品は、ほかのプロセスの読み・書き・削除を許す共有で開き、排他で開かれていても待たず、拡張長パスの形（`\\?\`）で 260 文字を超えるパスも開く。引数の形の検証は、ディスパッチャー（`CALL-RULE-06`）が機能の前に済ませる。

仕様書：docs/spec/agent/functions/file.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`FILE-SEQ-01`（読める）、`FILE-SEQ-02`（絶対パスでない）、`FILE-SEQ-03`（ない・フォルダ）、`FILE-SEQ-04`（権限がない・排他）、`FILE-SEQ-05`（上限を超える）、`FILE-SEQ-06`（文字コードで読めない）、`FILE-SEQ-07`（ほかの理由で読めない）、`FILE-SEQ-08`（共有の開き方）、`FILE-SEQ-09`（長いパス）。`FILE-SEQ-08` と `FILE-SEQ-09` は部品の中の振る舞いで、図には出さず、実際のファイルのテストで確かめる。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant F as read_file
    participant W as ファイル（windows/）

    D->>F: 検証済みの path, encoding
    alt FILE-SEQ-02 絶対パスでない
        F-->>D: invalid_path（開かない）
    else 絶対パス
        F->>W: 先頭から上限＋1 バイトまで読む
        alt FILE-SEQ-03 ない・フォルダ
            W-->>F: 見つからない
            F-->>D: file_not_found
        else FILE-SEQ-04 権限がない・排他
            W-->>F: 権限がない（待たない）
            F-->>D: file_access_denied
        else FILE-SEQ-07 ほかの理由
            W-->>F: 入出力の誤り
            F-->>D: file_read_failed
        else 読めた
            W-->>F: バイト列
            F->>F: 長さと文字コードを確かめる（FILE-DEC）
            F-->>D: 結果か、上限・文字コードのエラー
        end
    end
```

## 読んだバイト列の扱い（デシジョンテーブル）

| 番号 | 上限（10 MiB）を超える | 指定の文字コードで読める | 結果 |
| --- | --- | --- | --- |
| FILE-DEC-01 | いいえ | はい | 文字列（改行は変えず、先頭の BOM は外す）。`FILE-SEQ-01` |
| FILE-DEC-02 | はい | （見ない） | `file_too_large`。`FILE-SEQ-05` |
| FILE-DEC-03 | いいえ | いいえ | `text_decode_failed`（置き換えない）。`FILE-SEQ-06` |

## 未決

なし
