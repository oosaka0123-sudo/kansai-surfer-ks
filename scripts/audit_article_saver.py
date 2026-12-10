#!/usr/bin/env python3
"""Print the *shape* of how production saves a blog article, without exporting source.

Reads local copies of auto_wave_today.php and admin/save_post.php (downloaded read-only by
the workflow) and prints, for save_article() and for save_post.php's file writes, each line
with ordinary string literals redacted. Only short plain-ASCII literals (paths, file
names, array keys, slug parts) are kept, because those are what the second blog's publisher must match. Any line that
mentions a credential-like word is dropped. Run: audit_article_saver.py DIR
"""
import re
import sys
from pathlib import Path

SECRETISH = re.compile(r"(?i)pass|token|secret|api[_-]?key|auth|cookie|session|login|x-api|bearer|config\.php")
STRING = re.compile(r"""(['"])((?:\\.|(?!\1).)*)\1""")
# Short plain-ASCII literals (paths, file names, array keys, slug parts, date formats) are kept;
# anything with other characters (article text, prompts) or longer than 40 characters is redacted.
KEEPABLE = re.compile(r"^[A-Za-z0-9_\-./:{}$ ]{0,40}$")
LONG = re.compile(r"[A-Za-z0-9_\-]{32,}")
WRITES = re.compile(r"(?i)file_put_contents|fopen|fwrite|rename\s*\(|copy\s*\(|mkdir|unlink|include|require|json_encode|json_decode|flock|articles|posts|thumb|slug|status|htmlBody|category|region|sitemap|indexnow|ob_start|ob_get|template")


def scrub(line: str) -> str:
    def keep(m):
        text = m.group(2)
        return m.group(0) if KEEPABLE.match(text) else '"<str>"'
    return LONG.sub("<long>", STRING.sub(keep, line)).rstrip()[:240]


def function_body(text: str, name: str):
    m = re.search(r"(?is)function\s+" + re.escape(name) + r"\s*\(", text)
    if not m:
        return None, []
    start = text.index("{", m.end())
    depth, i = 0, start
    while i < len(text):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            break
        i += 1
    first = text.count("\n", 0, m.start()) + 1
    return first, text[m.start(): i + 1].splitlines()


def main(root: Path) -> int:
    print("ARTICLE_SAVER_SHAPE_V1")
    today = (root / "auto_wave_today.php").read_text(encoding="utf-8", errors="ignore")
    first, lines = function_body(today, "save_article")
    print("SAVE_ARTICLE_FOUND=" + ("yes" if lines else "no"))
    for n, line in enumerate(lines, start=first or 1):
        if line.strip() and not SECRETISH.search(line):
            print(f"save_article:{n}: {scrub(line)}")
    for name in ("generate_eyecatch", "sanitize_article_body"):
        f, body = function_body(today, name)
        print(f"FUNC[{name}]_LINES={len(body)}")
    post = root / "save_post.php"
    if post.exists():
        text = post.read_text(encoding="utf-8", errors="ignore")
        print("SAVE_POST_LINES=" + str(text.count("\n") + 1))
        for n, line in enumerate(text.splitlines(), start=1):
            if WRITES.search(line) and not SECRETISH.search(line):
                print(f"save_post:{n}: {scrub(line)}")
    print("AUDIT_COMPLETE_NO_SOURCE_EXPORTED")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
