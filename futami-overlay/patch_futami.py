#!/usr/bin/env python3
"""Build a candidate from a separately saved current production futami.html; no upload."""
import argparse, pathlib, re
p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('output');a=p.parse_args()
raw=pathlib.Path(a.baseline).read_bytes();s=raw.decode('utf-8')
if not re.search(r'<body\b[^>]*data-shimanto-id="futami"',s): raise SystemExit('Wrong target: Futami only')
for marker in ['<section class="spot-hero">','</head>','</body>','id="hamburger"','id="mobileMenu"']:
    if s.count(marker)!=1: raise SystemExit('Unexpected marker count: '+marker)
if 'assets/futami-overlay/' in s: raise SystemExit('Already patched; use original baseline')
hero='''<section class="ks-futami-hero" aria-label="双海のイメージ映像">
  <video class="ks-futami-video" muted playsinline preload="none" aria-hidden="true"></video>
  <video class="ks-futami-video" muted playsinline preload="none" aria-hidden="true"></video>
  <div class="ks-futami-copy"><span class="ks-futami-kicker">KANSAI SURFER KS / SHIMANTO</span><p class="ks-futami-title">双海</p><a class="ks-futami-link" href="#ks-futami-forecast">今日の波情報を見る ↓</a></div>
  <div class="ks-futami-controls"><span>イメージ映像（非ライブ）</span><button type="button">一時停止</button></div>
</section>
'''
changes=[('</head>','<link rel="stylesheet" href="assets/futami-overlay/overlay.css">\n</head>'),('<section class="spot-hero">',hero+'<section class="spot-hero" id="ks-futami-forecast">'),('</body>','<script src="assets/futami-overlay/overlay.js"></script>\n</body>')]
for old,new in changes:s=s.replace(old,new,1)
restored=s
for old,new in reversed(changes):restored=restored.replace(new,old,1)
assert restored.encode('utf-8')==raw,'Baseline content modified unexpectedly'
out=pathlib.Path(a.output)
if out.resolve()==pathlib.Path(a.baseline).resolve():raise SystemExit('Never overwrite baseline')
out.write_bytes(s.encode('utf-8'));print('Candidate built; reversible byte-for-byte. No deployment.')
