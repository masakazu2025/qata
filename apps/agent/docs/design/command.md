# コマンドの実行（run_command）

機能 `run_command` が、`cwd` が絶対パスかを確かめ、`windows/` の部品に渡す。部品は、フォルダの有無を確かめ、シェルを通さずに argv を Windows の決まりで引用して中断した状態で起こし、ジョブオブジェクトに入れてから動かす（子孫もジョブに入る）。標準入力は空で閉じ、標準出力と標準エラー出力は別のスレッドで並行して読む。機能が、出力を cp932 で文字列にして返す。引数の形の検証は、ディスパッチャー（`CALL-RULE-06`）が機能の前に済ませる。

仕様書：docs/spec/agent/functions/command.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`CMD-SEQ-01`（終わって結果を返す。終了コードが 0 以外でも成功）、`CMD-SEQ-02`（`cwd` が絶対パスでない・NUL）、`CMD-SEQ-03`（`cwd` のフォルダがない）、`CMD-SEQ-04`（`argv[0]` が見つからない）、`CMD-SEQ-05`（ほかの理由で起動できない）、`CMD-SEQ-06`（上限の時間を超える。結末は `CMD-RES` の表）、`CMD-SEQ-07`（標準入力は空で閉じる。部品の中の振る舞いで、図には出さず、実際のプロセスのテストで確かめる）、`CMD-SEQ-08`（空白・`"`・`\` を含む引数がそのまま届く。同じく部品の中）、`CMD-SEQ-09`（`argv[0]` が `.bat`・`.cmd`。`cmd.exe` を通って引数が変わるので、機能が起動せずに `invalid_arguments`。引数の形の検証と同じ層なので図には出さない）。

```mermaid
sequenceDiagram
    participant D as ディスパッチャー
    participant F as run_command
    participant W as プロセス（windows/）

    D->>F: 検証済みの argv, cwd
    alt CMD-SEQ-02 cwd が絶対パスでない・NUL
        F-->>D: invalid_path（起動しない）
    else cwd が絶対パス、または省く
        F->>W: run（argv, cwd）
        alt CMD-SEQ-03 cwd のフォルダがない
            W-->>F: フォルダでない
            F-->>D: directory_not_found
        else CMD-SEQ-04 argv[0] が見つからない
            W-->>F: 見つからない
            F-->>D: command_not_found
        else CMD-SEQ-05 ほかの理由で起動できない
            W-->>F: 入出力の誤り
            F-->>D: command_start_failed
        else CMD-SEQ-06 上限の時間を超える
            W-->>F: 時間切れ（ジョブごと止めた）
            F-->>D: command_timed_out
        else CMD-SEQ-01 終わった
            W-->>F: 終了コード・出力のバイト列・切ったか
            F-->>D: 結果（出力は cp932 で文字列にする）
        end
    end
```

## 終わり方（デシジョンテーブル）

本体が上限の時間（30 秒）内に終わるかと、本体が終わったあとにパイプを持ち続ける子孫がいるかで、返し方が決まる。

| 番号 | 本体が上限内に終わる | パイプを持ち続ける子孫 | 結果 |
| --- | --- | --- | --- |
| CMD-RES-01 | はい | いない | 終了コードと全部の出力 |
| CMD-RES-02 | はい | いる | 二本のパイプ合わせて猶予（2 秒）のあいだに読めた分の出力で返す。子孫は止めない |
| CMD-RES-03 | いいえ | いない | ジョブごと止め、`command_timed_out` |
| CMD-RES-04 | いいえ | いる | 同上。子孫もジョブに入っているので止まる |

## 出力（デシジョンテーブル）

stdout・stderr のそれぞれに当てはまる。

| 番号 | 出力が上限（1 MiB）以内 | cp932 で読める | 結果 |
| --- | --- | --- | --- |
| CMD-OUT-01 | はい | はい | そのまま文字列にする。切ったことを示す値は `false` |
| CMD-OUT-02 | いいえ | はい | 先頭の 1 MiB だけを返し、切ったことを示す値は `true`。残りは読んで捨てる（読まないと本体が詰まる） |
| CMD-OUT-03 | はい | いいえ | 読めないバイトを U+FFFD に置き換える。エラーにしない |
| CMD-OUT-04 | いいえ | いいえ | 先頭の 1 MiB（切った境目の読めないバイトを含む）を置き換えて返し、切ったことを示す値は `true` |

## 未決

なし
