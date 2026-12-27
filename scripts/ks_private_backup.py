#!/usr/bin/env python3
"""PC-local, encrypted Kansai production backup. Never run from public CI."""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import ssl
import sys
import tempfile
from ftplib import FTP_TLS
from pathlib import Path

if __package__:
    from .backup_artifact_guard import encrypt_backup, _require_passphrase
else:
    from backup_artifact_guard import encrypt_backup, _require_passphrase

SITE_ROOT = "/kansai"
PRIVATE_KEY = "KS_PRIVATE_BACKUP_KEY"
MAX_FILES = 50000
MAX_DEPTH = 32


def validated_name(name):
    if (not isinstance(name, str) or name in ("", ".", "..")
            or any(c in name for c in '/\\:*?"<>|')
            or any(ord(c) < 32 or ord(c) == 127 for c in name)
            or name.endswith((" ", "."))
            or re.fullmatch(r"(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", name, re.I)):
        raise RuntimeError("Unsafe or unsupported remote filename")
    return name


def connect():
    user = os.environ.get("KS_NAMI_FTP_USER")
    password = os.environ.get("KS_NAMI_FTP_PASSWORD")
    if not user or not password:
        raise RuntimeError("FTPS credentials are not configured locally")
    ftp = FTP_TLS(context=ssl.create_default_context(), timeout=45)
    ftp.connect("ftp.lolipop.jp")
    ftp.login(user, password)
    ftp.prot_p()
    ftp.cwd(SITE_ROOT)
    return ftp


def download_tree(ftp, dest, max_bytes, max_files=MAX_FILES):
    """Stream one explicitly rooted tree to a private local staging directory."""
    total = 0
    records = []
    directories = []
    visited = set()

    def walk(relative, depth):
        nonlocal total
        if depth > MAX_DEPTH:
            raise RuntimeError("Maximum directory depth exceeded")
        remote = SITE_ROOT + ("/" + "/".join(relative) if relative else "")
        local = dest.joinpath(*relative)
        if remote in visited:
            raise RuntimeError("Repeated remote directory")
        visited.add(remote)
        if len(visited) + len(records) > max_files:
            raise RuntimeError("Maximum backup item count exceeded")
        local.mkdir(exist_ok=False, parents=True)
        entries = list(ftp.mlsd(remote, facts=["type", "size", "modify"]))
        names = set()
        for raw_name, facts in entries:
            typ = facts.get("type", "").lower()
            if typ in ("cdir", "pdir"):
                continue
            name = validated_name(raw_name)
            # Windows is case-insensitive: never silently overwrite a file.
            folded = name.casefold()
            if folded in names:
                raise RuntimeError("Duplicate or case-colliding remote filename")
            names.add(folded)
            if typ == "dir":
                walk((*relative, name), depth + 1)
                continue
            if typ != "file" or "size" not in facts:
                raise RuntimeError("Remote file type or size not verified")
            size = int(facts["size"])
            if size < 0 or total + size > max_bytes or len(records) + len(visited) >= max_files:
                raise RuntimeError("Backup size or item limit exceeded")
            path = local / name
            digest = hashlib.sha256()
            written = 0
            with path.open("xb") as output:
                def consume(data):
                    nonlocal written
                    written += len(data)
                    if written > size or total + written > max_bytes:
                        raise RuntimeError("Remote file changed size or exceeded limit")
                    output.write(data)
                    digest.update(data)
                ftp.retrbinary("RETR " + remote + "/" + name, consume)
            if written != size:
                raise RuntimeError("Incomplete remote transfer")
            total += written
            records.append({
                "path": "/".join((*relative, name)), "size": written,
                "sha256": digest.hexdigest(), "remote_modify": facts.get("modify")
            })
        directories.append(remote.removeprefix(SITE_ROOT) or "/")

    walk((), 0)
    if not records:
        raise RuntimeError("Empty backup refused")
    return records, directories, total


def make_backup(output_dir, max_bytes):
    if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        raise RuntimeError("Private production backups are prohibited in GitHub Actions")
    if not output_dir.is_absolute() or not output_dir.is_dir() or output_dir.is_symlink():
        raise RuntimeError("Use an existing absolute private encrypted local directory")
    # Refuse cloud-synchronized folders and UNC network shares; the operator
    # must confirm encryption/permissions of the local volume separately.
    normalized = str(output_dir.resolve()).replace("\\", "/").lower()
    if (normalized.startswith("//") or any(
            part == "shared" or part.startswith(("onedrive", "dropbox", "google drive", "icloud drive"))
            for part in normalized.split("/"))):
        raise RuntimeError("Backup destination must be a private local volume")
    if os.name == "nt":
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(str(output_dir.anchor)) != 3:
            raise RuntimeError("Use a fixed local drive, not a mapped or removable volume")
    _require_passphrase(PRIVATE_KEY)
    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = output_dir / ("kansai-private-" + timestamp + ".tar.gpg")
    with tempfile.TemporaryDirectory(prefix=".ks-local-backup-", dir=output_dir) as td:
        stage = Path(td)
        raw = stage / "kansai"
        start = dt.datetime.now(dt.timezone.utc).isoformat()
        with connect() as ftp:
            records, directories, total = download_tree(ftp, raw, max_bytes)
        metadata = {
            "site": SITE_ROOT, "started_utc": start,
            "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "consistency": "per-file byte count and hash; not a transactional server snapshot",
            "directories": directories, "files": records,
        }
        (stage / "private-backup-manifest.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        # Local staging volume must be protected; no public logs/artifacts.
        encrypt_backup(stage, out, env_var=PRIVATE_KEY, scratch_parent=output_dir)
    return out.name, len(records), total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--max-gib", type=int, default=5)
    parser.add_argument("--confirmed-private-encrypted-local-volume",
                        action="store_true")
    args = parser.parse_args()
    if not args.confirmed_private_encrypted_local_volume or not 1 <= args.max_gib <= 100:
        sys.exit("Confirm an encrypted private local volume and backup limit before running.")
    try:
        name, files, size = make_backup(args.output_dir, args.max_gib * 1024**3)
        print(f"PRIVATE_BACKUP_VERIFIED archive={name} files={files} bytes={size}")
    except Exception:
        # Never print raw server paths, responses, configuration or credentials.
        sys.exit("Private backup failed; no unverified final archive was created.")


if __name__ == "__main__":
    main()
