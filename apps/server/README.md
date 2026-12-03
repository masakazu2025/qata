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

手順と位置の表の保存先は SQLite のファイル（[ADR 0014](docs/adr/0014-procedure-storage.md)・[ADR 0023](docs/adr/0023-position-table-storage.md)）。

機能ごとの振る舞い（シーケンス図・条件の組み合わせの表・原因ごとの表・値の範囲の表）は [docs/design/](docs/design/) に、設計の判断の理由は [docs/adr/](docs/adr/) にある。

## 使い方

qata-agent を同じ端末で起動しておき（`apps/agent/README.md`）、qata-server を起動する。

```
uv sync
uv run qata-server                                     # http://127.0.0.1:8100/ で待ち受ける（MCP は /mcp）
uv run qata-server --port 8123                         # ポートを変える
uv run qata-server --agent-url http://127.0.0.1:8001   # qata-agent の場所を変える
uv run qata-server --db-file C:/qata/procedures.db     # 手順と位置の表の保存先を変える
```

* 待ち受けるのは `127.0.0.1` だけで、同じ端末からだけ呼べる（[ADR 0004](docs/adr/0004-loopback-only.md)）。止めるときは Ctrl+C

* qata-agent の場所は、`--agent-url` か環境変数 `QATA_AGENT_URL` で変えられる。両方あれば `--agent-url` が勝ち、環境変数が空なら設定していないものとして扱う。既定は `http://127.0.0.1:8000`。場所の後ろに `/screenshot`・`/key-press`・`/tap` を付けて呼ぶ

* 場所が URL として使えない（ポートが数字でない・範囲の外、`?`・`#`・空白がある、`@` がある（`ユーザー名:パスワード@` も、道の `@` も）など）ときは、起動のときに止まる。エラーの文には、何が誤りかと、どの設定（`--agent-url` か `QATA_AGENT_URL`）から来たかだけを書き、入れた URL は出さない（秘密が入っていても漏らさないため）

* 手順と位置の表の保存先は、`--db-file` か環境変数 `QATA_DB_FILE` で変えられる（両方あれば `--db-file` が勝ち、環境変数が空なら設定していないものとして扱う）。既定は利用者のホームの下の `.qata/qata-server.db`（リポジトリの外。手順に画面の位置などが入るため）。フォルダがなければ作り、起動のときに形を最新にする。開けない・SQLite のファイルでないなら、待ち受ける前に止まる（文に場所は出さない。[procedure-store.md](docs/design/procedure-store.md)）

* `--port` は半角の数字だけを受け付ける

* 受け付けるキーの名前の一覧は、起動のときに契約の `contracts/schemas/key-name.schema.json` から読む。リポジトリを checkout した中（`apps/server/`）から起動する。読めなければ起動しない（[ADR 0012](docs/adr/0012-key-names-from-contract.md)）。一覧を直したら起動し直す

### ブラウザで使う（qata-web）

一度だけ（と、qata-web を更新したとき）、`apps/web` で `npm ci` と `npm run build` を実行して、画面のファイル（`apps/web/dist`）を作る。qata-server を起動して、ブラウザで `http://127.0.0.1:8100/`（ポートを変えたときは、そのポート）を開く。

