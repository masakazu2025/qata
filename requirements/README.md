# 要件定義

やりたいこと一つにつき、フォルダを一つ作る。

```
requirements/
├── candidates.md        要件の候補。次の要件を決めるときに、ここから拾う
└── 0001-<やりたいことの短い名前>/
    ├── README.md        やりたいこと、アプリへの振り分け、受け入れ条件
    ├── qata-agent.md    qata-agent への機能要件
    ├── qata-server.md   qata-server への機能要件
    ├── qata-web.md      qata-web への機能要件
    └── delivery.md      依頼から受け入れまでの記録（モノレポにする前の 0001 だけ。今は PR に残る）
```

* アプリへの機能要件は、受け持つアプリの分だけ置く
* 粒度は、担当が SpecKit などでそのまま実装に入れる程度にする
* アプリをまたぐ受け渡しは、[contracts/](../contracts/) の契約を指す
* 一つだけでは回すほどでない小さなこと（PR の質問から出たことなど）は、[candidates.md](candidates.md) に書きため、次の要件にまとめて入れる
