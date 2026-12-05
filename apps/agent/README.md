# qata-agent

qata のアプリの一つ。Windows 上で操作を実行し、結果とスクリーンショットを返す。

qata の全体はルートの [README.md](../../README.md) に、決まりは [CLAUDE.md](CLAUDE.md) にある。

作り直すので、今はコードがない（ツールの設定だけを置いている）。作り直しの前のものは、タグ `archive/before-rebuild-2026-12-05` にある。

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

* コードがない間は、`pytest`・`pyright`・`lint-imports` は実行する対象がないので通らない（CI も飛ばす）
* コードを置くときは、`pyproject.toml` の `[tool.uv] package = false` を消し、`[project.scripts]` と `[tool.importlinter]` を足す
* Windows で `lint-imports` を実行するときは、`PYTHONUTF8=1` を付ける
* 対話できるデスクトップの画面が要るテストには `real_screen` のマーカーを付ける。外すときは `uv run pytest -m "not real_screen"`
* 大きさの上限は、リポジトリの根で `python -I .github/scripts/check_code_size.py agent --strict` を実行して確かめる

## ライセンス

[Apache-2.0](LICENSE)
