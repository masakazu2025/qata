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

待ち受けるのは `127.0.0.1` だけで、同じ端末からだけ呼べる。止めるときは Ctrl+C。ポートがほかのプロセスに使われているときは、そう伝える一行を出して止まる（終了コード 1）。

同じ端末のブラウザで `http://127.0.0.1:8000/docs` を開くと、口を試せる。

| 口 | 返すもの |
| --- | --- |
| `GET /screenshot` | 全モニターを一枚に撮ったスクリーンショット（`200`、`image/png`）。撮る処理が 10 秒のうちに終わらないときは `503` の `screenshot_failed` |
| `POST /key-press` | 本文 `{"key": "<キーの名前>"}` で指したキーを一つ押して、すぐ離す（`200`、`{"key": "<名前>"}`）。キーは、そのときキーボードのフォーカスがあるところに届く。画面がロックされているときなどは、押さずに `503` の `input_failed`。押す処理が 5 秒のうちに終わらないときも `input_failed` |
| `POST /tap` | 本文 `{"x": <整数>, "y": <整数>}` で指した画面の位置を一つタップする（触れて、すぐ離す。Windows のタッチの入力）（`200`、`{"x": <x>, "y": <y>}`）。位置は `GET /screenshot` の画像の画素の位置で、左上が `(0, 0)`。画面の外（画像の幅と高さの外、モニターの間の隙間）は、タップせずに `400` の `position_out_of_screen`。画面がロックされているときなどは `503` の `input_failed`。タップする処理が 5 秒のうちに終わらないときも `input_failed` |

キーの名前は `KeyboardEvent.code` の値（`KeyA`・`Digit1`・`Enter`・`F5`・`ArrowLeft` など）。受け付ける名前の一覧は、契約の [contracts/schemas/key-name.schema.json](../../contracts/schemas/key-name.schema.json) にある。PowerShell からは、本文をファイルに書いてから送る（PowerShell の版によって、引数の中の `"` の渡り方が違うため）。

```
'{"key": "KeyA"}' | Set-Content $env:TEMP\key.json
curl.exe -s -i -X POST http://127.0.0.1:8000/key-press -H "Content-Type: application/json" --data-binary "@$env:TEMP\key.json"
```

キーは、キーボードの上の位置で送る（[docs/design/key-press.md の KEY-SEND](docs/design/key-press.md)）。入る文字は、キーボードの配列・IME・NumLock の状態で決まり、本物のキーボードでその位置のキーを押したときと同じになる。

タップは、その位置に表示されているものに届く（ウィンドウを選んだり前面に出したりしない）。タッチの跡は画面に出さない。送り方と座標の直し方は [docs/design/tap.md](docs/design/tap.md) にある。本文は、キーと同じくファイルに書いてから送る（`'{"x": 120, "y": 45}' | Set-Content $env:TEMP\tap.json` のあと、`/key-press` を `/tap` に、`key.json` を `tap.json` に替える）。

### 制限

* リモートデスクトップでつないだ側が、その窓を最小化している間は、正しく撮れない（黒い画像が `200` で返るか、`screenshot_failed` になる）。状態では見分けられないため、制限としている（[docs/design/screen-state.md](docs/design/screen-state.md)）
* 前面のウィンドウが管理者の権限で動いていると、Windows はそのウィンドウにキーやタッチの入力を届けないが、`POST /key-press`・`POST /tap` は `200` を返す。見分けられないため、制限としている（[docs/design/key-press.md](docs/design/key-press.md)・[docs/design/tap.md](docs/design/tap.md)）

### 撮る処理が返らないとき

撮る処理は 10 秒まで待ち、終わらなければ `503` の `screenshot_failed` を返す。撮る処理は途中で止められないので、終わらなかった撮る処理が残っている間は、撮らずにすぐ `screenshot_failed` を返す。残っていた撮る処理が終われば、次の呼び出しで撮れる。終わらないままなら、qata-agent を起動し直す（[docs/design/screenshot.md の SHOT-WAIT](docs/design/screenshot.md)）。

### ログ

ログは標準エラーに、一件を一行で出す。時刻・レベル・`qata-agent`・ロガーの名前・文のあとに、分かる文脈（`operation=screenshot`・`code=screenshot_failed` など）を並べる。形とレベルは [docs/design/logging.md](docs/design/logging.md) にある。

```
2026-11-30T09:00:00.123+09:00 WARNING qata-agent qata_agent.app 画面を撮れなかった: 画面がロックされている（…） operation=screenshot code=screenshot_failed
```

アクセスのログには、パスの `?` から後ろを出さない（[docs/design/errors.md の「秘密を出さない」](docs/design/errors.md)）。

### エラー

エラーは Problem Details に `code` を足した形（`application/problem+json`）で返す。

