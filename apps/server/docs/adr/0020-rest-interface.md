# 0020 REST のインターフェースは rest/ に置き、MCP と同じ ProcedureService を呼ぶ

* 状態：決めた（仮）
* 日付：2026-12-02

## 背景

要件 0010 で、qata-web 向けの REST（一覧・中身・再生）を足す。中身は MCP のツールと同じ振る舞いで、再生中も MCP と分け合う。呼んだ側の接続が切れたら再生を止める。

## 決めたこと

* `rest/` は、機能ごとの `APIRouter`（`procedures.py`）と、本文の受け取り（`body.py`）、例外を Problem に変えてログを出すところ（`answers.py`）、切断の見張り（`disconnect.py`）に分ける
* 中身は `create_app` が作る一つの `ProcedureService` を `app.state` に置き、エンドポイントは `Depends` で受ける。型は REST の側の Protocol（要る関数だけ）。再生中は `ProcedureService.playback` の一つなので、MCP と自然に分け合う
* 一覧と中身の JSON の形は、`procedures/model.py` の `as_document()` に置き、MCP のツールと REST が同じものを使う
* 再生が途中で止まったことは、`procedure_step_failed` の `QataError` の下の型（`RunStoppedError`）が、道筋・元の `code`・元の説明・操作の個数を持つ。MCP は今までどおり文を使い、REST は欄を使う。文を読み直して欄に戻すことはしない
* 切断は、`rest/disconnect.py` が、本文を読み終えた後の `receive` で `http.disconnect` を待ち、来たら再生の取り消しの範囲を取り消す。`mcp/cancel.py` は広げない
* 契約の code と HTTP の状態・`title` の表は `errors.py`。表にない `code` は `internal_error` にする
* Problem の応答を作る関数は、`app.py`・`loopback.py`・`browser_guard.py`・`rest/` が使うので、`problem.py` に置く

## 理由

* `mcp/cancel.py` は、MCP の本文を読んで JSON-RPC の番号を覚える作り。REST は、エンドポイントの中で一つの呼び出しを見るだけで足りる。インターフェースどうしは import しない決まりもある
* 同じ `ProcedureService` を呼べば、確かめる順と再生中の決まりを書き直さずに済む

## 影響

* ステップ 10（作る・直す・消す）は、`rest/procedures.py` にエンドポイントを足す。200 行を超えるときは、読む・再生・書くで分ける
