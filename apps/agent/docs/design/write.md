# ファイルの書き込み（write_file）

機能 `write_file` が、パスが絶対パスかを確かめ、中身を指定の文字コードのバイト列にして（BOM は頼まれたときだけ）上限を確かめ、`windows/` の部品に渡す。部品は、同じフォルダの一時ファイルに書き切ってから `ReplaceFileW`（元があるとき。元の属性とアクセス権を保つ）か `MoveFileExW`（元がないとき）で置き換える。引数の形の検証は、ディスパッチャー（`CALL-RULE-06`）が機能の前に済ませる。

仕様書：docs/spec/agent/functions/write.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`WRITE-SEQ-01`（書ける）、`WRITE-SEQ-02`（絶対パスでない・NUL・親のフォルダがない）、`WRITE-SEQ-03`（path がフォルダ）、`WRITE-SEQ-04`（元があるときの置き換え。部品の中の振る舞いで、図には出さず、実際のファイルのテストで確かめる）、`WRITE-SEQ-05`（権限がない・共有を許されない）、`WRITE-SEQ-06`（ほかの理由。一時ファイルを残さない）、`WRITE-SEQ-07`（上限を超える）。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant F as write_file
    participant W as ファイル（windows/）

    D->>F: 検証済みの path, content, encoding, bom
    alt WRITE-SEQ-02 絶対パスでない・NUL
        F-->>D: invalid_path（書かない）
    else 絶対パス
        F->>F: バイト列にする（WRITE-ENC）
        alt 表せない文字・WRITE-SEQ-07 上限を超える
            F-->>D: text_encode_failed か file_too_large（書かない）
        else バイト列にできた
            F->>W: write（path, バイト列）
            alt WRITE-SEQ-02 親のフォルダがない
                W-->>F: 見つからない
                F-->>D: directory_not_found
            else WRITE-SEQ-03 path がフォルダ
                W-->>F: フォルダである
                F-->>D: path_is_directory
            else WRITE-SEQ-05 権限がない・共有を許されない
                W-->>F: 権限がない
                F-->>D: file_access_denied
            else WRITE-SEQ-06 ほかの理由
                W-->>F: 入出力の誤り
                F-->>D: file_write_failed
            else WRITE-SEQ-01 書けた
                W-->>F: 置き換え済み
                F-->>D: null
            end
        end
    end
```

## 書くバイト列（デシジョンテーブル）

| 番号 | 表せない文字がある | bom | 結果 |
| --- | --- | --- | --- |
| WRITE-ENC-01 | いいえ | false（省く） | 中身だけのバイト列（改行は変えない） |
| WRITE-ENC-02 | はい | （見ない） | `text_encode_failed`（置き換えない・書かない） |
| WRITE-ENC-03 | いいえ | true | 先頭に BOM をつけたバイト列（`cp932` は BOM を付けない） |

## 未決

なし
