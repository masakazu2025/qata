# 0001 契約の写しの置き方と確かめ方

* 状態：置き換えた（[0004 契約をルートの contracts/ から直接読む](0004-read-root-contracts.md)）
* 日付：2026-11-28

> モノレポにして、契約はルートの `contracts/` を直接読むことになった。写し（`contracts/`）・`contracts.lock`・`scripts/contracts.py` はなくした。以下は、モノレポにする前の別のリポジトリだったときの記録。

## 背景

qata の `contracts/` を正として実装する。受け取り方（qata の `contracts/README.md`）では、写しを自分の `contracts/` に置き、写した版を qata のコミットで記録し、CI で同じかを確かめる。写しは手で直さない。仕組みは各リポジトリが作る。

## 決めたこと

* 写した版は、`contracts/` の外の `contracts.lock`（TOML）に、qata のリポジトリ名とコミットの完全な SHA で記録する

* 写し直しと確かめは、`scripts/contracts.py` の `sync` と `check` で行う。どちらも GitHub のアーカイブ（`codeload.github.com` の tar.gz）をコミットの SHA で取り、`contracts/` の下だけを使う

* `check` は、ファイルの有り無しとバイト列が同じかを見る。CI で毎回回す

## 理由

* 版の記録を `contracts/` の中に置くと、写しが qata の `contracts/` と一致しなくなる。外に置けば、写しはそのまま比べられる

* SHA だけを受け付けるのは、ブランチ名やタグだと、あとから指す先が変わり、同じ記録で別の中身になりうるから

* git の submodule や subtree は、qata のリポジトリ全体を持ち込み、手順も増える。アーカイブなら標準のライブラリだけで、要るのは `contracts/` だけになる

* qata は公開のリポジトリなので、認証なしで取れる

## 影響

* `check` はネットワークにつなぐ。テスト（pytest）はネットワークを使わず、取り出しと比べ方だけを確かめる

* 改行は、このリポジトリの `.gitattributes`（LF）と qata の中身がそろっている前提で、バイト列で比べている。qata 側で CRLF のファイルが入ると、写したあとの checkout で変わって落ちうる。そのときは比べ方を見直す
