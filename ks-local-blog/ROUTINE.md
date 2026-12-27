# 関西 地域ブログ 毎日のルーティン手順

**2026-12-26 から、毎日の記事と画像はアンチグラビティ（Gemini）が担当する**（まこの判断）。下の「アンチグラビティの担当」を先に読み、この手順を上から順に行う。
迷ったら「書かない」を選ぶ。
**1日3本の試行（2026-12-16〜2027-01-15、まこ承認）**: 3つの部署が1本ずつ、計3本を書く。
関西部＝大阪・京都・兵庫・奈良・滋賀・和歌山・三重・徳島（と東海・京丹後）、北陸・山陰部＝北陸・若狭・鳥取・島根、四国部＝高知・四万十。
`plan` の `desks` に部署ごとの地域とカテゴリが出る。期間が終わると `plan` は自動で1部署（全地域から1日1本）に戻る。
記事は **12:00（日本時間）** に公開される。それより前に push しても、専用ブランチのワークフローが 12:00 を過ぎるまで待ってから公開を起動する（GitHub の定時実行は抜けることがあるので頼らない）。

## 守ること

- 書いてよいのは、出典ページを自分で開いて本文で確かめた事実だけ。推測・記憶・検索結果の見出しだけで書かない。
- 出典は公式（自治体、観光協会、施設・主催者の公式サイト、県）を最優先。できれば2つ。個人ブログ・まとめサイト・SNSの噂は出典にしない。
- 日時・料金・駐車場などの値は出典ページの値だけ。ページ同士で食い違う値は書かない。
- 波・うねり・ポイントのコンディションは書かない（このブログは波情報ではない。波は /blog/ と /daily/ の役目）。
- 私人の名前、未発表の情報、事件・事故の被害者の詳細、政治的な主張、広告の約束は書かない。
- 出典の文章を丸写ししない。自分の言葉で、短く、サーファー目線（海上がりに寄れる、朝イチの前後など）で。
- 書くのは `oosaka0123-sudo/kansai-surfer-ks` の専用ブランチ `kansai-local-blog` の `content/local-blog/posts/` だけ。
  main へのpush、強制push、ファイル・ブランチの削除、他の場所の変更はしない。画像は書き手（アンチグラビティ）が作る（下の「画像の作り方」）。有料のAPIは呼ばない。
- 確かめられる話題がない部署・日は記事を出さずに終え（ほかの部署の分は出す）、理由を `content/local-blog/skipped/YYYY-MM-DD.md` に1〜3行で残して push する（作り話で埋めない）。

## 手順

1. 準備
   ```bash
   cd /home/claude && rm -rf klb-main klb-blog
   git clone --depth 1 https://github.com/oosaka0123-sudo/kansai-surfer-ks klb-main
   git clone --depth 1 --branch kansai-local-blog https://github.com/oosaka0123-sudo/kansai-surfer-ks klb-blog
   cd klb-main
   python3 -E ks-local-blog/localblog.py plan --dir=../klb-blog/content/local-blog/posts
   ```
   `desks` の部署ごとに 2.〜6. を行い、1部署1本ずつ書く（3本まとめて 7. で push してよい）。
   部署の `already_posted_today` が空でなければ、その部署は今日はもう書いたので飛ばす。全部署が書き済みなら 9. の確認だけ行って終える。
   同じ日の3本は、別の地域・別の話題にする（`plan` がカテゴリもずらしている）。

2. 企画（1. 企画部の出力を使う）: その部署の `first_choice` の地域とカテゴリから始める。`towns` がその地域の範囲。

3. 取材: その地域×カテゴリで、次のどれかに当たる話題をWeb検索で探す。
   - イベント: 今日から30日以内に開かれる、または開催中のもの
   - 街のニュース・海と環境: 公表から14日以内のもの
   - グルメ・歴史・文化・季節: 公式の情報が今も載っている店・名物・名所・季節の見どころ
   `recent_posts_45_days` の題名と `source_urls_used_45_days` の出典は使わない。
   見つからなければその部署の `category_fallback_order` の順にカテゴリを変え、それでもなければ `area_fallback_order` の順に地域を変える
   （ほかの部署の地域には移らない）。

4. 確認: 使う出典ページを1つずつ開き（WebFetch など）、記事に書く日付・曜日・時間・料金・場所・名称を全部照合する。年度が今年か確かめる。
   合わないもの、確かめられないもの、出典同士で食い違うものは書かない。

