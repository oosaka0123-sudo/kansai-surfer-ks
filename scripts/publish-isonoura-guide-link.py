"""One exact href repair. Never export the production HTML as an artifact."""
import io
import os
import re
import runpy
import sys
import time
from pathlib import Path
from urllib.parse import quote

PAGE = "isonoura_guide.html"
PREFIX = "https://kansai.rss7.net/blog/posts/2026-06-07-121822-"
OLD = (PREFIX + quote("本当は教えたくない夏の磯ノ浦攻略法") + ".php").encode()
NEW = (PREFIX + quote("本当は教えたいない夏の磯ノ浦攻略法") + ".php").encode()
def patch(original):
    old, new = b'href="' + OLD + b'"', b'href="' + NEW + b'"'
    if original.count(old) != 1 or new in original:
        raise ValueError("Exact original href not found exactly once")
    updated = original.replace(old, new, 1)
    assert updated.replace(new, old, 1) == original
    return updated

def selftest():
    example = b'<html><a href="' + OLD + b'">title</a><p>preserved</p></html>'
    assert patch(example) == example.replace(OLD, NEW)
    for invalid in (b"", example + example, patch(example), example + patch(example)):
        try:
            patch(invalid)
        except ValueError:
            continue
        raise AssertionError("unexpected baseline accepted")
    print("exact one-link patch and 4 rejection cases passed")

def main(mode):
    if mode == "selftest":
        selftest()
        return
    ops = runpy.run_path(str(Path(__file__).with_name("publish-home-forecast-slots.py")))
    need, public, read_file, connect, digest = (ops[k] for k in ("need", "public", "read_file", "connect", "digest"))
    expected = os.environ.get("EXPECTED_SHA", "")
    need(re.fullmatch(r"[a-f0-9]{64}", expected), "Reviewed SHA required")
    need(mode in ("prepare","publish"), "Invalid mode")
    need(all(os.environ.get(k, "").strip() for k in ("KS_FTP_USER", "KS_FTP_PASSWORD")), "Missing credentials")
    source = Path(PAGE).read_bytes()
    need(source.count(b'href="' + NEW + b'"') == 1 and OLD not in source, "Approved source fix must be merged first")
    stage_id = ops["stage_id"]().replace(".ks-home-slots-", ".ks-isonoura-link-", 1)
    work = Path(os.environ["RUNNER_TEMP"]) / "ks-isonoura-link"
    work.mkdir(mode=0o700, exist_ok=True)
    before, after = work / "before.html", work / "after.html"
    def matches(expected):
        for _ in range(5):
            if public("/" + PAGE) == expected:
                return True
            time.sleep(3)
        return False
    def replace(ftp, baseline, candidate, stage):
        need(read_file(ftp, PAGE) == baseline, "Concurrent change")
        need(stage not in dict(ftp.mlsd()), "Unexpected staging file")
        try:
            ftp.storbinary("STOR " + stage, io.BytesIO(candidate))
            need(read_file(ftp, stage) == candidate, "Staging verification failed")
            need(read_file(ftp, PAGE) == baseline, "Changed during staging")
            ftp.rename(stage, PAGE)
        finally:
            if stage in dict(ftp.mlsd()):
                ftp.delete(stage)
    def check_target():
        target_path = NEW.decode().removeprefix("https://kansai.rss7.net")
        need("本当は教えたくない夏の磯ノ浦攻略法".encode() in public(target_path), "Article content mismatch")
    if mode == "prepare":
        check_target()
        with connect() as ftp:
            original = read_file(ftp, PAGE)
        need(digest(original) == expected, "Reviewed digest changed")
        need(public("/" + PAGE) == original, "HTTPS/FTPS differ")
        candidate = patch(original)
        need(len(candidate) <= ops["LIMIT"], "Candidate too large")
        before.write_bytes(original)
        after.write_bytes(candidate)
        print("PRECHECK OK", digest(original), digest(candidate))
        return
    original, candidate = before.read_bytes(), after.read_bytes()
    need(digest(original) == expected and patch(original) == candidate, "Invalid candidate")
    check_target()
    with connect() as ftp:
        need(public("/" + PAGE) == original, "HTTPS changed after preflight")
        try:
            replace(ftp, original, candidate, stage_id)
            need(read_file(ftp, PAGE) == candidate and matches(candidate), "Readback failed")
            check_target()
            print("PUBLISHED one guide href; exact FTPS and HTTPS verified",digest(candidate))
        except Exception:
            with connect() as rescue:
                current = read_file(rescue, PAGE)
                if current == candidate:
                    replace(rescue, candidate, original, stage_id + ".rollback")
                    need(read_file(rescue, PAGE) == original and matches(original), "Rollback verification failed")
                    print("Rollback verified")
                elif current != original:
                    print("Concurrent change, refusing blind rollback")
            raise

if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as exc:
        print("Stopped:", type(exc).__name__)
        sys.exit(1)
