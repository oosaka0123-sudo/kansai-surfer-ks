#!/usr/bin/env python3
"""Teach the production morning generator to use the daily KS research.

Target: /kansai/admin/auto_wave_today.php (cron, Claude Haiku 5.5, posts the
daily article automatically). The patch is fail-closed:
- the source must match a known SHA-256 (or already carry the marker: no-op);
- exactly one generate_article() opener and one `$prompt = <<<PROMPT` heredoc;
- the research is used only when /kansai/data/blog-research.json is verified,
  dated today (JST) and fresh; otherwise the prompt is exactly as before.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import re
import sys
import tempfile

# auto_wave_today.php as read from production by the post-merge run on 2026-12-10
# (the 2026-12-05 audit hash e2224884... no longer matched, so nothing was changed then).
DEFAULT_EXPECTED_SHA256 = "d0780f8fd8955c3e31c5a91eaf183777d9d74f2d3b501b110147fe164d0057e2"
MARKER = "KS_BLOG_RESEARCH_V1"

FUNCTION_OPENER = re.compile(r"(function\s+generate_article\s*\([^)]*\)\s*\{\s*\r?\n)", re.I)
PROMPT_OPENER = re.compile(r"(\$prompt\s*=\s*<<<PROMPT\s*\r?\n)")

LOADER = r"""    // KS_BLOG_RESEARCH_V1: use the daily KS research only when verified, dated today and fresh.
    $ksBlogResearchBlock = '';
    $ksBlogResearchPath = __DIR__ . '/../data/blog-research.json';
    if (is_file($ksBlogResearchPath)) {
        $ksBlogResearchRaw = @file_get_contents($ksBlogResearchPath);
        $ksBlogResearch = is_string($ksBlogResearchRaw) ? json_decode($ksBlogResearchRaw, true) : null;
        if (is_array($ksBlogResearch)) {
            try {
                $ksBlogResearchNow = new DateTimeImmutable('now', new DateTimeZone('Asia/Tokyo'));
                $ksBlogResearchAt = !empty($ksBlogResearch['generated_at'])
                    ? new DateTimeImmutable($ksBlogResearch['generated_at'])
                    : null;
                $ksBlogResearchAge = $ksBlogResearchAt
                    ? $ksBlogResearchNow->getTimestamp() - $ksBlogResearchAt->getTimestamp()
                    : null;
                $ksBlogResearchText = is_string($ksBlogResearch['research_text'] ?? null)
                    ? trim($ksBlogResearch['research_text'])
                    : '';
                if (
                    (($ksBlogResearch['schema_version'] ?? '') === 'ks-blog-research-v1') &&
                    (($ksBlogResearch['verified'] ?? false) === true) &&
                    (($ksBlogResearch['date'] ?? '') === $ksBlogResearchNow->format('Y-m-d')) &&
                    is_int($ksBlogResearchAge) && $ksBlogResearchAge >= -300 && $ksBlogResearchAge <= 43200 &&
                    $ksBlogResearchText !== '' && mb_strlen($ksBlogResearchText) <= 8000
                ) {
                    $ksBlogResearchBlock = "【今朝のKSリサーチ（確認済みの補足情報）】\n"
                        . "・天気、全体の傾向、各スポットのひとこと、国内大会（JPSA・S.LEAGUE）、WSLは、このリサーチに書かれた内容だけを事実として使う。\n"
                        . "・波ランキングと各スポットの数値は従来どおり下のデータを使う。リサーチの数値・サイズ・大会名・選手名・順位は書き換えない。\n"
                        . "・リサーチで「不明」の項目は推測で埋めない。結果が不明な大会は触れないか、まだ分かっていないとだけ書く。\n"
                        . "・リサーチでサイズに「目安」とあるものは気象庁の沖の波高からの換算で、実測ではない。記事でも「目安」であり実測ではないことを明記する。\n"
                        . "・サイト名・媒体名・URL・「リサーチ」「出典」という言葉は本文に書かない。\n"
                        . "<research>\n" . $ksBlogResearchText . "\n</research>\n【ここまでKSリサーチ】\n\n";
                }
            } catch (Throwable $e) {
                $ksBlogResearchBlock = '';
            }
        }
    }

