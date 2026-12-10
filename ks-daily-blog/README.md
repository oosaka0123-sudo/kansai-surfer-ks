# 関西サーフ朝刊（2本目のブログ：Gemini → Gmail → GitHub → Claude Haiku）

関西サーファーKSのブログ記事を、ChatGPT を使わずに作る新しい流れです。
この段階では **下書きまで** を作ります。本番サイトへの公開・cron・既存の自動投稿（ロリポップの
`auto_wave_post.php` など）には一切触れません。

## 流れ

1. **Gemini**（スケジュール、毎朝7:30）がディープリサーチし、件名 `【KSリサーチ】YYYY-MM-DD` のメールを送る。
2. **Apps Script**（`apps-script/Code.gs`、15分ごと）が、自分が送ったそのメールだけを読み、
   GitHub の `ks-research-inbox` ブランチに `ks-daily-blog/inbox/YYYY-MM-DD.md` として保存し、
   GitHub Actions に合図を送る。main には書かない。
3. **GitHub Actions**（`.github/workflows/ks-daily-blog-draft.yml`）が `generate.py` を動かす。
   - まず無料のチェック。波の高さがほぼ全部「不明」、または出典がない資料は、API を呼ばずに止める。
   - **Claude Haiku 5.5**（`claude-haiku-5-5`）が記事を書き、抽象画の「色と形の指示」を決める。
   - `svg_art.py` がその指示から、その日の波と空で色と形が変わる抽象SVG（1200×630、約10KB、スクリプトなし）を描く。
   - 体験談の捏造（「今朝見てきました」等）や HTML の混入があれば下書きにしない。
4. 下書きは `ks-research-inbox` ブランチの `ks-daily-blog/drafts/YYYY-MM-DD/` に置かれる。
   - `draft.json`（CMS の記事行の形、`status: "draft"`）
   - `thumb.svg`（アイキャッチ）
   - `preview.html`（ブラウザで開ける確認用ページ）
   - `meta.json`（使ったトークン数と料金の目安）

## 2本目のブログとしての位置づけ（PR 268 との並び）

関西ブログは毎朝2本出す方針です。この仕組みは **2本目「関西サーフ朝刊」** です。

| | 1本目（PR 268） | 2本目（この仕組み） |
|---|---|---|
| 材料 | `ks-blog-research` ブランチの `blog-research/日付.md` | Gemini のメール → `ks-research-inbox` ブランチの `ks-daily-blog/inbox/日付.md` |
| 書く場所 | 本番の `auto_wave_today.php`（Haiku 5.5） | GitHub Actions の `generate.py`（Haiku 5.5） |
| スラッグ | `YYYY-MM-DD-wave-today…` | `YYYY-MM-DD-surf-brief` |
| カテゴリ | 波情報 | サーフニュース |
| タイトル | 「◯月◯日の波情報」など | 「関西サーフ朝刊｜…」 |
| 中身 | 9地点の波が中心 | 大会・WSL・天気が中心、波はひとことずつ |
| 画像 | 既存の写真 | 抽象SVG `/blog/img/surf-brief/日付.svg` |

トップページの「今日の波情報」欄は `wave-today`、GPT版の欄は `gpt-wave-brief` だけを拾うので、
2本目はどちらの欄にも入らず、新着一覧に並びます。`generate.py` はこれらのスラッグを作れないように止めています。

## 料金の目安

Haiku 5.5 は入力 $0.10 / 出力 $0.50（100万トークンあたり）。1記事で入力 6千〜1万、出力 3千〜5千トークン程度の想定で、
**1記事 約 $0.002〜0.004（1円未満）、1か月 約 $0.1（約15円）**。実際の値は毎回 `meta.json` に記録される。

## 動かすまでの準備（まこさんの承認が必要）

1. **GitHub のトークン**: fine-grained トークンを、リポジトリ `kansai-surfer-ks` だけ・権限 `Contents: Read and write` で作る。
2. **Apps Script**: script.google.com で新しいプロジェクトを作り、`Code.gs` と `appsscript.json` を貼る。
   プロジェクトの設定 > スクリプト プロパティに `GITHUB_TOKEN` を入れ、`ksResearchInstallTrigger` を1回実行して Google の許可を出す。
3. **GitHub の設定**: リポジトリ secret `ANTHROPIC_API_KEY` を確認（なければ追加）し、リポジトリ変数 `KS_DAILY_BLOG_ENABLED` を `true` にする。
   `true` にするまで、有料APIは一度も呼ばれない。
4. **Gemini の指示文の直し**（2026-12-10 のテストで分かったこと）:
   - 宛先を自分の Gmail にする（テストでは仮のアドレス宛てで戻ってきた）。
   - 地点を9つ全部名前で書く: 磯ノ浦・国府の浜・生見・小松海岸・伊良湖・静波・浜詰・高浜・白兎
     （「など」と書くと、KSにない地点が入る）。
   - Deep Research を実際に動かす（テストは全項目「不明」の見本だった）。

## まだやっていないこと

- **本番への公開**。下書きを本番ブログ（`blog/articles.json` と `posts/`）に載せる方法は別に決める。
  例: 下書きを見てまこさんが管理画面で公開する／自動公開の仕組みを作る（本番変更なので別PR・別承認）。
  本番の記事を作る管理画面のコード（`admin/save_post.php`）はこのリポジトリになく、作業環境から本番も読めないため、
  自動公開は、本番のその仕組みを読んで確かめてから別のPRで作る。

## テスト

```sh
python -m pip install 'pydantic>=2,<3'
python ks-daily-blog/test_generate.py          # API は呼ばない
python ks-daily-blog/generate.py --check-only --date 2026-12-10 \
  --research ks-daily-blog/fixtures/research-filled-sample.md --out /tmp/ks
```

`fixtures/research-filled-sample.md` は架空のテストデータです。
