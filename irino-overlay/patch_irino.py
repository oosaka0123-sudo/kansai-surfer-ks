#!/usr/bin/env python3
"""Build a candidate from a separately saved current production irino.html; no upload."""
import argparse, pathlib, re
p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('output');a=p.parse_args()
raw=pathlib.Path(a.baseline).read_bytes();s=raw.decode('utf-8')
if not re.search(r'<body\b[^>]*data-shimanto-id="irino"',s): raise SystemExit('Wrong target: Irino only')
for marker in ['<section class="spot-hero">','</head>','</body>','id="hamburger"','id="mobileMenu"']:
    if s.count(marker)!=1: raise SystemExit('Unexpected marker count: '+marker)
if 'assets/irino-overlay/' in s: raise SystemExit('Already patched; use original baseline')
hero='''<section class="ks-irino-hero" aria-label="入野のイメージ映像">
  <video class="ks-irino-video" muted playsinline preload="none" aria-hidden="true"></video>
  <video class="ks-irino-video" muted playsinline preload="none" aria-hidden="true"></video>
  <div class="ks-irino-copy"><span class="ks-irino-kicker">KANSAI SURFER KS / SHIMANTO</span><p class="ks-irino-title">入野</p><a class="ks-irino-link" href="#ks-irino-forecast">今日の波情報を見る ↓</a></div>
  <div class="ks-irino-controls"><span>イメージ映像（非ライブ）</span><button type="button">一時停止</button></div>
</section>
'''
changes=[('</head>','<link rel="stylesheet" href="assets/irino-overlay/overlay.css">\n</head>'),('<section class="spot-hero">',hero+'<section class="spot-hero" id="ks-irino-forecast">'),('</body>','<script src="assets/irino-overlay/overlay.js"></script>\n</body>')]
for old,new in changes:s=s.replace(old,new,1)
restored=s
for old,new in reversed(changes):restored=restored.replace(new,old,1)
assert restored.encode('utf-8')==raw,'Baseline content modified unexpectedly'
out=pathlib.Path(a.output)
if out.resolve()==pathlib.Path(a.baseline).resolve():raise SystemExit('Never overwrite baseline')
out.write_bytes(s.encode('utf-8'));print('Candidate built; reversible byte-for-byte. No deployment.')
