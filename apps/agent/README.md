# qata-agent

qata のアプリの一つ。Windows 上で操作を実行し、結果とスクリーンショットを返す。

qata の全体はルートの [README.md](../../README.md) に、決まりは [CLAUDE.md](CLAUDE.md) にある。

## アーキテクチャ

| 部品 | 使うもの |
| --- | --- |
| 言語 | Python 3.12 |
| UI の操作 | pywinauto |
| 指示を受ける口 | FastAPI＋uvicorn |
| 受け渡しの型と検証 | pydantic＋jsonschema（契約は qata の JSON Schema を正とする） |
| スクリーンショット | Pillow（`ImageGrab.grab(all_screens=True)` で全モニターを撮る） |

画像で探す・文字を読む部品は、いまは入れない。

設計の判断の理由は [docs/adr/](docs/adr/) にある。

## 使い方

Windows で、画面を撮りたいユーザーのデスクトップから起動する（サービスなど、デスクトップのないセッションでは撮れない）。

```
uv sync
uv run qata-agent              # http://127.0.0.1:8000 で待ち受ける
uv run qata-agent --port 8123  # ポートを変える
```

待ち受けるのは `127.0.0.1` だけで、同じ端末からだけ呼べる。止めるときは Ctrl+C。

同じ端末のブラウザで `http://127.0.0.1:8000/docs` を開くと、口を試せる。

| 口 | 返すもの |
| --- | --- |
| `GET /screenshot` | 全モニターを一枚に撮ったスクリーンショット（`200`、`image/png`） |

### エラー

エラーは Problem Details に `code` を足した形（`application/problem+json`）で返す。

```json
{"type": "about:blank", "title": "Screenshot failed", "status": 503, "detail": "...", "code": "screenshot_failed"}
```

| `code` | HTTP | どんなとき |
| --- | --- | --- |
| `screenshot_failed` | 503 | 画面を撮れなかった（デスクトップのないセッションで動いているなど） |
| `client_not_allowed` | 403 | 相手が同じ端末（ループバックのアドレス）でない |
| `not_found` | 404 | ないパスを呼んだ |
| `method_not_allowed` | 405 | `/screenshot` を `GET` 以外で呼んだ |
| `internal_error` | 500 | 予期しないエラー |

決めた理由は [0002 エラーの code と HTTP のステータス](docs/adr/0002-error-codes.md)。

## 契約

受け渡しの形は、qata の `contracts/` を正とする。[contracts/](contracts/) はその写しで、手で直さない。写した版（qata のコミット）は [contracts.lock](contracts.lock) にある。

写し直すときは、qata の新しいコミットの完全な SHA（40 桁）を指定して、PR で入れる。

```
uv run python scripts/contracts.py sync <qata のコミットの SHA>
uv run python scripts/contracts.py check   # 写しが contracts.lock の版と同じか確かめる（CI でも回す）
```

`sync` は `contracts/` を消して写し直し、`contracts.lock` を書き換える。仕組みの理由は [0001 契約の写しの置き方と確かめ方](docs/adr/0001-contracts-copy.md)。

アプリの口が契約とそろっているかは、テスト（[tests/test_contract.py](tests/test_contract.py)）で確かめる。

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

VS Code で開くと、入れるとよい拡張機能（Python・Pylance・Ruff）が表示される。保存すると ruff で整形され、テストはテストの画面から回せる。実行とデバッグの画面に「テストをデバッグ」がある。

## ライセンス

[Apache-2.0](../../LICENSE)
