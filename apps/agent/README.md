# qata-agent

qata のアプリの一つ。Windows 上で操作を実行し、結果とスクリーンショットを返す。

qata の全体と、このリポジトリへの依頼は [qata](https://github.com/masakazu2025/qata) にある。

## アーキテクチャ

| 部品 | 使うもの |
| --- | --- |
| 言語 | Python 3.12 |
| UI の操作 | pywinauto |
| 指示を受ける口 | FastAPI＋uvicorn |
| 受け渡しの型と検証 | pydantic＋jsonschema（契約は qata の JSON Schema を正とする） |
| スクリーンショット | Pillow（`ImageGrab.grab(all_screens=True)` で全モニターを撮る） |

画像で探す・文字を読む部品は、いまは入れない。

## 開発

Windows で動かす。[uv](https://docs.astral.sh/uv/) を使う。

```
uv sync
uv run pytest
uv run ruff check
uv run ruff format --check
uv run pyright
```

CI（GitHub Actions）は windows-latest で、同じものを回す。

VS Code で開くと、入れるとよい拡張機能（Python・Pylance・Ruff）が表示される。保存すると ruff で整形され、テストはテストの画面から回せる。実行とデバッグの画面に「qata-agent を起動」（http://127.0.0.1:8000/docs）と「テストをデバッグ」がある。