* qata-server は、チェックアウトした `apps/web/dist` にあるファイルを、`/` から配る。なくても起動して MCP は使え、`/` は `404` になり、起動のログに `npm run build` することが出る（[web-files.md](docs/design/web-files.md)）
* qata-web は、同じオリジンの REST のインターフェース（`/api/procedures`・`/api/procedures/{name}`・`/api/procedures/{name}/runs`。形は `contracts/qata-server/openapi.yaml`）を呼ぶ。中身は `list_procedures`・`get_procedure`・`run_procedure` と同じで、再生中も MCP と一つ（[rest-api.md](docs/design/rest-api.md)）
* 手順を作る・直す・名前を直す・消す（`POST /api/procedures`、`PUT`・`PATCH`・`DELETE /api/procedures/{name}`）も受ける。中身は `create_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure` と同じで、保存先も MCP と一つ（[rest-write.md](docs/design/rest-write.md)）
* `/mcp` の外は、`Host` が `127.0.0.1`・`localhost`・`[::1]` と待ち受けのポートでなければ `421`。`/api/` は、qata-server が配った画面でないページからの呼び出し（`Origin`・`Sec-Fetch-Site`）を `403` で断る。CORS の許可は返さない（[browser-guard.md](docs/design/browser-guard.md)）。ポート 80 で起動すると、画面は使えない
* 再生の `POST` を呼んだ接続が切れると、次の操作に進まずに止まる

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

### 手順のツール

操作を並べて名前を付けた手順を保存し、名前で再生する。手順の形は `contracts/schemas/procedure.schema.json`（名前 1〜64 文字・説明 500 文字まで・操作 1〜100 個。操作は `take_screenshot`・`press_key`・`tap_screen`・`wait`・`call_procedure` で、`wait`・`call_procedure` 以外は名前と引数が同じ名前のツールと同じ）。

| ツール | 引数 | 返すもの |
| --- | --- | --- |
| `create_procedure` | `name`・`operations`（必須）、`description`・`parameters` | 保存して「手順 〈名前〉 を保存した（操作 〈個数〉 個）」。同じ名前があれば `procedure_already_exists` |
| `list_procedures` | なし | `{"procedures": [{"name", "description", "operation_count"}, ...]}` の JSON の文字（名前のコードポイントの順） |
| `get_procedure` | `name` | 保存した中身の JSON の文字。ないとき `procedure_not_found` |
| `update_procedure` | `create_procedure` と同じ | 説明と操作の並びを丸ごと置き換える。名前は変えない。ないとき `procedure_not_found` |
| `rename_procedure` | `name`・`new_name`（どちらも必須） | 名前だけを直して「手順 〈名前〉 の名前を 〈新しい名前〉 に直した」。中身と、中で持つ手順ごとの id（ツールには出さない）は変えない。同じ名前なら何も変えずに同じ文字。ないとき `procedure_not_found`、新しい名前の手順がもうあるとき `procedure_already_exists` |
| `delete_procedure` | `name` | 消して「手順 〈名前〉 を消した」。ないとき `procedure_not_found`、ほかの手順から呼ばれているとき `procedure_in_use`（説明に、直接呼んでいる手順の名前） |
| `run_procedure` | `name`（必須）、`values` | 手順の再生中は `procedure_running`。`values` が手順のパラメータと合わなければ `procedure_values_mismatch`。先頭から順に実行し、「手順 〈名前〉 を再生した（操作 〈個数〉 個）」のあとに、撮った画像を撮った順に返す。失敗したらそこで止まり、`procedure_step_failed`（何番目のどの操作でどの `code` で止まったか）。実行済みの操作は元に戻さない |

`call_procedure`（`{"name": 呼ぶ手順の名前, "values": 渡す値（省ける）}`）も、手順の中だけの操作（`call_procedure` というツールはない）で、保存したほかの手順を呼び、その手順の操作を先頭から順に実行してから次の操作に進む。保存の中では、呼ぶ手順を手順の id で結び、呼ばれる手順の名前を直しても切れない（[ADR 0017](docs/adr/0017-call-storage.md)）。`create_procedure`・`update_procedure` は、呼ぶ手順がない（`procedure_not_found`）・循環する（`procedure_call_cycle`）・展開すると入れ子が 5 段か実行する操作が 1000 個を超える（`procedure_too_large`）ときは保存しない。`update_procedure` は、直す手順を呼んでいる手順も、直した後の中身で見る。止まったときの二行目は、呼び出しの道筋（`手順 A の 2 番目の操作（call_procedure） → 手順 B の 3 番目の操作（press_key）で止まった：input_failed`）。振る舞いは [procedure-call.md](docs/design/procedure-call.md)。

