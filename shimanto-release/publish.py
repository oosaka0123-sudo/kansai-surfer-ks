"""Use the existing Kansai FTPS transport after approval, never mirror the site."""
import os
import sys
from pathlib import Path
from scope import ASSETS, CHARTS, ORDER, PAGES, build

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'irino-forecast-repair'))
from release import check, connect, find, public, write_atomic


def main():
    mode = os.environ.get('RELEASE_MODE')
    check(mode in ('preflight', 'publish'), 'Unknown mode')
    live = {p: public(p) for p in (*CHARTS, *PAGES)}
    expected = build(live)
    check(tuple(expected) == ORDER and len(ORDER) == 14, 'Unexpected scope')
    with connect() as ftp:
        before = {p: find(ftp, p) for p in ORDER}
        for path in ORDER:
            if path in ASSETS:
                check(before[path] in (None, expected[path]), 'Asset collision: '+path)
            else:
                check(before[path] == live[path], 'FTPS baseline mismatch: '+path)
                backup = Path('shimanto-before') / path
                backup.parent.mkdir(parents=True, exist_ok=True)
                backup.write_bytes(before[path])
        print('Checked 5 pages, 5 frames and 4 scripts.', flush=True)
        if mode == 'preflight':
            return
        touched = []
        try:
            for path in ORDER:
                check(find(ftp, path) == before[path], 'Concurrent edit: '+path)
                if before[path] != expected[path]:
                    touched.append(path)
                    write_atomic(ftp, path, expected[path])
                check(public(path) == expected[path], 'HTTPS mismatch: '+path)
            print('All 14 public paths verified.')
        except Exception:
            # Restore every changed reference. Leave new static assets unreferenced.
            failed = []
            with connect() as recovery:
                for path in reversed(touched):
                    if before[path] is None:
                        continue
                    try:
                        if find(recovery, path) == expected[path]:
                            write_atomic(recovery, path, before[path])
                        check(find(recovery, path) == before[path], 'Rollback conflict')
                        check(public(path) == before[path], 'Rollback HTTPS mismatch')
                    except Exception:
                        failed.append(path)
            print('Rollback failures:', failed)
            raise


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__, file=sys.stderr)
        sys.exit(1)
