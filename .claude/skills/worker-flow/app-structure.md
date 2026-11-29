# アプリの中の構造（目指す形）

38 段（[steps.md](../../../ideas/0001-legacy-app-testing/steps.md)）を終えたときの量から逆算した、各アプリのフォルダの分け方。見積もりは [notes/2026-11-29-scale.md](../../../notes/2026-11-29-scale.md)。作業者はスキル worker-flow からこのファイルを読み、レビュアーはこの形と突き合わせる。リードが持ち主として直す。

一度に移さない。表の「移すとき」の要件で、その要件で触るところだけを移す。移すだけの PR は出さず、振る舞いを足す PR の中で、移すコミットを先に分けて置く（レビュアーが差分を読みやすいため）。

## 三つのアプリに共通すること

* **口と中身を分ける**：外からの口（HTTP の道・MCP の道具・画面）は薄くし、受け取った値を確かめて中身の関数を呼ぶだけにする。同じ振る舞いを二つの口（MCP と REST）から呼べるようにするため
* **外とのやり取りは、差し替えられる形にする**：OS・qata-agent・DB・ファイルは、型（Protocol など）の後ろに置き、テストでは偽物に差し替える
* **テストは、ソースと同じ分け方で並べる**。`test_design.py` と契約のテストは、今のまま根に置く
* **機能（ステップのまとまり）ごとのフォルダにする**。層ごと（routers/・models/・services/ を全部の機能で一つずつ）にはしない。38 段では機能が 15 前後になり、層ごとだと一つの要件が五つのフォルダにまたがるため

## qata-server（38 段すべてで受け持つ。一番大きくなる）

```
src/qata_server/
  __main__.py  settings.py      起動と設定（今の startup）
  app.py                        FastAPI を組み立てる。口を差し込むだけ
  errors.py                     コードの一覧（契約の code）
  mcp/                          MCP の口
    server.py                   道具の登録
    tools/<機能>.py             道具の組ごとに一つ（screenshot・operations・procedures・testcases・evidence・settings・agents）
  rest/                         qata-web 向けの REST の口（ステップ 9 から）
    <機能>.py                   APIRouter を機能ごとに一つ
  <機能>/                       中身。機能ごとに一つのフォルダ
    model.py                    値と規則（I/O なし。テストは偽物なしで回る）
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
  problem.py                    エラーの形（契約の problem）
  api/<操作>.py                 HTTP の道。操作ごとに一つ（screenshot・input・command・files・config・process）
  windows/<操作>.py             Windows の API を呼ぶところ。ctypes などはここだけに置く
  session.py  runner.py         画面の状態（ロック中など）と、時間で打ち切る実行（今のまま、操作の間で共有）
tests/  api/  windows/  （本物の画面が要るテストは windows/ に印を付けて分ける）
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
| qata-server | `mcp_server.py` を `mcp/server.py` と `mcp/tools/screenshot.py` に分け、キーの道具を `mcp/tools/operations.py` に置く。`agent.py` を `agent/` に | 1（キー）：二つ目の道具が入るとき | qata-server の作業者 |
| qata-server | `procedures/` と `db/` を作る（初めての永続化） | 3（手順の保存） | qata-server の作業者 |
| qata-server | `rest/` を作り、`procedures/service.py` を REST からも呼ぶ | 9（qata-web から見る） | qata-server の作業者 |
| qata-agent | `api/` と `windows/` に分け、スクリーンショットを移し、キーを足す | 1（キー）：二つ目の操作が入るとき | qata-agent の作業者 |
| qata-web | `api/`・`routes/`・`features/` を作る | 9 | qata-web の作業者 |
