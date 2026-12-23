"""Strict allowlist. Parent HTML is live-only. Change its script and iframe URLs in place."""
from hashlib import sha256
from pathlib import Path

PAGES = {
    'ukibuchi.html': '4c46cb6975137d05a2bce1dee17cb16f207f6e607e3deb4d1a6435bec3edfb26',
    'irino.html': '123c3326b06542c17e84f9d834cdaacf05a1f7201be9276d834b43345f637289',
    'futami.html': 'aee08290f58c8b925c9c50ff51ce51add56646314a2f295944dd33a7ee1124a8',
    'hirano.html': 'd8bd3576eb12055f11b48eeb33ddb28c2e8ed580b271c38f9a309c1ac0657920',
    'oki.html': '07283f58205d75080558b9a7838d3f422c4767aca3578b3cbe6557307cb5a1a9',
}
CHARTS = {
    'shimanto/hourly/app.js': '621f7f1b7d95feeb129c16bad52d55453010793ee0a1105e19683595eac39d28',
    'shimanto/hourly/futami.html': '11ab84779b65833f96949ce6bccbd62037074355d3aeafc9f6d99662edcc7e11',
    'shimanto/hourly/hirano.html': '690d41a7986b3c02e9dd4a54af569c882a618f6f89a1ff0444d96eab7e88c358',
    'shimanto/hourly/irino.html': '72926c07e2e3985911afb4d365e649eb4d0c554d65dd37a1e07128bccfcf2cc5',
    'shimanto/hourly/oki.html': 'eb0edab0562c148687ea25e6e73914233dce68abca2e1a20d3bbf0b539e63686',
    'shimanto/hourly/ukibuchi.html': '7f50065611813afc62693c07c0abab2728163353b9db503195abbb17833bcb5e',
}
ASSETS = ('shimanto/forecast.js', 'shimanto/conditions.js', 'shimanto/hourly/forecast-adapter.js')
ORDER = (*ASSETS, *CHARTS, *PAGES)


def patch(page, data):
    if sha256(data).hexdigest() != PAGES[page]:
        raise RuntimeError('Parent HTML has changed: ' + page)
    irino = page == 'irino.html'
    old = 'irino-shared-forecast-20261205.js' if irino else 'unified.js?v=20261128-5'
    old_script = f'<script src="shimanto/{old}" defer></script>'.encode()
    new_script = (b'<script src="shimanto/forecast.js?v=20261217" defer></script>'
                  b'<script src="shimanto/conditions.js?v=20261217" defer></script>')
    frame = f'shimanto/hourly/{page}?v='.encode()
    old_frame = frame + (b'20261205-shared' if irino else b'20261128-2')
    if data.count(old_script) != 1 or data.count(old_frame) != 2:
        raise RuntimeError('Unexpected script or iframe: ' + page)
    return data.replace(old_script, new_script).replace(old_frame, frame + b'20261217')


def build(live):
    for path, expected in CHARTS.items():
        if sha256(live[path]).hexdigest() != expected:
            raise RuntimeError('Chart has changed: ' + path)
    result = {p: Path(p).read_bytes() for p in (*ASSETS, *CHARTS)}
    result.update({p: patch(p, live[p]) for p in PAGES})
    return result
