# qata-server・qata-web：ステップの番号のずれを直す

要件の外の仕事。ステップの並び（[steps.md](../ideas/0001-legacy-app-testing/steps.md)）に qata-web から使う段を足した（#115）ので、設計の図や表と ADR の中の番号の一部が、別の段を指している。番号の正は、main の steps.md。

## 頼むこと

作業者は、自分の `apps/<名前>/` を直す。

1. ステップの番号を書いた所を探し、書かれた中身と steps.md の段を突き合わせて、今の番号に直す。前の番号と今の番号の対応は、steps.md の「決まったこと」の下の注にある
2. 段の総数（「38 段」）を書いた所は、数を書かない言い方にする

今分かっている所（目安。ほかにもあれば直す）：

| アプリ | ファイル | 直す所 |
| --- | --- | --- |
| qata-server | `docs/adr/0016-playback-state-and-cancel.md` | 「ステップ 36・37」 |
| qata-server | `docs/design/playback.md` | 「ステップ 36・37」 |
| qata-server | `docs/adr/0021-browser-guard-and-web-files.md` | 「ステップ 35」 |
| qata-server | `docs/adr/0009-errors-at-the-edge.md`・`docs/adr/0013-tool-registry.md` | 「38 段」 |
| qata-web | `docs/adr/0001-folders-and-state.md` | 「ステップ 27」 |

番号と段の数のほかは変えない。コードの振る舞いも、判断の中身も変えない。

## 確かめ

* スキル worker-flow の「進め方」の確認が通る。画面の見た目も振る舞いも変えないので、対話できるデスクトップの画面が要るテストは回さない
