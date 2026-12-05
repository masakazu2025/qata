# qata-agent

アプリの一つ。作業者は [qata-agent](../../.claude/agents/qata-agent.md)、レビュアーは [qata-agent-reviewer](../../.claude/agents/qata-agent-reviewer.md) の Agent。全体の決まり（リードと担当の分け方・仕事の振り方・PR・公開してよい内容）は、ルートの [CLAUDE.md](../../CLAUDE.md) にある。

* 役割：Windows 上で操作を実行し、結果とスクリーンショットを返す

* 作り・開発のしかた・テストの回し方は [README.md](README.md) にある

* 作業はこのフォルダと、仕様書の `docs/spec/agent/` の中でする。ほかのアプリと `contracts/`・`requirements/`、`docs/spec/agent/` のほかの `docs/` は読むだけにする
