"""Offline checks for search-pages-release. No network, no secrets: python3 -E test_patch.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch  # noqa: E402

LIVE_ROBOTS = b'User-agent: *\nAllow: /\n\nSitemap: https://kansai.rss7.net/sitemap.xml\n'
FAILS = []


def ok(cond, msg):
    if not cond:
        FAILS.append(msg)


def refuses(fn, msg):
    try:
        fn()
    except RuntimeError:
        return
    FAILS.append('should refuse: ' + msg)


def page(canonical=None, robots=None):
    head = ''
    if robots:
        head += f'<meta name="robots" content="{robots}">'
    if canonical:
        head += f'<link rel="canonical" href="{canonical}">'
    return f'<!doctype html><html lang="ja"><head>{head}</head><body>x</body></html>'.encode()


SHIMANE_PAGE = ('<!doctype html><html lang="ja"><head></head><body><p class="spot-intro">開発プレビュー：海岸・モデル格子を確認中。'
                '表示値は沖合モデルの参考予報で、現地の砕波サイズ・安全性・評価点ではありません。</p></body></html>').encode()


def live(**over):
    base = {p: SHIMANE_PAGE for p in patch.SHIMANE}
    base[patch.ROBOTS] = LIVE_ROBOTS
    base[patch.SITEMAP] = None
    base.update({k.replace('_', '.'): v for k, v in over.items()})
    return base


def main():
    out = patch.transform(live())
    ok(set(out) == set(patch.SHIMANE) | {patch.ROBOTS, patch.SITEMAP}, 'writes only the five Shimane pages, robots.txt and sitemap-pages.xml')
    for p in patch.SHIMANE:
        ok(out[p] == SHIMANE_PAGE.replace(patch.LABEL, b''), 'only the label words go: ' + p)
        ok('開発プレビュー'.encode() not in out[p] and patch.DISCLAIMER in out[p], 'disclaimer stays: ' + p)
    ok(patch.ORDER[-2:] == (patch.SITEMAP, patch.ROBOTS), 'robots.txt is written last')
    ok(out[patch.ROBOTS] == LIVE_ROBOTS + b'Sitemap: https://kansai.rss7.net/sitemap-pages.xml\n'
       b'Sitemap: https://kansai.rss7.net/local-blog/sitemap.xml\n', 'robots.txt gains exactly two lines: ' + repr(out[patch.ROBOTS]))
    locs = patch.locations(out[patch.SITEMAP])
    ok(len(locs) == len(set(locs)) == len(patch.PAGES) == 20, 'twenty distinct pages')
    ok(patch.locations(patch.shimanto_sitemap_bytes()) == locs + ['https://kansai.rss7.net/shimanto/'], 'Shimanto extends original sitemap by one URL')
    ok(patch.already_done({**out, patch.SITEMAP: patch.shimanto_sitemap_bytes()}), 'legacy release does not overwrite expanded sitemap')
    ok(all(u.startswith('https://kansai.rss7.net/') for u in locs), 'same-site URLs only')
    ok('https://kansai.rss7.net/sitemap.xml' not in locs and not any('local-blog' in u for u in locs), 'no sitemap or local blog in the page list')
    ok(not any(u.endswith(('forecast-10day/', 'daily/')) for u in locs), 'forecast-10day (PR #341) and daily (other project) stay out')
    crlf = LIVE_ROBOTS.replace(b'\n', b'\r\n')
    ok(patch.transform(live(robots_txt=crlf))[patch.ROBOTS].count(b'\r\n') == 6, 'CRLF robots keeps CRLF')
    ok(patch.transform({**live(), patch.SITEMAP: out[patch.SITEMAP]})[patch.ROBOTS] == out[patch.ROBOTS], 'a stale earlier sitemap of ours is accepted')
    ok(patch.already_done(out), 'a finished release is recognised')
    ok(not patch.already_done({**out, patch.SHIMANE[0]: SHIMANE_PAGE}), 'a page still labelled is not done')
    ok(not patch.already_done(live()), 'a fresh site is not done')
    refuses(lambda: patch.transform({**live(), patch.ROBOTS: out[patch.ROBOTS]}), 'robots already lists other sitemaps')
    refuses(lambda: patch.transform({**live(), patch.SITEMAP: b'<urlset/>'}), 'another file at sitemap-pages.xml')
    refuses(lambda: patch.transform({**live(), patch.ROBOTS: b'User-agent: *\nDisallow: /\nSitemap: https://kansai.rss7.net/sitemap.xml\n'}), 'Disallow rule')
    refuses(lambda: patch.transform({**live(), patch.ROBOTS: b'User-agent: *\nAllow: /\n'}), 'missing site sitemap line')
    bare = LIVE_ROBOTS.rstrip(b'\n')  # production has no final newline
    ok(patch.transform({**live(), patch.ROBOTS: bare})[patch.ROBOTS] == bare + b'\nSitemap: https://kansai.rss7.net/sitemap-pages.xml'
       b'\nSitemap: https://kansai.rss7.net/local-blog/sitemap.xml', 'robots.txt without a final newline keeps that form')
    ok(patch.already_done({**out, patch.ROBOTS: patch.transform({**live(), patch.ROBOTS: bare})[patch.ROBOTS]}), 'done is recognised without a final newline')
    refuses(lambda: patch.transform({patch.ROBOTS: LIVE_ROBOTS, patch.SITEMAP: None}), 'wrong scope')
    refuses(lambda: patch.transform({**live(), patch.SHIMANE[1]: SHIMANE_PAGE.replace(patch.LABEL, b'')}), 'a page without the label')
    refuses(lambda: patch.transform({**live(), patch.SHIMANE[2]: SHIMANE_PAGE.replace(b'</p>', b'</p>' + SHIMANE_PAGE)}), 'a page with the label twice')
    patch.check_page('oki.html', page('https://kansai.rss7.net/oki.html'), '')
    patch.check_page('about.html', page(), '')
    patch.check_page('line/', page('https://kansai.rss7.net/line/', 'index,follow'), '')
    refuses(lambda: patch.check_page('oki.html', page(robots='noindex,follow'), ''), 'noindex page')
    refuses(lambda: patch.check_page('oki.html', page(), 'noindex'), 'noindex header')
    refuses(lambda: patch.check_page('oki.html', page('https://kansai.rss7.net/irino.html'), ''), 'canonical elsewhere')
    refuses(lambda: patch.check_page('oki.html', b'not html', ''), 'not a page')
    if FAILS:
        print('FAIL'); print('\n'.join(FAILS)); return 1
    print('PASS: Shimane labels removed (disclaimer kept); sitemap-pages.xml lists 20 pages; robots.txt gains two Sitemap lines; unsafe states refused')
    return 0


if __name__ == '__main__':
    sys.exit(main())