"""

PROMPT_INSERT = "{$ksBlogResearchBlock}"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def patch_source(raw: bytes, expected_sha256: str) -> tuple[bytes | None, str]:
    """Return (patched_bytes or None when already patched, source hash)."""
    old_hash = sha256_bytes(raw)
    text = raw.decode("utf-8")
    if MARKER in text:
        if text.count(MARKER) != 1 or text.count(PROMPT_INSERT) != 1:
            raise ValueError("research marker present but patch shape is unexpected")
        return None, old_hash
    if old_hash != expected_sha256:
        raise ValueError(f"source hash changed: expected={expected_sha256} actual={old_hash}")

    if len(FUNCTION_OPENER.findall(text)) != 1:
        raise ValueError("expected exactly one generate_article function opener")
    text = FUNCTION_OPENER.sub(lambda m: m.group(1) + LOADER, text, count=1)

    if len(PROMPT_OPENER.findall(text)) != 1:
        raise ValueError("expected exactly one `$prompt = <<<PROMPT` opener")
    text = PROMPT_OPENER.sub(lambda m: m.group(1) + PROMPT_INSERT, text, count=1)

    if text.count(MARKER) != 1 or text.count(PROMPT_INSERT) != 1:
        raise ValueError("patch did not produce exactly one loader and one prompt binding")
    # The loader must sit before the prompt so the variable exists when the heredoc is built.
    if text.index(MARKER) > text.index(PROMPT_INSERT):
        raise ValueError("research loader ended up after the prompt")
    return text.encode("utf-8"), old_hash


def apply_file(source: pathlib.Path, output: pathlib.Path, expected_sha256: str) -> int:
    patched, old_hash = patch_source(source.read_bytes(), expected_sha256)
    print(f"SOURCE_SHA256={old_hash}")
    if patched is None:
        print("BLOG_RESEARCH_PATCH_ALREADY_PRESENT")
        return 2
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(patched)
    print(f"PATCHED_SHA256={sha256_bytes(patched)}")
    print("BLOG_RESEARCH_PATCH_READY")
    return 0


FIXTURE = (
    "<?php\n"
    "function generate_article($spots_data, $osaka_weather, $angleName = '', $angleText = '', $sundayNote = '') {\n"
    "    $prompt = <<<PROMPT\n"
    "old prompt {$angleText}\n"
    "PROMPT;\n"
    "    return $prompt;\n"
    "}\n"
    "function generate_eyecatch($scene) {\n"
    "    $prompt = 'image ' . $scene;\n"
    "    return $prompt;\n"
    "}\n"
)


def self_test() -> None:
    raw = FIXTURE.encode()
    patched, _ = patch_source(raw, sha256_bytes(raw))
    out = patched.decode()
    assert out.count(MARKER) == 1 and out.count(PROMPT_INSERT) == 1
    assert out.index(MARKER) < out.index("$prompt = <<<PROMPT")
    assert "$prompt = 'image ' . $scene;" in out  # eyecatch prompt untouched

    assert patch_source(patched, "0" * 64)[0] is None  # idempotent: already patched

    for bad, why in (
        (raw, "hash"),
        (FIXTURE.replace("<<<PROMPT\n", "'x';\n").encode(), "opener"),
        ((FIXTURE + FIXTURE.replace("generate_eyecatch", "other")).encode(), "function"),
    ):
        try:
            patch_source(bad, "0" * 64 if why == "hash" else sha256_bytes(bad))
        except ValueError:
            pass
        else:
            raise AssertionError(f"must fail: {why}")

    with tempfile.TemporaryDirectory() as tmp:
        src, dst = pathlib.Path(tmp) / "in.php", pathlib.Path(tmp) / "out.php"
        src.write_bytes(raw)
        assert apply_file(src, dst, sha256_bytes(raw)) == 0 and dst.exists()
    print("SELF_TEST_OK")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=pathlib.Path)
    ap.add_argument("--output", type=pathlib.Path)
    ap.add_argument("--expected-sha256", default=DEFAULT_EXPECTED_SHA256)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--write-fixture", type=pathlib.Path, help="write the self-test PHP fixture (for php -l tests)")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.write_fixture:
        args.write_fixture.write_text(FIXTURE, encoding="utf-8")
        return 0
    if not args.source or not args.output:
        ap.error("--source and --output are required unless --self-test is used")
    return apply_file(args.source, args.output, args.expected_sha256)


if __name__ == "__main__":
    sys.exit(main())
