# スクリーンショット（take_screenshot）

機能 `take_screenshot` が、Pillow の `ImageGrab.grab` による撮影を一度だけ呼び、PNG を結果として返す。撮る処理が例外で失敗したときだけ、画面の状態の見分け（[screen-state.md](screen-state.md)）で原因を分ける。画像は端末のファイルに書かない。

仕様書：docs/spec/agent/functions/screenshot.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`SHOT-SEQ-01`（撮れる）、`SHOT-SEQ-03`（撮れない）。撮れないときの分かれ方は `SHOT-COMB` の表にある。撮る前に画面が使えない流れは、なくした（番号は使い回さない）。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant S as take_screenshot
    participant W as 画面（windows/）

    D->>S: 空の引数
    alt SHOT-SEQ-01 撮れる
        S->>W: 撮る
        W-->>S: PNG のバイト列
        S-->>D: Image（image/png）（画面の状態は読まない）
    else SHOT-SEQ-03 撮れない
        S->>W: 撮る
        W-->>S: 例外
        S->>W: 画面の状態を読む
        S-->>D: SHOT-COMB の結果
    end
```

## 撮る処理が例外のときの組み合わせ（デシジョンテーブル）

撮れたときは画面の状態を読まず、画像をそのまま返す（`SHOT-COMB-01`）。撮る前と撮ったあとの確かめの行は、なくした（番号は使い回さない）。

| 番号 | 撮る | 例外のあとの画面の状態 | 結果 |
| --- | --- | --- | --- |
| SHOT-COMB-01 | 撮れた | 読まない | 画像を返す（ロック中の黒い画像も成功で返る） |
| SHOT-COMB-03 | 例外 | 使える | `screenshot_failed` |
| SHOT-COMB-04 | 例外 | 使えない | `screen_unavailable` |
| SHOT-COMB-06 | 例外 | 読めなかった | `screenshot_failed`（警告をログに出す） |

* `screen_unavailable` の `detail` は、ロック中・画面に出ていない・ログオフ中のどれかが分かる文にする

## 未決

なし
