# 0013 MCP のツールは、登録の表に各ファイルが自分を登録する

* 状態：決めた
* 日付：2026-11-30

## 背景

設計の型（`.claude/skills/worker-flow/app-structure.md` の「設計の型」）で、操作の種類の足し方は「登録の表（レジストリ）。各ファイルが自分を表に登録し、表はフォルダのファイルを並べて読む」と決まった。要件 0004 で二つ目のツール `press_key` が入り、qata-server で初めてこの型を使う。これまでは、`list_tools` と `call_tool` にツールを手で書いていた（[ADR 0001](0001-mcp-lowlevel-server.md) の「影響」）。

## 決めたこと

* 表は `src/qata_server/mcp/tools/__init__.py` に置く。ツールのファイル（`mcp/tools/<組>.py`）は、ツールの関数に `@register(<名前>, <ツールの形を返す関数>)` を付けて、自分を表に登録する
* `load_tools()` が、`mcp/tools/` のファイルを並べて import し、表を返す。ツールを一つ足すのは、ファイルを足すか、組のファイルに関数を一つ足すだけで、`mcp/server.py` は直さない
* `mcp/server.py` の `list_tools` は表のツールを名前の順に返し、`call_tool` は名前で表から引いて呼ぶ。表にない名前は、今のとおり MCP のプロトコルのエラー
* ツールの関数は `(agent, arguments)` を受け、結果を返すか `QataError` を投げる。結果の形に変えるのとログは、`mcp/server.py` が一か所で受け持つ
* ツールが使う中身は、ツールのファイルが自分の Protocol（`ScreenshotSource`・`KeyPresser`）で書く。表は中身の型を知らない（`Any`）。組み立て（`app.py`）は、すべての Protocol を合わせた `Agent` で `AgentClient` を受け、型チェックで合っているかを確かめる
* ツールの形（`Tool`）は、関数で返す。`press_key` の `inputSchema` は、起動のときに読むキーの名前の一覧から作るため（[ADR 0012](0012-key-names-from-contract.md)）

## 理由

* ステップを進めるとツールは十を超える。`call_tool` の分かれ道を手で足すと、足し忘れや、一覧と呼び出しの食い違いが起きる。表を一つにすれば、一覧と呼び出しは同じものから作られる
* 結果の形とログを `server.py` に寄せると、ツールの関数は「引数を確かめて中身を呼ぶ」だけの薄いインターフェースになる

## 影響

* [ADR 0010](0010-assembly.md) の「口は中身を `mcp_server.ScreenshotSource` で受ける」は、ツールごとの Protocol と、`app.py` の `Agent` に変わった
* 中身が qata-agent のほかに増えたら（DB はステップ 3）、ツールの関数に渡すものを決め直す
