# 関西サーファーKS 専属モデル・ライター毎日波予想（Phase 1）

東北サーファーTSの「佐藤雪乃の波予想」と同等の構成を、関西サーファーKS向けに導入する Phase 1（`nami.rss7.net` 先行検証）実装です。

## 構成

- `make_hero_webp.py` — 1200×675 WebP ヒーロー画像合成スクリプト（`klb_make_webp.py` ベース）。地点ディレクトリに複数枚ある場合は自動ランダム選択（`--seed` で再現実行も可能）。
- `build_preview.py` — `articles/*.md` から Phase 1 検証用静的サイト（`dist/`）を生成。
  - トップの最新波予想ヒーローバナー（`ks-wave-hero`）
  - 構造化ランキングカード（定番9地点 BEST9、1〜3位ゴールド/シルバー/ブロンズ、地点詳細リンク、3カラム指標バー）
  - 広域番外メモ枠（北陸・島根・四万十）
  - 安全注意コールアウト明記・出典ボックス非表示
  - 末尾の「専属モデル・ライター」プロフィールカード（海野 みなみ）＋プロフィールページ
  - 横長関連記事カード
- `assets/spots/<spot_key>/` — 9地点のベース画像（1200×675 WebP）。
  - `isonoura/` は3枚（`01.webp`〜`03.webp`）を格納し、ランダム選択に対応。
  - `kounohama/01.webp` は2.5Dアニメ映画風ベース画像。他地点も同パスに2.5D WebPを差し替えるだけでコード変更なく反映可能。
- `assets/writer/avatar.webp` — 専属モデル・ライターのプロフィール画像（差し替え可能）。
- `test_writer_forecast.py` — ユニットテスト。

## ローカルビルド・テスト

```bash
python3 -m unittest ks-writer-forecast/test_writer_forecast.py
python3 ks-writer-forecast/build_preview.py --deterministic
```

## Phase 展開方針

1. **Phase 1（本PR）**: `.github/workflows/deploy-nami-writer-forecast-preview.yml` により `https://nami.rss7.net/writer-forecast/` のみに先行公開し、見た目・モバイル表示・カード構成を検証（本番 `/kansai/` には一切触れない）。
2. **Phase 2（オーナー承認後）**: 既存 `blog-evening` / `daily_wave_snapshot.py` と接続し、本番 `kansai.rss7.net` へ限定公開。
3. **Phase 3**: 毎日運用・LINE連動。
