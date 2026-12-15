"""Add only the canonical 10-day forecast URL to a current sitemap."""
import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

URL = "https://kansai.rss7.net/forecast-10day/"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

def locations(raw):
    root = ET.fromstring(raw)
    if root.tag != NS + "urlset":
        raise ValueError("Unexpected sitemap root")
    return [n.findtext(NS + "loc") for n in root.findall(NS + "url")]

def patch(raw):
    old = locations(raw)
    if not old or any(not u or not u.startswith("https://kansai.rss7.net/") for u in old):
        raise ValueError("Unexpected sitemap URLs")
    if old.count(URL) == 1:
        return raw
    if old.count(URL) > 1 or raw.count(b"</urlset>") != 1:
        raise ValueError("Unexpected duplicate or closing tag")
    nl = b"\r\n" if b"\r\n" in raw else b"\n"
    added = b"  <url><loc>" + URL.encode() + b"</loc></url>" + nl
    out = raw.replace(b"</urlset>", added + b"</urlset>", 1)
    if locations(out) != old + [URL] or out.replace(added, b"", 1) != raw:
        raise ValueError("Out of scope sitemap change")
    return out

def test():
    for nl in (b"\n", b"\r\n"):
        raw = nl.join([b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">', b'  <url><loc>https://kansai.rss7.net/</loc></url>', b'</urlset>']) + nl
        out = patch(raw)
        assert locations(out) == locations(raw) + [URL]
        assert patch(out) == out
        assert out.replace(b"  <url><loc>" + URL.encode() + b"</loc></url>" + nl, b"", 1) == raw
    for invalid in (b"<sitemapindex/>", b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>', b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.org/</loc></url></urlset>'):
        try:
            patch(invalid)
        except ValueError:
            continue
        raise AssertionError("Invalid sitemap accepted")
    print("SITEMAP TESTS PASS")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["test", "patch"])
    parser.add_argument("source", nargs="?")
    parser.add_argument("destination", nargs="?")
    args = parser.parse_args()
    if args.mode == "test":
        test()
    else:
        Path(args.destination).write_bytes(patch(Path(args.source).read_bytes()))
