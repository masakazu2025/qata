# 設計の図や表

機能ごとに一つのファイルにし、要件のたびに育てる。書き方はスキル design-models（`.claude/skills/design-models/`）にある。番号はテストから指す。

| ファイル | 機能 | 番号の頭 | 図や表 |
| --- | --- | --- | --- |
| [screenshot.md](screenshot.md) | スクリーンショットを撮る口 | `SHOT` | シーケンス図、口の振り分けと撮る処理の分かれ道（条件の組み合わせの表）、値の範囲の表 |
| [screen-state.md](screen-state.md) | 画面の状態の見分け | `STATE` | 読む値と読めないとき（原因ごとの表）、状態の見分け（条件の組み合わせの表） |
| [startup.md](startup.md) | 起動の設定 | `BOOT` | 値の範囲の表、起動で止まる原因（原因ごとの表） |
| [errors.md](errors.md) | エラー | `ERR` | 失敗の原因（原因ごとの表）、エラーの形 |
