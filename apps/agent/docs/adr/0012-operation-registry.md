# 0012 操作の足し方：`api/` のファイルを並べて読む登録の表

* 状態：決めた
* 日付：2026-11-30

## 背景

app-structure.md の「設計の型」で、操作の種類の足し方は「登録の表（レジストリ）。各ファイルが自分を表に登録し、表はフォルダのファイルを並べて読む（一覧を手で直さない）」と決まった。要件 0004（キーを一つ押す）で二つ目の操作が入り、`api/` と `windows/` に分けた。qata-agent での当てはめ方を残す。

## 決めたこと

* qata-agent の操作は、HTTP のパス（`api/<操作>.py`）とする。各ファイルは `router`（FastAPI の `APIRouter`）を一つ持ち、そこに自分のパスを置く

* `api/__init__.py` の `routers()` が、`api/` のファイルをファイルの名前の順に並べて読み、`router` を集める。`create_app` は、集めた `router` をすべて差し込む。`router` のないファイルを置くと、起動のときに `TypeError` で止まる（置き忘れに気づくため）

* パスが使う差し替えられるもの（撮る処理・押す処理と、それを回す `TimedRunner`）は、今までどおり `create_app` の一か所で組み立てて `app.state` に置く（[0010](0010-assembly.md)）。パスの関数は `Depends` で `app.state` から引く

* Windows の API を呼ぶところは `windows/<操作>.py` に置く。ctypes・pywinauto を import してよいのは `windows/` だけ（ruff の `TID251`）

* import の向きは import-linter で確かめる：中身（`windows/`・`session.py`・`runner.py` など）は `api/`・`app.py`・`__main__.py` を import しない。`api/` は `app.py`・`__main__.py` を import しない。`api/` のファイルどうしは import しない

## 理由

* パスの一覧を `create_app` に手で並べると、操作を足すたびに `app.py` が育ち、置き忘れも起きる。ファイルを並べて読めば、パスは足したファイルのほうに閉じる

* 組み立て（差し替えるものを作って渡す）まで登録の表に入れると、各ファイルが組み立ての仕組みを持つことになり、テストで差し替える場所が散らばる。組み立ては 0010 のとおり一か所に残した。そのため、差し替えるものを持つ操作を足すときは、`create_app` にも一行足す

## 影響

* 操作を一つ足すのは、`api/<操作>.py` と `windows/<操作>.py` を足し、差し替えるものがあれば `create_app` で組み立てること
* `api/` に、パスを持たない共有のファイルは置かない。パスの間で共有するものは、`api/` の外（`problem.py`・`runner.py` など）に置く
