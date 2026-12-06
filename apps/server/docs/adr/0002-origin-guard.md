# 0002 Origin の確かめを自分で持つ

## 状況

`Origin` のあるループバックでない要求を 403 で断る（`Origin` のない要求は断らない）。`mcp` のライブラリにも DNS rebinding の保護（`Origin` と `Host` の確かめ）があるが、`Origin` を `http://127.0.0.1:*` のように「ポートつき」でしか認めず、ポートのない `http://127.0.0.1` や `https://localhost` を断る。

## 決めたこと

* ライブラリの保護は切り（`enable_dns_rebinding_protection=False`）、`browser_guard.py` の ASGI のミドルウェアで `Origin` だけを確かめる。形は `http` か `https`・ホストが `127.0.0.1`・`localhost`・`[::1]`・ポートは任意・パスなし
* `Origin` のヘッダーが複数あれば、すべてがループバックのときだけ通す
* `Host` は確かめない。待ち受けが `127.0.0.1` だけで、ブラウザからの呼び出しは `Origin` で断れるため

## 結果

ライブラリが持つ `Host` の確かめがなくなる。`Content-Type` の確かめ（`application/json`）は、ライブラリの保護とは別に残る。
