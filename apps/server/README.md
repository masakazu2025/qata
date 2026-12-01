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

機能ごとの振る舞い（シーケンス図・条件の組み合わせの表・原因ごとの表・値の範囲の表）は [docs/design/](docs/design/) に、設計の判断の理由は [docs/adr/](docs/adr/) にある。

## 使い方

qata-agent を同じ端末で起動しておき（`apps/agent/README.md`）、qata-server を起動する。

```
uv sync
uv run qata-server                                     # http://127.0.0.1:8100/mcp で待ち受ける
uv run qata-server --port 8123                         # ポートを変える
uv run qata-server --agent-url http://127.0.0.1:8001   # qata-agent の場所を変える
```

* 待ち受けるのは `127.0.0.1` だけで、同じ端末からだけ呼べる（[ADR 0004](docs/adr/0004-loopback-only.md)）。止めるときは Ctrl+C

* qata-agent の場所は、`--agent-url` か環境変数 `QATA_AGENT_URL` で変えられる。両方あれば `--agent-url` が勝ち、環境変数が空なら設定していないものとして扱う。既定は `http://127.0.0.1:8000`。場所の後ろに `/screenshot`・`/key-press`・`/tap` を付けて呼ぶ

* 場所が URL として使えない（ポートが数字でない・範囲の外、`?`・`#`・空白がある、`@` がある（`ユーザー名:パスワード@` も、道の `@` も）など）ときは、起動のときに止まる。エラーの文には、何が誤りかと、どの設定（`--agent-url` か `QATA_AGENT_URL`）から来たかだけを書き、入れた URL は出さない（秘密が入っていても漏らさないため）

* `--port` は半角の数字だけを受け付ける

* 受け付けるキーの名前の一覧は、起動のときに契約の `contracts/schemas/key-name.schema.json` から読む。リポジトリを checkout した中（`apps/server/`）から起動する。読めなければ起動しない（[ADR 0012](docs/adr/0012-key-names-from-contract.md)）。一覧を直したら起動し直す

### Claude Code に登録する

```
claude mcp add --transport http qata-server http://127.0.0.1:8100/mcp
```

ポートを変えたときは、URL のポートも合わせる。登録したら、Claude Code で「画面を見て」などと頼むとツール `take_screenshot` が、「Enter キーを押して」などと頼むとツール `press_key` が、「画面の (120, 45) をタップして」などと頼むとツール `tap_screen` が呼ばれる。

### 道具

| 道具 | 引数 | 返すもの |
| --- | --- | --- |
| `take_screenshot` | なし | qata-agent に撮らせた、全モニターを一枚にしたスクリーンショット（MCP の画像、`image/png`） |
| `press_key` | `key`（必須）：キーの名前。W3C の `KeyboardEvent.code` の値（`KeyA`・`Digit1`・`Enter`・`F5` など）。受け付ける一覧は `contracts/schemas/key-name.schema.json` | qata-agent に、キーを一つ押して離させる。キーは、そのときキーボードのフォーカスがあるところに届く。押せたら文字「キー 〈名前〉 を押した」。`agent_timeout` のときは、キーが押されたか分からない |
| `tap_screen` | `x`・`y`（どちらも必須）：画面の位置。`take_screenshot` の画像の画素の位置で、左上が `(0, 0)`、`x` は右・`y` は下に増える 0 以上の整数（画像を縮めずに、実際の画素で数える）。形は `contracts/schemas/screen-position.schema.json` | qata-agent に、その位置を一つタップさせる（触れて、すぐ離す）。タップは、その位置に表示されているものに届く。タップできたら文字「位置 (〈x〉, 〈y〉) をタップした」。画面の外なら `position_out_of_screen`（qata-server は画面の大きさを知らず、qata-agent が決める）。`agent_timeout` のときは、タップされたか分からない。呼び直すと、二回タップすることがある |

### エラー

撮れなかった・押せなかった・タップできなかったときは、ツールの結果を `isError` にし、文字の一行目に `code`、二行目から説明を書く。

```
agent_unreachable
qata-agent（http://127.0.0.1:8000）につながらない
```

どんなときにどれを返すかの一覧は、設計の原因ごとの表を正にする。

