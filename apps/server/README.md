# qata-server

qata のアプリの一つ。テストケースの検証・登録、実行の指揮、結果の保存。

qata の全体はルートの [README.md](../../README.md) に、決まりは [CLAUDE.md](CLAUDE.md) にある。

作り直している途中。作り直しの前のものは、タグ `archive/before-rebuild-2026-12-05` にある。

* 使い方・MCP のインターフェース・エラーは[仕様書](../../docs/spec/server/README.md)にある
* 起動：`uv run qata-server [--port 8100] [--agent-url http://127.0.0.1:8101]`
* 設計の図や表は [docs/design/](docs/design/README.md)、設計判断記録は [docs/adr/](docs/adr/README.md)

## 開発

[uv](https://docs.astral.sh/uv/) を使う。このフォルダで実行する。

```
uv sync
uv run pytest
uv run ruff check
uv run ruff format --check
uv run pyright
uv run lint-imports
```

* Windows で `lint-imports` を実行するときは、`PYTHONUTF8=1` を付ける
* 大きさの上限は、リポジトリの根で `python -I .github/scripts/check_code_size.py server --strict` を実行して確かめる

## ライセンス

[Apache-2.0](LICENSE)
