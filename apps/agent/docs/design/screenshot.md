# スクリーンショット（take_screenshot）

機能 `take_screenshot` が、Pillow の `ImageGrab.grab` による撮影を一度だけ呼び、PNG を結果として返す。`save_path` があるときだけ、撮ったのと同じバイト列を、[write.md](write.md) の書き込み（`core` の `write_bytes`。一時ファイルに書いてから置き換える）で端末に書く。画面の状態（ロック中など）は、どの時点でも読まない。

仕様書：docs/spec/agent/functions/screenshot.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`SHOT-SEQ-01`（撮れる）、`SHOT-SEQ-03`（撮れない）、`SHOT-SEQ-04`（`save_path` が絶対パスでない・NUL）、`SHOT-SEQ-05`（書けた）、`SHOT-SEQ-06`（書けない）。撮れたあとの確かめも、失敗したあとの状態の見分けもない。欠番の番号は使い回さない。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant S as take_screenshot
    participant W as 画面（windows/）
    participant F as ファイル（windows/）

    D->>S: 検証済みの引数（save_path は省略可）
    alt SHOT-SEQ-04 save_path が絶対パスでない・NUL
        S-->>D: invalid_path（撮らない）
    else SHOT-SEQ-03 撮れない
        S->>W: 撮る
        W-->>S: 例外
        S-->>D: screenshot_failed（書かない）
    else SHOT-SEQ-01 撮れた・save_path がない
        S->>W: 撮る
        W-->>S: PNG のバイト列
        S-->>D: Image（image/png。ファイルに触れない）
    else SHOT-SEQ-05 撮れた・save_path があり、書けた
        S->>W: 撮る
        W-->>S: PNG のバイト列
        S->>F: write（save_path, 同じバイト列）
        F-->>S: 置き換え済み
        S-->>D: Image（同じバイト列）
    else SHOT-SEQ-06 撮れた・save_path があり、書けない
        S->>W: 撮る
        W-->>S: PNG のバイト列
        S->>F: write（save_path, 同じバイト列）
        F-->>S: 例外
        S-->>D: 区分「ファイル」の code（画像は返さない）
    end
```

## 撮る結果（デシジョンテーブル）

| 番号 | 撮る | save_path | 結果 |
| --- | --- | --- | --- |
| SHOT-COMB-01 | 撮れた | ない | 画像をそのまま返す（ロック中などの黒い画像も成功で返る）。ファイルに触れない |
| SHOT-COMB-03 | 例外 | （どちらでも） | `screenshot_failed`（理由は見分けない）。書かない |
| SHOT-COMB-04 | 撮れた | ある | 返すのと同じバイト列を一度だけ書き、書けたら画像を返す。書けなければ区分「ファイル」の code |

## 未決

なし
