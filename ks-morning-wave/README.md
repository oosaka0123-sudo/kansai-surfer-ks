# 関西サーファーKS 朝刊ブログ（木山｜Antigravity 自動運用）

毎朝 **07:30 JST** に Antigravity のスケジュール実行で最新情報を検索・照合し、木山（Main Forecaster / Surf Writer）の朝刊記事を生成・公開するための専用パイプラインです。

## 構成

* `scripts/publish_morning_wave.py` — 朝刊JSON検証・HTML生成（木山ライターカード＆Facebookリンク付き）・`articles.json` 重複防止マージ・`sitemap.xml` 追記
* `scripts/test_publish_morning_wave.py` — 単体テスト
* `.github/workflows/publish-morning-wave.yml` — 専用コンテンツブランチ（`kansai-morning-blog`）から当日記事1本・サムネイルWebP・木山アバター・`articles.json`・`sitemap.xml` のみを本番へ安全配信（TOCTOU検証・自動ロールバック・HTTPS照合付き）
* `ks-morning-wave/assets/writer/avatar.webp` — 木山の2.5Dセミリアル調アバター（`256×256` WebP）

## ルールと安全制約

1. **Open-Meteo は一切使用しない**（本文・参照元ともに自動検査でブロック）。
2. **架空の現地体験談を禁止**（「今朝見てきた」「チェックしてきました」等を自動検査でブロック）。未確認項目は「未確認」「予想」と明記し、参照元と取得時刻は記事JSONの `sources` 配列に記録（読者向けHTMLおよび `articles.json` には出力しない）。
3. **二重投稿防止**：本番 `articles.json` に当日スラッグ（`YYYY-MM-DD-wave-today-YYYYMMDD`）が既に存在する場合はデフォルトで上書きを拒否して停止する。
4. **変更範囲の分離**：トップページHTML（`index.html` は `blog/articles.json` から当日記事を自動取得）、夕刊「明日の波予想」、地域ブログ、波情報グラフ、他サイトには一切触れない。
5. **旧方式の切替**：ロリポップ側の `auto_wave_today.php` は使用しない。試験公開の検証完了後にロリポップの旧 cron を停止してから本番スケジュールを有効化する。

## キャラクター設定（木山 / KIYAMA）

* 所属：関西サーファーKS
* ホームポイント：磯ノ浦
* 肩書き：Main Forecaster / Surf Writer
* 担当：波情報・波予報・朝刊ブログ
* 性格：温厚で親しみやすく、面倒見が良い
* 話し方：丁寧でフレンドリーな標準語
* Facebook：https://www.facebook.com/mkkiyama
* ビジュアル：2.5Dセミリアル調。キャップ（黒・KSロゴ入り）とサングラス（黒縁ボストン型・薄い青）はランダム切替。室内シーンでは薄い色のサングラスを着用。パーカーやシャツの左胸に小さい KS ロゴを入れる。
