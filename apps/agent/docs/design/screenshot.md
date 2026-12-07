# スクリーンショット（take_screenshot）

機能 `take_screenshot` が、Pillow の `ImageGrab.grab` による撮影を一度だけ呼び、PNG を結果として返す。画面の状態（ロック中など）は、どの時点でも読まない。画像は端末のファイルに書かない。

仕様書：docs/spec/agent/functions/screenshot.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`SHOT-SEQ-01`（撮れる）、`SHOT-SEQ-03`（撮れない）。撮れたあとの確かめも、失敗したあとの状態の見分けもない。欠番の番号は使い回さない。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant S as take_screenshot
    participant W as 画面（windows/）

    D->>S: 空の引数
    alt SHOT-SEQ-01 撮れる
        S->>W: 撮る
        W-->>S: PNG のバイト列
        S-->>D: Image（image/png）
    else SHOT-SEQ-03 撮れない
        S->>W: 撮る
        W-->>S: 例外
        S-->>D: screenshot_failed
    end
```

## 撮る結果（デシジョンテーブル）

| 番号 | 撮る | 結果 |
| --- | --- | --- |
| SHOT-COMB-01 | 撮れた | 画像をそのまま返す（ロック中などの黒い画像も成功で返る） |
| SHOT-COMB-03 | 例外 | `screenshot_failed`（理由は見分けない） |

## 未決

なし
