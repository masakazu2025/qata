# qata-agent

qata のアプリの一つ。Windows 上で操作を実行し、結果とスクリーンショットを返す。

qata の全体はルートの [README.md](../../README.md) に、決まりは [CLAUDE.md](CLAUDE.md) にある。

## アーキテクチャ

| 部品 | 使うもの |
| --- | --- |
| 言語 | Python 3.12 |
| 画面の操作 | Windows API（ctypes） |
| HTTP の受け付け | FastAPI＋uvicorn |
| 受け渡しの型と検証 | pydantic＋jsonschema（契約は qata の JSON Schema を正とする） |
| スクリーンショット | Pillow（`ImageGrab.grab(all_screens=True)` で全モニターを撮る） |

画像で探す・文字を読む部品は、いまは入れない。

設計の判断の理由は [docs/adr/](docs/adr/) にある。

## 使い方とエラー

使い方、例外処理、制約事項とリスクは、仕様書にある。

| 知りたいこと | 仕様書 |
| --- | --- |
| 何ができるか、全体の制約 | [qata-agent](../../docs/spec/agent/README.md) |
| 起動と停止、起動の引数、ログ | [起動と停止](../../docs/spec/agent/operation.md) |
| 呼び出しの形、共通のエラー | [API](../../docs/spec/agent/api.md) |
| スクリーンショット | [スクリーンショット](../../docs/spec/agent/functions/screenshot.md) |
| キー入力 | [キー入力](../../docs/spec/agent/functions/press-key.md) |
| タップ | [タップ](../../docs/spec/agent/functions/tap.md) |

起動は、このフォルダで次を実行する。

```
uv sync
uv run qata-agent
```

## ローカルで確かめる手順

自動のテストでは確かめられないことを、実機で確かめる手順。

### ロックした状態で確かめる

1. `uv run qata-agent` で起動する
2. 別の PowerShell で、次を打ってから 15 秒以内に Win+L でロックする

   ```
   Start-Sleep 15; curl.exe -s -i http://127.0.0.1:8000/screenshot -o $env:TEMP\locked.txt
   ```

3. 20 秒ほど待ってからサインインし直し、`Get-Content $env:TEMP\locked.txt` で中を見る。`503` と、`code` が `screenshot_failed`、`detail` に「ロックされている」が入っていればよい

Win+L の代わりに、スタートのメニューの「ユーザーの切り替え」でも試せる。そのときの `detail` は「このセッションが画面に出ていない」になる。

キーを押すエンドポイントも、同じ手順で確かめる。[機能の呼び出し](../../docs/spec/agent/call.md)のとおりに `key.json` を書いておき（`"KeyA"` にする）、2 で打つものを次にし、`503` と、`code` が `input_failed`、`detail` に「ロックされている」が入っていればよい。サインインし直すとき、パスワードの欄に `a` が入っていないことも見る。

```
Start-Sleep 15; curl.exe -s -i -X POST http://127.0.0.1:8000/key-press -H "Content-Type: application/json" --data-binary "@$env:TEMP\key.json" -o $env:TEMP\locked.txt
```

タップするエンドポイントも同じ。本文 `{"x": 120, "y": 45}` の `tap.json` を書いておき、上の `/key-press` を `/tap` に、`key.json` を `tap.json` に替えて打つ。`503` と、`code` が `input_failed`、`detail` に「タップできなかった: 画面がロックされている」が入っていればよい。

### モニター2枚以上・拡大率を変えて確かめる

CI（windows-latest）はモニター1枚・拡大率 100% なので、モニターが2枚以上のときと、拡大率がモニターごとに違うときは、手元で確かめる。

1. モニターを2枚以上つなぎ、設定の「ディスプレイ」で、どれかのモニターの拡大率を変える（例：一枚を 100%、もう一枚を 150%）
2. `uv run pytest -k test_real_capture_covers_all_monitors` を回す。撮った PNG の大きさが、全モニターを合わせた範囲（仮想画面）の実際の画素の大きさと同じか確かめる。通ればよい。`uv run pytest -k test_read_screen_has_same_size_as_screenshot` も回す（タップで受け付ける範囲が、撮った画像の大きさと同じか）
3. 目でも見るときは、`uv run qata-agent` で起動し、別の PowerShell で `curl.exe -s http://127.0.0.1:8000/screenshot -o $env:TEMP\shot.png` を打ち、`$env:TEMP\shot.png` を開く。全部のモニターが、縮まずに一枚に写っていればよい

## 設計

設計の図や表は [docs/design/](docs/design/)、OS の API の呼び出しは [OS との境目の対応表](docs/os-boundary.md) にある。テストは図や表の番号を指す。

## 契約

受け渡しの形は、リポジトリのルートの [contracts/](../../contracts/) を正とする。写さずに直接読む（[contracts/README.md](../../contracts/README.md) の「受け取り方」）。理由は [0004 契約をルートの contracts/ から直接読む](docs/adr/0004-read-root-contracts.md)。

アプリのエンドポイントが契約とそろっているかは、テスト（[tests/test_contract.py](tests/test_contract.py)）で確かめる。テストはルートの `contracts/` を読むので、リポジトリ全体を checkout したうえで回す。

## 開発

Windows で動かす。[uv](https://docs.astral.sh/uv/) を使う。

```
uv sync
uv run pytest
uv run ruff check
uv run ruff format --check
uv run pyright
uv run lint-imports
```

`lint-imports` は import の向き（中身がインターフェースを import しない）を確かめる。決まりは `pyproject.toml` の `[tool.importlinter]` にある。Windows の API（ctypes・pywinauto）を import してよいファイルは、ruff の `TID251` で限っている。

大きさの上限は、リポジトリの根で `python -I .github/scripts/check_code_size.py agent --strict` を回して確かめる。

対話できるデスクトップの画面が要るテスト（画面を撮る・ロックしていないデスクトップを調べる・キーを送る・タッチの入力を初期化する）には `real_screen` のマーカーを付けている。画面がロックされているときや、デスクトップのないところで回すときは、マーカーで外す。

```
uv run pytest -m "not real_screen"
```

CI（GitHub Actions）は windows-latest で、同じものを回す。

VS Code で開くと、入れるとよい拡張機能（Python・Pylance・Ruff）が表示される。保存すると ruff で整形され、テストはテストの画面から回せる。実行とデバッグの画面に「テストをデバッグ」がある。

## ライセンス

[Apache-2.0](../../LICENSE)
