"""Guarded one-file release of Kansai's article cards. No other remote path is writable."""
import ftplib
import hashlib
import io
import json
from datetime import datetime, timezone, timedelta
import os
import re
import ssl
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = "/kansai"
HOME = "index.html"
HTTPS = "https://kansai.rss7.net"
LIMIT = 3_000_000
ARTICLE_INDEX_LIMIT = 10_000_000
WORK = Path(os.environ["RUNNER_TEMP"]) / "ks-home-slots"
SSL = ssl.create_default_context()

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def public(path):
    for _ in range(3):
        dest = HTTPS + path + "?ks-slot-release=" + str(time.time_ns())
        try:
            with urlopen(Request(dest, headers={"Cache-Control": "no-cache"}), timeout=15, context=SSL) as response:
                need(response.geturl() == dest and response.status == 200, "Unexpected live URL")
                need(response.headers.get_content_type() == "text/html", "Unexpected content type")
                data = response.read(LIMIT + 1)
                need(0 < len(data) <= LIMIT, "Unexpected live page size")
                return data
        except (OSError, TimeoutError):
            time.sleep(2)
    raise RuntimeError("Could not read live homepage")

def read_file(ftp, name):
    data = io.BytesIO()
    def collect(chunk):
        need(data.tell() + len(chunk) <= LIMIT, "Unexpected FTPS file size")
        data.write(chunk)
    ftp.retrbinary("RETR " + name, collect)
    return data.getvalue()

def connect():
    ftp = ftplib.FTP_TLS(context=SSL, timeout=25, encoding="utf-8")
    ftp.connect("ftp.lolipop.jp", 21)
    ftp.login(os.environ["KS_FTP_USER"], os.environ["KS_FTP_PASSWORD"])
    ftp.prot_p()
    ftp.cwd(ROOT)
    need(ftp.pwd().rstrip("/") == ROOT, "Wrong FTPS directory")
    return ftp

def stage_id():
    number = os.environ["GITHUB_RUN_ID"]
    attempt = os.environ["GITHUB_RUN_ATTEMPT"]
    need(re.fullmatch(r"\d{1,20}", number) and re.fullmatch(r"\d{1,6}", attempt), "Invalid run identity")
    return f".ks-home-slots-{number}-{attempt}.tmp"

def replace(ftp, expected, content, stage):
    need(read_file(ftp, HOME) == expected, "Remote homepage changed; refusing overwrite")
    # Existing staged files are never touched. Promotion is a rename in the same directory.
    need(stage not in dict(ftp.mlsd()), "Unexpected pre-existing staging file")
    try:
        ftp.storbinary("STOR " + stage, io.BytesIO(content))
        need(read_file(ftp, stage) == content, "Staged upload differs")
        need(read_file(ftp, HOME) == expected, "Remote homepage changed during staging")
        ftp.rename(stage, HOME)
    finally:
        # Delete only this run's exact private staging file, never a public file.
        if stage in dict(ftp.mlsd()):
            ftp.delete(stage)

def mask(data):
    pattern = rb"<script(?:\s[^>]*)?>[\s\S]*?</script>"
    items = [m for m in re.finditer(pattern, data) if b"async function loadArticles()" in m.group()]
    need(len(items) == 1, "Unexpected article script count")
    match = items[0]
    return data[:match.start()] + data[match.end():]

def validate(original, updated):
    need(len(updated) <= LIMIT and mask(original) == mask(updated), "Non-article homepage bytes changed")
    old = "+ '<h3>メンテナンス中</h3><p>波情報記事の更新を調整中です。各ポイントの波情報はページ上部からご確認ください。</p>'".encode()
    new = "+ (metaLabel === '明日の予想' ? '<h3>' + escapeHtml(fallbackTitle) + '</h3><p>' + escapeHtml(fallbackDesc || '時間をおいて再度ご確認ください。') + '</p>' : '<h3>メンテナンス中</h3><p>波情報記事の更新を調整中です。各ポイントの波情報はページ上部からご確認ください。</p>')".encode()
    need(original.count(old) == 1 and updated == original.replace(old, new, 1), "Unexpected tomorrow fallback patch")
    need(original.count(b"const tomorrowArticle = selectIssue") == 1, "Unexpected article selector")

DUAL_PLACEHOLDER = b'    <div class="forecast-card-wrap" id="gptTodayCard" hidden></div>\n'

def dual_enabled():
    variant = os.environ.get("KS_HOME_VARIANT", "maintenance")
    need(variant in ("maintenance", "dual-morning"), "Unknown homepage variant")
    return variant == "dual-morning"

