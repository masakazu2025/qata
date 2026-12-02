# アプリの中の構造（目指す形）

38 段（[steps.md](../../../ideas/0001-legacy-app-testing/steps.md)）を終えたときの量から逆算した、各アプリのフォルダの分け方。見積もりは [notes/2026-11-29-scale.md](../../../notes/2026-11-29-scale.md)。命名・lint・大きさ・エラーとログは [coding-rules.md](coding-rules.md) にある。作業者はスキル worker-flow からこのファイルを読み、レビュアーはこの形と突き合わせる。リードが持ち主として直す。

一度に移さない。表の「移すとき」の要件で、その要件で触るところだけを移す。移すだけの PR は出さず、振る舞いを足す PR の中で、移すコミットを先に分けて置く（レビュアーが差分を読みやすいため）。

## 三つのアプリに共通すること

* **口と中身を分ける**：外からの口（HTTP の道・MCP の道具・画面）は薄くし、受け取った値を確かめて中身の関数を呼ぶだけにする。同じ振る舞いを二つの口（MCP と REST）から呼べるようにするため
* **外とのやり取りは、差し替えられる形にする**：OS・qata-agent・DB・ファイルは、型（Protocol など）の後ろに置き、テストではモックに差し替える
* **テストは、ソースと同じ分け方で並べる**。`test_design.py` と契約のテストは、今のまま根に置く
* **機能（ステップのまとまり）ごとのフォルダにする**。層ごと（routers/・models/・services/ を全部の機能で一つずつ）にはしない。38 段では機能が 15 前後になり、層ごとだと一つの要件が五つのフォルダにまたがるため

## import の向き（CI で確かめる）

上の形を、import の向きの決まりにして lint で確かめる。破ったら CI が落ちる。Python は import-linter（pyproject の `[tool.importlinter]`。標準ライブラリなど import-linter で書けないものは ruff の `TID251`）、web は eslint の import の制限で書く。決まりの設定は各アプリの作業者が持ち、フォルダを移したら同じ PR で直す。

* 口（`mcp/`・`rest/`・`api/`・`routes/`）→ 中身の向きだけ。中身は口を import しない。口どうしも import しない
* `model.py` は I/O（DB・HTTP・ファイル・OS・`store.py`・`agent/`）を import しない
* 機能のフォルダどうしは、`service.py` を通してだけ呼ぶ（ほかの機能の `store.py` を直接呼ばない）
* qata-agent：ctypes・pywinauto などの Windows の API は `windows/` だけが import する
* qata-web：`api/` の型とクライアントを使うのは `features/` だけ。`components/ui/` は `features/` と `routes/` を import しない。`routes/` は `features/` を通して画面を作る
* まだないフォルダの決まりは、そのフォルダを作る PR で足す

## 設計の型

38 段で何度も出てくる決めごとは、ここで型を決めておき、作業者は毎回選び直さない。重い型（クリーンアーキテクチャ・本格的な DDD、深い継承、汎用の基底クラス）は入れない。先回りの抽象化（使うところが一つしかない Protocol や基底クラス、まだ要らない設定の口）もしない。各アプリで初めて使うときに、作業者が ADR を書く（そのアプリでの置き場所と、型の当てはめ方）。

| 決めること | 型 | 決めるとき |
| --- | --- | --- |
| 操作の種類の足し方 | 登録の表（レジストリ）。各ファイルが自分を表に登録し、表はフォルダのファイルを並べて読む（一覧を手で直さない）。操作を一つ足すのは、ファイルを一つ足すだけ | ステップ 1 の前 |
| エラーの扱い | 中身は例外、口で契約のコードに変える（[coding-rules.md](coding-rules.md) の「エラー」） | ステップ 1 の前 |
| 組み立て | FastAPI の `Depends` と、起動のところ（`app.py`）で一度に組み立てる。DI のライブラリは入れない | ステップ 1 の前 |
| 同期・非同期 | qata-server は非同期（`async def`）、qata-agent は同期（`def`。FastAPI がスレッドで回す） | ステップ 1 の前 |
| 保存 | リポジトリ（`store.py`）。トランザクションの区切りは `service.py` が持つ | ステップ 3 の前 |
| 手順の再生 | 操作をデータとして並べて順に流す（コマンドの型）。一段は「操作の名前と引数」で、流すところは登録の表から操作を引く | ステップ 3 の前 |
| 実行の状態 | 状態遷移を一か所の表（`(状態, 出来事) → 次の状態`）で持つ。設計の状態遷移表と一対一にし、テストは表からパラメータで作る | テストケースを実行する段の前 |
| web の状態 | サーバーのデータは TanStack Query、画面だけの状態は部品の中で最小限。全体の状態の入れ物（Redux など）は入れない | ステップ 9 の前 |

