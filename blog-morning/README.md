# kansai-morning-blog

関西サーファーKS 朝刊「今日の波情報」（木山）の専用コンテンツブランチです。
毎朝 07:30 JST の Antigravity 自動タスクが `blog-morning/YYYY-MM-DD-wave-today-YYYYMMDD.json` と
`blog-morning/img/YYYY-MM-DD-wave-today-YYYYMMDD.webp` を保存し、`main` の
`.github/workflows/publish-morning-wave.yml` が検証・本番配信します。
