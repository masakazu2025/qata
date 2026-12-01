# 指示：利用手順書を、ツールごとのファイルに分ける（2026-12-02）

要件の外の仕事。利用手順書（`docs/usage/README.md`）は、要件ごとに節を足してきたので、ツールが十になって読みにくくなった（人の言葉：「usageは、ツールごとにわかれていないと、もう読みにくいな」）。ツールごとのファイルに分ける。中身（手順・例・エラー）は今のまま移し、足したり削ったりしない。

## 分け方

* `docs/usage/README.md` は目次にする。初めに一度だけ要る準備（qata-agent と qata-server を起動し、Claude Code に qata-server を登録する。導入手順書へのリンク）と、ツールの表（ツールの名前・何をするか・ファイルへのリンク）を置く。表は、画面を見る・操作する・手順の順に並べる
* Claude Code から呼ぶツール（qata-server の MCP のツール）は、一つにつき一つのファイル：`docs/usage/tools/<ツールの名前>.md`（例：`docs/usage/tools/press_key.md`）。今あるツールは十（`take_screenshot`・`press_key`・`tap_screen`・`create_procedure`・`list_procedures`・`get_procedure`・`update_procedure`・`rename_procedure`・`delete_procedure`・`run_procedure`）
* ツールのファイルは同じ節の並びにする：何をするか／前の準備（README の準備と違うものだけ）／Claude Code への頼み方と呼ばれ方（今の例を移す）／返るもの／よくあるエラー（今の文から移す）／関係するツール。今の文にない節は、空にせず省く
* 手順のツール七つで共通の説明（手順とは何か、手順の形は仕様書にあること）は、`create_procedure.md` に置き、ほかの六つからはそこを指す
* qata-agent を直に呼ぶ使い方（ブラウザやコマンドで撮る・キーを押す・タップする）は、`docs/usage/agent.md` にまとめる。Claude Code を使わない人向けの、試すための使い方として、目次では表の下に分けて置く
* ほかの製品ドキュメント（仕様書・導入手順書）から利用手順書の節を指しているリンクは、新しいファイルに直す

## あわせて直すもの

* 用語集 `docs/glossary/domain.md` の「レビュアー」の行：決まりのレビュアー（qata-rules-reviewer）は「決まり全体を見る」のではなく、渡された範囲（差分・材料・全体）で決まりを見る（ルートの CLAUDE.md の「役割」）

## 出し方

* ブランチは `docs/usage-split`。PR の説明に、一行 `指示：notes/2026-12-02-usage-split.md` を書く。issue は閉じない（要件の外の仕事）
* 後の要件でツールを足すときは、ツールのファイルを一つ足し、目次の表に一行足す。この決まりを、製品ドキュメントの作業者の定義に足すかは、リードが決める（報告に、足すとよいかを一行で書く）