5. 執筆: 次の形のJSONを `../klb-blog/content/local-blog/posts/YYYY-MM-DD-slug.json` に書く（日付は今日のJST、slugは英小文字とハイフン）。
   ```json
   {
     "schema_version": "kansai-local-blog-post-v1",
     "date": "YYYY-MM-DD",
     "slug": "english-words-with-hyphens",
     "area": "（config.json の areas のキー）",
     "category": "event | gourmet | town | season | culture | ocean",
     "title": "8〜60文字",
     "description": "40〜140文字。一覧と共有に出る要約",
     "lead": "40〜300文字。記事の書き出し",
     "facts": [{"label": "期間", "value": "出典どおりの値"}],
     "sections": [{"heading": "見出し", "paragraphs": ["20〜420文字の段落"]}],
     "sources": [{"title": "ページ名", "publisher": "発行元", "url": "https://...", "checked": "YYYY-MM-DD"}]
   }
   ```
   - 見出しは2〜6個。リードと本文の合計は800〜1800文字が目安（検査は600〜4000）。
   - `facts` は日時・場所・料金など、出典で確かめた要点だけ（最大8、なくてもよい）。
   - 本文にURL・HTMLは書かない。最後の一文は「お出かけ前に公式情報を確認」のような案内でよい。
   - 地域タグ（大阪／京都／兵庫／奈良／滋賀／和歌山／三重／四国／四万十／東海／日本海／北陸／島根）は `area` から自動で付く。
     話題の場所に一番近い地域を選ぶ（関西全体の話題だけ `kansai`）。海沿いでない話題（京都の寺社、奈良の行事、琵琶湖など）も書いてよい。
   - 画像は書き手が作って `content/local-blog/images/` に置く（下の「画像の作り方」）。作れなかった日は、記事ごとのSVGイラストが自動で出る。
     そのSVGの絵が話題に合わないときだけ `"art": {"scene": "dawn|day|sunset|night", "motif": "lights|food|town|flowers|lanterns|waves|shrine"}` を付ける。

6. 検査
   ```bash
   python3 -E ks-local-blog/localblog.py validate --dir=../klb-blog/content/local-blog/posts --new=../klb-blog/content/local-blog/posts/ファイル名.json
   ```
   `LOCAL_BLOG_OK` が出るまで直す。出典と本文をもう一度読み比べ、出典にない事実が残っていないか確かめる。

7. 公開（push）
   ```bash
   cd ../klb-blog
   git add content/local-blog/posts/ content/local-blog/images/  # 今日書いた記事（最大3本）と、同じ名前の画像を同じコミットで
   git commit -m "local-blog: YYYY-MM-DD 地域名 題名"
   git push origin kansai-local-blog
   ```
   push で `Kansai local blog content push` が動き、12:00 を過ぎてから main の `Kansai local blog`（検査→画像→公開→本番配信）を起動する。
   `gh api "repos/oosaka0123-sudo/kansai-surfer-ks/actions/workflows/kansai-local-blog.yml/runs?per_page=3"` で success を確かめる。
   失敗していたら原因を直し、同じブランチに追加のコミットで push する。

8. 12:00 を過ぎたら、`Kansai local blog` が success か確かめる。動いていなければ
   `gh api -X POST repos/oosaka0123-sudo/kansai-surfer-ks/actions/workflows/kansai-local-blog.yml/dispatches -f ref=main` で起動する。

9. 本番確認（共通ヘッダー・フッターと紺の配色で出ていることも見る）: `https://kansai.rss7.net/local-blog/` と記事のURLを、ブラウザでスマホ幅（幅500px）で開き、
   一覧の先頭に今日の記事（試行中は3本、それぞれ地域タグ付き）が出ていること、記事が開けること、画像が出ることを確かめる。確かめてから「公開した」とする。

10. 報告: 成功した日は報告しない（タスクの記録だけ）。失敗した日、見送った日だけ、理由と次にすることを短く報告する。

## 過去の記事の誤りに気づいたら

`kansai-local-blog` 上の該当JSONを正しい内容に書き直し、確認日（`checked`）を更新して push する。削除はしない。
出したくない記事はまこに伝え、`ks-local-blog/config.json` の `blocked_slugs` に入れるPRを作る
（一覧からは消えるが、記事ページを本番から消すのは削除なので、まこの承認を得てから）。

## アンチグラビティの担当（2026-12-26〜）