手順は、呼ばれるときに受け取る値（`parameters`。1〜20 個の `{"name", "type", "description"}`、`type` は `string` か `integer`）を決められる。`press_key` の `key`・`tap_screen` の `x` と `y`・`wait` の `milliseconds` には、値の代わりに参照 `{"parameter": 名前}` を書ける。値は `run_procedure` の `values`（`{"名前": 値}`）と、`call_procedure` の `values`（値か、呼ぶ側のパラメータの参照）で渡し、足りない・余る・種類が違うときは `procedure_values_mismatch` になる。渡した値は、エラーの説明とログに出さない。振る舞いは [procedure-values.md](docs/design/procedure-values.md)。

```json
{
  "name": "位置をタップしてキーを押す",
  "parameters": [
    { "name": "key", "type": "string" },
    { "name": "x", "type": "integer" },
    { "name": "y", "type": "integer" }
  ],
  "operations": [
    { "operation": "tap_screen", "arguments": { "x": { "parameter": "x" }, "y": { "parameter": "y" } } },
    { "operation": "press_key", "arguments": { "key": { "parameter": "key" } } }
  ]
}
```

`wait`（`{"milliseconds": 1〜60000 の整数}`）は、手順の中だけの操作で、qata-agent を呼ばずに、少なくとも決めた時間だけ待って次に進む（`wait` というツールはない）。

再生中（`run_procedure` が再生を始めてから終わるまで。qata-server 全体で一つ）は、`take_screenshot`・`press_key`・`tap_screen`・`run_procedure` を、qata-agent を呼ばずにすぐ `procedure_running`（二行目に再生中の手順の名前）で断る。手順を保存するツールと位置の表のツールは断らない。呼ぶ側が切れた・取り消した（`notifications/cancelled`）ときは、次の操作に進まずに止めて、再生中を解く（[playback.md](docs/design/playback.md)）。

再生は、始めに手順（呼び出しをたどって届く手順も）を一度だけ読み、すべての操作の引数を今の決まりで確かめ直してから実行する。再生の全体にかける時間の上限はない（操作ごとに qata-agent を待つ 15 秒と、`wait` で決めた時間だけ）。撮った画像は、再生の間メモリに持つ。

### 位置の表のツール

利用者が作った位置の表（画面の状態ごとの、UI 要素の画面の位置とキーの名前）を読み込み、構成ごとに版をつけて持ち、引く。ファイルの形は `contracts/schemas/position-table.schema.json`（UTF-8 の JSON。10 MiB まで）。引いた結果は返すだけで、操作はしない。qata-agent を呼ばないので、止まっていても使える。

| ツール | 引数 | 返すもの |
| --- | --- | --- |
| `import_position_table` | `path`（必須）：qata-server が動く端末の、ドライブ文字で始まる絶対の場所 | 「位置の表 〈構成〉 の版 〈番号〉 を読み込んだ（画面の状態 〈個数〉 個、UI 要素 〈個数〉 個）」。読むたびに新しい版になる |
| `list_position_tables` | なし | `{"position_tables": [{"configuration", "versions": [...]}]}` の JSON の文字 |
| `look_up_position_table` | `configuration`・`screen_state`・`element`（必須）、`version` | `{"configuration", "version", "screen_state", "element", "position", "key"}` の JSON の文字。`position` と `key` は表に書いたものだけ。`version` を省けば一番新しい版 |

```json
{
  "configuration": "sample-config-a",
  "description": "見本の構成 A",
  "screen_states": [
    {
      "name": "menu",
      "elements": [
        { "name": "ok", "position": { "x": 100, "y": 200 }, "key": "Enter" },
        { "name": "cancel", "key": "Escape" }
      ]
    }
  ]
}
```

