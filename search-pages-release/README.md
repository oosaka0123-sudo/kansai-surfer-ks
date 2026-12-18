# 検索に出ていない公開ページをサイトマップに載せ、島根5地点の「開発プレビュー」表示を外す（限定リリース）

2026-12-16 の確認で、検索から外す設定（noindex）は無いのに、どのサイトマップにも載っていないページが20件あった。

- 島根5地点（shimane-koura / kumura / hane / senjo / otsuka）と四万十5地点（ukibuchi / irino / futami / hirano / oki）。12/05 にサイトマップへ足したが、サーバー側のブログがサイトマップを作り直して消えた。
- ガイド6件（komatsu / irago / shizunami / hamadutu / takahama / hakuto の `_guide.html`）
- line/・gear/・about.html・privacy.html

島根5地点（12/05 に検索へ出した）は、冒頭の「開発プレビュー：海岸・モデル格子を確認中。」だけを外す。その後ろの「表示値は沖合モデルの参考予報で…」の注意書きは残す（2026-12-18 まこ「全部おすすめでOK」）。リポジトリの shimane-*.html の同じ直しは、島根の範囲チェックに合わせて別のPRにしてある。北陸4地点は開発中のまま検索に出さないので触れない。

サイト全体の `sitemap.xml` はサーバーが作り直すので、ここには足さない。代わりに固定のサイトマップ `sitemap-pages.xml` を1つ置き、`robots.txt` にそれと地域ブログ専用の `local-blog/sitemap.xml` の2行を足す。ほかのページや `sitemap.xml` には触れない。`forecast-10day/` は PR #341、`daily/` は新 関西サーファー側の担当なので入れない。

手順（main にマージ後）:

1. Actions の「Guarded search sitemap and Shimane labels」を mode=preflight、approved_sha=main の最新コミットで実行。20ページが公開・indexable か、島根の表示と robots.txt が想定どおりかを確かめ、FTPS と HTTPS の中身が同じことを確認するだけで何も書かない。
2. 同じコミットで mode=publish。島根5ページ、`sitemap-pages.xml`、`robots.txt` の順に書き、HTTPS で読み直して確認する。失敗したら島根のページと robots.txt を元に戻す（新しいサイトマップのファイルは残しても害はないので残す）。2回目以降の実行は「済み」で終わる。

`python3 -E search-pages-release/test_patch.py` でオフライン確認できる。PR では資格情報なしで本番を読むだけの確認（RELEASE_MODE=check）も走る。
