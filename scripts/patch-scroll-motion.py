import pathlib, re, sys
ROOT = pathlib.Path(sys.argv[1])
TAG = b'<!-- ks-scroll-motion-v1 -->\n<link rel="stylesheet" href="/scroll-motion/ks-scroll.css?v=20261202">\n<script defer src="/scroll-motion/ks-scroll.js?v=20261202"></script>\n'
def patch(raw):
    if TAG in raw: return raw
    if b'ks-scroll-motion-v1' in raw: raise ValueError('unexpected existing marker')
    hits = list(re.finditer(br'</head\s*>', raw, re.I))
    if len(hits) != 1: raise ValueError('expected exactly one head closing tag')
    i = hits[0].start()
    return raw[:i] + TAG + raw[i:]
if __name__ == '__main__':
    for rel in (ROOT/'manifest').read_text().splitlines():
        before = (ROOT/'before'/rel).read_bytes()
        after = patch(before)
        assert after.replace(TAG,b'',1) == before or after == before
        out=ROOT/'after'/rel
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_bytes(after)
        print('PATCH',rel)
