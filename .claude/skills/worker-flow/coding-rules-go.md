# コーディングの決まり（Go 版の qata-agent）

qata-agent の作業者とレビュアーだけが読む（担当の定義から指す）。ほかの作業者には読み込ませない。共通の決まりは [coding-rules.md](coding-rules.md)。リードが持ち主として直す。

qata-agent は Go 1.10 で作り直す（XP で動く実行ファイルを作れるのは Go 1.10 まで）。Python 版を消すまで（0004 のステップ 10）、同じ `apps/agent/` に並べて置く。[coding-rules.md](coding-rules.md) の節のうち Python と TS に寄ったところ（PEP 8・pyproject・`logging`・`contextvars`・例外）は、Go 版では次のとおりに読み替える。

* **確かめ方**：ビルド・テスト・書式・vet は Go 1.10 で、リポジトリの根の `bash .github/scripts/go110.sh`（`GO110` に Go 1.10 の `go` のパス）。lint は新しい Go の golangci-lint で、`apps/agent/` で `golangci-lint run ./...`（`GOOS=windows`）。CI（agent の go110・golangci）が同じものを回す
* **Go 1.10 で使えるものだけ**：モジュールはない。import のパスは `qata/agent/...`（スクリプトが一時の GOPATH に写す）。Go 1.11 から足された標準ライブラリの関数（`strings.ReplaceAll`・`os.ReadFile`・`errors.Is` など）と、ジェネリクスなどの新しい書き方は使えない。Go 1.10 のビルドが落とす
* **外のモジュールに頼らない**：標準ライブラリと `syscall` だけで作る。要るときは、入れずに報告に書く（リードが決める）
* **XP にない Windows の API に頼らない**：API は `syscall.NewLazyDLL` で引き、XP にないものを使うときは `Find()` で有無を確かめ、ない OS でも同じ振る舞いにする
* **書式と命名**：Go 1.10 の `gofmt` に合わせる（新しい `gofmt` とは文書のコメントの整え方が違う）。命名は Go のふつう（MixedCaps、パッケージは小文字の一語）。契約の欄と機能の名前は、coding-rules.md の「命名」のとおり snake_case のまま
* **lint の外し方**：`//nolint:gosec // 理由` のように、規則の名前と理由を書く（nolintlint が落とす）。`gosec` は外さない。`run_command` のように外すときは、その行だけ
* **大きさ**：数は Python と同じ `code`。テストのファイルは `*_test.go`。同じ形の並びは、表で回すテスト（table-driven）にまとめる。対話できるデスクトップの画面が要るテストは、頭で `testing.Short()` のときに飛ばす（`--short` で外せる）
* **エラー**：中身は、契約の `code` を持つ error の型を返す。panic で知らせない。契約の形に変える表は一か所（`core` の problem）。予期しない error と、入口で拾った panic は `internal_error` にする
* **ログ**：標準の `log` で、一件を一行（形と `key=value` の並びは [coding-rules.md](coding-rules.md) の「ログ」と同じ）。文脈は、入口で作った値を引数（`context.Context` か、文脈の型）で渡す。ログの形は一つのパッケージに置く
