# レポート 3：テスト設計

> 見本：要件 0014 の qata-agent。中身は確かめていない紙の上の例で、形だけを見る。場面の番号（CALL-DT・SHOT-DT・SESS-DT・BOOT）は、設計の図や表があればこう付く、という仮の番号。テストの番号（U・I・K・M）も仮。リンクの `<owner>` と `<commit>` は、書くときに埋める。

---

## 単体

Windows と HTTP を差し替える。

下の層から並べる：④ Windows の層 → ③ 機能 → ② ディスパッチャー → ① 入口 → 起動。番号と部品の名前は 2 枚目の「全体の流れ」のもの。

### テーマ 1：Windows の値から画面の状態を見分ける

層：④ Windows の層（`windows/session`）
対応：[表 B の SESS-DT](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/session.md#sess-dt)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| SESS-DT-01 ユーザー名が空 → ログオフ中 | U1 | |
| SESS-DT-02 接続の状態が `WTSActive` でない → 非アクティブ | U2 | |
| SESS-DT-03 `WTSActive` で、ロックの印あり → ロック中 | U3 | |
| SESS-DT-04 `WTSActive` で、ロックの印なし → 使える | U4 | |
| SESS-DT-05 値が読めない → 取得できない | U5 | |

### テーマ 2：モニターの値から仮想スクリーンの範囲を求める

層：④ Windows の層（`windows/screen`）
対応：なし

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| モニターが一つ → その画面の四角 | U6 | |
| プライマリの左や上にモニターがある → 左上が負の座標 | U7 | |
| 拡大率が 100% でない → 縮めない物理ピクセル | U8 | |

### テーマ 3：画面の状態と撮る処理の結果の組み合わせごとのスクリーンショットの結果

層：③ 機能
対応：[表 A の SHOT-DT](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/screenshot.md#shot-dt)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| SHOT-DT-01 使える → 撮る → PNG | U9 | |
| SHOT-DT-02 撮った後にロック → 画像を捨てて `screen_unavailable` | U10 | |
| SHOT-DT-03 撮った後の状態を取得できない → 画像を返す（仕様書の制約事項とリスク） | U29 | |
| SHOT-DT-04 撮る処理が例外 → `screenshot_failed` | U11 | |
| SHOT-DT-05 使えない（ロック中・非アクティブ・ログオフ中）→ `screen_unavailable`。撮る処理は呼ばれない | U12 | |
| SHOT-DT-06 撮る前の問い合わせで取得できない | U13 | 結果は未決 |
| 撮った画像をファイルに書かない | U14 | |

### テーマ 4：一か所からの機能の呼び出し

層：② ディスパッチャー
対応：なし。[要件 0014 の「決まったこと」](https://github.com/<owner>/qata/blob/<commit>/requirements/0014-agent-call-screenshot/qata-agent.md#決まったこと)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| 受けた呼び出しは、名前の機能に引数を渡して実行し、名前をログに一行出す | U15 | |
| arguments を省いたら空の object と同じ | U16 | |
| 知らない名前・引数の形の誤り → 機能が呼ばれず、ログも出ない | U17 | |
| 機能の予期しない例外 → `internal_error`。スタックとファイルの場所を出さない | U18 | |

### テーマ 5：確かめる順による受け付けと断り

層：① 入口（`POST /call`）。確かめる順は ② ディスパッチャーの断りまで通して見る
対応：[CALL-DT](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/call.md#call-dt)、[契約の「確かめる順」](https://github.com/<owner>/qata/blob/<commit>/contracts/qata-agent/openapi.yaml)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| CALL-DT-01 `POST /call` 以外のパス・メソッド → 404 か 405、何も実行しない（受け入れ条件 4） | — | 結合のテーマ 3（I5）で、本物の HTTP の振り分けで確かめる |
| CALL-DT-02 Origin あり → 403 `origin_not_allowed`（ループバックの Origin も） | U19 | |
| CALL-DT-03 Content-Type が JSON でない・ない → 415 `unsupported_media_type`（大文字小文字・charset は見ない） | U20 | |
| CALL-DT-04 本文が Call の形でない → 400 `invalid_request` | U21 | |
| CALL-DT-05 知らない機能の名前 → 404 `unknown_function` | U22 | |
| CALL-DT-06 引数の形の誤り → 400 `invalid_arguments` | U23 | |
| CALL-DT-07 機能のエラー → 機能ごとの `code` と状態コード（409・500） | U25 | |
| CALL-DT-08 どれにも当たらない → 機能の結果を 200 で返し、機能名をログに一行出す | U15 | |
| CALL-DT-09 本文の大きさの上限を超える | — | 断り方を仮に決めていない（要件の「任せること」） |
| 確かめる順：二つ以上に当たる → 先の一つだけ返す | U24 | |

### テーマ 6：起動の引数と、待ち受けの失敗

層：起動
対応：[BOOT](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/boot.md#boot)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| BOOT-01 ポートの引数を省く → 8101 | U26 | |
| BOOT-02 ポートの引数を渡す → そのポート | U27 | |
| BOOT-03 ポートが使われている・権限で使えない → 理由を一行出し、0 でない終了コード | U28 | |

---

## 結合

対話できるデスクトップが要る。

### テーマ 1：画面の状態の見分け

結合：`windows/session` と Windows の API
対応：[表 B の SESS-DT-04](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/session.md#sess-dt)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| ロックしていない本物の端末で「使える」になる | I1 | |

### テーマ 2：仮想スクリーンの一枚の撮影

結合：`windows/screen` と Windows の API
対応：[表 A の SHOT-DT-01](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/screenshot.md#shot-dt)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| 画像の大きさが、拡大率で縮めない仮想スクリーンの物理ピクセルと同じ | I2 | |
| PNG として読める | I3 | |
| 左上が仮想スクリーンの左上（負の座標のモニター） | — | CI の端末はモニターが一つ。求め方は単体のテーマ 2、本物は手へ |

### テーマ 3：外から届く要求の受け付けと断り

結合：起動 と ① 入口 と HTTP のソケット
対応：[BOOT](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/boot.md#boot)、[CALL-DT](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/call.md#call-dt)、[契約の「待ち受け」](https://github.com/<owner>/qata/blob/<commit>/contracts/qata-agent/openapi.yaml)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| 127.0.0.1 だけで待ち受ける | I4 | |
| CALL-DT-01 ほかのパス・メソッド → 404 か 405、何も実行しない | I5 | |
| 本物のソケットで、ほかのプロセスが使っているポートに黙って入らない | I6 | |

### テーマ 4：呼び出しからスクリーンショットまでの通し

結合：① 入口 と ② ディスパッチャー と ③ 機能（スクリーンショット） と ④ Windows の層 と Windows の API
対応：[表 A の SHOT-DT-01](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/screenshot.md#shot-dt)、[CALL-DT](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/call.md#call-dt)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| HTTP で `take_screenshot` を呼ぶ → 200、PNG | I7 | |

---

## 契約

### テーマ 1：応答の形

対応：[契約](https://github.com/<owner>/qata/blob/<commit>/contracts/qata-agent/openapi.yaml)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| 成功の応答の JSON（Image・`image/png`） | K1 | |
| 断るときの Problem Details と `code`・状態コードの組（一覧の 8 行） | K2 | |

---

## 手動（実機）

### テーマ 1：受け入れ条件と、自動では作れない画面の状態

対応：[要件 0014 の受け入れ条件](https://github.com/<owner>/qata/blob/<commit>/requirements/0014-agent-call-screenshot/README.md#受け入れ条件)、[表 B](https://github.com/<owner>/qata/blob/<commit>/apps/agent/docs/design/session.md#sess-dt)

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| Win+L でロック → `screen_unavailable` | M1 | |
| ユーザーの切り替え → `screen_unavailable` | M2 | |
| リモートデスクトップの切断 → `screen_unavailable` | M3 | |
| ログオフ中 | — | 手では確かめられない（ログオフするとプロセスが終わる） |

### テーマ 2：モニターの並びと拡大率

対応：なし。単体のテーマ 2 の本物

| 場面 | テスト | 確かめていない理由 |
| --- | --- | --- |
| プライマリの左にモニターがある → 画像の左上が仮想スクリーンの左上 | M4 | |
| 拡大率 150% → 画像が縮まない | M5 | |

---

## カバレッジ

| 層 | 行のカバレッジ | 通っていない主な行 |
| --- | --- | --- |
| ④ Windows の層 | （見本では測っていない） | |
| ③ 機能 | | |
| ② ディスパッチャー | | |
| ① 入口 | | |
| 起動 | | |
