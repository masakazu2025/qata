# アプリの中の構造（目指す形）

アイディア 0001 のステップの並び（作り直しの前の掃除で消した）の段をみな終えたときの量から逆算した、各アプリのフォルダの分け方。見積もりは [notes/2026-11-29-scale.md](../../../notes/2026-11-29-scale.md)。命名・lint・大きさ・エラーとログは [coding-rules.md](coding-rules.md) にある。作業者はスキル worker-flow からこのファイルを読み、レビュアーはこの形と突き合わせる。リードが持ち主として直す。

一度に移さない。「移すとき」の節の表にある要件で、その要件で触るところだけを移す。移すだけの PR は出さず、振る舞いを足す PR の中で、移すコミットを先に分けて置く（レビュアーが差分を読みやすいため）。

## 三つのアプリに共通すること

* **インターフェースと中身を分ける**：外からのインターフェース（HTTP のパス・MCP のツール・画面）は薄くし、受け取った値を確かめて中身の関数を呼ぶだけにする。同じ振る舞いを二つのインターフェース（MCP と REST）から呼べるようにするため
* **外とのやり取りは、差し替えられる形にする**：OS・qata-agent・DB・ファイルは、型（Protocol など）の後ろに置き、テストではモックに差し替える
* **テストは、ソースと同じ分け方で並べる**。`test_design.py` と契約のテストは、今のまま根に置く
* **機能（ステップのまとまり）ごとのフォルダにする**。層ごと（routers/・models/・services/ を全部の機能で一つずつ）にはしない。段をみな終えると機能が増え、層ごとだと一つの要件が五つのフォルダにまたがるため

## import の向き（CI で確かめる）

上の形を、import の向きの決まりにして lint で確かめる。破ったら CI が落ちる。Python は import-linter（pyproject の `[tool.importlinter]`。標準ライブラリなど import-linter で書けないものは ruff の `TID251`）、Go 版の qata-agent は golangci-lint の depguard（`.golangci.yml`）、web は eslint の import の制限で書く。決まりの設定は各アプリの作業者が持ち、フォルダを移したら同じ PR で直す。

* インターフェース（`mcp/`・`rest/`・qata-agent の `server/`・qata-web の `routes/`）→ 中身の向きだけ。中身はインターフェースを import しない。インターフェースどうしも import しない
* `model.py` は I/O（DB・HTTP・ファイル・OS・`store.py`・`agent/`）を import しない
* 機能のフォルダどうしは、`service.py` を通してだけ呼ぶ（ほかの機能の `store.py` を直接呼ばない）
* qata-agent：ctypes・pywinauto などの Windows の API は `windows/` だけが import する。`windows/` は `features/`・`runtime/`・`server/` を import しない（`core/` の型は import してよい）。`core/` は I/O と `runtime/` を import しない。`features/` の機能のファイルどうしは import しない
* qata-web：`api/` の型とクライアントを使うのは `features/` だけ。`components/ui/` は `features/` と `routes/` を import しない。`routes/` は `features/` を通して画面を作る
* まだないフォルダの決まりは、そのフォルダを作る PR で足す

## 設計の型

段をまたいで何度も出てくる決めごとは、ここで型を決めておき、作業者は毎回選び直さない。重い型（クリーンアーキテクチャ・本格的な DDD、深い継承、汎用の基底クラス）は入れない。先回りの抽象化（使うところが一つしかない Protocol や基底クラス、まだ要らない設定の項目）もしない。各アプリで初めて使うときに、作業者が ADR を書く（そのアプリでの置き場所と、型の当てはめ方）。

