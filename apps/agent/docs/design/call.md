# POST /call とディスパッチャー

エンドポイント `POST /call` が呼び出し（機能の名前と引数）を受けて確かめ、ディスパッチャー一か所を通して、登録の表から引いた機能を実行する。機能は、ディスパッチャーを通らずに呼ばれない。

仕様書：docs/spec/agent/api.md、docs/spec/agent/call.md
関わる契約：contracts/qata-agent/openapi.yaml

## やり取り（シーケンス図）

番号：`CALL-SEQ-01`（実行できる）、`CALL-SEQ-02`（確かめで断る）、`CALL-SEQ-03`（機能が契約のコードのエラーで終わる）、`CALL-SEQ-04`（予期しない例外）

```mermaid
sequenceDiagram
    participant C as 呼び出し元
    participant E as POST /call
    participant D as ディスパッチャー
    participant F as 機能

    C->>E: POST /call
    alt CALL-SEQ-01 実行できる
        E->>D: 機能の名前と引数
        D->>D: 機能の名前をログに一行出す
        D->>F: 検証済みの引数
        F-->>D: 結果
        D-->>E: 結果
        E-->>C: 200 {"result": ...}
    else CALL-SEQ-02 確かめで断る
        E-->>C: 4xx problem（CALL-RULE の最初に当たった code）
    else CALL-SEQ-03 機能が契約のコードのエラーで終わる
        E->>D: 機能の名前と引数
        D->>F: 検証済みの引数
        F-->>D: 例外（code を持つ）
        E-->>C: problem（その code）
    else CALL-SEQ-04 予期しない例外
        E->>D: 機能の名前と引数
        D->>F: 検証済みの引数
        F-->>D: 例外
        E-->>C: 500 problem（internal_error。中の様子は載せない）
    end
```

* ディスパッチャーは、機能の名前の検証（`CALL-RULE-05`）と引数の検証（`CALL-RULE-06`）も受け持つ。断った呼び出しでは、機能の名前のログを出さず、機能を呼ばない
* ディスパッチャーは状態を持たない。実行中の呼び出しがあるときに次の呼び出しをどうするかは決めない

## 確かめる順（デシジョンテーブル）

条件は一行に一つ。上の行から順に確かめ、最初に当たった行で終える（以降は確かめない）。

| 番号 | 条件 | 当たったときの結果 |
| --- | --- | --- |
| CALL-RULE-01 | `Origin` のヘッダーがある（値は見ない） | 403 `origin_not_allowed`。本文を読まない |
| CALL-RULE-02 | `Content-Type` のメディアタイプが `application/json` でない（ヘッダーがないときも）。大文字小文字は区別せず、パラメーターは見ない | 415 `unsupported_media_type`。本文を読まない |
| CALL-RULE-03 | 本文が上限（16 MiB）を超える | 400 `invalid_request` |
| CALL-RULE-04 | 本文が呼び出しの形に合わない（JSON として読めない・object でない・`function` がない・文字でない・`arguments` が object でない・ほかの欄がある） | 400 `invalid_request` |
| CALL-RULE-05 | `function` が登録の表にない | 404 `unknown_function` |
| CALL-RULE-06 | `arguments`（省いたら `{}`）が、その機能の引数の形に合わない | 400 `invalid_arguments` |
| CALL-RULE-07 | どれにも当たらない | 機能を実行し、結果を 200 で返す |

## 未決

なし
