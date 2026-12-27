"""Default-deny deployment target ownership for Kansai.

This does not grant new publication paths. Production runtime data and
server-specific files must never be passed to the generic static publisher.
"""
from pathlib import PurePosixPath

ALLOWED_POINT_HTML = frozenset(p + ".html" for p in
    "isonoura ikumi irago komatsu kounohama hakuto hamadutu shizunami takahama".split())

RUNTIME_PREFIXES = frozenset({
    "data", "blog", "daily", "local-blog", "uploads", "cache", "ks-redesign",
})
PROTECTED_PREFIXES = frozenset({
    "admin", "secret", "secret_data", "secrets", "line", "line-bot", "config",
    "logs", ".github", "scripts", "tests", "docs",
})
PROTECTED_SUFFIXES = frozenset({".php", ".env", ".pem", ".key", ".p12", ".pfx"})


def classify(path):
    if not isinstance(path, str) or not path or any(c in path for c in ("\\", "%", "\x00", "?", "#")):
        return "invalid"
    if any(ord(c) < 32 or ord(c) == 127 for c in path):
        return "invalid"
    parts = path.split("/")
    if len(parts) == 0 or any(p in ("", ".", "..") for p in parts):
        return "invalid"
    p = PurePosixPath(path)
    if p.as_posix() != path or p.is_absolute():
        return "invalid"
    if path in ALLOWED_POINT_HTML:
        return "allowed-point-html"
    if parts[0].lower() in RUNTIME_PREFIXES or "data" in [p.lower() for p in parts]:
        return "runtime-owned"
    if (parts[0].lower() in PROTECTED_PREFIXES or any(s.startswith(".") for s in parts)
            or p.suffix.lower() in PROTECTED_SUFFIXES
            or path.lower() == "index.html"):
        return "protected"
    return "unreviewed"


def allowed_point(path):
    return classify(path) == "allowed-point-html"
