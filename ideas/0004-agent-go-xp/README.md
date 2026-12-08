# 0004 qata-agent を Go で作り直し、Windows XP と Windows 10・11 で共通の一本にする

## 目的

qata-agent を、Windows XP と Windows 10・11 の両方で動く一本に作り直す。

* 今の qata-agent（`apps/agent`。Python 3.12・FastAPI・pywinauto・Pillow）は、XP で動かない。XP をサポートする Go は 1.10 が最後なので、Go 1.10 で作り直す
* 作り直すときに、qata-agent を薄くする（機能の数を減らす）。残すのは、端末の上でしか実行できない基本の操作だけにする（下の「qata-agent の機能」）
* ゴールは、Go 版が、契約（[contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml)）の残す機能をすべて `POST /call` で受け、Python 版を消して置き換えたところ（ステップの並びのステップ 10）
* 動作確認は、アイディア [0003](../0003-agent-remote-operation/) と同じく、qata-agent の `POST /call` に HTTP のリクエストを直接送って行う

アイディア 0003（qata-agent を HTTP のリクエストで遠隔から操作する）は閉じない。0003 で作った機能のうち残すものは、このアイディアで Go に移す。0003 の残りの段（同時の呼び出しのルール・テストするアプリ・シナリオ・認証など）は、このアイディアの後に Go 版の上で作る（0003 の steps.md）。

## 言葉

| 言葉 | 意味 |
| --- | --- |
| Python 版 | 今の qata-agent（`apps/agent`）。Python 3.12 で作ったもの |
| Go 版 | このアイディアで作る qata-agent。Go 1.10 で作る。同じソースから 32 ビットと 64 ビットの実行ファイルを作り、XP と Windows 10・11 で動かす |
| `POST /call`・機能・ディスパッチャー | アイディア 0003 の「言葉」と同じ |

## こうなっていたい姿

### 一本の qata-agent

* qata-agent は一本にする。XP 用の qata-agent を別に足さない。Go 版ができたら、Python 版は git のタグで残してから消して置き換える（ステップ 10）
* Go 版は、XP にない Windows の API に頼らない。今の Python 版で当たるのは次のもの（どれも、Go 版では使わないか、ある OS でだけ使い、ない OS でも同じ振る舞いになるようにする）
  * InjectTouchInput・InitializeTouchInjection（Windows 8 から）：一点を押すのをマウスの左クリックにするので使わない
  * SetThreadDpiAwarenessContext（Windows 10 1607 から）：スクリーンショットとクリックの座標をそろえるのに使っていた
  * FindFirstFileExW の FindExInfoBasic と FIND_FIRST_EX_LARGE_FETCH（Windows 7 から）：フォルダの一覧を外すので使わない
  * ジョブオブジェクトの入れ子（Windows 8 から）：コマンドの子孫を止めるのに使っていた
* 配る実行ファイルは、同じソースから 32 ビットと 64 ビットの両方をビルドする。64 ビットの Windows の上の 32 ビットのプロセスは、System32 とレジストリの一部がリダイレクトされ、`run_command` で呼ぶ `reg` などの結果が Python 版と変わるため。どちらをどの OS に配るかは、ステップ 1 の要件で書く
* XP で動くかは、確かめないまま進める。XP の VM は用意できないので、区切りの確かめは Windows 10・11 の上で行い、XP の上での確かめは制限事項にする（スキル hold-or-stack の「バックログに入れるもの」の制限事項）

### qata-agent のエンドポイント

* エンドポイントは、今までどおり `POST /call` 一つ。契約 [contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml) を基にし、Go 版も同じ要求に同じ応答を返す
* 機能を外すことと、一点を押す機能をマウスの左クリックにして名前を変えることは、契約の変更として扱う（下の「契約の変更」）

### qata-agent の機能

Go 版に残す機能。どれも、Python 版で契約にある振る舞いのまま移す（クリックだけ、送り方と名前を変える）。

| 機能 | 契約の機能の名前 | 中身 |
| --- | --- | --- |
| スクリーンショット | `take_screenshot` | 仮想画面を一枚撮って返す。`save_path` を渡したときは、端末のファイルにも書く |
| キー | `press_key`・`press_keys` | キーを一つ押す。キーを同時押しする |
| クリック | `click_point`（今の `tap_point` を改名） | 画面の一点を、マウスの左クリック（SendInput）で押す。Windows 10・11 でもマウスで送る |
| コマンド | `run_command` | コマンドを実行し、終わるのを待って、終了コードと出力を返す |
| ファイル | `read_file`・`write_file` | ファイルを読む・書く（文字コードを渡せる） |

### 契約の変更

契約を直すのはリード。何をいつ main に入れるかは、リードが決める。

* `list_directory` と `get_file_info` を、契約から外す。ステップ 1 を始める前に main に入れる（仮。下の「前提」）。Go 版は 1 から、二つを知らない機能の名前として断る
* `tap_point` を、Windows のタッチの入力ではなく、マウスの左クリックとして送る形にし、振る舞いに合わせて名前を変える。機能の名前は `click_point`、エラーの code は `touch_input_failed` を `mouse_input_failed` にする。既存の受け渡しを壊す変更なので、どう変えるかをステップ 6 の要件の「契約」の節に書き、いつ main に入れるかはリードが決める