def require_live_morning_articles():
    today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    gpt = today + "-gpt-wave-brief"
    date_key = today.replace("-", "")
    live_json_url = HTTPS + "/blog/articles.json?ks-slot-release=" + str(time.time_ns())
    with urlopen(Request(live_json_url, headers={"Cache-Control": "no-cache"}), timeout=15, context=SSL) as response:
        need(response.geturl() == live_json_url and response.status == 200, "Unexpected articles index response")
        data = response.read(ARTICLE_INDEX_LIMIT + 1)
    need(0 < len(data) <= ARTICLE_INDEX_LIMIT, "Unexpected articles index size")
    rows = json.loads(data)
    need(isinstance(rows, list), "Unexpected articles index format")
    hits = [row for row in rows if isinstance(row, dict) and row.get("slug") == gpt]
    need(len(hits) == 1 and hits[0].get("status") == "published"
         and str(hits[0].get("date", "")).replace(".", "-") == today
         and not any(hits[0].get(k) for k in ("url", "link")),
         "GPT morning article is not uniquely published in the CMS for today")
    claude_pattern = re.compile(re.escape(today) + r"-wave-today(?:-" + date_key + r")?")
    claude = [row for row in rows if isinstance(row, dict)
              and claude_pattern.fullmatch(str(row.get("slug", "")))
              and str(row.get("date", "")).replace(".", "-") == today
              and row.get("status", "published") == "published"]
    need(len(claude) == 1 and not any(claude[0].get(k) for k in ("url", "link")),
         "Existing Claude morning article is not uniquely published for today")
    for slug in (claude[0]["slug"], gpt):
        public("/blog/posts/" + slug + ".php")

def assert_dual_output(original, updated):
    need(0 < len(updated) <= LIMIT and DUAL_PLACEHOLDER not in original
         and updated.count(DUAL_PLACEHOLDER) == 1
         and mask(original) == mask(updated.replace(DUAL_PLACEHOLDER, b"", 1)),
         "Unexpected change outside the morning-card markup and article script")

def main(mode):
    expected = os.environ["EXPECTED_SHA"]
    need(re.fullmatch(r"[a-f0-9]{64}", expected), "Invalid expected SHA-256")
    WORK.mkdir(exist_ok=True)
    before = WORK / "index.before.html"
    after = WORK / "index.after.html"
    dual = dual_enabled()
    patch = "scripts/patch-home-dual-morning.cjs" if dual else "scripts/patch-home-forecast-article-slots.cjs"
    if mode == "prepare":
        with connect() as ftp:
            original = read_file(ftp, HOME)
        need(digest(original) == expected, "Reviewed homepage digest changed")
        need(public("/") == public("/index.html") == original, "HTTPS and FTPS homepage bytes differ")
        before.write_bytes(original)
        subprocess.run(["node", patch, str(before), str(after)], check=True)
        if dual:
            assert_dual_output(original, after.read_bytes())
            require_live_morning_articles()
        else:
            validate(original, after.read_bytes())
        print("PRECHECK OK: one homepage only, exact approved baseline, permitted card change.")
        return
    need(mode == "publish", "Invalid operation")
    original, updated = before.read_bytes(), after.read_bytes()
    if dual:
        assert_dual_output(original, updated)
        verified = WORK / "index.verified.html"
        subprocess.run(["node", patch, str(before), str(verified)], check=True)
        need(verified.read_bytes() == updated, "Prepared homepage differs from reviewed patch")
        require_live_morning_articles()
    else:
        validate(original, updated)
    need(digest(original) == expected, "Backup digest changed")
    stage = stage_id()
    with connect() as ftp:
        need(public("/") == public("/index.html") == original, "Homepage changed since preflight")
        try:
            replace(ftp, original, updated, stage)
            need(read_file(ftp, HOME) == updated, "Remote verification failed")
            for attempt in range(5):
                if public("/") == public("/index.html") == updated:
                    if dual:
                        require_live_morning_articles()
                    print("PUBLISHED: both live homepage routes match the one-file candidate.")
                    return
                time.sleep(3)
            raise RuntimeError("HTTPS did not match candidate")
        except Exception:
            # Do not restore over a concurrent third-party change or an untouched original.
            with connect() as rescue:
                current = read_file(rescue, HOME)
                if current == updated:
                    replace(rescue, updated, original, stage + ".rollback")
                    need(read_file(rescue, HOME) == original, "Rollback could not be verified by FTPS")
                    print("Restored the original homepage; original backup remains available.", flush=True)
                elif current != original:
                    print("Homepage changed externally; no blind rollback was attempted.", flush=True)
            raise

if __name__ == "__main__":
    main(sys.argv[1])