* ツールの結果で返すエラー：[take-screenshot.md の「失敗の原因」](docs/design/take-screenshot.md#失敗の原因)、[press-key.md の「失敗の原因」](docs/design/press-key.md#失敗の原因)、[tap-screen.md の「失敗の原因」](docs/design/tap-screen.md#失敗の原因)、[agent-client.md の「応答の見分け」](docs/design/agent-client.md#応答の見分け)・[「キーを押す応答の見分け」](docs/design/agent-client.md#キーを押す応答の見分け)・[「タップする応答の見分け」](docs/design/agent-client.md#タップする応答の見分け)と[「つなぐ・読むときの失敗」](docs/design/agent-client.md#つなぐ読むときの失敗)
* HTTP の口で返すエラー（ほかの端末から呼んだとき、`/mcp` のほかの道を呼んだときなど）：[mcp-endpoint.md の「HTTP の口の失敗」](docs/design/mcp-endpoint.md#http-の口の失敗)
* 起動のときに止まる原因：[startup.md の「起動の失敗」](docs/design/startup.md#起動の失敗)と、[press-key.md の KEY-CAUSE-05](docs/design/press-key.md#失敗の原因)

`code` を決めた理由は [ADR 0002](docs/adr/0002-error-codes.md)。

### ログ

標準エラーに、一件を一行で出す。形は `<時刻> <レベル> qata-server <ロガー> <文> key=value…`（文脈は `operation`・`code` など）。既定は `info` 以上で、ツールが呼ばれたことと、返した結果の `code` が出る。どの出来事をどのレベルで出すかは [docs/design/logging.md](docs/design/logging.md) を正にする。

## 契約

受け渡しの形は、リポジトリのルートの [contracts/](../../contracts/) を正とする。写さずに直接読む。

* [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md)：MCP の口と道具
* [contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml)：qata-agent を呼ぶ口

契約を読むのは、テスト（`tests/conftest.py` の `CONTRACTS`）と、起動のときのキーの名前の一覧（`src/qata_server/operations/key_names.py`。[ADR 0012](docs/adr/0012-key-names-from-contract.md)）だけ。アプリもテストも、リポジトリ全体を checkout したうえで動かす。

## 開発

[uv](https://docs.astral.sh/uv/) を使う。

```
uv sync
uv run pytest
uv run ruff check
uv run ruff format --check
uv run pyright
uv run lint-imports
```

* ruff の規則の組と pyright の `strict` は、`.claude/skills/worker-flow/coding-rules.md` の「lint と型」に合わせている。場所ごとに外すものは `pyproject.toml` の `per-file-ignores` に理由と一緒に書く
* `lint-imports`（import-linter）は、import の向き（中身は口を import しない、口どうしは import しない、など）を確かめる。決まりは `pyproject.toml` の `[tool.importlinter]` にあり、モジュールを足したり移したりしたら同じ PR で直す
* 大きさ（ファイル・関数の行数）は、リポジトリの根で `python -I .github/scripts/check_code_size.py server --strict` を実行して確かめる

CI（GitHub Actions）は ubuntu-latest で、同じものを回す。

対話できるデスクトップの画面が要るテストはない（qata-agent はモックで置き換えるため）。人がいない間（`QATA_UNATTENDED=1`）も、そのまま `uv run pytest` を実行する。

テストでは qata-agent を本物で立てず、httpx の `MockTransport` でモックに置き換える（`tests/conftest.py` の `fake_agent`）。MCP のインターフェースは、本物の uvicorn で立て、MCP の SDK のクライアントから Streamable HTTP でつないで確かめる（`tests/test_app.py`・`tests/test_loopback.py`）。

テストは設計の図や表（`docs/design/`）から作り、確かめている番号（`SHOT-CAUSE-03` など）を、説明の一行目かパラメータの `id` に書く。どの番号もどれかのテストに書かれていることを `tests/test_design.py` が確かめる。不具合と考えるマスは `xfail(strict=True, raises=AssertionError)` にしている（[ADR 0006](docs/adr/0006-design-ids-in-tests.md)）。

VS Code で開くと、入れるとよい拡張機能（Python・Pylance・Ruff）が表示される。保存すると ruff で整形され、テストはテストの画面から回せる。実行とデバッグの画面に「テストをデバッグ」がある。

## ライセンス

[Apache-2.0](../../LICENSE)
