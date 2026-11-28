# 0002 Claude Code から MCP でスクリーンショットを見る

## 目的

Claude Code から、テストする端末の画面を見られるようにする。日本語で書いた手順からテストを作り、再生した結果を確かめるときに、Claude Code が画面を見て判断するための土台になる。

進め方としては、初めて二つのアプリ（qata-server と qata-agent）にまたがる要件で、担当を二人に振って回す。

## やりたいこと

* Claude Code に qata-server を MCP サーバーとして登録すると、スクリーンショットを撮る道具（MCP の tool）が使えるようになる

* その道具を呼ぶと、qata-server が qata-agent に撮らせ、全モニターを一枚に撮った画像を、Claude Code が見られる形（MCP の画像）で返す

* 撮れなかったときは、理由が分かるエラーを、道具の結果として返す。qata-agent につながらないときと、qata-agent が撮れなかったときを分ける

* 画面がロックされているときや、ログオフしているときは、qata-agent が黒い画像を返さず、撮れなかったエラー（`screenshot_failed`）を返す

## やらないこと

* qata-agent を別の端末に置くこと。将来は、qata-agent をテストする端末に、qata-server を別の端末に置く。0002 ではどちらも同じ端末で動かし、qata-agent は今までどおり `127.0.0.1` からだけ受ける。別の端末から qata-agent を呼べる形は、認証と一緒に別の要件にする（[candidates.md](../candidates.md)）。qata-server は、qata-agent の場所を設定で変えられるようにして、そのときに作り直さずに済むようにしておく

* qata-agent を何台もつなぐことと、どの qata-agent で撮るかを選ぶこと

* 撮った画像を qata-server に保存しておくこと

* MCP の口の認証。qata-server も `127.0.0.1` だけで待ち受け、同じ端末からだけ受ける

* 画面を撮る以外の道具（クリックや入力など）

* qata-web

## アプリへの振り分け

| アプリ | 受け持つこと | 機能要件 |
| --- | --- | --- |
| qata-server | MCP の口を作り、スクリーンショットの道具を置く。道具が呼ばれたら qata-agent を呼び、画像かエラーを返す | [qata-server.md](qata-server.md) |
| qata-agent | 画面がロック中・ログオフ中のとき、黒い画像ではなく `screenshot_failed` を返す（[candidates.md](../candidates.md) から入れた） | [qata-agent.md](qata-agent.md) |

二人の担当には、同時に振ってよい。qata-server は、qata-agent の今の口（[contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml)）を呼ぶだけで作れる。

## 契約

* [contracts/qata-server/mcp.md](../../contracts/qata-server/mcp.md)：qata-server の MCP の口と、道具の形（新しく書いた）

* [contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml)：qata-agent の HTTP の口。ロック中・ログオフ中も `screenshot_failed` になることを書き足した

* [contracts/schemas/problem.schema.json](../../contracts/schemas/problem.schema.json)：エラーの形（アプリ共通）

## 受け入れ条件

1. qata-agent と qata-server を同じ端末で起動し、Claude Code に qata-server を MCP サーバーとして登録できる。登録のしかた（コマンド）が、qata-server の PR の説明にある

2. Claude Code で画面を見るよう頼むと、スクリーンショットの道具が呼ばれ、Claude Code がそのときの画面の中身を言い当てられる。モニターが2枚以上あるとき、全部のモニターが写っている

3. qata-agent を止めた状態で道具を呼ぶと、qata-agent につながらないことが分かるエラーが返る

4. 画面をロックした状態で道具を呼ぶと、黒い画像ではなく、撮れなかったことが分かるエラーが返る。qata-agent を直接呼んだときも、`screenshot_failed` が返る

5. qata-server は、ほかの端末からは呼べない

6. どんなときにどのエラーを返すかの一覧が、それぞれの PR の説明にある