振る舞いは [position-tables.md](docs/design/position-tables.md)。

### エラー

撮れなかった・押せなかった・タップできなかった・手順や位置の表を扱えなかったときは、ツールの結果を `isError` にし、文字の一行目に `code`、二行目から説明を書く。

```
agent_unreachable
qata-agent（http://127.0.0.1:8000）につながらない
```

どんなときにどれを返すかの一覧は、設計の原因ごとの表を正にする。

* ツールの結果で返すエラー：[take-screenshot.md の「失敗の原因」](docs/design/take-screenshot.md#失敗の原因)、[press-key.md の「失敗の原因」](docs/design/press-key.md#失敗の原因)、[tap-screen.md の「失敗の原因」](docs/design/tap-screen.md#失敗の原因)、[agent-client.md の「応答の見分け」](docs/design/agent-client.md#応答の見分け)・[「キーを押す応答の見分け」](docs/design/agent-client.md#キーを押す応答の見分け)・[「タップする応答の見分け」](docs/design/agent-client.md#タップする応答の見分け)と[「つなぐ・読むときの失敗」](docs/design/agent-client.md#つなぐ読むときの失敗)
* 手順のツールで返すエラー：[procedures.md の「失敗の原因」](docs/design/procedures.md#失敗の原因)、[procedure-run.md の「失敗の原因」](docs/design/procedure-run.md#失敗の原因)、[playback.md の「失敗の原因」](docs/design/playback.md#失敗の原因)、[wait.md の「失敗の原因」](docs/design/wait.md#失敗の原因)、[procedure-call.md の「失敗の原因」](docs/design/procedure-call.md#失敗の原因)、[procedure-values.md の「失敗の原因」](docs/design/procedure-values.md#失敗の原因)
* HTTP の口で返すエラー（ほかの端末から呼んだとき、`/mcp` のほかの道を呼んだときなど）：[mcp-endpoint.md の「HTTP の口の失敗」](docs/design/mcp-endpoint.md#http-の口の失敗)
* 位置の表のツールで返すエラー：[position-tables.md の「失敗の原因」](docs/design/position-tables.md#失敗の原因)
* REST のインターフェースと画面のファイルで返すエラー：[rest-api.md の「失敗の原因」](docs/design/rest-api.md#失敗の原因)、[rest-write.md の「失敗の原因」](docs/design/rest-write.md#失敗の原因)、[browser-guard.md の「失敗の原因」](docs/design/browser-guard.md#失敗の原因)、[web-files.md の「失敗の原因」](docs/design/web-files.md#失敗の原因)
* 起動のときに止まる原因：[procedure-store.md の「起動の失敗」](docs/design/procedure-store.md#起動の失敗)と、[startup.md の「起動の失敗」](docs/design/startup.md#起動の失敗)と、[press-key.md の KEY-CAUSE-05](docs/design/press-key.md#失敗の原因)

`code` を決めた理由は [ADR 0002](docs/adr/0002-error-codes.md)。

### ログ

標準エラーに、一件を一行で出す。形は `<時刻> <レベル> qata-server <ロガー> <文> key=value…`（文脈は `operation`・`code` など）。既定は `info` 以上で、ツールが呼ばれたことと、返した結果の `code` が出る。どの出来事をどのレベルで出すかは [docs/design/logging.md](docs/design/logging.md) を正にする。

## 契約

受け渡しの形は、リポジトリのルートの [contracts/](../../contracts/) を正とする。写さずに直接読む。

* [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md)：MCP の口と道具
* [contracts/qata-server/openapi.yaml](../../contracts/qata-server/openapi.yaml)：qata-web 向けの REST のインターフェース
* [contracts/schemas/procedure.schema.json](../../contracts/schemas/procedure.schema.json)：手順の形
* [contracts/schemas/position-table.schema.json](../../contracts/schemas/position-table.schema.json)：位置の表の形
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
