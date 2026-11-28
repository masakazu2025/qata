# 0001 スクリーンショットを撮って返す：振り返り

要件定義は [requirements/0001-screenshot/](../requirements/0001-screenshot/) にある。

## 検討すること

* PR を出すタイミングについて検討

* 依頼の issue を立てたあと、qata-agent で作業を始めるための指示を、人が別に書いて渡した（下にそのまま残す）。issue と CLAUDE.md だけで始められるようにするか、この指示をテンプレートやスキルにするかを検討

* 依頼の issue が立ったら、各リポジトリの agent が自動で動き出すようにするかを検討（下の「自動で動かす方法の検討」）

## 記録

### qata-agent に渡した指示

依頼の issue：[qata-agent#2](https://github.com/masakazu2025/qata-agent/issues/2)

```
qata からの依頼 issue #2「0001 スクリーンショットを撮って返す」に取り組んでください。

https://github.com/masakazu2025/qata-agent/issues/2

- まず CLAUDE.md と README.md を読み、issue からリンクしている qata の要件定義と契約を読んでください
- 実装の方針は仮に決めて進めてください。構造を大きく変える判断が要るときだけ、実装の前に issue で質問してください
- ブランチを切って作業し、main には PR で入れてください。CI が通ってからマージしてください
- 終わったら main に日付のタグを付け、issue の「納品」にある項目をそろえて、issue にコメントで返してください
- push する前と、issue・PR に書く前に、公開してよい内容か確かめてください
```

CLAUDE.md と issue に書いてあることと重なるところがある。最初の一回なので、何を読めばよいかと、どこまでやれば終わりかをはっきりさせるために入れた。

### 自動で動かす方法の検討

依頼の issue が立ったら agent が自動で動き出すようにできるかを調べた。まだ入れていない。

| 方法 | 動き方 | 気になる点 |
| --- | --- | --- |
| Claude Code GitHub Actions | issue やラベルをきっかけに、GitHub Actions の上で Claude Code が動き、PR まで作る | 公開リポジトリなので、動き出すきっかけを書き込み権限のある人だけに絞る |
| クラウドのスケジュールしたタスク | 決めた間隔で、クラウドの Claude Code が新しい依頼を探して取りかかる | すぐには動かない |
| この端末で定期的に動かす | タスクスケジューラーなどで、手元の Claude Code を起動する | 本物の画面を使うので、人が画面を使わない時間に回す |

おすすめは Claude Code GitHub Actions。依頼から PR までが GitHub の上に残り、issue で依頼して PR で納品する流れとそのまま合う。

* 入れ方：各リポジトリで `/install-github-app` を実行する（人が各リポジトリに入る立ち上げの作業）
* きっかけ：決めたラベル（例：`qata-request`）が付いたときにする。ラベルは書き込み権限のある人しか付けられないので、他人の issue で動かない
* 画面を撮る確認：GitHub の Windows のランナーでテストと CI は回せるが、本物の画面での確認は、受け入れのときに手元で行う
* 料金：公開リポジトリの GitHub Actions は無料。Claude は、サブスクリプション（Pro・Max）のトークン（`claude setup-token`）を使えば別には払わない。手元の Claude Code と利用枠を分け合う。API キーを使うと従量課金になる。料金の決まりは、入れる前に今のものを確かめる
