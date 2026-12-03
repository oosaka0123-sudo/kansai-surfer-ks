#!/usr/bin/env python3
"""Patch only public, independently verified static blog posts and literal index HTML."""
import concurrent.futures as cf
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

SITE = 'https://kansai.rss7.net/blog/'
MARK = b'<!-- ks-scroll-motion-v1 -->'
POST = re.compile(r'^\d{4}-\d{2}-\d{2}-[^"\x00-\x1f\x7f/\\]+\.php$')
CSS = pathlib.Path('scroll-motion/ks-scroll.css').read_bytes()
JS = pathlib.Path('scroll-motion/ks-scroll.js').read_bytes()
assert b'</script' not in JS.lower() and b'</style' not in CSS.lower()
LEGACY_JS = subprocess.check_output(['git', 'show', '1fa6583b1f93dac8af96a0c8e42295d2eeabd4cc:scroll-motion/ks-scroll.js'])
TAG = MARK + b'\n<style id="ks-scroll-motion-css">\n' + CSS + b'\n</style>\n<script id="ks-scroll-motion-js">\n' + JS + b'\n</script>\n'

OLD_TAG = TAG.replace(JS, LEGACY_JS, 1)

def fetch(rel, version):
    url = SITE + urllib.parse.quote(rel, safe='/') + '?ks-scroll=' + urllib.parse.quote(version)
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 KS release verification', 'Cache-Control': 'no-cache'})
            with urllib.request.urlopen(req, timeout=20) as r:
                assert r.status == 200 and r.url.startswith(SITE), 'Unexpected response'
                return r.read()
        except Exception:
            if i == 2:
                raise
            time.sleep(1+i)

def inject(raw):
    if MARK in raw:
        assert raw.count(MARK) == 1, 'Multiple existing scroll blocks'
        if raw.count(TAG) == 1:
            return raw
        assert raw.count(OLD_TAG) == 1, 'Unexpected existing scroll block'
        after = raw.replace(OLD_TAG, TAG, 1)
        assert after.replace(TAG, OLD_TAG, 1) == raw
        return after
    hits = list(re.finditer(br'</body\s*>', raw, re.I))
    assert len(hits) == 1, 'Not exactly one body closing tag'
    i = hits[0].start()
    after = raw[:i] + TAG + raw[i:]
    assert after.replace(TAG, b'', 1) == raw
    return after

def same_file(path, expected):
    return path.is_file() and path.read_bytes() == expected.read_bytes()

def parallel(items, fn):
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(fn, items))

def prepare_index(w, run):
    src = w/'before/index.php'
    raw = src.read_bytes()
    # PHP tokenization, not execution: prove the closing body belongs to literal HTML.
    code = '$n=0; foreach(token_get_all(file_get_contents($argv[1])) as $t){if(is_array($t)&&$t[0]===T_INLINE_HTML){$n+=preg_match_all("~</body\\s*>~i",$t[1]);}} exit($n===1?0:1);'
    subprocess.run(['php','-r',code,str(src)],check=True)
    html = fetch('index.php',run+'-before')
    assert re.search(br'</body\s*>',html,re.I) and b'blog-card' in html, 'Unexpected index output'
    (w/'index-public-before.html').write_bytes(html)
    dst = w/'after/index.php'
    dst.write_bytes(inject(raw))
    subprocess.run(['php','-l',str(dst)],check=True)
    print('INDEX READY',flush=True)

def prepare_posts(w, run):
    listed = (w/'listing').read_text(encoding='utf-8').splitlines()
    expected = sorted({pathlib.PurePosixPath(x).name for x in listed if x.endswith('.php')})
    downloaded = sorted(x.name for x in (w/'before/posts').iterdir() if x.is_file())
    assert expected and set(expected).issubset(downloaded), 'Incomplete FTP download'
    assert len(expected) <= 2000, 'Unexpected archive size'
    def check(name):
        if not POST.fullmatch(name):
            return (name,'held: unexpected filename')
        raw = (w/'before/posts'/name).read_bytes()
        if b'<?' in raw or not re.search(br'<html\b',raw,re.I):
            return (name,'held: not static HTML')
        try:
            after = inject(raw)
        except AssertionError:
            return (name,'held: unrecognized markup')
        try:
            public = fetch('posts/'+name,run+'-before')
        except Exception as exc:
            return (name,'held: HTTP '+type(exc).__name__)
        if raw != public:
            return (name,'held: FTP/HTTP mismatch')
        if after == raw:
            return (name,'already applied')
        (w/'after/posts'/name).write_bytes(after)
        return (name,'ready')
    rows = parallel(expected,check)
    ready = [n for n,s in rows if s=='ready']
    (w/'posts-manifest.json').write_text(json.dumps(ready,ensure_ascii=False),encoding='utf-8')
    (w/'report.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
    for n,s in rows:
        if s.startswith('held'):
            print('HELD',n,s,flush=True)
    print('POSTS inventory',len(expected),'ready',len(ready),'already',sum(s=='already applied' for n,s in rows),'held',sum(s.startswith('held') for n,s in rows),flush=True)
    assert ready or all(s=='already applied' for n,s in rows), 'No safe archive candidates'
    backup = w/'public-backup'
    backup.mkdir(exist_ok=True)
    for n in ready:
        shutil.copyfile(w/'before/posts'/n,backup/n)

def compare_posts(w):
    for n in json.loads((w/'posts-manifest.json').read_text()):
        assert same_file(w/'verify/posts'/n,w/'before/posts'/n), 'Concurrent edit: '+n

def verify_posts(w, run):
    names=json.loads((w/'posts-manifest.json').read_text())
    def check(n):
        assert fetch('posts/'+n,run+'-after') == (w/'after/posts'/n).read_bytes(), 'HTTP verification mismatch: '+n
        return n
    result=parallel(names,check)
    print('POSTS VERIFIED',len(result),flush=True)

def verify_index(w, run):
    result=fetch('index.php',run+'-after')
    assert result.count(TAG)==1 and result.count(MARK)==1 and b'blog-card' in result, 'Index render verification failed'
    before=(w/'index-public-before.html').read_bytes()
    title=lambda x: re.search(br'<title[^>]*>(.*?)</title>',x,re.I|re.S)
    assert title(result) and title(before) and title(result)[1]==title(before)[1], 'Index title changed'
    print('INDEX VERIFIED; output equal except scroll block:',result.replace(TAG,b'',1)==before,flush=True)

if __name__=='__main__':
    mode,w,run=sys.argv[1],pathlib.Path(sys.argv[2]),sys.argv[3]
    {'prepare-index':lambda:prepare_index(w,run),'prepare-posts':lambda:prepare_posts(w,run),'compare-posts':lambda:compare_posts(w),'verify-posts':lambda:verify_posts(w,run),'verify-index':lambda:verify_index(w,run)}[mode]()
