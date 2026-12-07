# qata-agent：take_screenshot で画面の状態を見ない

qata-agent の作業者（`qata-agent`）に頼む。

## 人が決めたこと

* take_screenshot は、画面の状態（ロック中・画面に出ていない・ログオフ中）を見ない。撮る前・撮った後・失敗したときのどれでも読まない
* 撮れたら、その画像をそのまま成功で返す。撮れなければ `screenshot_failed`（理由は見分けない）
* ロック中などに撮ると黒い画像が成功で返りうることは、制限事項にする。自動テストを回す段階では、画面をロックしている状況はない
* 連続で撮る使い方を見込むので、撮る道筋に毎回通る処理を置かない
* 要件 0014（閉じている）の qata-agent.md の画面の状態の記述（52・57〜59 行目など）とは食い違うが、要件は直さない

## 頼むこと

1. 画面の状態を読む処理（`ScreenState`・`REASONS`・`read_state`・`screen_state.py`・`session.py` の状態を読む部分・`ScreenUnavailableError`・`ensure_available`）と、それを確かめるテストを消す。ほかで使っていなければ、まるごと消してよい
2. 設計の図や表・仕様書・OS との境目の対応表・manual-checks・ADR を合わせる。画面の状態の見分け方の表（screen-state.md など）は消してよい。理由を ADR に書く
3. PR の説明の「まだ確かめていない行」に、境目の表に残る「文書のみ」「未確認」の行を挙げる

## 契約

`contracts/qata-agent/openapi.yaml` から `screen_unavailable`（409）を、リードがこのブランチで外した。
