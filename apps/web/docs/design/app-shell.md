# 画面の土台

どの画面も、同じオリジンの qata-server を呼び、応答を一つの処理で判別して画面に渡す。開発のときだけ、Vite の開発サーバーが間で中継する。

仕様書：docs/spec/web/open.md
関わる契約：contracts/qata-server/openapi.yaml、contracts/schemas/problem.schema.json

## 読み込みのやり取り（シーケンス図）

画面を開いて読み込めるまで（`APP-SEQ-01`）：

```mermaid
sequenceDiagram
    participant B as ブラウザ（画面）
    participant S as qata-server

    B->>S: GET /（画面の入口）
    S-->>B: index.html
    B->>S: GET /assets/...（同じオリジンのファイルだけ）
    B->>S: GET /api/procedures（同じオリジン）
    S-->>B: 200 一覧の JSON
```

読み込みに失敗して読み直す（`APP-SEQ-02`）：

```mermaid
sequenceDiagram
    participant U as 利用する人
    participant B as ブラウザ（画面）
    participant S as qata-server

    B->>S: GET /api/procedures
    S-->>B: Problem・読めない応答・応答なし
    Note over B: 自動で呼び直さず、失敗と「読み直す」を出す
    U->>B: 読み直す
    B->>S: GET /api/procedures
```

## 応答の判別（デシジョンテーブル）

「本文が合う」は、2xx では画面が使うフィールドがそろうこと（消すは本文でなく `204`）、2xx 以外では Problem（文字の `code` を持つ object）であること。

| 番号       | 応答があるか | 2xx か | 本文が合うか | 判別の結果                           |
| ---------- | ------------ | ------ | ------------ | ------------------------------------ |
| APP-RES-04 | ない         | —      | —            | 返らなかった                         |
| APP-RES-01 | ある         | はい   | はい         | 成功                                 |
| APP-RES-06 | ある         | はい   | いいえ       | 読めない応答                         |
| APP-RES-02 | ある         | いいえ | はい         | エラー（`code` と、あれば `detail`） |
| APP-RES-03 | ある         | いいえ | いいえ       | 読めない応答                         |

## 開発の中継で送る Origin（デシジョンテーブル）

`npm run dev` の開発サーバーだけの処理。「自身のオリジン」は `http://` ＋ そのリクエストの `Host`。

| 番号       | `Origin` があるか | 自身のオリジンと同じか | 中継で送る `Origin`                |
| ---------- | ----------------- | ---------------------- | ---------------------------------- |
| APP-DEV-01 | ある              | はい                   | 中継先のオリジンに付け替える       |
| APP-DEV-02 | ある              | いいえ                 | 付け替えない（qata-server が断る） |
| APP-DEV-03 | ない              | —                      | 付けない                           |

## 未決

なし
