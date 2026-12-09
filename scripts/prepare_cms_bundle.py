#!/usr/bin/env python3
"""Build an offline, review-only Kansai CMS transaction bundle. No network or production writes."""
import argparse
import hashlib
import io
import json
import os
import re
import tempfile
import zipfile
from datetime import date, timedelta
from pathlib import Path


SLUG = re.compile(r"(\d{4}-\d\d-\d\d)-wave-(today|forecast)-(\d{8})\Z")
TEXT_FIELDS = ("title", "excerpt", "body", "category", "region")
ROW_FIELDS = ("slug", "date", *TEXT_FIELDS, "htmlBody", "thumb", "status")
ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_json(data):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError("duplicate JSON key")
            out[key] = value
        return out
    return json.loads(data, object_pairs_hook=unique)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def transaction(index_bytes, draft_bytes, row_bytes, post_bytes, reviewed_post_sha):
    index, draft, row = map(read_json, (index_bytes, draft_bytes, row_bytes))
    if not isinstance(draft, dict) or not isinstance(row, dict):
        raise ValueError("draft and renderer metadata must be JSON objects")
    slug = draft.get("slug")
    match = SLUG.fullmatch(slug) if isinstance(slug, str) else None
    if not match or draft.get("status") != "draft":
        raise ValueError("expected a staged morning/evening draft")
    issue = date.fromisoformat(match[1])
    target = issue + timedelta(days=match[2] == "forecast")
    if match[3] != target.strftime("%Y%m%d") or draft.get("date") != issue.strftime("%Y.%m.%d"):
        raise ValueError("invalid issue/target dates")
    if set(row) != set(ROW_FIELDS) or row["status"] != "published":
        raise ValueError("expected the published renderer row with exact known CMS fields")
    if any(row[k] != draft.get(k) for k in ("slug", "date", *TEXT_FIELDS)):
        raise ValueError("renderer changed the reviewed draft fields")
    if any(not isinstance(row[k], str) for k in ROW_FIELDS):
        raise ValueError("expected string CMS row fields")
    if any(not row[k].strip() for k in ("title", "excerpt", "body", "category", "htmlBody")):
        raise ValueError("incomplete renderer output")
    if (not post_bytes.lstrip().startswith(b"<?php") or not post_bytes.strip()[5:] or
            sha(post_bytes) != reviewed_post_sha):
        raise ValueError("expected exact reviewed PHP artifact")
    if not isinstance(index, list):
        raise ValueError("existing CMS index must be a list")
    slugs = set()
    for item in index:
        if not isinstance(item, dict) or not isinstance(item.get("slug"), str) or not item["slug"]:
            raise ValueError("invalid existing CMS index item")
        key = item["slug"].casefold()
        if key in slugs:
            raise ValueError("existing index has duplicate slugs")
        slugs.add(key)
    if slug.casefold() in slugs:
        raise ValueError("refusing to replace an existing article")
    next_index = encoded([row, *index])
    post_name = f"posts/{slug}.php"
    manifest = {
        "format": "ks-cms-offline-bundle-v1", "state": "review-only", "slug": slug,
        "issue_date": issue.isoformat(), "target_date": target.isoformat(),
        "target_paths": [post_name, "articles.json"],
        "required_base_index_sha256": sha(index_bytes),
        "required_post_absent": post_name,
        "sha256": {"articles.json": sha(next_index), post_name: sha(post_bytes),
                   "rollback/articles.json": sha(index_bytes)},
    }
    records = {"manifest.json": encoded(manifest), post_name: post_bytes,
               "articles.json": next_index, "rollback/articles.json": index_bytes}
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, contents in records.items():
            z.writestr(zipfile.ZipInfo(name), contents, compress_type=zipfile.ZIP_DEFLATED)
    return manifest, archive.getvalue()


def save_bundle(directory, slug, data, protected):
    directory = directory.resolve(strict=True)
    if (not directory.is_dir() or directory == ROOT or ROOT in directory.parents or
            directory in [item.resolve().parent for item in protected] or
            (directory / "articles.json").exists()):
        raise ValueError("use a private staging directory separate from input files and checkout")
    final = directory / f"{slug}.review.zip"
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=directory, prefix=".ks-cms-", delete=False) as handle:
            temp = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temp, final)
        except FileExistsError:
            if final.is_symlink() or not final.is_file() or final.read_bytes() != data:
                raise ValueError("a different bundle already exists; refusing to overwrite")
        return final
    finally:
        if temp is not None:
            temp.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("index", "draft", "renderer-row", "post"):
        p.add_argument("--" + flag, required=True, type=Path)
    p.add_argument("--reviewed-post-sha256", required=True)
    p.add_argument("--stage-dir", type=Path, help="explicit write to a private local directory; default dry run")
    a = p.parse_args()
    paths = (a.index, a.draft, a.renderer_row, a.post)
    try:
        manifest, bundle = transaction(*(path.read_bytes() for path in paths), a.reviewed_post_sha256)
        if a.stage_dir is None:
            print("DRY RUN: zero writes")
        else:
            print(f"Private review bundle: {save_bundle(a.stage_dir, manifest['slug'], bundle, paths).name}")
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        p.exit(1, "Bundle refused: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