- 担当: 関西の地域ブログの毎日の記事と画像は、アンチグラビティ（Gemini）が書いて公開する。この手順書と `localblog.py`（検査）・`image.py check`（画像の検査）に従う。
- 本数: 2027-01-15 までは1日3本（関西部・北陸・山陰部・四国部が1本ずつ。地域は上の「1日3本の試行」のとおり）、2027-01-16 からは1日1本（`plan` が自動で切り替える）。
- カテゴリ: event・gourmet・culture・season・ocean（town も可）から、`plan` の順に選ぶ。同じ地域・同じ題材が続かないよう、`recent_posts_45_days` を見て回す。地域タグは `area` から自動で付く。
- 出典: 自治体・観光協会・官公庁・施設や主催者の公式ページで確かめた事実だけ書き、記事JSONの `sources` に入れる。
  出典どうしで食い違う数字・日付・料金、古いかもしれない料金は書かない。終わったイベントは書かない。
- 文章: 自然な日本語で、サーファーが海へ行くついでに寄れる目線を入れる。
- 公開の流れ: 3本書いて `validate` と、画像ごとに `image.py check` を通す → 当日 11:30 ごろまでに、記事と画像を同じコミットで `kansai-local-blog` ブランチへ push（ワークフローが 12:00 まで待って公開する）
  → 12:05 以降に本番の一覧 `https://kansai.rss7.net/local-blog/` と記事ページをスマホ幅（500px）で開き、3本が先頭に出ていること・記事が開けること・画像が出ることを確かめる。
- 書けなかった日は、後から日付をさかのぼって出さない（理由は `content/local-blog/skipped/` に残す）。
- 報告: 成功した日は報告しない。失敗した日だけ、何が起きたかを短くまこに伝える。
- してはいけないこと: main への直接 push（仕組みを直すときは作業ブランチでPRを作り、マージはまこの承認を待つ）、/blog/・/daily/ など地域ブログ以外のページに触ること、
  ファイルやブランチの削除、お金がかかる操作。ページを足すときは必ずサイトの統一ヘッダー・フッター・同じ配色にする。

## 画像の作り方（アンチグラビティが生成）

- 1記事につき1枚。記事の題材（場所・行事・料理など）が一目で分かる絵にする。
- その地域の公開日の天気予報（気象庁など公式の予報）を確かめ、空・光・雨や雪・季節感を天気に合わせる（晴れなら明るい光、雨なら濡れた路面、雪なら雪景色）。
- タッチは「アニメ調と写真の真ん中」。高精細で、色と光は写真寄り、輪郭や雰囲気は少しイラスト寄り。
- 人物: サイト専属のキャラクターを1人入れる。服は公開日の季節に合わせ、構図（立ち位置・向き・寄り引き）は毎回ランダムに変える。
  実在の人物の顔、他社のキャラクターや商標は描かない。実在の建物や景色は、実物と大きく違う形にしない。
- 文字: 画像の4隅のどこかに、記事の題名を短くしたタイトルを入れる（長い題名をそのまま入れない）。ロゴ・透かし・URLは入れない。
- 大きさ: 横 1200px・縦 675px（16:9）。
- 有料のAPIキーや従量課金のサービスは使わない。今の利用枠の中だけで作る。作れなかった日はSVGのままでよい。
- 形式と置き場所: **WebP**、ファイルの大きさ **1,000〜450,000 バイト**（450KB以内。450KiB=460,800バイトではない）。`kansai-local-blog` ブランチの
  `content/local-blog/images/YYYY-MM-DD-slug.webp`（記事JSONと同じ名前。記事のIDは記事JSONのファイル名から `.json` を除いたもの。例 `2026-12-27-akashi-uonotana.webp`）。
  記事JSONには画像用の項目を一切足さない（`image`・`hero` などを足すと記事ごと検査で落ちる）。同じ名前の画像があれば公開部が自動で使い、一覧・記事・共有画像（og:image）に `hero.webp` として出す。無ければSVGが出る。
- push 前の検査:
  ```bash
  python3 -m pip install --quiet "pillow>=10,<13"
  python3 -E ks-local-blog/image.py check --dir=../klb-blog/content/local-blog/posts --post=../klb-blog/content/local-blog/images/<記事のID>.webp
  ```
  `IMAGE_OK` が出るまで直す。記事と画像は**同じコミット**で push する（7. の `git add` のとおり）。
  画像フォルダの `ledger.json` は GitHub Actions の記録なので、書き換えない。
- GitHub Actions の Gemini 画像ジョブは `config.json` の `"hero_images": "writer"` のあいだ何も予約せず、Gemini を呼ばず、置かれた画像を上書きしない
  （もともと画像が置かれた記事は予約しない）。古い仕組みに戻すときは `"gemini"` に変える PR を作り、まこの承認を得る。
- 12:05 以降、本番の記事ページで画像が出ているかスマホ幅で確かめる。
