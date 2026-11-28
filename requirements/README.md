# 要件定義

やりたいこと一つにつき、フォルダを一つ作る。

```
requirements/
└── 0001-<やりたいことの短い名前>/
    ├── README.md        やりたいこと、アプリへの振り分け、受け入れ条件
    ├── qata-agent.md    qata-agent への機能要件
    ├── qata-server.md   qata-server への機能要件
    └── qata-web.md      qata-web への機能要件
```

* アプリへの機能要件は、受け持つアプリの分だけ置く
* 粒度は、各リポジトリが SpecKit などでそのまま実装に入れる程度にする
* アプリをまたぐ受け渡しは、[contracts/](../contracts/) の契約を指す
