# qata-agent

qata のアプリの一つ。Windows 上で操作を実行し、結果とスクリーンショットを返す。

qata の全体はルートの [README.md](../../README.md) に、決まりは [CLAUDE.md](CLAUDE.md) にある。

作り直している途中。作り直しの前のものは、タグ `archive/before-rebuild-2026-12-05` にある。

* 使い方・API・エラーは[仕様書](../../docs/spec/agent/README.md)にある
* 起動：`uv run qata-agent [--port 8101]`
* 実機で確かめる手順は [docs/manual-checks.md](docs/manual-checks.md)
* 設計の図や表は [docs/design/](docs/design/README.md)、OS との境目の対応表は [docs/os-boundary.md](docs/os-boundary.md)、設計判断記録は [docs/adr/](docs/adr/README.md)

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
* 対話できるデスクトップの画面が要るテストには `real_screen` のマーカーを付ける。外すときは `uv run pytest -m "not real_screen"`
* 大きさの上限は、リポジトリの根で `python -I .github/scripts/check_code_size.py agent --strict` を実行して確かめる

## ライセンス

[Apache-2.0](LICENSE)
