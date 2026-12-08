# ファイルの書き込み（save_path）

機能 `take_screenshot` の `save_path` が、パスが絶対パスかを確かめ、撮ったバイト列を `windows/` の部品に渡す。部品は、同じフォルダの一時ファイルに書き切ってから `ReplaceFileW`（元があるとき。元の属性とアクセス権を保つ）か `MoveFileExW`（元がないとき）で置き換える。引数の形の検証は、ディスパッチャー（`CALL-RULE-06`）が機能の前に済ませる。

仕様書：docs/spec/agent/functions/screenshot.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`WRITE-SEQ-01`（書ける）、`WRITE-SEQ-02`（絶対パスでない・NUL・親のフォルダがない）、`WRITE-SEQ-03`（path がフォルダ）、`WRITE-SEQ-04`（元があるときの置き換え。部品の中の振る舞いで、図には出さず、実際のファイルのテストで確かめる）、`WRITE-SEQ-05`（権限がない・共有を許されない）、`WRITE-SEQ-06`（ほかの理由。一時ファイルを残さない）。欠番は使い回さない。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant F as take_screenshot
    participant W as ファイル（windows/）

    D->>F: 検証済みの save_path
    alt WRITE-SEQ-02 絶対パスでない・NUL
        F-->>D: invalid_path（書かない）
    else 絶対パス
        F->>W: write（save_path, バイト列）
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
            F-->>D: 画像を返す
        end
    end
```

## 未決

なし
