# 導入手順書

動作環境と導入のしかた。

## qata-agent

### 動作環境

* Windows

* [uv](https://docs.astral.sh/uv/)（Python 3.12 は uv が入れる）

* 画面を撮りたいユーザーとしてログオンしていること。サービスのような、デスクトップのないセッションでは撮れない

### 導入のしかた

使うリリースのタグ（例：`agent-2026-11-28`）を取ってきて、依存を入れる。

```
git clone --branch agent-2026-11-28 https://github.com/masakazu2025/qata.git
cd qata/apps/agent
uv sync
```

### 起動と停止

```
uv run qata-agent              # http://127.0.0.1:8000 で待ち受ける
uv run qata-agent --port 8123  # ポートを変えるとき
```

止めるときは Ctrl+C を押す。