## qata-server（38 段すべてで受け持つ。一番大きくなる）

```
src/qata_server/
  __main__.py  settings.py      起動と設定（今の startup）
  app.py                        FastAPI を組み立てる。口を差し込むだけ
  errors.py                     コードの一覧と、例外を契約のコードに変える表（一か所）
  log.py                        ログの形と文脈（coding-rules.md の「ログ」）
  loopback.py                   接続元の確かめ（ループバックからだけ受ける。ASGI のミドルウェア）
  mcp/                          MCP の口
    server.py                   道具の登録
    tools/<機能>.py             道具の組ごとに一つ（screenshot・operations・procedures・testcases・evidence・settings・agents）
  rest/                         qata-web 向けの REST の口（ステップ 9 から）
    <機能>.py                   APIRouter を機能ごとに一つ
  <機能>/                       中身。機能ごとに一つのフォルダ
    model.py                    値と規則（I/O なし。テストはモックなしで実行できる）
    service.py                  一つの振る舞い（MCP と REST が同じ関数を呼ぶ）
    store.py                    永続化（SQLAlchemy）。要るものだけ
  agent/                        qata-agent を呼ぶ（今の agent.py）。台の一覧（ステップ 36）もここ
  db/                           エンジン・セッション・Alembic の移行
tests/  mcp/  rest/  <機能>/  agent/  db/  test_design.py  test_contract.py
```

機能のフォルダの見込み：`operations`（キー・タッチ・コマンド・設定の操作）、`procedures`（手順の保存と再生、同時に動くときの決め方）、`translation`（位置の表・画面の状態の手がかり・見分ける・探す）、`testcases`（テストケース・結果・まとめて流す・戻し・人を待つ）、`evidence`。

## qata-agent（9 段で受け持つ）

```
src/qata_agent/
  __main__.py  app.py           起動と組み立て。ループバックと、ステップ 35 の認証の入口
  problem.py                    エラーの形（契約の problem）と、例外を契約のコードに変える表（一か所）
  log.py                        ログの形と文脈（coding-rules.md の「ログ」）
  api/<操作>.py                 HTTP の道。操作ごとに一つ（screenshot・input・command・files・config・process）
  windows/<操作>.py             Windows の API を呼ぶところ。ctypes などはここだけに置く
  session.py  runner.py         画面の状態（ロック中など）と、時間で打ち切る実行（今のまま、操作の間で共有）
tests/  api/  windows/  （対話できるデスクトップの画面が要るテストは windows/ に置き、マーカーを付けて分ける）
```

## qata-web（3 段で受け持つ。9・10・27）

```
src/
  api/                          openapi-typescript で作る型と、openapi-fetch のクライアント（手で書かない）
  routes/                       TanStack Router のファイル。procedures/・results/ など画面ごと
  features/<機能>/              画面の部品と、TanStack Query の呼び出し（procedures・results・evidence）
  components/ui/                shadcn/ui の部品
tests/ は features/ と同じ分け方、e2e/ は画面の流れごと
```

## 移すとき

| アプリ | 移すもの | 移すとき（steps.md の番号） | 頼む相手 |
| --- | --- | --- | --- |
| qata-server | `mcp_server.py` を `mcp/server.py` と `mcp/tools/screenshot.py` に分け、キーの道具を `mcp/tools/operations.py` に置く | 1（キー）：二つ目の道具が入るとき | qata-server の作業者 |
| qata-server | `agent.py` を `agent/` に（大きさの上限を超えたので先に移す） | コーディングの決まりに合わせる仕事（[notes/2026-11-30-coding-rules.md](../../../notes/2026-11-30-coding-rules.md)） | qata-server の作業者 |
| qata-server | `procedures/` と `db/` を作る（初めての永続化） | 3（手順の保存） | qata-server の作業者 |
| qata-server | `rest/` を作り、`procedures/service.py` を REST からも呼ぶ | 9（qata-web から見る） | qata-server の作業者 |
| qata-agent | `api/` と `windows/` に分け、スクリーンショットを移し、キーを足す | 1（キー）：二つ目の操作が入るとき | qata-agent の作業者 |
| qata-web | `api/`・`routes/`・`features/` を作る | 9 | qata-web の作業者 |
