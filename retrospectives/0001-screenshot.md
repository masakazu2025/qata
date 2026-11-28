# 0001 スクリーンショットを撮って返す：振り返り

要件定義は [requirements/0001-screenshot/](../requirements/0001-screenshot/) にある。

## 検討すること

* PR を出すタイミングについて検討

* 依頼の issue を立てたあと、qata-agent で作業を始めるための指示を、人が別に書いて渡した（下にそのまま残す）。issue と CLAUDE.md だけで始められるようにするか、この指示をテンプレートやスキルにするかを検討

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
