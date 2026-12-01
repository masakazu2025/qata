# 0015 ツールに渡す中身を Backend にまとめる

* 状態：決めた（仮）
* 日付：2026-12-02

## 背景

[ADR 0013](0013-tool-registry.md) の「影響」に、中身が qata-agent のほかに増えたら（DB はステップ 3）、ツールの関数に渡すものを決め直す、とある。要件 0006 で手順の保存が入り、ツールが使う中身は、qata-agent を呼ぶ部品（`AgentClient`）と、手順を持つ部品（`ProcedureService`）の二つになった。

## 決めたこと

* ツールの関数が受ける一つ目の引数は、`app.py` の `Backend`。`AgentClient` の三つの関数（`get_screenshot`・`press_key`・`tap`）をそのまま渡し、手順は `backend.procedures`（`ProcedureService`）で渡す
* ツールのファイルは、自分が要るものだけを自分の Protocol で書く（今までどおり）。手順のツールは、`procedures` の属性を持つ Protocol を書く。`ProcedureService` は、再生で操作を実行するために、`AgentClient` を受ける（Protocol は `operations.execute.OperationAgent`）
* `create_app(agent, engine)` が、`AgentClient`・保存先・`ProcedureService` を組み立てて `Backend` にする。保存先を渡さなければメモリの SQLite になる（テスト用）

## 理由

* ツールの関数の形（`(中身, 引数)`）と登録の表を変えずに済み、今のツール三つとテストを書き換えない
* 再生は、ツールを直接呼ぶときと同じ関数で操作を実行する必要がある（要件）。同じ `AgentClient` を `ProcedureService` に渡せば、待つ時間の上限・`code` の分け方が自然に同じになる

## 影響

* 中身がさらに増えるときも、`Backend` に属性を足し、ツールが自分の Protocol で要るものを書く
