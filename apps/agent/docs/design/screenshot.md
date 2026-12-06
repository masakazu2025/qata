# スクリーンショット（take_screenshot）

機能 `take_screenshot` が、画面の状態の見分け（[screen-state.md](screen-state.md)）と、Pillow の `ImageGrab.grab` による撮影を、撮る前・撮った後の順に組み合わせ、PNG を結果として返す。画像は端末のファイルに書かない。

仕様書：docs/spec/agent/functions/screenshot.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`SHOT-SEQ-01`（撮れる）、`SHOT-SEQ-02`（撮る前に画面が使えない）、`SHOT-SEQ-03`（撮れない・撮る間に使えなくなった）。三つ目の分かれ方は `SHOT-COMB` の表にある。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant S as take_screenshot
    participant W as 画面（windows/）

    D->>S: 空の引数
    alt SHOT-SEQ-01 撮れる
        S->>W: 画面の状態を読む
        W-->>S: 使える
        S->>W: 撮る
        W-->>S: PNG のバイト列
        S->>W: 画面の状態を読む
        W-->>S: 使える
        S-->>D: Image（image/png）
    else SHOT-SEQ-02 撮る前に画面が使えない
        S->>W: 画面の状態を読む
        W-->>S: ロック中・画面に出ていない・ログオフ中
        S-->>D: screen_unavailable（撮らない）
    else SHOT-SEQ-03 撮れない・撮る間に使えなくなった
        S->>W: 画面の状態を読む
        W-->>S: 使える
        S->>W: 撮る
        W-->>S: 例外か PNG
        S->>W: 画面の状態を読む
        S-->>D: SHOT-COMB の結果
    end
```

## 撮る前・撮る・撮った後の組み合わせ（デシジョンテーブル）

| 番号 | 撮る前の画面 | 撮る | 撮った後の画面 | 結果 |
| --- | --- | --- | --- | --- |
| SHOT-COMB-01 | 使える | 撮れた | 使える | 画像を返す |
| SHOT-COMB-02 | 使える | 撮れた | 使えない | `screen_unavailable`（黒い画像かもしれないので捨てる） |
| SHOT-COMB-03 | 使える | 例外 | 使える | `screenshot_failed` |
| SHOT-COMB-04 | 使える | 例外 | 使えない | `screen_unavailable` |
| SHOT-COMB-05 | 使えない | 撮らない | 見ない | `screen_unavailable` |

* 画面の状態を読む処理そのものが例外を投げたときは、警告を一行ログに出し、使える側に倒す（撮ってみる）
* `screen_unavailable` の `detail` は、ロック中・画面に出ていない・ログオフ中のどれかが分かる文にする

## 未決

なし
