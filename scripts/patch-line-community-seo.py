"""Scoped LINE page SEO patch. Use only verified current production HTML.
Writes a separate candidate; never uploads or accesses credentials.
"""
import re
import sys
from pathlib import Path

TITLE = '関西・大阪のサーフィン仲間募集・仲間探し｜関西サーファーKS'
H1 = '関西・大阪のサーフィン仲間募集・仲間探し'
OLD_TITLE = '関西サーファーKS LINE一覧｜波情報・現地情報・仲間探し'
OLD_OG = '関西サーファーKS LINE一覧'
OLD_HERO = '<h1 class="hero-title"><span class="cream">海でつながる。</span><span class="green">関西サーファーLINE</span></h1>'
NEW_HERO = '<div class="hero-title ks-line-seo-title"><span class="cream">海でつながる。</span><h1 class="green">関西・大阪のサーフィン<wbr>仲間募集・仲間探し</h1></div>'
STYLE = '''<style id="ks-line-seo-style">
.hero-video-ks .ks-line-seo-title h1.green{display:block;width:auto;max-width:100%;white-space:normal;font-family:inherit;font-weight:inherit;font-size:clamp(1.75rem,4.4vw,3.4rem)!important;line-height:1.14!important;margin:0;letter-spacing:-.035em!important;overflow-wrap:anywhere}
.ks-line-seo-info{padding:36px 0 40px;border-top:1px solid rgba(242,234,217,.15);color:var(--cream-soft,#e2d9c8);line-height:1.85}
.ks-line-seo-info h2,.ks-line-seo-info h3{font-family:"Shippori Mincho B1",serif;color:var(--cream,#f2ead9);line-height:1.45}
.ks-line-seo-info h2{font-size:clamp(1.35rem,4.5vw,2rem);margin:0 0 18px}
.ks-line-seo-info h3{font-size:1.12rem;margin:22px 0 8px}
.ks-line-seo-info p{margin:0 0 12px}
.ks-line-seo-info .ln-join{max-width:360px}
</style>
'''
SECTION = '''<section id="ks-line-seo-info" class="ks-line-seo-info" aria-labelledby="ks-line-seo-heading">
<div class="wrap" style="padding-inline:18px">
<h2 id="ks-line-seo-heading">関西・大阪でサーフィン仲間を探そう</h2>
<p>大阪・兵庫・京都・奈良・滋賀・和歌山など、関西でサーフィン仲間を探している方へ。関西サーファーKSは、波情報や現地情報の交換を通じて、サーファー同士のつながりを応援しています。</p>
<h3>初心者から経験者まで、一緒に海へ</h3>
<p>サーフィンを始めたばかりで仲間が欲しい方、一人で海へ行くことが多い方、久しぶりに波乗りを再開した方。平日や土日祝など、休みの合うサーフィン仲間を募集したいときにも活用できます。</p>
<h3>相乗り・遠征仲間探し</h3>
<p>大阪や関西各地から磯ノ浦、国府の浜、生見、小松海岸、伊良湖、静波、浜詰、高浜、白兎などへ。行き先や日程、サーフィンの経験を伝えて、一緒に海へ行ける仲間を探してみませんか。</p>
<h3>LINEで仲間募集・情報交換</h3>
<p>上の一覧から目的に合うLINEグループを選べます。仲間探しは通常のLINEグループで、LINEの名前とアイコンが他のメンバーに表示されます。参加時はグループの案内を確認し、挨拶と自己紹介をお願いします。相乗りの費用や集合場所などは参加者同士で事前に確認しましょう。</p>
<a class="ln-join" href="#buddy">仲間探しグループの参加案内へ</a>
</div>
</section>
'''

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Expected exactly one baseline marker: ' + old[:80])
    return s.replace(old, new, 1)

def patch(raw):
    s = raw.decode('utf-8')
    changes = [
        ('<title>'+OLD_TITLE+'</title>', '<title>'+TITLE+'</title>'),
        ('<meta property="og:title" content="'+OLD_OG+'">', '<meta property="og:title" content="'+TITLE+'">'),
        (OLD_HERO, NEW_HERO),
        ('</head>', STYLE+'</head>'),
    ]
    if s.count('id="buddy"') != 1 or s.count('<footer>') != 1:
        raise ValueError('Unexpected page structure')
    if 'ks-line-seo-info' in s:
        raise ValueError('Already patched or conflicting SEO section')
    # Keep all old bytes except the three metadata/heading replacements
    # and the two scoped insertions. Retain line endings.
    eol = '\r\n' if '\r\n</main>' in s else '\n'
    changes.append(('</main>'+eol+'<footer>', SECTION.replace('\n', eol)+'</main>'+eol+'<footer>'))
    for old,new in changes:
        s=once(s,old,new)
    restored=s
    for old,new in reversed(changes):
        restored=once(restored,new,old)
    if restored.encode('utf-8') != raw:
        raise ValueError('Unrelated bytes changed')
    if len(re.findall(r'<h1\b',s,re.I)) != 1:
        raise ValueError('Expected one H1')
    return s.encode('utf-8')

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: patch-line-community-seo.py INPUT OUTPUT')
    source,dest=map(Path,sys.argv[1:])
    if source.resolve()==dest.resolve():
        raise SystemExit('Output must be separate from input')
    dest.write_bytes(patch(source.read_bytes()))
    print('LINE SEO patch OK; exact reverse comparison passed.')
