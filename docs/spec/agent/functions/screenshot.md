# スクリーンショット

端末の仮想画面（つないだすべてのモニターを合わせた四角）を、PNG 一枚に撮って返す。撮った画像は端末のファイルに書かない（メモリの中だけで扱い、応答に入れる）。

* 画像の大きさは、拡大率で縮めない実際の画素。モニター 1 枚なら、そのモニターの解像度と同じ
* 画像の左上は、仮想画面の左上。プライマリより左や上にモニターがあると、Windows の座標では負になる位置に当たる
* 結果は画像だけで、モニターの並びや解像度は別の値として返さない

## ユースケース

| 操作 | 送るもの |
| --- | --- |
| 今の画面を確認する | `take_screenshot`、引数なし |

## リクエストとレスポンス

[POST /call](../api.md#post-call) に、次を送る。`arguments` は省いてもよい。

```json
{
  "function": "take_screenshot",
  "arguments": {}
}
```

撮れたら、PNG の画像が結果になる。

```json
{
  "result": {
    "type": "image",
    "mime_type": "image/png",
    "data": "<PNG を base64 にしたもの>"
  }
}
```

## 引数の詳細

引数の欄はない。`{}` か省略だけが通り、ほかの欄があれば `invalid_arguments` で断る。

## 例外処理

機能に固有の `code` は次の二つ。リクエストの誤りなど、どの機能にも共通の `code` は [API](../api.md#エラー) にある。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| 撮る前に、画面がロック中・画面に出ていない（ユーザーの切り替え・リモートデスクトップの切断）・ログオフ中 | 撮らずに断る | `screen_unavailable` | `detail` で、ロック中・画面に出ていない・ログオフ中のどれかが分かる。黒い画像を成功として返さない |
| 撮る間に画面がロックされた・画面に出なくなった | 撮れた画像を捨てて断る | `screen_unavailable` | 撮った後にもう一度画面の状態を見る |
| 撮る処理が例外を返した（デスクトップのないセッションなど） | 断る | `screenshot_failed` | `detail` に例外の種類 |
| 撮る処理が例外を返し、その後に画面が使えない状態だった | 断る | `screen_unavailable` | ロック中などが原因とみなす |
| 画面の状態を読めなかった | 撮ってみる | （成功） | セッションの値・デスクトップの名前を読めなかったときは、失敗した API とエラーの番号をログに警告で出す（入力を受けているデスクトップを開けないだけのときは、ロック中にもふつう開けないので、デバッグのログにだけ出す）。読めなかった値は使える側に倒す |

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| 画面の状態を読めない環境（対話でないウィンドウステーションなど）では、ロック中でも黒い画像を成功として返しうる | [ADR 0003](../../../../apps/agent/docs/adr/0003-screen-state-fail-open.md)・[境目の表](../../../../apps/agent/docs/os-boundary.md#wtsquerysessioninformationw) | 対話ログオンしたデスクトップで起動する | |
| UAC の確認画面（安全なデスクトップ）が出ている間に撮ると、黒い画像が成功で返るか `screenshot_failed` になるかが分からない（`SessionFlags` はロックでなく、`OpenInputDesktop` は開けないだけで「使える」と見なすため） | [境目の表](../../../../apps/agent/docs/os-boundary.md#pillow-imagegrabgraball_screenstrue) | UAC の確認画面を閉じてから撮る。撮った画像を呼び出し側で確認する | 実機では確かめていない |
| 撮っている最中にロックされ、撮った後の確認までの間に戻った場合は、黒い画像が成功で返りうる | [境目の表](../../../../apps/agent/docs/os-boundary.md#pillow-imagegrabgraball_screenstrue) | なし | まれ |
| キャプチャを禁止したウィンドウ・全画面の DirectX・ハードウェアの重ね合わせは、黒い・古い内容で写ることがあり、成功が返る | OS の仕様（[境目の表](../../../../apps/agent/docs/os-boundary.md#pillow-imagegrabgraball_screenstrue)） | 撮った画像を呼び出し側で確認する | |
| 撮る処理が Windows の側で返らないことがあり、時間切れで止める仕組みがない。返らない呼び出しが溜まると、ほかの呼び出しにも応答しなくなる | [ADR 0001](../../../../apps/agent/docs/adr/0001-feature-registry.md)・[境目の表](../../../../apps/agent/docs/os-boundary.md#pillow-imagegrabgraball_screenstrue) | 応答しなくなったら qata-agent を起動し直す（止めた直後に起動できないときは、しばらく待つか別のポートで起動する。[起動](../README.md)） | |
| マウスのカーソルが写らないことがある | OS の仕様（未確認） | なし | |
| 拡大率の違うモニターを混在させたときの大きさは、実機で確かめていない | [境目の表](../../../../apps/agent/docs/os-boundary.md#pillow-imagegrabgraball_screenstrue) | 人が撮った画像の大きさを確かめる | |
