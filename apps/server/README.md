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
| MCP | 公式の MCP SDK（`mcp` 2.x。FastMCP は `MCPServer` に名前が変わっている）。streamable HTTP で、FastAPI と同じプロセスの `/mcp` に置き、Claude Code からつなぐ |

Claude を server から直接呼ぶ道具は、まだ決めていない。

## 開発

[uv](https://docs.astral.sh/uv/) を使う。

```
uv sync
uv run pytest
uv run ruff check
uv run ruff format --check
uv run pyright
```

CI（GitHub Actions）は ubuntu-latest で、同じものを回す。テストがまだ1本もないあいだは、pytest の「テストなし」（終了コード 5）を通す。

VS Code で開くと、入れるとよい拡張機能（Python・Pylance・Ruff）が表示される。保存すると ruff で整形され、テストはテストの画面から回せる。実行とデバッグの画面に「テストをデバッグ」がある。

## ライセンス

[Apache-2.0](../../LICENSE)
