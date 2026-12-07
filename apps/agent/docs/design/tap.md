# タップ（tap_point）

機能 `tap_point` が、画面の形（仮想画面とモニターの四角）を拡大率で縮めない画素で読み、画像の位置を Windows の座標に直してから、`InitializeTouchInjection`（指 1 本・跡を出さない）と `InjectTouchInput`（触れる・離す）を続けて呼ぶ。撮る側（Pillow）と同じく、読む間とタッチを送る間だけ、スレッドをモニターごとの拡大率を意識した状態にする。切り替えられないときは、ずれた位置を押さないよう、続けずに断る。画面の状態（ロック中など）と、入るウィンドウは、どの時点でも見ない。引数の形の検証は、ディスパッチャー（`CALL-RULE-06`）が機能の前に済ませる。

仕様書：docs/spec/agent/functions/tap.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`TAP-SEQ-01`（触れて離せる）、`TAP-SEQ-02`（触れる前に断られる）、`TAP-SEQ-03`（触れたあとで離せない。離し直す）、`TAP-SEQ-04`（画面の形を読めない。拡大率の状態に切り替えられない場合を含む）、`TAP-SEQ-05`（画面の外）、`TAP-SEQ-06`（触れる処理で拡大率の状態に切り替えられない）。画面の外の判定（`TAP-SEQ-05`）は、位置の判定の表（`TAP-POS`）に任せる。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant T as tap_point
    participant W as タッチ（windows/）

    D->>T: 検証済みの x, y
    T->>W: 画面の形を読む
    alt TAP-SEQ-04 読めない
        W-->>T: 例外
        T-->>D: touch_input_failed
    else TAP-SEQ-05 画面の外
        W-->>T: 画面の形
        T-->>D: position_out_of_screen（TAP-POS。送らない）
    else TAP-SEQ-06 拡大率の状態に切り替えられない
        W-->>T: 画面の形
        T->>W: Windows の座標に触れて離す
        W-->>T: 例外（送らない）
        T-->>D: touch_input_failed
    else TAP-SEQ-02 触れる前に断られる
        W-->>T: 画面の形
        T->>W: Windows の座標に触れて離す
        W-->>T: 例外（初期化か触れる入力）
        T-->>D: touch_input_failed
    else TAP-SEQ-03 離す入力が入らない
        W-->>T: 画面の形
        T->>W: Windows の座標に触れて離す
        W->>W: 離す入力を一度だけ送り直す
        W-->>T: 例外
        T-->>D: touch_input_failed
    else TAP-SEQ-01 触れて離せる
        W-->>T: 画面の形
        T->>W: Windows の座標に触れて離す
        W-->>T: 受け付けた
        T-->>D: null
    end
```

## 位置の判定（デシジョンテーブル）

画面の形の幅を W、高さを H とする。画像の `(0, 0)` は仮想画面の左上に当たり、Windows の座標は「仮想画面の左上 ＋ 画像の位置」。

| 番号 | x < W | y < H | Windows の座標がどれかのモニターの四角に入る | 結果 |
| --- | --- | --- | --- | --- |
| TAP-POS-01 | はい | はい | はい | 仮想画面の左上を足した座標に触れる |
| TAP-POS-02 | いいえ | （見ない） | （見ない） | `position_out_of_screen`（送らない） |
| TAP-POS-03 | はい | いいえ | （見ない） | `position_out_of_screen`（送らない） |
| TAP-POS-04 | はい | はい | いいえ | `position_out_of_screen`（モニターの間の隙間。送らない） |

## 未決

なし