| 決めること | 型 | 決めるとき |
| --- | --- | --- |
| 操作の種類の足し方 | 登録の表（レジストリ）。各ファイルが自分を表に登録し、表はフォルダのファイルを並べて読む（一覧を手で直さない）。操作を一つ足すのは、ファイルを一つ足すだけ | ステップ 1 の前 |
| エラーの扱い | 中身は例外、インターフェースで契約のコードに変える（[coding-rules.md](coding-rules.md) の「エラー」） | ステップ 1 の前 |
| 組み立て | FastAPI の `Depends` と、起動のところ（`app.py`）で一度に組み立てる。DI のライブラリは入れない | ステップ 1 の前 |
| 同期・非同期 | qata-server は非同期（`async def`）、qata-agent は同期（`def`。FastAPI がスレッドで回す） | ステップ 1 の前 |
| 保存 | リポジトリ（`store.py`）。トランザクションの区切りは `service.py` が持つ | ステップ 3 の前 |
| 手順の再生 | 操作をデータとして並べて順に流す（コマンドの型）。一段は「操作の名前と引数」で、流すところは登録の表から操作を引く | ステップ 3 の前 |
| 実行の状態 | 状態遷移を一か所の表（`(状態, 出来事) → 次の状態`）で持つ。設計の状態遷移表と一対一にし、テストは表からパラメータで作る | テストケースを実行する段の前 |
| web の状態 | サーバーのデータは TanStack Query、画面だけの状態は部品の中で最小限。全体の状態の入れ物（Redux など）は入れない | ステップ 9 の前 |

## qata-server（一番大きくなる）

```
src/qata_server/
  __main__.py  settings.py      起動と設定
  app.py                        FastAPI を組み立てる。インターフェースを差し込むだけ
  errors.py                     コードの一覧と、例外を契約のコードに変える表（一か所）
  log.py                        ログの形と文脈（coding-rules.md の「ログ」）
  loopback.py                   接続元の確かめ（ループバックからだけ受ける。ASGI のミドルウェア）
  browser_guard.py              ブラウザを通した、ほかのサイトからの呼び出しを断る（ASGI のミドルウェア）
  web_files.py                  qata-web をビルドした画面のファイルを配る
  problem.py                    REST のエラーの応答の形（契約の problem）
  mcp/                          MCP のインターフェース
    server.py                   ツールの登録
    cancel.py                   呼ぶ側が切れた・取り消したときに、再生を止める
    tools/<機能>.py             ツールの組ごとに一つ（screenshot・operations・procedures・testcases・evidence・settings・agents）
  rest/                         qata-web 向けの REST（ステップ 9 から）
    <機能>.py                   APIRouter を機能ごとに一つ
    answers.py  body.py  disconnect.py  機能で共通の部分（ログと例外の変換・本文の受け取り・切断で取り消す）
  <機能>/                       中身。機能ごとに一つのフォルダ
    model.py                    値と規則（I/O なし。テストはモックなしで実行できる）
    service.py                  一つの振る舞い（MCP と REST が同じ関数を呼ぶ）
    store.py                    永続化（SQLAlchemy）。要るものだけ
  agent/                        qata-agent を呼ぶ。端末の一覧（ステップ 40）もここ
  db/                           エンジン・セッション・Alembic の移行
tests/  mcp/  rest/  <機能>/  agent/  db/  test_design.py  test_contract.py
```

機能のフォルダの見込み：`operations`（キー・タッチ・コマンド・設定の操作）、`procedures`（手順の保存と再生、同時に動くときの決め方）、`translation`（位置の表・画面の状態の手がかり・見分ける・探す）、`testcases`（テストケース・結果・まとめて流す・戻し・人を待つ）、`evidence`。

## qata-agent

```
src/qata_agent/
  __main__.py  app.py           起動と組み立て
  core/                         副作用なし。決め方と形だけ
    rules.py                    受け付けの決め方（今の状態 × 呼び出し → 受けるか断るか・次の状態）
    problem.py                  エラーの形（契約の problem）と、例外を契約のコードに変える表（一か所）
  runtime/                      アプリとしての状態を持つのはここだけ
    gate.py                     受け付けの本体。今の状態を持ち、rules.py に聞いて決める
    runner.py  log.py           時間で打ち切る実行と、ログ（coding-rules.md の「ログ」）
  server/                       入口。呼び出しのエンドポイント一つで機能の名前と引数を受け、gate を通して機能に渡す
  features/<機能>.py            外から呼ばれる機能。一つの機能が一つのファイル（screenshot・key・touch・command・files・app など）。qata の決まり（受け付ける引数・結果の形・断り方）はここ。windows/ の部品を組み合わせて使う
  windows/<部品>.py             外から呼ばれない中の部品。Windows の決まり（キーの名前から送る値・座標の直し など）と、端末への作用は、みなここ。qata の決まりを置かない。Windows の働きごとに分ける（input・screen・touch・process・session・files など）
tests/ は src と同じ分け方（対話できるデスクトップの画面が要るテストは、マーカーを付けて分ける）
```

