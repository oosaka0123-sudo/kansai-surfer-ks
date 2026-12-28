# 関西サーファーKS 地域ブログ

https://kansai.rss7.net/local-blog/ に、関西2府4県（大阪・京都・兵庫・奈良・滋賀・和歌山）と三重、
サイトのメニューにあるサーフエリア（四国・高知四万十・東海・日本海・北陸・島根）の
地域の話題（イベント・グルメ・街の話題・季節・歴史文化・海と環境）を毎日1本、日本時間12:00に公開する。
九州サーファーKS の地域ブログ（`oosaka0123-sudo/chat-homepage` の `ops/kyushu-local-blog/`）と同じ作り。波情報ではない。

既存の `/blog/`（ブログ）と `/daily/`（関西サーフ日誌）とは別物で、それらのファイルには触れない。

## 6つの部署

| 部署 | 中身 | 動く時 |
|---|---|---|
| 1. 企画部 | `localblog.py plan` — 地域の順番（`config.json` の `rotation`）と曜日のカテゴリ、直近45日の題名・出典 | ルーティンの最初 |
| 2. 取材・執筆部 | 毎日のルーティン（タスクのスレッドの Claude）。手順は `ROUTINE.md` | 毎日 11:30 ごろ JST |
| 3. 画像部 | `image.py`（gemini-2.5-flash-image・Flex、1日1枚、呼ぶ前に予約、失敗時は `localblog.py` の SVG） | 公開の直前 |
| 4. 検査部 | `localblog.py validate`（形式・文字数・出典・URL/HTML混入・45日の重複・1日1本） | push のたび |
| 5. 公開部 | `localblog.py build`（一覧・記事・posts.json・CSS・JS。12:00 JST 前の記事は出さない） | 公開のたび |
| 6. 本番配信部 | `publish.py`（`/kansai/local-blog/` の中だけ、本番と違うファイルだけ書き、FTPS と HTTPS で読み戻す） | 12:00 過ぎ・12:01・3時間ごと |

ワークフロー: `.github/workflows/kansai-local-blog.yml`（main）と、専用ブランチ `kansai-local-blog` に置く
`content-branch/kansai-local-blog-content.yml`（記事の push を受け、12:00 を過ぎてから main のワークフローを起動）。
記事・画像は専用ブランチ `kansai-local-blog` の `content/local-blog/posts/`・`content/local-blog/images/` に置く。main には置かない。

## 見た目（まこのルール）

サイトに足すページは必ずサイトの統一ヘッダー・フッター付きで、サイトと同じ配色にする。

- ヘッダー・モバイルメニュー・フッターは、本番の共通シェル `rider/common.php` から組版のたびにそのまま取り出す。
  足すのはメニューとフッターの「地域ブログ」へのリンクだけ。共通シェルの形が変わって取り出せないときは、組版が止まる（推測で作らない）。
- スタイルはサイト共通の `/nami_common.css` と、`.klb` で始まるクラスだけの `local-blog.css`。背景は紺（`--ink`）、文字は生成り（`--cream`）。

## 安全のための決まり

- 書く場所は本番の `/kansai/local-blog/` だけ。既存ページへの追記はしない。削除はしない。
- ページが読むサイト内のファイル（`/nami_common.css`・ロゴ・地点ページなどのリンク先）が本番に無ければ、何も書かずに止まる。
- `/local-blog/` にこの地域ブログ以外の物が既にあれば、何も書かずに止まる。
- 地域ブログのページは `index,follow` で検索に出す（2026-12-13 まこ「検索に出す」）。一覧と表示中の記事は専用の `local-blog/sitemap.xml` に載る（サイトの robots.txt からの案内は未設定）。
- 一覧は開くたびに `posts.json` を取り直し、新しい記事があれば並べ直す。
- 一覧の地域タグは `filter-flow.js`（一覧ページだけが読む）でゆっくり流れる。触っている間と地域を選んだ後は止まる。

## 画像（有料）

gemini-2.5-flash-image・Flex（1枚およそ6円）、1日1枚まで。九州の地域ブログと同じ条件。
API キーは **kansai-surfer-ks の Actions Secrets の `GEMINI_API_KEY`**（関西サーフ日誌と共用）。無ければ何も呼ばず、SVG のまま公開する。
1日1枚を超える、別のモデルに変えるときは、まこに確認してから。

## テスト

```bash
python3 -E ks-local-blog/test_local_blog.py      # 通信なし（Pillow があれば画像の決まりも試す）
python3 -E ks-local-blog/publish.py plan DIR      # 本番を読むだけ（PRで自動）
```

## 地域タグ

各記事には `area` から地域タグが1つ付き、一覧（`/local-blog/?region=タグ`）で絞り込める。記事ページにもタグを出す。
タグ: 大阪・京都・兵庫・奈良・滋賀・和歌山・三重・四国・四万十・東海・日本海・北陸・島根（関西全体の話題だけ「関西」）。
企画部は、いちばん長く書いていないタグを先に選び、その中でいちばん長く書いていない地域を選ぶので、タグが偏らない。
対象エリアはサイトのメニュー（rider/common.php とトップページ）に合わせる。メニューにエリアが増えたら、
`localblog.py` の `SPOTS` と `config.json` の `areas`・`regions`・`rotation`、`image.py` の `SCENES` に足す。

## 1日3本の試行（2026-12-16〜2027-01-15）

まこの承認（「1日3本で試して」「一ヶ月だけで良い」）で、`config.json` の `desks` の3部署が毎日1本ずつ書く。
関西部・北陸山陰部・四国部。公開は3本とも12:00。画像は Gemini で1記事1枚、1日3枚まで（約18円/日）。
`desks_until`（2027-01-15）を過ぎると、企画・検査・画像の上限が自動で1日1本・1枚に戻る。続けるかはまこに確認してから。
