# 関西サーファーKS 入野 フルオーバーレイ素材
対象: https://kansai.rss7.net/irino.html
正本: https://github.com/oosaka0123-sudo/web-design-master/blob/main/skills/ks-full-overlay/SKILL.md

再生順: 24067.mp4 → 24070.mp4 → 24077.mp4 → 24067.mp4。
全動画0.5倍速、無音、autoplay、playsinline。各動画の ended で次へ。固定時間切替禁止。複数動画では個別の loop 属性を付けない。現動画と次動画のみ先読みし、2つの video 要素で次の再生フレームが表示可能になるまで現動画を維持する。poster.jpg は冒頭フレーム。100svh、object-fit:cover。動画は元の映像ストリームを再エンコードせず、音声を削除し、MP4 Fast Start化済み。

本番の入野HTMLと既存の双海等の検収済みHeroを取得し、作業前にGitHubへ現状を保存してから、入野のみを変更。既存ヘッダー・全画面ナビ・波情報・地図・予報・その他地点を維持。停止/再開、画面外および非表示タブでの停止、reduced motion、エラー時のポスター表示、AIイメージ映像（非ライブ）表記を実装。320/390/1440pxの表示と全動画の完全再生・無限循環を検証後に既存経路で限定デプロイし、本番検収を行う。
