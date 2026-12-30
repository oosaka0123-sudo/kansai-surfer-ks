"""Make the forecast and guide pages that the site-wide sitemap leaves out findable by search engines,
and take the "開発プレビュー" (development preview) label off the five Shimane spot pages.

The site-wide sitemap.xml is rewritten on the server by the blog, so URLs appended to it do not last
(the 2026-12-05 additions were overwritten). This release instead adds one small static sitemap,
sitemap-pages.xml, and points robots.txt at it and at the local blog's own sitemap.
On the five Shimane pages only the label's opening words go; the forecast disclaimer after it stays.
Nothing else changes: no other page, no sitemap.xml.
"""
import re
import xml.etree.ElementTree as ET

SITE = 'https://kansai.rss7.net'
SITEMAP = 'sitemap-pages.xml'
ROBOTS = 'robots.txt'
SHIMANE = tuple('shimane-' + s + '.html' for s in ('koura', 'kumura', 'hane', 'senjo', 'otsuka'))
LABEL = '開発プレビュー：海岸・モデル格子を確認中。'.encode('utf-8')
DISCLAIMER = '表示値は沖合モデルの参考予報で、現地の砕波サイズ・安全性・評価点ではありません。'.encode('utf-8')
# The labels go first; the new sitemap exists before robots.txt points at it.
ORDER = SHIMANE + (SITEMAP, ROBOTS)
# Public pages that are search-visible (no noindex) but listed in no sitemap, checked 2026-12-16.
PAGES = (
    'shimane-koura.html', 'shimane-kumura.html', 'shimane-hane.html', 'shimane-senjo.html', 'shimane-otsuka.html',
    'ukibuchi.html', 'irino.html', 'futami.html', 'hirano.html', 'oki.html',
    'komatsu_guide.html', 'irago_guide.html', 'shizunami_guide.html',
    'hamadutu_guide.html', 'takahama_guide.html', 'hakuto_guide.html',
    'line/', 'gear/', 'about.html', 'privacy.html',
)
MAIN_LINE = 'Sitemap: ' + SITE + '/sitemap.xml'
NEW_LINES = ('Sitemap: ' + SITE + '/' + SITEMAP, 'Sitemap: ' + SITE + '/local-blog/sitemap.xml')
NS = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
ROBOTS_META = re.compile(rb'<meta\b[^>]*\bname=["\']?(?:robots|googlebot)["\']?[^>]*>', re.I)
CANONICAL = re.compile(rb'<link\b[^>]*\brel=["\']?canonical["\']?[^>]*\bhref=["\']([^"\']+)["\']', re.I)


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def url(page):
    return SITE + '/' + page


def sitemap_bytes():
    body = ''.join('  <url><loc>' + url(p) + '</loc></url>\n' for p in PAGES)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + '</urlset>\n').encode('utf-8')


def shimanto_sitemap_bytes():
    """The area release extends the original static sitemap by exactly one URL."""
    return sitemap_bytes().replace(b'</urlset>\n', b'  <url><loc>https://kansai.rss7.net/shimanto/</loc></url>\n</urlset>\n', 1)


def locations(blob):
    xml = ET.fromstring(blob)
    check(xml.tag == NS + 'urlset', 'Unexpected sitemap type')
    return [item.findtext(NS + 'loc') for item in xml.findall(NS + 'url')]


def check_page(page, raw, robots_header):
    """A listed page must be a normal, indexable page that names itself (or nothing) as canonical."""
    check('noindex' not in (robots_header or '').lower(), 'Robots header blocks ' + page)
    for tag in ROBOTS_META.findall(raw):
        check(b'noindex' not in tag.lower(), 'Page is noindex: ' + page)
    found = CANONICAL.findall(raw)
    check(len(found) <= 1, 'More than one canonical: ' + page)
    if found:
        check(found[0].decode() in (url(page), url(page).removesuffix('/')), 'Canonical points elsewhere: ' + page)
    check(b'<html' in raw[:2048].lower() and b'</html>' in raw.lower(), 'Not a full HTML page: ' + page)


def transform_robots(raw):
    """Add the two sitemap lines right after the site-wide one; refuse anything unexpected."""
    text = raw.decode('utf-8')
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.split(nl)  # the live file has no final newline; either form is kept as it is
    check(lines.count(MAIN_LINE) == 1, 'robots.txt site sitemap line changed')
    check(not any(l.strip().lower().startswith('disallow:') and l.split(':', 1)[1].strip() for l in lines), 'robots.txt has a Disallow rule')
    others = [l for l in lines if l.lower().startswith('sitemap:') and l != MAIN_LINE]
    check(not others, 'robots.txt already lists other sitemaps: ' + ', '.join(others))
    at = lines.index(MAIN_LINE) + 1
    out = nl.join(lines[:at] + list(NEW_LINES) + lines[at:]).encode('utf-8')
    check(out.replace(nl.join(('',) + NEW_LINES).encode(), b'', 1) == raw, 'Out of scope robots.txt edit')
    return out


def unlabel(page, raw):
    """Remove the preview label's opening words once; keep the disclaimer that follows it."""
    check(raw.count(LABEL) == 1 and raw.count(LABEL + DISCLAIMER) == 1, 'Unexpected preview label: ' + page)
    out = raw.replace(LABEL, b'', 1)
    check(out.count(DISCLAIMER) == raw.count(DISCLAIMER) and '開発プレビュー'.encode() not in out, 'Out of scope label edit: ' + page)
    return out


def transform(live):
    """live: {page: bytes, robots.txt: bytes, sitemap-pages.xml: bytes or None} -> files to write."""
    check(set(live) == set(ORDER), 'Unexpected patch scope')
    new_map = sitemap_bytes()
    check(locations(new_map) == [url(p) for p in PAGES], 'Sitemap does not list exactly the pages')
    check(live[SITEMAP] in (None, new_map), 'Something else is already at /' + SITEMAP)
    out = {p: unlabel(p, live[p]) for p in SHIMANE}
    out[SITEMAP] = new_map
    out[ROBOTS] = transform_robots(live[ROBOTS])
    return out


def already_done(live):
    """True when an earlier run already wrote every file."""
    if any(LABEL in live[p] or DISCLAIMER not in live[p] for p in SHIMANE):
        return False
    if live[SITEMAP] not in (sitemap_bytes(), shimanto_sitemap_bytes()):
        return False
    text = live[ROBOTS].decode('utf-8', 'replace')
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.split(nl)
    at = lines.index(MAIN_LINE) if MAIN_LINE in lines else -1
    return at >= 0 and tuple(lines[at + 1:at + 1 + len(NEW_LINES)]) == NEW_LINES
