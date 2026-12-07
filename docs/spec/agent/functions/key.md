# キー入力

キーを一つ、押して離す。キーは文字（仮想キーコード）で送り、位置（スキャンコード）では送らない。いま前にあるウィンドウに入る（どのウィンドウかは見ない）。キーが効いたかは見ないので、呼び出し側が[スクリーンショット](screenshot.md)で確かめる。

* キーの名前は、Windows の仮想キーコードの名前から `VK_` を外したもの。別名（`ALT`・`ENTER` など）は持たない
* 押したまま・離すだけ・長押しはできない。同時押しは[キー同時押し](keys.md)
* キーボードの配列や OS の違いは埋めない。名前の指すキーは、その端末の配列で決まる

## ユースケース

| 操作 | 送るもの |
| --- | --- |
| 文字のキーを押す | `press_key`、`{ "key": "A" }` |
| Enter を押す | `press_key`、`{ "key": "RETURN" }` |
| 押してから画面を確かめる | `press_key` のあとに `take_screenshot` |

## リクエストとレスポンス

[POST /call](../api.md#post-call) に、次を送る。

```json
{
  "function": "press_key",
  "arguments": {
    "key": "RETURN"
  }
}
```

送れたら、結果は `null`。

```json
{
  "result": null
}
```

## 引数の詳細

| 引数 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| key | string | ○ | キーの名前。大文字小文字は区別する。下の一覧のどれか |

ほかの欄・一覧にない名前は `invalid_arguments` で断る。

| 種類 | 名前 |
| --- | --- |
| 文字・数字 | `A`〜`Z`、`0`〜`9` |
| ファンクション | `F1`〜`F24` |
| テンキー | `NUMPAD0`〜`NUMPAD9`、`MULTIPLY`、`ADD`、`SUBTRACT`、`DECIMAL`、`DIVIDE` |
| 編集・移動 | `RETURN`、`ESCAPE`、`TAB`、`SPACE`、`BACK`、`DELETE`、`INSERT`、`HOME`、`END`、`PRIOR`（Page Up）、`NEXT`（Page Down）、`LEFT`、`UP`、`RIGHT`、`DOWN` |
| 修飾 | `SHIFT`、`LSHIFT`、`RSHIFT`、`CONTROL`、`LCONTROL`、`RCONTROL`、`MENU`（Alt）、`LMENU`、`RMENU`、`LWIN`、`RWIN` |
| そのほか | `APPS`、`CAPITAL`、`NUMLOCK`、`SCROLL`、`SNAPSHOT`、`PAUSE` |

配列で入る文字が変わる OEM のキー（`OEM_1` など）は受けない。

## 例外処理

機能に固有の `code` は次の一つ。画面の状態（ロック中など）は見ない。リクエストの誤りなど、どの機能にも共通の `code` は [API](../api.md#エラー) にある。

| 事象 | 処理 | `code` | 備考 |
| --- | --- | --- | --- |
| Windows がキーの入力を受け付けなかった | 断る（理由は見分けない） | `key_input_failed` | `detail` に例外の種類 |
| 押すだけが入り、離すが入らなかった | 離すを一度だけ送り直し、断る | `key_input_failed` | 送り直しも入らないと、キーが押されたままになる（制約事項を参照） |

送れたときは、効いたかを見ずに `null` を成功で返す。

## 制約事項とリスク

| 事象 | 根拠 | 回避策 | 備考 |
| --- | --- | --- | --- |
| 画面がロック中・UAC の確認画面が出ている・権限の高いウィンドウが前にあるときは、成功（`null`）を返してもキーが効かないことがある | OS の仕様（[境目の表](../../../../apps/agent/docs/os-boundary.md#sendinputキー入力)） | `press_key` のあとに `take_screenshot` で効いたかを確かめる。テスト対象の端末はロックしない | |
| ユーザーの切り替え中・リモートデスクトップの切断中（最小化を含む）・ログオフ中・デスクトップのないセッション（サービスなど）では、入力が届かず、`key_input_failed` になるか、成功（`null`）を返してもキーが効かない。どちらになるかは確かめていない | OS の仕様（[境目の表](../../../../apps/agent/docs/os-boundary.md#sendinputキー入力)） | `press_key` のあとに `take_screenshot` で確かめる。テスト対象の端末を切断・切り替えせず、対話できるデスクトップのセッションで起動する | 未確認 |
| IME がオン・CapsLock がオン・Shift が押されている・キーボードの配列が違うと、成功（`null`）を返しても入る文字が変わる（IME オンの `A` は「あ」など、CapsLock オンの `A` は大文字） | OS の仕様（[境目の表](../../../../apps/agent/docs/os-boundary.md#sendinputキー入力)）、指示のファイル notes/2026-12-07-press-key.md の「OS ごとの違いを埋めない」 | テストの前に IME をオフ・CapsLock をオフにする。押したあとに `take_screenshot` で確かめる | |
| 入ったウィンドウが、そのキーを使わなければ、何も起きなくても成功を返す | 指示のファイル notes/2026-12-07-press-key.md の「決まったこと」（効いたかは見ない） | スクリーンショットで確かめる | |
| どのウィンドウに入るかは、いま前にあるウィンドウで決まる。呼ぶ間に前のウィンドウが変わると、別のウィンドウに入る | 指示のファイル notes/2026-12-07-press-key.md の「決まったこと」（入るウィンドウは見ない） | 呼ぶ前に、前にあるウィンドウをスクリーンショットで確かめる | |
| 呼ぶ前から押されているキー（実際のキーボードを含む）があると、それと合わさったキーとして届きうる | [境目の表](../../../../apps/agent/docs/os-boundary.md#sendinputキー入力) | テスト中は、端末のキーボードに触らない | |
| 押すだけ入って離すの送り直しも入らないと、キーが押されたままになる | [境目の表](../../../../apps/agent/docs/os-boundary.md#sendinputキー入力) | 同じキーをもう一度 `press_key` で送る | 実機では起きることを確かめていない |
| 押したまま・離すだけ・長押しは送れない（組み合わせ（Ctrl+C など）は[キー同時押し](keys.md)） | 指示のファイル notes/2026-12-07-press-key.md の「決まったこと」（押して離すだけ） | 組み合わせは `press_keys` | 修飾キーを単独で押して離しても、続くキーには効かない |
| 呼び出しが返らないときの時間切れの仕組みはない | [ADR 0001](../../../../apps/agent/docs/adr/0001-feature-registry.md) | 応答しなくなったら qata-agent を起動し直す（[起動](../README.md)） | |
