# ログ

qata-agent のログの形と、口で入れる文脈。夜に止まった原因を、朝にログだけで追えるようにする。形と文脈の入れ方は `src/qata_agent/log.py` の一か所に置く。

関わる要件：なし（要件の外の仕事。notes/2026-11-30-coding-rules.md）
関わる契約：contracts/README.md（アプリ共通の決まり：エラーの文とログに秘密を出さない）

> 決まりの文は `.claude/skills/worker-flow/coding-rules.md` の「ログ」。秘密を出さない決まりは [errors.md](errors.md) の ERR-SECRET を正とする。

## 一件の形（決まりの表）

| 番号 | 決まり |
| --- | --- |
| LOG-FORM-01 | 一件を一行で出す。形は `<時刻> <レベル> qata-agent <ロガーの名前> <文>`。時刻は ISO 8601 で、ミリ秒とタイムゾーンまで（`2026-11-30T09:00:00.123+09:00`） |
| LOG-FORM-02 | 文の終わりの改行は落とし（uvicorn の `Exception in ASGI application` の文など）、文の中の改行は `\n` の二文字に置き換え、一件が二行に割れないようにする（撮る処理の例外の文に改行が入っていても、一行のまま） |
| LOG-FORM-03 | 文脈は、文のあとに `key=value` を空白で区切って並べる。並びは `operation`・`procedure`・`step`・`run`・`code` の順。入っていない key は出さない |
| LOG-FORM-04 | 例外のスタックを添えるときは、その一行のあとの行に続けて出す。一行目だけで、いつ・何の操作で・どのコードで止まったかが分かる |

## 文脈の入れ方（決まりの表）

| 番号 | 決まり |
| --- | --- |
| LOG-CTX-01 | 口（`GET /screenshot`）で `operation=screenshot` を入れる。口を出たら外す。中身の関数には引数で渡さない（`contextvars`） |
| LOG-CTX-02 | 撮る処理のスレッド（`qata-capture`）にも、呼んだ口の文脈を引き継ぐ。上限を過ぎた撮る処理が、口を出たあとに終わったときの警告（SHOT-WAIT-08）にも `operation` が付く |
| LOG-CTX-03 | `screenshot_failed` を返すときの警告には、`operation` と `code` を付ける |
| LOG-CTX-04 | 文脈を入れ子にすると、内側の値を足し（同じ key は内側が勝つ）、内側を出たら外側の値に戻る |
| LOG-CTX-06 | エンドポイント（`POST /key-press`）で `operation=key_press` を入れる。押す処理のスレッド（`qata-input`）にも引き継ぐ（LOG-CTX-02 と同じ） |
| LOG-CTX-07 | エンドポイント（`POST /tap`）で `operation=tap` を入れる。タップする処理のスレッド（`qata-touch`）にも引き継ぐ（LOG-CTX-02 と同じ） |
| LOG-CTX-05 | 決まった五つのほかの key を入れようとしたら、`ValueError` にする（作る側の書き違い。ログの key を増やすときは、この表と coding-rules.md を先に直す） |

## どこへ出すか（決まりの表）

| 番号 | 決まり |
| --- | --- |
| LOG-OUT-01 | 起動すると（`uv run qata-agent`）、qata-agent のログと、uvicorn のログ（待ち受けの場所・アクセスのログ・予期しない例外）を、どれも LOG-FORM の形で標準エラーに出す |
| LOG-OUT-02 | アクセスのログは、LOG-FORM の形にしたうえで、パスの `?` から後ろを外す（ERR-SECRET-01 のまま） |

## レベル（条件の組み合わせの表）

今あるログを、coding-rules.md の「ログ」のレベルに当てはめたもの。

| 番号 | 出すとき | レベル | 当てはめ |
| --- | --- | --- | --- |
| LOG-LEVEL-01 | `screenshot_failed` を返した（ERR-CAUSE-05〜10・14・15） | `warning` | 撮れなかったが、qata-agent は続けて受ける |
| LOG-LEVEL-02 | 画面の状態を調べられず、撮ってみた（SHOT-COMB-06） | `warning` | 倒して続けた。スタックを添える |
| LOG-LEVEL-03 | 上限を過ぎた撮る処理が終わった（SHOT-WAIT-08） | `warning` | 結果を捨てて続けた |
| LOG-LEVEL-05 | `invalid_request`・`input_failed` を返した（ERR-CAUSE-16〜29） | `warning` | 押せなかったが、qata-agent は続けて受ける |
| LOG-LEVEL-06 | キーを押す前と押したあと（本文を確かめたあと）。キーの名前を添える | `info` | エンドポイントでリクエストを受けたときと応答を返したとき |
| LOG-LEVEL-07 | キーを離す入力を Windows が受け付けず、押されたままのことがある（KEY-COMB-06） | `warning` | 押せなかったと返して続けた |
| LOG-LEVEL-08 | `invalid_request`・`position_out_of_screen`・`input_failed` を `POST /tap` で返した（ERR-CAUSE-30〜47） | `warning` | タップできなかったが、qata-agent は続けて受ける |
| LOG-LEVEL-09 | タップする前とあと（本文を確かめたあと）。位置を添える | `info` | エンドポイントでリクエストを受けたときと応答を返したとき |
| LOG-LEVEL-10 | 離す入力を Windows が受け付けず、触れたままのことがある（TAP-COMB-08） | `warning` | タップできなかったと返して続けた |
| LOG-LEVEL-04 | 待ち受けを始めた（BOOT-RANGE-02） | `info` | 口の始まり |

予期しない例外（ERR-CAUSE-12）は、uvicorn が `error` でスタックを添えて一回だけ出す（口の外側で出すので、qata-agent の文脈は付かない）。qata-agent の中では、出してから投げ直さない。

## 要件の段への提案

なし

## 未決

なし