## やらないこと

* `list_directory`・`get_file_info` の代わりの機能。qata-agent にも qata-server にも作らない。要るときは、テストを書く人が `run_command` で `cmd /c dir` などを呼ぶ
* タッチの入力（InjectTouchInput）。Windows 10・11 でも使わない
* アイディア 0003 の残りの段（同時の呼び出しのルール・コマンドの後半・テストするアプリ・シナリオ・記録・認証など）。0003 で、Go 版の上で作る
* take_screenshot で画像を返さないこと（`return_image`）。このアイディアの外で扱う
* qata-server・qata-web

## 前提

* Go 版の決まりと CI（lint・型・テスト・アプリの構造・`apps/agent/CLAUDE.md`・スキル worker-flow の coding-rules）は、リードが Go 用に作り直す。ステップ 1 を始める前に、main に入っていること
* Go 版をどのフォルダに置くか（Python 版を消すまで並べて置くか）も、リードが決める
* 契約から `list_directory`・`get_file_info` を外すのも、ステップ 1 を始める前に main に入っていること（仮）。Go 版が 1 から契約のとおりに二つを断れるようにするため
* 契約から二つを外すのと同じ時に、Python 版からも二つの機能（コード・テスト・仕様書のページ・設計の図や表）を外す。Python 版のテストは契約のスキーマを読むので、契約だけを外すと CI が落ちるため。`apps/agent/` と `docs/spec/agent/` を直すのは qata-agent の作業者で、リードが指示のファイルで振る。外した後は、Python 版も二つを知らない機能の名前として断る
* ステップ 10 で Python 版を消す前に、リードが Python 版の最後の状態に git のタグ（`archive/agent-python-<日付>`）を付けて残す。タグを付けるのはリードの仕事で、ステップの外
* Go 1.10 にはモジュールがない（1.11 から）、cp932 の変換は標準ライブラリにない、といった制約は、作業者が設計で扱う。ステップには、新しい軸になるときだけ出す

## 人と決めたこと（2026-12-08、リードのまとめ）

リードが人と話して決めたことを、リードがまとめたもの。人の言い方は写さず、決めたことだけを書く。

| 決めたこと | このアイディアで受けるところ |
| --- | --- |
| XP 用の qata-agent を別に足さず、XP と Windows 10・11 で共通の一本にする | 「一本の qata-agent」 |
| 言語は Go 1.10 | 「目的」 |
| qata-agent を薄くする（機能の数を減らす）。残すのは、スクリーンショット（`save_path` を含む）・キーを一つ押す・キーの同時押し・クリック・`run_command`・`read_file`・`write_file` | 「qata-agent の機能」、ステップ 2〜9 |
| タップ（`tap_point`）は、マウスの左クリック（SendInput）で作る。共通の一本なので、Windows 10・11 でもマウスで送る。InjectTouchInput は使わない | 「qata-agent の機能」「契約の変更」、ステップ 6 |
| 配る実行ファイルは、同じソースから 32 ビットと 64 ビットの両方をビルドする | 「言葉」の Go 版、「一本の qata-agent」、ステップ 1 |
| 一点を押す機能は、振る舞いに合わせて名前を変える。機能の名前は `click_point`、エラーの code は `touch_input_failed` に代えて `mouse_input_failed`（名前はリードが決めた）。契約の変更として扱う | 「qata-agent の機能」「契約の変更」、ステップ 6 |
| XP の VM は用意しない。区切りは Windows 10・11 の上で確かめる。XP で動くかは確かめないまま進め、制限事項として残す | 「一本の qata-agent」、steps.md の「XP の上での確かめ」 |
| Python 版は消してよい。消す前に、リードが Python 版の最後の状態に git のタグ（`archive/agent-python-<日付>`）を付けて残す。区切りは Windows 10・11 の上で確かめ、三つ目の区切りの後にステップ 10 で置き換える | 「目的」「一本の qata-agent」「前提」、ステップ 10 |
| `list_directory` と `get_file_info` は外す。代わりの機能は qata-agent にも qata-server にも作らない。要るときは、テストを書く人が `run_command` で `cmd /c dir` などを呼ぶ | 「契約の変更」「やらないこと」 |

### リードの読み（PR で人が確かめる）

| 読み | このアイディアで受けるところ |
| --- | --- |
| エンドポイントは `POST /call` 一つのまま。契約を基にし、機能を外すことは、契約の変更として扱う | 「qata-agent のエンドポイント」「契約の変更」 |
| XP にない API には頼らない | 「一本の qata-agent」 |
| 決まりと CI の作り直しは、リードの仕事なのでステップに入れない | 「前提」 |
| `take_screenshot` の `return_image`（まだ main に入っていない）は、このアイディアの外 | 「やらないこと」 |
