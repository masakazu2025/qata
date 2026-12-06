# シナリオ（予定）

まだ実装していない。すべて仮。

操作の並び（手順）をまとめて渡すと、qata-agent が上から順に実行する。一つずつ `POST /call` を呼ぶ代わりに、まとめて渡して、あとから結果を受け取る。

## ユースケース

| 操作 | 手順 |
| --- | --- |
| 入力欄を移ってダイアログを確定し、その前後の画面を残す | スクリーンショット → キー入力（`Tab`）→ キー入力（`Enter`）→ スクリーンショット |
| 画面の決まった位置を順にタップして、メニューを開く | タップ → タップ → スクリーンショット |

## リクエストとレスポンス

[POST /scenario](api.md#予定シナリオ) に、手順の並びを送る。再生の終了を待たずに 202 が返る。

```json
{
  "steps": [
    {
      "function": "take_screenshot"
    },
    {
      "function": "press_key",
      "arguments": {
        "key": "Tab"
      }
    },
    {
      "function": "press_key",
      "arguments": {
        "key": "Enter"
      }
    },
    {
      "function": "take_screenshot"
    }
  ]
}
```

[GET /scenario](api.md#予定シナリオ) で、再生の状況と、終わった手順の結果を取得する。次は、3 番目の手順で失敗した例。

```json
{
  "status": "failed",
  "steps": [
    {
      "function": "take_screenshot",
      "status": "succeeded",
      "result": {},
      "images": [
        {
          "media_type": "image/png",
          "data": "iVBORw0KGgo..."
        }
      ]
    },
    {
      "function": "press_key",
      "status": "succeeded",
      "result": {
        "key": "Tab"
      },
      "images": []
    },
    {
      "function": "press_key",
      "status": "failed",
      "error": {
        "code": "input_failed",
        "detail": "画面がロックされている"
      }
    },
    {
      "function": "take_screenshot",
      "status": "skipped"
    }
  ]
}
```

再生の状況（`status`）：

| 値 | 意味 |
| --- | --- |
| `running` | 再生中 |
| `succeeded` | すべての手順が成功した |
| `failed` | 手順のどれかが失敗し、そこで止まった |
| `stopped` | 止める要求で止まった |

手順の状況（`steps[].status`）：

| 値 | 意味 |
| --- | --- |
| `pending` | まだ実行していない |
| `running` | 実行中 |
| `succeeded` | 成功した |
| `failed` | 失敗した |
| `skipped` | 前の手順の失敗や停止で、実行しなかった |

止めるときは [DELETE /scenario](api.md#予定シナリオ) を呼ぶ。

## 再生のしかた

* 手順を上から一つずつ実行する。前の手順が終わってから次に進む
* 手順と手順の間で待たない
* 各手順の振る舞いとエラーは、その機能のページのとおり

## 例外処理

| 事象 | 処理 | 再生の状況 | 備考 |
| --- | --- | --- | --- |
| 手順のどれかに、存在しない機能名や引数の誤りがある | 再生を始めない | 変わらない | 一つも実行しない |
| 再生中に、`POST /call` や `POST /scenario` が来た | 受け付けない | 変わらない | 409 `scenario_running` |
| 手順が失敗した | 残りの手順を実行しない | `failed` | |
| 止める要求が来た | 実行中の手順を最後まで実行し、残りを実行しない | `stopped` | |

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| 途中で失敗・停止すると、テスト対象の画面は途中まで操作された状態で残る | 仮の決め（元に戻す操作はしない） | 次のテストの前に、画面を初期状態に戻す | |
| 前の操作で画面が切り替わる前に、次の操作が入ることがある | 仮の決め（手順の間で待たない） | なし | 画面の変化を待つ機能は未定 |
