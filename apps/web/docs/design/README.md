# 設計の図や表

書く条件に当たる機能だけ、機能ごとに一つのファイルにする。書き方はスキル design-models（`.claude/skills/design-models/`）にある。番号はテストから指す。

外から見た振る舞い（例外処理・制約事項・入力の範囲）は、仕様書（[docs/spec/web/](../../../../docs/spec/web/README.md)）にある。qata-web は OS の API や外部のコマンドを呼ばないので、OS との境目の対応表はない。

| ファイル                                                 | 機能                                           | 番号の頭 | 図や表                                                               |
| -------------------------------------------------------- | ---------------------------------------------- | -------- | -------------------------------------------------------------------- |
| [app-shell.md](app-shell.md)                             | 画面の土台（呼び出し・応答の判別・開発の中継） | `APP`    | シーケンス図、応答の判別と中継の `Origin` のデシジョンテーブル       |
| [procedure-list.md](procedure-list.md)                   | 手順の一覧                                     | `LIST`   | 状態遷移表                                                           |
| [procedure-detail.md](procedure-detail.md)               | 手順の中身                                     | `DETAIL` | 状態遷移表、操作の引数の出し方のデシジョンテーブル                   |
| [procedure-run.md](procedure-run.md)                     | 手順の再生                                     | `RUN`    | シーケンス図、状態遷移表                                             |
| [procedure-edit.md](procedure-edit.md)                   | 手順を作る・直す                               | `EDIT`   | シーケンス図、読み込みと保存の状態遷移表、移り先のデシジョンテーブル |
| [procedure-rename-delete.md](procedure-rename-delete.md) | 手順の名前を直す・消す                         | `MANAGE` | シーケンス図、状態遷移表、移り先のデシジョンテーブル                 |

## テストの分け方

- 状態・出し方・入力の確かめ・応答の判別は、`tests/` の Vitest＋Testing Library（qata-server の応答は、契約の型で作ったモック）
- 実際のブラウザでないと確かめられないもの（`#` の後ろと読み直し、リクエストの行き先、画像が幅に収まること、キーボードでの操作）は、`e2e/` の Playwright（ビルドした画面のファイルを出し、`/api/` はモック）
