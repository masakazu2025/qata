# 導入手順書

動作環境と導入のしかた。

## qata-agent

### 動作環境

* Windows

* [uv](https://docs.astral.sh/uv/)（Python 3.12 は uv が入れる）

* 画面を撮りたい・キーを押したい・タップしたいユーザーとしてログオンしていること。サービスのような、デスクトップのないセッションでは撮れず、押せず、タップできない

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

ポートがほかのアプリに使われているなどで待ち受けられないときは、その理由を一行で出して止まる（終了コード 1）。ポートを変えて起動し直す。

## qata-server

### 動作環境

* qata-agent と同じ端末（今は qata-agent がほかの端末から呼べないため）

* [uv](https://docs.astral.sh/uv/)（Python 3.12 は uv が入れる）

* MCP のクライアント（[Claude Code](https://code.claude.com/) など）

### 導入のしかた

使うリリースのタグ（例：`server-2026-11-29`）を取ってきて、依存を入れる。

```
git clone --branch server-2026-11-29 https://github.com/masakazu2025/qata.git
cd qata/apps/server
uv sync
```

### 起動と停止

先に qata-agent を起動しておく。

```
uv run qata-server                                     # http://127.0.0.1:8100/mcp で待ち受ける
uv run qata-server --port 8123                         # ポートを変えるとき
uv run qata-server --agent-url http://127.0.0.1:8001   # qata-agent の場所を変えるとき
```

`press_key` が受け付けるキーの名前は、起動のときに契約のファイル（`contracts/schemas/key-name.schema.json`）から読む。そのため、取ってきたリポジトリの中の `apps/server/` から起動する。読めないときは、理由を標準エラーに出して止まる（終了コード 2）。

qata-agent の場所は、環境変数 `QATA_AGENT_URL` でも変えられる。両方あれば `--agent-url` が使われる。止めるときは Ctrl+C を押す。

### 手順の保存先

保存した手順は、SQLite のファイルに入る。既定の場所は、利用者のホームの下の `.qata/qata-server.db`（フォルダがなければ作る）。手順に画面の位置などが入るので、リポジトリの中には置かない。変えるときは、起動のときに指す。

```
uv run qata-server --db-file C:/qata/procedures.db   # 保存先を変えるとき
```

環境変数 `QATA_DB_FILE` でも変えられる。両方あれば `--db-file` が使われる。ファイルの形は、起動のときに最新にする。保存先を開けない・SQLite のファイルでない・今の qata-server より新しい版が作ったファイルのときは、理由と、どの設定から来たかを標準エラーに出して止まる（終了コード 2。場所は出さない）。

### Claude Code に登録する

```
claude mcp add --transport http qata-server http://127.0.0.1:8100/mcp
```

ポートを変えたときは、URL のポートも合わせる。`claude mcp list` で `qata-server` が「Connected」になっていればよい。
