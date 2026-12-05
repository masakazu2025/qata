# qata-web

qata のアプリの一つ。テストケースの確認・管理、実行、結果の閲覧。

qata の全体はルートの [README.md](../../README.md) に、決まりは [CLAUDE.md](CLAUDE.md) にある。

作り直すので、今はコードがない（ツールの設定だけを置いている）。作り直しの前のものは、タグ `archive/before-rebuild-2026-12-05` にある。

## 開発

Node 24 以上と npm を使う。このフォルダで実行する。

```
npm ci
npm run check         # 型チェック・lint・format・テストをまとめて実行する
npm run dev
npm run build
npm run e2e           # 初めは npx playwright install chromium でブラウザを入れる
```

* コードがない間は、テスト・`dev`・`build`・`e2e` は実行する対象がないので通らない（CI も飛ばす）。型チェック・lint・format は通る
* 大きさの上限は、リポジトリの根で `python -I .github/scripts/check_code_size.py web --strict` を実行して確かめる

## ライセンス

[Apache-2.0](LICENSE)
