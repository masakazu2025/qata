# 画面のファイルを配る

qata-web をビルドしてできるファイル（チェックアウトしたリポジトリの `apps/web/dist`）を、`/` から配る。接続元と `Host` の確かめ（[browser-guard.md](browser-guard.md)）の後。

関わる要件：0010（requirements/0010-web-view-run/qata-server.md）
関わる契約：contracts/README.md（アプリ共通の code）

コード：`src/qata_server/web_files.py`、`src/qata_server/__main__.py`（場所を渡す）
テスト：`tests/test_web_files.py`

## どのパスで何を返すか（条件の組み合わせの表）

パスは、パーセントデコードした後のもの。ファイルは、`dist` の中にある名前と一文字も違わないものだけを配る（[ADR 0021](../adr/0021-browser-guard-and-web-files.md)）。

| 番号 | 状況 | 結果 |
| --- | --- | --- |
| WEB-PATH-01 | `/` | `index.html` を `200` |
| WEB-PATH-02 | `dist` にあるファイルのパス（`/index.html`・`/assets/app.js`） | そのファイルを `200` |
| WEB-PATH-03 | ないパス | `404` `not_found`（`index.html` に読み替えない） |
| WEB-PATH-04 | フォルダのパス（`/assets`・`/assets/`）・ファイルの末尾に `/` | `404` |
| WEB-PATH-05 | `dist` の外を指す書き方（`..`・`%2e%2e`・`\`・ドライブ名） | `404` |
| WEB-PATH-06 | 大文字と小文字が違う・末尾の点や空白・`::$DATA`（Windows がファイルとして開く別の書き方） | `404` |
| WEB-PATH-07 | あるファイルに `HEAD` | `200`、ヘッダーだけ |
| WEB-PATH-08 | あるファイル（`/` も）に、`GET`・`HEAD` でないメソッド | `405` `method_not_allowed`、`Allow` は `GET, HEAD` |
| WEB-PATH-09 | ないパスに、どのメソッドでも | `404` |
| WEB-PATH-10 | `/api/` の下（`dist` に `api` というフォルダがあっても） | 画面のファイルは配らない（[rest-api.md](rest-api.md) のとおり） |
| WEB-PATH-11 | 問い合わせの文字列が付く（`/index.html?x=1`） | 付かないときと同じ |

## 画面のファイルがあるか（条件の組み合わせの表）

| 番号 | 状況 | 起動 | `/` | 起動のときのログ |
| --- | --- | --- | --- | --- |
| WEB-STATE-01 | `dist` がない | 起動し、MCP と REST は使える | `404` `not_found` | warning「画面のファイル（apps/web/dist）がない。apps/web で npm run build する」（絶対パスは出さない） |
| WEB-STATE-02 | `dist` はあるが `index.html` がない | 同じ | `404` | 同じ warning |
| WEB-STATE-03 | `index.html` がある | 起動する | `200` | warning を出さない |
| WEB-STATE-04 | 起動の後でビルドした・ビルドし直した | そのまま | 起動し直さずに、今あるファイルを配る | なし |

## 応答のヘッダー（値の範囲の表）

| 番号 | ヘッダー | 値 |
| --- | --- | --- |
| WEB-HEAD-01 | `Content-Security-Policy` | `frame-ancestors 'none'`（画面のファイルの応答のすべて） |
| WEB-HEAD-02 | `X-Frame-Options` | `DENY`（同上） |
| WEB-HEAD-03 | `X-Content-Type-Options` | `nosniff` |
| WEB-HEAD-04 | `Cache-Control` | `no-cache`（ビルドし直した画面が、すぐ出るように） |
| WEB-HEAD-05 | `Content-Type` | 拡張子で決めた表から（`.html`・`.js`・`.css`・`.json`・`.svg`・画像・フォントなど）。OS の設定（Windows のレジストリ）は読まない |
| WEB-HEAD-06 | `Content-Type`（表にない拡張子） | `application/octet-stream` |

## 失敗の原因

原因ごとの表。

| 番号 | 原因 | どこで起きるか | 返すもの | 利用者が分かること |
| --- | --- | --- | --- | --- |
| WEB-CAUSE-01 | ビルドしていない | `web_files.py` | WEB-STATE-01 | 起動のログで、`npm run build` すること |
| WEB-CAUSE-02 | 探してから読むまでの間にファイルが消えた（ビルドし直しの途中など） | `web_files.py` | `404` `not_found` | ログの warning |
| WEB-CAUSE-03 | ファイルやフォルダが読めない（権限など） | `web_files.py` | `404` `not_found` | ログの warning（例外の型だけ。場所は出さない） |

`dist` の中のシンボリックリンクは、たどって配る（`dist` は利用する人がビルドして作るもの）。

## 要件の段への提案

* WEB-HEAD-01・02：埋め込ませないヘッダーは、HTML でない画面のファイルにも付ける
* WEB-STATE-04：起動し直さずに、今あるファイルを配る

## 未決

なし
