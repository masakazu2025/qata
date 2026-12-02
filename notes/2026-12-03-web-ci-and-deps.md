# qata-web：開発の依存を上げ、CI に画面のテストが入ったことに合わせる

要件の外の仕事。要件 0010 の[振り返り](../retrospectives/0010-web-view-run.md)の直しの一部。

## 頼むこと

1. 開発の依存 `cross-spawn` を、`npm audit` の critical が消える版に上げる（GHSA-ghv9-86vm-4v8m。間接の依存で、直すのは `package-lock.json`）。ほかの依存の版は変えない。直したあとの `npm audit` の結果を PR の説明に書く
2. `apps/web/README.md` の「Playwright（`npm run e2e`）は、まだ CI に入っていない」を、今の CI（`.github/workflows/web.yml`）に合わせて直す。CI に画面のテストを足す直しが main に入ってから始める

画面の振る舞いは変えない。

## 確かめ

* `apps/web` の `npm run check` と `npm run e2e` が通る
* `npm audit` に critical がない
