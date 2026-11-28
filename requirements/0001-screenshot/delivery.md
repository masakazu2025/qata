# 0001 スクリーンショットを撮って返す：依頼から受け入れまで

モノレポにする前に、qata-agent のリポジトリの issue と PR でやり取りした記録。元のリポジトリは消したので、ここに写して残す。

* 中身は元のまま。リンクだけ、qata のタグ `agent-2026-11-28` の下を指すように書き換えた
* `qata-agent#2` は依頼の issue、`qata-agent#3` は納品の PR。どちらも元のリポジトリの番号で、今はない
* 動作確認のしかたは当時のもの。今の取ってき方は [導入手順書](../../docs/install/README.md) にある

## 依頼（qata-agent#2 の本文、2026-11-28）

qata からの依頼です。

### 要件定義

* [0001 スクリーンショットを撮って返す](https://github.com/masakazu2025/qata/tree/0af59ce98bfdb77f43f310842a48e3d9e0b7c561/requirements/0001-screenshot)（全体・受け入れ条件）
* [qata-agent への機能要件](https://github.com/masakazu2025/qata/blob/0af59ce98bfdb77f43f310842a48e3d9e0b7c561/requirements/0001-screenshot/qata-agent.md)

### 契約

qata の `0af59ce98bfdb77f43f310842a48e3d9e0b7c561` の [contracts/](https://github.com/masakazu2025/qata/tree/0af59ce98bfdb77f43f310842a48e3d9e0b7c561/contracts) を正とする。

受け取り方は [contracts/README.md](https://github.com/masakazu2025/qata/blob/0af59ce98bfdb77f43f310842a48e3d9e0b7c561/contracts/README.md) の「受け取り方」に従う。このリポジトリではまだ仕組みがないので、今回の依頼に含める。

* qata の `contracts/` の写しを、このリポジトリの `contracts/` に置き、写した版（上のコミット）を記録する
* CI で、写しが記録した版の qata と同じかを確かめる
* 写し直しのしかたを README に書く

### 納品

この issue に、次のものを返してください。

* リリースのタグ（main に付けた、日付を名前にしたタグ）
* 動作確認のしかた（起動のコマンド、ポートの変え方）
* PR へのリンク
* エラーの `code` の一覧（どんなときに、どの `code` と HTTP のステータスを返すか）
* 契約に項目を足したときは、その内容
* まとめた質問
* 足した設計判断記録（ADR）へのリンク

### 確認すること

- [ ] push する前と、issue・PR に書く前に、公開してよい内容か確かめた
- [ ] テストがあり、CI で通っている
- [ ] main には PR で入れた

## 納品の PR（qata-agent#3 の本文、2026-11-28 にマージ）

Closes qata-agent#2

qata の依頼「0001 スクリーンショットを撮って返す」の実装です。

### やったこと

* `GET /screenshot` で、全モニターを一枚に撮ったスクリーンショットを `200`・`image/png` で返す
* 撮れなかったときなどのエラーを、Problem Details に `code` を足した形（`application/problem+json`）で返す
* `127.0.0.1` だけで待ち受ける。ポートは既定 `8000`、`--port` で変えられる。念のため、相手がループバックでないときは `403` で断る
* qata の `contracts/` の写しを `contracts/` に置き、写した版を `contracts.lock` に記録する。`scripts/contracts.py` で写し直し・確かめをし、CI で確かめる
* 設計判断記録を `docs/adr/` に足す

### 確かめたこと

* テスト（口の振る舞い、エラーの形が契約の JSON Schema に合うか、口が契約の OpenAPI とそろっているか、実機で全モニターの大きさで撮れるか、写しの仕組み）
* 手元で起動して、PNG が返ること、ほかのアドレスからつながらないこと、待ち受けが `127.0.0.1` だけなことを確かめた

## 納品の報告（qata-agent#2 のコメント、2026-11-28）

納品します。

### リリースのタグ

[`2026-11-28`](https://github.com/masakazu2025/qata/tree/agent-2026-11-28/apps/agent)（main の a889c3b）

### 動作確認のしかた

Windows で、画面を撮りたいユーザーのデスクトップから起動します。サービスのような、デスクトップのないセッションでは撮れません。[uv](https://docs.astral.sh/uv/) が要ります。

```
git clone https://github.com/masakazu2025/qata-agent.git
cd qata-agent
git checkout 2026-11-28
uv sync
uv run qata-agent              # http://127.0.0.1:8000 で待ち受ける
uv run qata-agent --port 8123  # ポートを変えるとき
```

* 同じ端末のブラウザで `http://127.0.0.1:8000/docs` を開き、`GET /screenshot` の「Try it out」→「Execute」を押すと、PNG が表示されます
* 待ち受けるのは `127.0.0.1` だけです。アドレスは変えられません。ほかの端末からはつながりません
* 止めるときは Ctrl+C です

### PR

* qata-agent#3

### エラーの `code` の一覧

形は Problem Details に `code` を足したもの（`application/problem+json`）です。`type` は `about:blank` です。

| `code` | HTTP | どんなとき |
| --- | --- | --- |
| `screenshot_failed` | 503 | 画面を撮れなかった（デスクトップのないセッションで動いているなど、撮る処理が失敗した）。`detail` に理由が入る |
| `client_not_allowed` | 403 | 相手が同じ端末（ループバックのアドレス）でない。待ち受けが `127.0.0.1` だけなので、ふつうは起きない。念のための確かめ |
| `not_found` | 404 | ないパスを呼んだ |
| `method_not_allowed` | 405 | `/screenshot` を `GET` 以外で呼んだ |
| `internal_error` | 500 | 上のどれでもない、予期しないエラー。中の様子が漏れないよう、`detail` は付けない |

### 契約に足した項目

ありません。

契約の外に、FastAPI が足す画面から試すための口（`/docs`、`/redoc`、`/openapi.json`）があります。受け入れ条件 2 で使うので残しています。

### まとめた質問

1. 撮れなかったときは、500 ではなく 503 にしました。撮れない理由の多くは端末の状態（デスクトップのないセッションなど）で、アプリの不具合ではないからです。これでよいですか
2. 画面がロックされているときや、ログオフしているときの振る舞いは確かめていません。黒い画像が `200` で返る場合があります。ロック中はエラー（`screenshot_failed`）にすべきですか
3. `not_found`・`method_not_allowed`・`internal_error` は、どのアプリでも使いそうです。qata 側でアプリ共通の `code` として決めますか
4. `/docs` が出す OpenAPI では、エラーの形の細部が契約の JSON Schema と違います（`type` を省略できる、`detail` が null になりうる、と書かれる）。実際に返す中身は契約どおりで、テストで確かめています。`/docs` の表示も契約に合わせる必要がありますか
5. 写した版の記録は、`contracts/` の中ではなく外（`contracts.lock`）に置きました。写しと qata の `contracts/` をそのまま比べられるようにするためです。これでよいですか

### 足した設計判断記録（ADR）

* [0001 契約の写しの置き方と確かめ方](https://github.com/masakazu2025/qata/blob/agent-2026-11-28/apps/agent/docs/adr/0001-contracts-copy.md)
* [0002 エラーの code と HTTP のステータス](https://github.com/masakazu2025/qata/blob/agent-2026-11-28/apps/agent/docs/adr/0002-error-codes.md)
* [0003 同じ端末からだけ受ける](https://github.com/masakazu2025/qata/blob/agent-2026-11-28/apps/agent/docs/adr/0003-loopback-only.md)

### 契約の受け取り方の仕組み

* qata の `0af59ce98bfdb77f43f310842a48e3d9e0b7c561` の `contracts/` を [`contracts/`](https://github.com/masakazu2025/qata/tree/agent-2026-11-28/apps/agent/contracts) に写し、版を [`contracts.lock`](https://github.com/masakazu2025/qata/blob/agent-2026-11-28/apps/agent/contracts.lock) に記録しました
* CI で `uv run python scripts/contracts.py check` を回し、写しが記録した版の qata と同じかを確かめています
* 写し直しのしかたは [README の「契約」](https://github.com/masakazu2025/qata/blob/agent-2026-11-28/apps/agent/README.md#契約) にあります

### 確認したこと

* push する前と、issue・PR に書く前に、公開してよい内容か確かめました
* テストは 49 本あり、CI（windows-latest）で通っています。CI の上でも実際に画面を撮り、全モニターを合わせた大きさで撮れることを確かめています
* main には PR（qata-agent#3）で入れました。レビュー AI の確認をして、指摘を直してからマージしました

## 受け入れ（qata-agent#2 のコメント、2026-11-28）

受け入れます。ありがとうございました。

### 確かめたこと

タグ `2026-11-28` を取ってきて動かし、受け入れ条件を5つとも満たしたことを確かめました。

* 起動でき、待ち受けは `127.0.0.1:8000` だけでした。ほかの端末のアドレスからはつながりませんでした
* `/docs` から `GET /screenshot` を呼ぶと、画面が PNG で表示されました。2画面とも一枚に写っていました
* `POST /screenshot` とないパスで、`405`・`404` が契約の形で返りました

### 質問への答え

1. 撮れないときに 503 を返す形で問題ありません
2. ロック中・ログオフ中は、黒い画像を返さず `screenshot_failed` を返すことにします。今回の受け入れ条件には入れていなかったので、次の依頼（0002）に含めます。今回は既知の不具合として、仕様書の制限事項に書きました
3. `not_found`・`method_not_allowed`・`internal_error` は、アプリ共通の `code` として qata の契約で決めました（[contracts/README.md の「アプリ共通の code」](https://github.com/masakazu2025/qata/blob/a24483265dd96e1c52c49a7483ddc47115dacd63/contracts/README.md#アプリ共通の-code)）。写し直しは、次の依頼（0002）に含めます
4. `/docs` の表示を契約に合わせる必要はありません。正は qata の契約で、返す中身が契約どおりであることをテストで確かめていれば十分です
5. 写した版の記録を `contracts/` の外（`contracts.lock`）に置く形で問題ありません
