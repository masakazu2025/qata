# qata-server

qata のアプリの一つ。テストケースの検証・登録、実行の指揮、結果の保存。

qata の全体はルートの [README.md](../../README.md) に、決まりは [CLAUDE.md](CLAUDE.md) にある。

## アーキテクチャ

| 部品 | 使うもの |
| --- | --- |
| 言語 | Python 3.12 |
| web・agent とやり取りする口 | FastAPI＋uvicorn |
| 受け渡しの型と検証 | pydantic＋jsonschema（契約は qata の JSON Schema を正とする） |
| データの保存 | SQLite＋SQLAlchemy＋Alembic。画像は DB に入れず、ファイルで置く |
| MCP | 公式の MCP SDK（`mcp` 2.x）の低い層の `Server`。Streamable HTTP で、FastAPI と同じプロセスの `/mcp` に置き、Claude Code からつなぐ（[ADR 0001](docs/adr/0001-mcp-lowlevel-server.md)） |
| qata-agent を呼ぶ | httpx |

Claude を server から直接呼ぶ道具は、まだ決めていない。

設計の判断の理由は [docs/adr/](docs/adr/) にある。

## 使い方

qata-agent を同じ端末で起動しておき（`apps/agent/README.md`）、qata-server を起動する。

```
uv sync
uv run qata-server                                     # http://127.0.0.1:8100/mcp で待ち受ける
uv run qata-server --port 8123                         # ポートを変える
uv run qata-server --agent-url http://127.0.0.1:8001   # qata-agent の場所を変える
```

* 待ち受けるのは `127.0.0.1` だけで、同じ端末からだけ呼べる（[ADR 0004](docs/adr/0004-loopback-only.md)）。止めるときは Ctrl+C

* qata-agent の場所は、`--agent-url` か環境変数 `QATA_AGENT_URL` で変えられる。両方あれば `--agent-url` が勝ち、環境変数が空なら設定していないものとして扱う。既定は `http://127.0.0.1:8000`。場所の後ろに `/screenshot` を付けて呼ぶ

* 場所が URL として使えない（ポートが数字でない・範囲の外、`?`・`#`・空白がある、`ユーザー名:パスワード@` が付いているなど）ときは、起動のときに止まる

### Claude Code に登録する

```
claude mcp add --transport http qata-server http://127.0.0.1:8100/mcp
```

ポートを変えたときは、URL のポートも合わせる。登録したら、Claude Code で「画面を見て」などと頼むと、道具 `take_screenshot` が呼ばれる。

### 道具

| 道具 | 引数 | 返すもの |
| --- | --- | --- |
| `take_screenshot` | なし | qata-agent に撮らせた、全モニターを一枚にしたスクリーンショット（MCP の画像、`image/png`） |

### エラー

撮れなかったときは、道具の結果を `isError` にし、文字の一行目に `code`、二行目から説明を書く。

```
agent_unreachable
qata-agent（http://127.0.0.1:8000）につながらない
```

| `code` | どんなとき |
| --- | --- |
| `agent_unreachable` | qata-agent につながらない（起動していない、場所が違う、途中で切れた） |
| `agent_timeout` | qata-agent が 15 秒のうちに応答しない（[ADR 0003](docs/adr/0003-agent-timeout.md)） |
| `screenshot_failed` | qata-agent が `screenshot_failed` を返した（ロック中・ログオフ中など）。qata-agent の `detail` を説明に入れる |
| `agent_error` | qata-agent の応答が使えない。ほかのエラーを返した、応答が PNG でない、大きすぎる（64 MB まで。[ADR 0005](docs/adr/0005-agent-response-limit.md)）、HTTP として読めない。説明に、分かれば HTTP のステータスと、何が起きたか（qata-agent の `code`、content-type、httpx の例外の種類）を入れる |
| `invalid_arguments` | 引数を渡した（`take_screenshot` は引数を取らない） |
| `internal_error` | 予期しないエラー。説明は付けない |

ない道具の名前で呼んだときは、MCP のプロトコルのエラー（`-32602`）になる。決めた理由は [ADR 0002](docs/adr/0002-error-codes.md)。

ほかの端末から HTTP で届いたものは、`403`（`application/problem+json`、`code` は `client_not_allowed`）で断る。websocket は受け入れる前に閉じる。

## 契約

受け渡しの形は、リポジトリのルートの [contracts/](../../contracts/) を正とする。写さずに直接読む。

* [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md)：MCP の口と道具
* [contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml)：qata-agent を呼ぶ口

契約を読むのはテストだけで（`tests/conftest.py` の `CONTRACTS`）、アプリは動くときに契約のファイルを読まない。テストはリポジトリ全体を checkout したうえで回す。

## 開発

[uv](https://docs.astral.sh/uv/) を使う。

```
uv sync
uv run pytest
uv run ruff check
uv run ruff format --check
uv run pyright
```

CI（GitHub Actions）は ubuntu-latest で、同じものを回す。

テストでは qata-agent を本物で立てず、httpx の `MockTransport` で偽物に置き換える（`tests/conftest.py` の `fake_agent`）。MCP の口は、本物の uvicorn で立て、MCP の SDK のクライアントから Streamable HTTP でつないで確かめる（`tests/test_app.py`）。

VS Code で開くと、入れるとよい拡張機能（Python・Pylance・Ruff）が表示される。保存すると ruff で整形され、テストはテストの画面から回せる。実行とデバッグの画面に「テストをデバッグ」がある。

## ライセンス

[Apache-2.0](../../LICENSE)
