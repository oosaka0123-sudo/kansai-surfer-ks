#!/usr/bin/env python3
"""Weekly read-only check of the auto-published blogs.

It only reads: public pages over HTTP GET and post JSON files on disk.
It never writes to the site, the posts, or any deploy setting, and it calls
no paid or AI API. The result is a Markdown report.

  python3 scripts/weekly_blog_check.py --site kansai --out report.md
  python3 scripts/weekly_blog_check.py --site kanto --posts-dir content/local-blog/posts \
      --posts-dir blog-branch/content/local-blog/posts --out report.md
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

JST = dt.timezone(dt.timedelta(hours=9))
UA = "KS-weekly-blog-check/1.0 (read-only; GET only)"
FETCH_DELAY = 0.7  # seconds between requests to the same site

SITES = {
    "kansai": {
        "name": "関西サーファーKS",
        "index": "https://kansai.rss7.net/blog/index.php",
        "base": "https://kansai.rss7.net/",
        "greeting": "おはようございます、木山です。",
    },
    "kanto": {
        "name": "関東サーファーKS 地域ブログ",
        "index": "https://kanto.rss7.net/blog/",
        "base": "https://kanto.rss7.net/",
    },
}

# Words that suggest missing data or a broken template in reader-facing text.
WARN_WORDS = ["不明", "データなし", "取得できません", "取得できませんでした", "エラー",
              "undefined", "NaN", "null", "{{", "}}", "Warning:", "Fatal error", "Notice:",
              "Lorem", "TODO", "[object Object]"]
# Social sites often refuse bots; a refusal there is "could not check", not "broken".
SOFT_HOSTS = ("x.com", "twitter.com", "instagram.com", "facebook.com", "tiktok.com",
              "youtube.com", "www.youtube.com", "www.instagram.com", "www.facebook.com",
              "www.tiktok.com")
SKIP_LINK_PATTERNS = ("/admin/",)


# ---------------------------------------------------------------- fetching
class Fetcher:
    def __init__(self, delay: float = FETCH_DELAY, timeout: int = 25):
        self.delay = delay
        self.timeout = timeout
        self.cache: dict = {}
        self.last: dict[str, float] = {}

    def _wait(self, url: str) -> None:
        host = urllib.parse.urlsplit(url).netloc
        since = time.time() - self.last.get(host, 0)
        if since < self.delay:
            time.sleep(self.delay - since)
        self.last[host] = time.time()

    def get(self, url: str, want_body: bool = True) -> tuple[int, str]:
        """Return (status, body). status 0 means a network error."""
        if url in self.cache:  # a full GET answers both kinds of request
            return self.cache[url]
        if not want_body and ("probe", url) in self.cache:
            return self.cache[("probe", url)]
        self._wait(url)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja"})
        if not want_body:
            req.add_header("Range", "bytes=0-2047")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = r.read() if want_body else r.read(2048)
                status = r.status
                body = data.decode("utf-8", "replace") if want_body else ""
        except urllib.error.HTTPError as e:
            status, body = e.code, ""
        except Exception:  # DNS, timeout, TLS...
            status, body = 0, ""
        result = (status, body)
        self.cache[url if want_body else ("probe", url)] = result
        return result


# ---------------------------------------------------------------- HTML parsing
class PageParser(HTMLParser):
    """Collect links, images and the readable text of the main content."""

    SKIP = {"script", "style", "noscript", "template"}
    CHROME = {"header", "nav", "footer", "aside"}
    BLOCK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "section",
             "article", "tr", "dt", "dd", "blockquote", "figcaption"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []  # (href, container) container in {"main","page"}
        self.images: list[tuple[str, str]] = []
        self.svg_count = 0
        self.title = ""
        self.h1 = ""
        self._in_h1 = False
        self.og_image = ""
        self._stack: list[str] = []
        self._skip = 0
        self._chrome = 0
        self._main = 0  # depth inside <article> or <main>
        self._in_title = False
        self._a_href: str | None = None
        self._a_text: list[str] = []
        self.anchors: list[tuple[str, str]] = []  # (href, text)
        self.main_text: list[str] = []
        self.page_text: list[str] = []
        self.saw_main = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.SKIP:
            self._skip += 1
        if tag in self.CHROME:
            self._chrome += 1
        if tag in ("article", "main"):
            self._main += 1
            self.saw_main = True
        if tag == "title":
            self._in_title = True
        if tag == "h1" and not self.h1:
            self._in_h1 = True
        if tag == "meta" and a.get("property") == "og:image":
            self.og_image = a.get("content") or ""
        where = "main" if self._main and not self._chrome else "page"
        if tag == "a" and a.get("href"):
            self.links.append((a["href"], where))
            self._a_href = a["href"]
            self._a_text = []
        if tag in ("img", "source"):
            src = a.get("src") or (a.get("srcset") or "").split(" ")[0]
            if src:
                self.images.append((src, where))
        if tag == "svg" and where == "main":
            self.svg_count += 1
        if tag in self.BLOCK:
            self._newline()
        self._stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag in self.CHROME and self._chrome:
            self._chrome -= 1
        if tag in ("article", "main") and self._main:
            self._main -= 1
        if tag == "title":
            self._in_title = False
        if tag == "h1":
            self._in_h1 = False
        if tag == "a" and self._a_href is not None:
            self.anchors.append((self._a_href, "".join(self._a_text).strip()))
            self._a_href = None
        if tag in self.BLOCK:
            self._newline()

    def _newline(self):
        for buf in (self.main_text, self.page_text):
            if buf and buf[-1] != "\n":
                buf.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_h1:
            self.h1 += data
        if self._skip:
            return
        if self._a_href is not None:
            self._a_text.append(data)
        if not self._chrome:
            self.page_text.append(data)
            if self._main:
                self.main_text.append(data)

    def text(self) -> str:
        raw = "".join(self.main_text if self.saw_main and "".join(self.main_text).strip()
                      else self.page_text)
        lines = [re.sub(r"[ \t　]+", " ", ln).strip() for ln in raw.split("\n")]
        return "\n".join(ln for ln in lines if ln)


def parse(body: str) -> PageParser:
    p = PageParser()
    try:
        p.feed(body)
        p.close()
    except Exception:
        pass
    return p


# ---------------------------------------------------------------- text checks
SENT_SPLIT = re.compile(r"(?<=[。！？!?])|\n")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENT_SPLIT.split(text) if s and s.strip()]


def norm_sentence(s: str) -> str:
    s = re.sub(r"\d+", "#", s)  # numbers and dates change daily; wording is what repeats
    return re.sub(r"\s+", "", s)


def ngrams(text: str, n: int = 4) -> set[str]:
    t = re.sub(r"\s+", "", text)
    return {t[i:i + n] for i in range(max(0, len(t) - n + 1))}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


MISSING_WORD = re.compile(r"(?:^|[。！？\n「（、])\s*([のがをはへ][^\s。]{1,14})")


def missing_word_hints(text: str) -> list[str]:
    """Clauses that start with a bare particle, e.g. 「の安定した三角波」: a word was dropped."""
    hits = []
    for m in MISSING_WORD.finditer(text):
        frag = m.group(1)
        # Common words that legitimately start with these kana.
        if re.match(r"(のんびり|のみ|のち|のぼ|のび|のり|の前|が少|がっ|がん|はじ|はず|は$|へと|をはじめ)", frag):
            continue
        if frag.startswith(("は", "へ")) and len(frag) < 4:
            continue
        hits.append(frag)
    return hits[:5]


def warn_counts(text: str) -> dict[str, int]:
    out = {}
    for w in WARN_WORDS:
        c = text.count(w)
        if c:
            out[w] = c
    return out


# ---------------------------------------------------------------- link checks
def classify(status: int, url: str) -> str:
    host = urllib.parse.urlsplit(url).netloc.lower()
    if 200 <= status < 400:
        return "ok"
    if host in SOFT_HOSTS or host.endswith(SOFT_HOSTS):
        return "unchecked"
    if status in (401, 403, 405, 429):
        return "unchecked"
    return "broken"


def check_urls(fetcher: Fetcher, urls: list[str], limit: int = 80) -> tuple[list[tuple[str, int]], list[tuple[str, int]], int]:
    broken, unchecked = [], []
    checked = 0
    for u in urls[:limit]:
        status, _ = fetcher.get(u, want_body=False)
        if status in (0, 405, 416):  # some servers dislike Range; try a plain GET once
            status, _ = fetcher.get(u, want_body=True)
        checked += 1
        kind = classify(status, u)
        if kind == "broken":
            broken.append((u, status))
        elif kind == "unchecked":
            unchecked.append((u, status))
    return broken, unchecked, checked


# ---------------------------------------------------------------- site: kansai
KANSAI_POST = re.compile(r"/blog/posts/(\d{4}-\d{2}-\d{2})-(wave-today|wave-forecast)-(\d{8})\.php$")
KANSAI_ANY_POST = re.compile(r"/blog/posts/(\d{4}-\d{2}-\d{2})-[\w-]+\.php$")


def ymd(d: dt.date) -> str:
    return d.strftime("%Y%m%d")


def kansai_collect(fetcher: Fetcher, cfg: dict) -> tuple[int, dict[str, dict]]:
    status, body = fetcher.get(cfg["index"])
    posts: dict[str, dict] = {}
    if status != 200:
        return status, posts
    p = parse(body)
    for href, text in p.anchors:
        url = urllib.parse.urljoin(cfg["index"], href).split("#")[0]
        path = urllib.parse.urlsplit(url).path
        if not KANSAI_ANY_POST.search(path):
            continue
        m = KANSAI_POST.search(path)
        entry = posts.setdefault(url, {"url": url, "title": "", "kind": "other",
                                       "published": KANSAI_ANY_POST.search(path).group(1)})
        if text and len(text) > len(entry["title"]):
            entry["title"] = re.sub(r"\s+", " ", text)
        if m:
            entry["kind"] = m.group(2)
            entry["target"] = m.group(3)
    return status, posts


def kansai_expected(start: dt.date, end: dt.date, now: dt.datetime) -> list[tuple[str, str]]:
    """Slots that should exist: (label, url-path-fragment)."""
    out = []
    d = start
    while d <= end:
        if d < now.date() or now.hour >= 8:
            out.append((f"{d.month}/{d.day} 7時「今日の波」", f"{d.isoformat()}-wave-today-{ymd(d)}"))
        if d < now.date() or now.hour >= 18:
            nxt = d + dt.timedelta(days=1)
            out.append((f"{d.month}/{d.day} 17時「明日の波予想」", f"{d.isoformat()}-wave-forecast-{ymd(nxt)}"))
        d += dt.timedelta(days=1)
    return out


# ---------------------------------------------------------------- site: kanto
KANTO_POST = re.compile(r"/blog/(\d{4}-\d{2}-\d{2})-([\w-]+)/?$")


def kanto_load_json(dirs: list[str]) -> dict[str, dict]:
    posts = {}
    for d in dirs:
        for path in sorted(glob.glob(os.path.join(d, "*.json"))):
            try:
                with open(path, encoding="utf-8") as f:
                    j = json.load(f)
            except Exception as e:  # report unreadable files, do not stop
                posts[os.path.basename(path)] = {"error": f"JSONとして読めません: {e}", "file": path}
                continue
            if not isinstance(j, dict) or "slug" not in j or "date" not in j:
                continue
            key = f"{j['date']}-{j['slug']}"
            j["file"] = path
            posts[key] = j  # later dirs (the content branch) win
    return posts


def kanto_text(j: dict) -> str:
    parts = [j.get("title", ""), j.get("lead", "")]
    for f in j.get("facts", []) or []:
        parts.append(f"{f.get('label', '')}：{f.get('value', '')}")
    for s in j.get("sections", []) or []:
        parts.append(s.get("heading", ""))
        parts.extend(s.get("paragraphs", []) or [])
    return "\n".join(p for p in parts if p)


# ---------------------------------------------------------------- report
class Report:
    def __init__(self, title: str):
        self.title = title
        self.issues: list[str] = []
        self.notes: list[str] = []
        self.sections: list[str] = []

    def issue(self, s: str):
        self.issues.append(s)

    def note(self, s: str):
        self.notes.append(s)

    def add(self, s: str):
        self.sections.append(s)

    def render(self) -> str:
        out = [f"# {self.title}", ""]
        if self.issues:
            out.append(f"**要確認 {len(self.issues)} 件**")
            out.append("")
            out += [f"- {s}" for s in self.issues]
        else:
            out.append("**要確認 0 件**（大きな問題は見つかりませんでした）")
        if self.notes:
            out += ["", "参考:"] + [f"- {s}" for s in self.notes]
        out += ["", "---", ""] + self.sections
        out += ["", "_このチェックは読むだけです。記事・配信設定・本番ファイルは一切変更していません。_"]
        return "\n".join(out) + "\n"


def repeated_sentences(texts: dict[str, str], ignore: set[str], min_len: int = 22, min_posts: int = 3):
    seen: dict[str, set[str]] = {}
    sample: dict[str, str] = {}
    for key, text in texts.items():
        for s in sentences(text):
            if len(s) < min_len:
                continue
            n = norm_sentence(s)
            if n in ignore:
                continue
            seen.setdefault(n, set()).add(key)
            sample.setdefault(n, s)
    rep = [(len(v), sample[k]) for k, v in seen.items() if len(v) >= min_posts]
    rep.sort(key=lambda x: (-x[0], x[1]))
    return rep


def similar_pairs(texts: dict[str, str], threshold: float):
    keys = sorted(texts)
    grams = {k: ngrams(texts[k]) for k in keys}
    pairs = []
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            s = jaccard(grams[a], grams[b])
            if s >= threshold:
                pairs.append((s, a, b))
    pairs.sort(reverse=True)
    return pairs


def short(s: str, n: int = 60) -> str:
    s = s.replace("\n", " ")
    return s if len(s) <= n else s[: n - 1] + "…"


def run_kansai(args, fetcher: Fetcher, now: dt.datetime) -> Report:
    cfg = SITES["kansai"]
    end = now.date()
    start = end - dt.timedelta(days=args.days - 1)
    rep = Report(f"{cfg['name']} 週次ブログチェック（{start:%m/%d}〜{end:%m/%d}）")
    status, posts = kansai_collect(fetcher, cfg)
    if status != 200:
        rep.issue(f"ブログ一覧 {cfg['index']} が開けません（HTTP {status}）。")
        return rep
    by_path = {urllib.parse.urlsplit(u).path.rsplit("/", 1)[-1][:-4]: e for u, e in posts.items()}

    # 1. schedule
    expected = kansai_expected(start, end, now)
    missing = [label for label, frag in expected if frag not in by_path]
    rows = []
    for label, frag in expected:
        rows.append(f"| {label} | {'○' if frag in by_path else '×（一覧にない）'} |")
    if missing:
        rep.issue(f"予定どおり出ていない記事 {len(missing)} 本（{len(expected)} 本中）: " + "、".join(missing[:8])
                  + (" ほか" if len(missing) > 8 else ""))
    rep.add("## 1. 予定どおり出ているか\n\n| 枠 | 公開 |\n|---|---|\n" + "\n".join(rows) + "\n")

    # 2. each post in the window
    window = [e for e in posts.values()
              if start.isoformat() <= e["published"] <= end.isoformat()]
    window.sort(key=lambda e: (e["published"], e["kind"]))
    texts: dict[str, str] = {}
    table = ["| 記事 | 文字数 | 気になる語 | 語の抜けの疑い | 画像 |", "|---|---|---|---|---|"]
    all_links: list[str] = []
    all_images: list[str] = []
    lengths = []
    for e in window:
        st, body = fetcher.get(e["url"])
        name = short(e["title"] or e["url"].rsplit("/", 1)[-1], 40)
        if st != 200:
            rep.issue(f"記事が開けません（HTTP {st}）: {e['url']}")
            table.append(f"| {name} | 開けない（{st}） | | | |")
            continue
        p = parse(body)
        page_title = re.sub(r"\s+", " ", p.h1 or p.title.split("|")[0]).strip()
        if page_title:
            e["title"] = page_title
            name = short(page_title, 40)
        text = p.text()
        texts[e["url"]] = text
        lengths.append((len(text), e))
        warns = warn_counts(text)
        hints = missing_word_hints(text)
        imgs = [urllib.parse.urljoin(e["url"], s) for s, where in p.images if where == "main"]
        if not imgs and p.og_image:
            imgs = [urllib.parse.urljoin(e["url"], p.og_image)]
        content_imgs = [u for u in imgs if "logo" not in u.rsplit("/", 1)[-1]]
        all_images += content_imgs
        for href, where in p.links:
            u = urllib.parse.urljoin(e["url"], href).split("#")[0]
            if u.startswith(("http://", "https://")) and not any(x in u for x in SKIP_LINK_PATTERNS):
                all_links.append(u)
        e["text_len"] = len(text)
        table.append(f"| [{name}]({e['url']}) | {len(text)} | "
                     f"{'、'.join(f'{k}×{v}' for k, v in warns.items()) or '—'} | "
                     f"{'、'.join('「' + h + '」' for h in hints[:3]) or '—'} | "
                     f"{len(content_imgs) or '×なし'} |")
        if warns:
            rep.issue(f"{short(e['title'], 30)}: 気になる語 " + "、".join(f"「{k}」{v}回" for k, v in warns.items()))
        if hints:
            rep.issue(f"{short(e['title'], 30)}: 語が抜けている疑い " + "、".join(f"「{h}」" for h in hints[:3]))
        if not content_imgs:
            rep.issue(f"{short(e['title'], 30)}: 本文に画像がありません")
        if e["kind"] == "wave-today" and cfg["greeting"] not in text:
            rep.note(f"{short(e['title'], 30)}: 決まりの書き出し「{cfg['greeting']}」が見つかりません")
    if lengths:
        med = sorted(x[0] for x in lengths)[len(lengths) // 2]
        for n, e in lengths:
            if n < med * 0.5:
                rep.issue(f"{short(e['title'], 30)}: ほかの記事より極端に短い（{n}字、中央値 {med}字）")
    rep.add(f"## 2. 記事ごとの状態（{len(window)} 本）\n\n" + "\n".join(table) + "\n")

    # 3. repetition
    rep.add(repetition_section(rep, texts, {norm_sentence(cfg["greeting"])}, posts_label=lambda u: u))
    # opening topic vs the previous day
    openings = []
    for e in window:
        if e["kind"] != "wave-today" or e["url"] not in texts:
            continue
        t = texts[e["url"]]
        i = t.find(cfg["greeting"])
        body = t[i + len(cfg["greeting"]):] if i >= 0 else t
        openings.append((e, "".join(sentences(body)[:3])))
    same_open = []
    for (e1, o1), (e2, o2) in zip(openings, openings[1:]):
        s = jaccard(ngrams(o1), ngrams(o2))
        if s >= 0.35:
            same_open.append(f"{e1['published']} と {e2['published']}（似ている度 {s:.0%}）")
    if same_open:
        rep.issue("朝の記事の冒頭の話題が前日とよく似ています: " + "、".join(same_open))

    # 4. links and images
    rep.add(link_section(rep, fetcher, sorted(set(all_links)), sorted(set(all_images))))
    return rep


def repetition_section(rep: Report, texts: dict[str, str], ignore: set[str], posts_label) -> str:
    lines = ["## 3. 同じ話題・同じ言い回しの繰り返し", ""]
    repeated = repeated_sentences(texts, ignore)
    if repeated:
        lines.append(f"3本以上の記事に同じ文（数字だけ違うものを含む）が出ています。上位 {min(10, len(repeated))} 件:")
        lines.append("")
        lines += [f"- {n}本: 「{short(s, 70)}」" for n, s in repeated[:10]]
        if len(repeated) >= 5:
            rep.issue(f"同じ文の使い回しが {len(repeated)} 種類あります（3本以上に同じ文）。")
        else:
            rep.note(f"同じ文の使い回しが {len(repeated)} 種類あります。")
    else:
        lines.append("3本以上の記事に出る同じ文はありません。")
    pairs = similar_pairs(texts, 0.6)
    if pairs:
        lines.append("")
        lines.append("全体がとてもよく似ている記事の組:")
        lines += [f"- {s:.0%}: {short(posts_label(a), 70)} / {short(posts_label(b), 70)}" for s, a, b in pairs[:5]]
        rep.issue(f"中身がとてもよく似ている記事の組が {len(pairs)} 組あります（4文字単位で60%以上が同じ）。")
    return "\n".join(lines) + "\n"


def link_section(rep: Report, fetcher: Fetcher, links: list[str], images: list[str]) -> str:
    lines = ["## 4. 画像とリンク", ""]
    b_img, u_img, n_img = check_urls(fetcher, images, limit=40)
    b_link, u_link, n_link = check_urls(fetcher, links, limit=80)
    lines.append(f"- 画像: {n_img} 個を確認、表示できない {len(b_img)} 個")
    lines.append(f"- リンク: {n_link} 個を確認（全 {len(links)} 個）、切れている {len(b_link)} 個、相手側が機械の確認を断ったもの {len(u_link)} 個")
    for u, st in b_img:
        rep.issue(f"画像が表示できません（HTTP {st or '接続できず'}）: {u}")
    for u, st in b_link:
        rep.issue(f"リンク切れ（HTTP {st or '接続できず'}）: {u}")
    if b_img or b_link:
        lines.append("")
        lines += [f"- ×{st or '接続できず'} {u}" for u, st in b_img + b_link]
    return "\n".join(lines) + "\n"


def run_kanto(args, fetcher: Fetcher, now: dt.datetime) -> Report:
    cfg = SITES["kanto"]
    end = now.date()
    start = end - dt.timedelta(days=args.days - 1)
    rep = Report(f"{cfg['name']} 週次ブログチェック（{start:%m/%d}〜{end:%m/%d}）")
    posts = kanto_load_json(args.posts_dir or [])
    for k, j in posts.items():
        if "error" in j:
            rep.issue(f"{j['file']}: {j['error']}")
    posts = {k: j for k, j in posts.items() if "error" not in j}

    status, body = fetcher.get(cfg["index"])
    live: dict[str, str] = {}
    if status != 200:
        rep.issue(f"本番のブログ一覧 {cfg['index']} が開けません（HTTP {status}）。")
    else:
        for href, text in parse(body).anchors:
            url = urllib.parse.urljoin(cfg["index"], href).split("#")[0]
            m = KANTO_POST.search(urllib.parse.urlsplit(url).path)
            if m:
                live[f"{m.group(1)}-{m.group(2)}"] = url

    dates = sorted(j["date"] for j in posts.values())
    first = dt.date.fromisoformat(dates[0]) if dates else end
    slot_start = max(start, first)
    rows = []
    missing = []
    d = slot_start
    by_date: dict[str, list[dict]] = {}
    for j in posts.values():
        by_date.setdefault(j["date"], []).append(j)
    while d <= end:
        got = by_date.get(d.isoformat(), [])
        # The routine runs at 5:47 JST; do not count today before 7:00.
        due = d < now.date() or now.hour >= 7
        if not got and due:
            missing.append(f"{d.month}/{d.day}")
        rows.append(f"| {d.month}/{d.day} | {len(got) if got else ('×' if due else 'まだ')} |")
        d += dt.timedelta(days=1)
    if missing:
        rep.issue(f"記事が出ていない日 {len(missing)} 日: " + "、".join(missing))
    note = "" if slot_start == start else f"\n（最初の記事 {first:%m/%d} より前は数えていません）\n"
    rep.add("## 1. 予定どおり出ているか（毎日1本）\n\n| 日 | 本数 |\n|---|---|\n" + "\n".join(rows) + "\n" + note)

    window = sorted((j for j in posts.values() if start.isoformat() <= j["date"] <= end.isoformat()),
                    key=lambda j: j["date"])
    table = ["| 記事 | 地域 / 種類 | 文字数 | 気になる語 | 本番 | 絵 |", "|---|---|---|---|---|---|"]
    texts = {}
    source_urls = []
    page_links = []
    for j in window:
        key = f"{j['date']}-{j['slug']}"
        text = kanto_text(j)
        texts[key] = text
        warns = warn_counts(text)
        hints = missing_word_hints(text)
        url = live.get(key) or urllib.parse.urljoin(cfg["base"], f"blog/{key}/")
        st, page = fetcher.get(url)
        pp = parse(page) if st == 200 else None
        live_ok = st == 200 and j.get("title", "") in html.unescape(page)
        art = (pp.svg_count + len([1 for _, w in pp.images if w == "main"])) if pp else 0
        if pp:
            for href, where in pp.links:
                u = urllib.parse.urljoin(url, href).split("#")[0]
                if where == "main" and u.startswith("http"):
                    page_links.append(u)
        for s in j.get("sources", []) or []:
            if s.get("url"):
                source_urls.append(s["url"])
        table.append(f"| [{short(j.get('title', key), 34)}]({url}) | {j.get('area', '?')} / {j.get('category', '?')} | "
                     f"{len(text)} | {'、'.join(f'{k}×{v}' for k, v in warns.items()) or '—'} | "
                     f"{'○' if live_ok else f'×（{st}）'} | {art or '×なし'} |")
        if not live_ok:
            rep.issue(f"{short(j.get('title', key), 30)}: 本番ページで記事が見つかりません（HTTP {st}）: {url}")
        if warns:
            rep.issue(f"{short(j.get('title', key), 30)}: 気になる語 " + "、".join(f"「{k}」{v}回" for k, v in warns.items()))
        if hints:
            rep.issue(f"{short(j.get('title', key), 30)}: 語が抜けている疑い " + "、".join(f"「{h}」" for h in hints[:3]))
        if pp and not art:
            rep.note(f"{short(j.get('title', key), 30)}: 本番ページの本文部分に絵（SVG・画像）が見つかりません")
        if len(j.get("sources") or []) < 1:
            rep.issue(f"{short(j.get('title', key), 30)}: 出典がありません")
    rep.add(f"## 2. 記事ごとの状態（{len(window)} 本）\n\n" + "\n".join(table) + "\n")

    # Topic spread: same area or same category on consecutive days, duplicate sources.
    lines = []
    for a, b in zip(window, window[1:]):
        if a.get("area") and a.get("area") == b.get("area"):
            lines.append(f"{a['date']} と {b['date']} が同じ地域（{a['area']}）")
    seen_src: dict[str, str] = {}
    all_recent = sorted(posts.values(), key=lambda j: j["date"])
    for j in all_recent:
        for s in j.get("sources", []) or []:
            u = (s.get("url") or "").rstrip("/")
            if u and u in seen_src and seen_src[u] != j["date"] and j in window:
                lines.append(f"{j['date']} の出典が {seen_src[u]} の記事と同じ: {u}")
            seen_src.setdefault(u, j["date"])
    titles: dict[str, str] = {}
    for j in all_recent:
        t = re.sub(r"\s+", "", j.get("title", ""))
        if t in titles and j in window:
            lines.append(f"{j['date']} の題名が {titles[t]} と同じ")
        titles.setdefault(t, j["date"])
    for s in lines:
        rep.issue("話題の重なり: " + s)

    rep.add(repetition_section(rep, texts, set(), posts_label=lambda k: k))
    rep.add(link_section(rep, fetcher, sorted(set(source_urls + page_links)), []))
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", choices=sorted(SITES), required=True)
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--posts-dir", action="append", help="kanto: folder of post JSON files (repeatable)")
    ap.add_argument("--now", help="ISO time in JST for tests, e.g. 2026-12-14T07:30")
    ap.add_argument("--out", help="write the Markdown report here (default: stdout)")
    args = ap.parse_args(argv)
    now = dt.datetime.fromisoformat(args.now).replace(tzinfo=JST) if args.now else dt.datetime.now(JST)
    fetcher = Fetcher()
    rep = run_kansai(args, fetcher, now) if args.site == "kansai" else run_kanto(args, fetcher, now)
    text = rep.render()
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        with open(args.out + ".count", "w", encoding="utf-8") as f:
            f.write(str(len(rep.issues)))
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