```json
{"type": "about:blank", "title": "Screenshot failed", "status": 503, "detail": "...", "code": "screenshot_failed"}
```

どんなときにどの `code` と HTTP のステータスを返すかは、原因ごとの表（[docs/design/errors.md の「失敗の原因」](docs/design/errors.md#失敗の原因原因ごとの表)）を正とする。起動で止まるときは [docs/design/startup.md](docs/design/startup.md)、ロック中・ログオフ中の見分け方は [docs/design/screen-state.md](docs/design/screen-state.md) にある。

### ロックした状態で確かめる

1. `uv run qata-agent` で起動する
2. 別の PowerShell で、次を打ってから 15 秒以内に Win+L でロックする

   ```
   Start-Sleep 15; curl.exe -s -i http://127.0.0.1:8000/screenshot -o $env:TEMP\locked.txt
   ```

3. 20 秒ほど待ってからサインインし直し、`Get-Content $env:TEMP\locked.txt` で中を見る。`503` と、`code` が `screenshot_failed`、`detail` に「ロックされている」が入っていればよい

Win+L の代わりに、スタートのメニューの「ユーザーの切り替え」でも試せる。そのときの `detail` は「このセッションが画面に出ていない」になる。

キーを押すエンドポイントも、同じ手順で確かめる。上の「使い方」のとおりに `key.json` を書いておき、2 で打つものを次にし、`503` と、`code` が `input_failed`、`detail` に「ロックされている」が入っていればよい。サインインし直すとき、パスワードの欄に `a` が入っていないことも見る。

```
Start-Sleep 15; curl.exe -s -i -X POST http://127.0.0.1:8000/key-press -H "Content-Type: application/json" --data-binary "@$env:TEMP\key.json" -o $env:TEMP\locked.txt
```

タップするエンドポイントも同じ。`tap.json` を書いておき、上の `/key-press` を `/tap` に、`key.json` を `tap.json` に替えて打つ。`503` と、`code` が `input_failed`、`detail` に「タップできなかった: 画面がロックされている」が入っていればよい。

### モニター2枚以上・拡大率を変えて確かめる

CI（windows-latest）はモニター1枚・拡大率 100% なので、モニターが2枚以上のときと、拡大率がモニターごとに違うときは、手元で確かめる。

1. モニターを2枚以上つなぎ、設定の「ディスプレイ」で、どれかのモニターの拡大率を変える（例：一枚を 100%、もう一枚を 150%）
2. `uv run pytest -k test_real_capture_covers_all_monitors` を回す。撮った PNG の大きさが、全モニターを合わせた範囲（仮想画面）の実際の画素の大きさと同じか確かめる。通ればよい。`uv run pytest -k test_read_screen_has_same_size_as_screenshot` も回す（タップで受け付ける範囲が、撮った画像の大きさと同じか）
3. 目でも見るときは、`uv run qata-agent` で起動し、別の PowerShell で `curl.exe -s http://127.0.0.1:8000/screenshot -o $env:TEMP\shot.png` を打ち、`$env:TEMP\shot.png` を開く。全部のモニターが、縮まずに一枚に写っていればよい

## 設計

機能ごとの設計の図や表は [docs/design/](docs/design/) にある。テストは図や表の番号を指す。

## 契約

受け渡しの形は、リポジトリのルートの [contracts/](../../contracts/) を正とする。写さずに直接読む（[contracts/README.md](../../contracts/README.md) の「受け取り方」）。理由は [0004 契約をルートの contracts/ から直接読む](docs/adr/0004-read-root-contracts.md)。

アプリの口が契約とそろっているかは、テスト（[tests/test_contract.py](tests/test_contract.py)）で確かめる。テストはルートの `contracts/` を読むので、リポジトリ全体を checkout したうえで回す。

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

`lint-imports` は import の向き（中身が口を import しない）を確かめる。決まりは `pyproject.toml` の `[tool.importlinter]` にある。Windows の API（ctypes・pywinauto）を import してよいファイルは、ruff の `TID251` で限っている。

大きさの上限は、リポジトリの根で `python -I .github/scripts/check_code_size.py agent --strict` を回して確かめる。

対話できるデスクトップの画面が要るテスト（画面を撮る・ロックしていないデスクトップを調べる・キーを送る・タッチの入力を初期化する）には `real_screen` の印を付けている。画面がロックされているときや、デスクトップのないところで回すときは、印で外す。

```
uv run pytest -m "not real_screen"
```

CI（GitHub Actions）は windows-latest で、同じものを回す。

VS Code で開くと、入れるとよい拡張機能（Python・Pylance・Ruff）が表示される。保存すると ruff で整形され、テストはテストの画面から回せる。実行とデバッグの画面に「テストをデバッグ」がある。

## ライセンス

[Apache-2.0](../../LICENSE)
