# 設計の図や表

機能ごとに一つのファイル。要件のたびに、同じファイルを直して育てる。書き方はスキル design-models（ルートの `.claude/skills/design-models/`）にある。

表の行やマスの番号（`LIST-STATE-01` など）は、テストから指す。

| ファイル                                                 | 機能                                                                       | 番号の頭 | 図や表                                                                     |
| -------------------------------------------------------- | -------------------------------------------------------------------------- | -------- | -------------------------------------------------------------------------- |
| [app-shell.md](app-shell.md)                             | 画面の土台（呼び先・画面の場所・応答の見分け・データの読み方・開発の中継） | `APP`    | シーケンス図、条件の組み合わせの表、原因ごとの表                           |
| [procedure-list.md](procedure-list.md)                   | 手順の一覧                                                                 | `LIST`   | 状態遷移表、条件の組み合わせの表、原因ごとの表                             |
| [procedure-detail.md](procedure-detail.md)               | 手順の中身                                                                 | `DETAIL` | 状態遷移表、条件の組み合わせの表、原因ごとの表                             |
| [procedure-run.md](procedure-run.md)                     | 手順の再生                                                                 | `RUN`    | シーケンス図、状態遷移表、条件の組み合わせの表、値の範囲の表、原因ごとの表 |
| [procedure-edit.md](procedure-edit.md)                   | 手順を作る・直す                                                           | `EDIT`   | シーケンス図、状態遷移表、条件の組み合わせの表、原因ごとの表               |
| [procedure-rename-delete.md](procedure-rename-delete.md) | 手順の名前を直す・消す                                                     | `MANAGE` | シーケンス図、状態遷移表、条件の組み合わせの表、原因ごとの表               |

## テストの分け方

- 状態・出し方・入力の確かめ・応答の見分けは、`tests/` の Vitest＋Testing Library（qata-server の応答は、契約の型で作ったモック）
- 実際のブラウザでないと確かめられないもの（`#` の後ろと読み直し、リクエストの行き先、画像が幅に収まること、キーボードでの操作）は、`e2e/` の Playwright（ビルドした画面のファイルを出し、`/api/` はモック）

## エラーの一覧

各ファイルの原因ごとの表を正にする：[app-shell.md の「API の応答の見分け」](app-shell.md#api-の応答の見分け原因ごとの表)、[procedure-list.md の「読めなかったときの出し方」](procedure-list.md#読めなかったときの出し方原因ごとの表)、[procedure-detail.md の「読めなかったときの出し方」](procedure-detail.md#読めなかったときの出し方原因ごとの表)、[procedure-run.md の「断られる原因」](procedure-run.md#断られる原因原因ごとの表)、[procedure-edit.md の「保存できなかったときの出し方」](procedure-edit.md#保存できなかったときの出し方原因ごとの表)、[procedure-rename-delete.md の「断られた・返らなかったときの出し方」](procedure-rename-delete.md#断られた返らなかったときの出し方原因ごとの表)
