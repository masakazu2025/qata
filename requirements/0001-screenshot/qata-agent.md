# 0001 スクリーンショットを撮って返す：qata-agent への機能要件

全体は [README.md](README.md) にある。

## 機能要件

* `GET /screenshot` で、その端末の全モニターを一枚に撮ったスクリーンショットを、`200` と PNG（`image/png`）で返す

* 撮れなかったときは、Problem Details（`application/problem+json`）に `code` を足した形で返す

* `127.0.0.1` だけで待ち受ける。ポートは既定で `8000` とし、起動のときに変えられる

* 受け渡しの形は [contracts/qata-agent/openapi.yaml](../../contracts/qata-agent/openapi.yaml) を正とする

## 仮に決めて、納品のときに報告すること

* エラーの `code` の一覧（どんなときに、どの `code` と HTTP のステータスを返すか）

* 起動のしかた（コマンドと、ポートの変え方）

* 契約に項目を足したときは、その内容