* 機能は、名前で登録の表に載る。入口は表から機能を引く。機能を一つ足すのは、`features/` にファイルを一つ足すだけ（要る部品が `windows/` になければ、そこに足す）。一つの機能のファイルが大きくなったら、そのときにフォルダに分ける
* どの入口から来た呼び出しも、gate を通してから機能を実行する。機能は受け付けの決め方を持たず、機能どうしは呼び合わない
* 端末を変えうるもの（キー・タッチ・ファイルを書く・プロセス）は、みな `windows/` にある。features と `windows/` の受け渡しの型は `core/` に置き、テストは `windows/` を差し替える
* 常駐（トレイ・端末の画面）と、シナリオ・記録の機能は、アイディア [0002](../../../ideas/0002-agent-rebuild/steps.md) の後ろに回した段で足す

### Go 版（アイディア 0004）

分け方と import の向きは、上の Python 版と同じ。Python 版を消すまで、同じ `apps/agent/` に並べて置く（Python 版は `src/`・`tests/`、Go 版は `cmd/`・`internal/`）。

```
go.mod  .golangci.yml           golangci-lint のためのモジュールの宣言と lint の設定（ビルドは Go 1.10。coding-rules.md の「Go 版」）
cmd/qata-agent/main.go          起動と組み立て（Python 版の __main__.py・app.py）
internal/core/                  副作用なし。受け付けの決め方・エラーの形と変える表
internal/gate/                  アプリとしての状態を持つのはここだけ（Python 版の runtime/。標準の runtime と名前がぶつかるため）
internal/server/                入口。POST /call
internal/features/              外から呼ばれる機能。一つの機能が一つのファイル。登録の表には、各ファイルの init で載せる
internal/windows/               Windows の API（syscall）を呼ぶのはここだけ
テストは、試すファイルと同じフォルダに *_test.go で置く
```

* 組み立ては `main.go` で一度に行い、DI のライブラリは使わない。`windows/` との受け渡しは `core/` の interface にし、テストでは差し替える
* `syscall`・`unsafe` を import するのは `windows/` だけ。import の向きと合わせて depguard で確かめる（`.golangci.yml` に、フォルダを作る PR で足す。最初はステップ 1）

## qata-web

```
src/
  main.tsx  App.tsx             起動と組み立て
  router.ts  queryClient.ts     画面の切り替えと、サーバーのデータの読み方の設定
  routeTree.gen.ts              機械で作るルートの一覧
  api/                          openapi-typescript で作る型と、openapi-fetch のクライアント（手で書かない）
  routes/                       TanStack Router のファイル。procedures/・results/ など画面ごと
  features/<機能>/              画面の部品と、TanStack Query の呼び出し（procedures・results・evidence）
  components/ui/                shadcn/ui の部品
tests/ は features/ と同じ分け方（ほかに、型の突き合わせの api/、画面の土台の app/、テストの共通の部分の support/）、e2e/ は画面の流れごと
```

## 移すとき

表（アプリ・移すもの・移すとき（steps.md の番号）・頼む相手）に一行ずつ書き、済んだ行は消す。

| アプリ | 移すもの | 移すとき | 頼む相手 |
| --- | --- | --- | --- |
| qata-agent | Go 版を、上の「Go 版」の形で作る（Python 版は移さず、ステップ 10 で消す） | アイディア [0004](../../../ideas/0004-agent-go-xp/steps.md) のステップ 1〜9 の要件 | qata-agent |
