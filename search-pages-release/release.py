"""Restricted FTPS release: the five Shimane preview labels, /sitemap-pages.xml and two Sitemap lines in robots.txt. Nothing else."""
import ftplib
import io
import os
import pathlib
import ssl
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4
from patch import ORDER, PAGES, ROBOTS, SHIMANE, SITEMAP, already_done, check, check_page, transform

HOST = 'ftp.lolipop.jp'
SITE = 'https://kansai.rss7.net'
REMOTE_ROOT = '/kansai'
GUARD = ('index.html', 'isonoura.html')


def public(path, allow_missing=False):
    u = f'{SITE}/{path}?search_pages_guard={uuid4().hex}'
    try:
        with urlopen(Request(u, headers={'Cache-Control': 'no-cache', 'User-Agent': 'KansaiSurfRelease/1.0'}), timeout=20) as r:
            check(r.url.split('?')[0] == u.split('?')[0], 'Unexpected redirect: ' + path)
            header = r.headers.get('X-Robots-Tag') or ''
            raw = r.read(2 * 1024 * 1024 + 1)
    except HTTPError as exc:
        # This server answers a missing file with 404 or 500. Missing is confirmed over FTPS before any write.
        if allow_missing and exc.code in (404, 500):
            return None, ''
        raise RuntimeError(f'HTTP {exc.code}: {path}') from None
    check(len(raw) < 2 * 1024 * 1024, 'Unexpected file size: ' + path)
    return raw, header


def split(p):
    path = pathlib.PurePosixPath(p)
    return REMOTE_ROOT if str(path.parent) == '.' else REMOTE_ROOT + '/' + str(path.parent), path.name


def connect():
    f = ftplib.FTP_TLS(context=ssl.create_default_context(), timeout=25)
    f.connect(HOST, 21); f.login(os.environ['FTP_USER'], os.environ['FTP_PASS']); f.prot_p()
    return f


def find(ftp, p):
    d, name = split(p)
    ftp.cwd(d)
    names = {pathlib.PurePosixPath(i).name for i in ftp.nlst()}
    if name not in names:
        return None
    raw = io.BytesIO()
    ftp.retrbinary('RETR ' + name, raw.write)
    return raw.getvalue()


def write_atomic(ftp, p, b):
    d, name = split(p)
    ftp.cwd(d)
    stage = 'ks-search-pages-' + uuid4().hex + '.stage'
    attempted = False
    try:
        attempted = True
        ftp.storbinary('STOR ' + stage, io.BytesIO(b))
        got = io.BytesIO(); ftp.retrbinary('RETR ' + stage, got.write)
        check(got.getvalue() == b, 'Stage differs: ' + p)
        ftp.rename(stage, name)
        attempted = False
    finally:
        if attempted:
            names = {pathlib.PurePosixPath(i).name for i in ftp.nlst()}
            if stage in names:
                ftp.delete(stage)
    check(find(ftp, p) == b, 'FTPS readback differs: ' + p)


def main():
    mode = os.environ.get('RELEASE_MODE')
    check(mode in {'check', 'preflight', 'publish'}, 'Unexpected mode')
    for page in PAGES:
        raw, header = public(page)
        check_page(page, raw, header)
    print(f'{len(PAGES)} listed pages are public and indexable', flush=True)
    live = {p: public(p)[0] for p in SHIMANE}
    live[ROBOTS] = public(ROBOTS)[0]
    live[SITEMAP] = public(SITEMAP, allow_missing=True)[0]
    if already_done(live):
        print('PUBLISH OK: labels, sitemap-pages.xml and robots.txt already in place', flush=True)
        return
    after = transform(live)
    if mode == 'check':
        print('CHECK OK: read only over HTTPS; the release would write the five Shimane pages, sitemap-pages.xml and robots.txt only', flush=True)
        return
    work = pathlib.Path('search-pages-release-report/before')
    work.mkdir(parents=True, exist_ok=False)
    keep = {p: public(p)[0] for p in GUARD}
    with connect() as ftp:
        before = {p: find(ftp, p) for p in ORDER}
        check(all(before[p] == live[p] for p in ORDER), 'FTPS/HTTPS baseline mismatch')
        for p in SHIMANE + (ROBOTS,):
            (work / p).write_bytes(before[p])
        print('PREFLIGHT OK: five Shimane pages, robots.txt and the new sitemap-pages.xml only', flush=True)
        if mode == 'preflight':
            return
        touched = []
        try:
            for p in ORDER:
                check(find(ftp, p) == before[p], 'Concurrent edit: ' + p)
                touched.append(p)
                write_atomic(ftp, p, after[p])
            for p in ORDER:
                check(public(p)[0] == after[p], 'HTTPS verification failed: ' + p)
            for p in GUARD:
                check(public(p)[0] == keep[p], 'Protected route changed: ' + p)
            print('PUBLISH OK: five Shimane pages, sitemap-pages.xml and robots.txt verified over HTTPS; guard pages unchanged', flush=True)
        except Exception:
            # Pages and robots.txt are put back. The new sitemap file is harmless on its own and is left in place.
            failed = []
            with connect() as restore:
                for p in reversed(touched):
                    if p == SITEMAP:
                        continue
                    try:
                        if find(restore, p) == after[p]:
                            write_atomic(restore, p, before[p])
                        check(find(restore, p) == before[p], 'Rollback conflict: ' + p)
                    except Exception:
                        failed.append(p)
            print('Rollback ' + ('needs review: ' + ', '.join(failed) if failed else 'verified'), flush=True)
            raise


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__, file=sys.stderr)
        sys.exit(1)
