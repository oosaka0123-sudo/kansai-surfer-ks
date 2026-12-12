#!/usr/bin/env python3
"""Snapshot the site's own 9-spot wave data for the Claude daily blog.

The daily Claude writer runs where kansai.rss7.net is not reachable, so this
script runs in GitHub Actions, reads the same per-spot data the site uses
(https://kansai.rss7.net/data/spot_<key>.json), scores every spot with the
existing KS evaluation logic (build_morning_official_context.site_score) and
writes blog-waves/YYYY-MM-DD.json for the writer to read from git.

Sizes are forecast wave heights converted to a surfer's body-height label and
are always marked 目安 (an estimate, not an observation).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from datetime import datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_morning_official_context as ks  # noqa: E402

SCHEMA = "ks-daily-waves-v1"
HOURS = (6, 9, 12, 15)
SIZE_TABLE = (
    (0.2, "フラット〜スネ"), (0.4, "スネ〜ヒザ"), (0.6, "ヒザ〜モモ"), (0.8, "モモ〜コシ"),
    (1.0, "コシ〜ハラ"), (1.3, "ハラ〜ムネ"), (1.6, "ムネ〜カタ"), (2.0, "カタ〜アタマ"),
)


def size_label(h: float | None) -> str | None:
    if h is None:
        return None
    for limit, label in SIZE_TABLE:
        if h < limit:
            return label
    return "アタマ以上"


def wind_kind(cfg: dict, deg: float | None, speed: float | None) -> str | None:
    if deg is None or speed is None:
        return None
    if speed < 1.5:
        return "ほぼ無風"
    if ks.is_offshore(cfg, deg):
        return "オフショア"
    if ks.is_onshore(cfg, deg):
        return "オンショア"
    return "サイド"


def at(values, idx):
    return values[idx] if isinstance(values, list) and idx is not None and idx < len(values) else None


def close_idx(times, when: datetime):
    """Index of the hour nearest `when`, or None when the data does not cover it."""
    idx = ks.nearest_hour_idx(times, when)
    if idx is None:
        return None
    found = ks.local_time(times[idx])
    try:
        stamp = datetime.fromisoformat(found)
    except (TypeError, ValueError):
        return None
    return idx if abs((stamp - when).total_seconds()) <= 90 * 60 else None


def spot_at(cfg: dict, data: dict, when: datetime) -> dict:
    mh = (data.get("marine") or {}).get("hourly") or {}
    wh = (data.get("weather") or {}).get("hourly") or {}
    m_idx = close_idx(mh.get("time"), when)
    w_idx = close_idx(wh.get("time"), when)
    h = ks.number(at(mh.get("wave_height"), m_idx))
    p = ks.number(at(mh.get("wave_period"), m_idx))
    sd = ks.number(at(mh.get("swell_wave_direction"), m_idx))
    ws = ks.number(at(wh.get("wind_speed_10m"), w_idx))
    wd = ks.number(at(wh.get("wind_direction_10m"), w_idx))
    return {
        "time": ks.local_time(at(mh.get("time"), m_idx)),
        "wave_height_m": h,
        "wave_period_s": p,
        "size": size_label(h),
        "swell_dir": ks.dir_jp(sd),
        "wind_dir": ks.dir_jp(wd),
        "wind_speed_ms": ws,
        "wind_kind": wind_kind(cfg, wd, ws),
        "score": None if h is None else round(ks.site_score(cfg, h, p, ws, wd, sd), 1),
    }


def build(day: str, rank_hour: int, loader) -> dict:
    base = datetime.fromisoformat(day).replace(tzinfo=ks.JST)
    rows, failed = [], []
    for cfg in ks.SPOT_CONFIGS:
        url = f"{ks.PROD_SPOT_BASE}/spot_{cfg['key']}.json"
        try:
            data = loader(url)
            slots = {f"{h:02d}:00": spot_at(cfg, data, base + timedelta(hours=h)) for h in HOURS}
            main = spot_at(cfg, data, base + timedelta(hours=rank_hour))
            if main["wave_height_m"] is None:
                raise ValueError("wave_height missing")
            rows.append({"key": cfg["key"], "spot": cfg["name"], "source": url,
                         "updated_at": data.get("updated_at"), "main": main, "hours": slots})
        except Exception as exc:  # one spot failing must not hide the others
            failed.append({"key": cfg["key"], "spot": cfg["name"], "source": url, "error": type(exc).__name__})
    rows.sort(key=lambda r: (-r["main"]["score"], r["spot"]))
    for i, r in enumerate(rows, start=1):
        r["rank"] = i
    return {
        "schema": SCHEMA,
        "date": day,
        "rank_time": f"{rank_hour:02d}:00",
        "generated_at": ks.iso(datetime.now(ks.JST)),
        "basis": "サイトの地点別予報データ（Open-Meteo）と既存のKS評価ロジック。サイズは波高からの目安で実測ではない。",
        "complete": not failed,
        "spots": rows,
        "failed": failed,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.now(ks.JST).strftime("%Y-%m-%d"))
    ap.add_argument("--rank-hour", type=int, default=7)
    ap.add_argument("--output", type=pathlib.Path, required=True)
    args = ap.parse_args(argv)
    if not 0 <= args.rank_hour <= 23:
        ap.error("--rank-hour must be 0-23")
    result = build(args.date, args.rank_hour, ks.fetch_json)
    if not result["spots"]:
        print("ERROR: no spot data could be read", file=sys.stderr)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("DAILY_WAVES_READY", args.date, "spots:", len(result["spots"]), "failed:", len(result["failed"]))
    for r in result["spots"]:
        m = r["main"]
        print(f"  {r['rank']}. {r['spot']} {m['size']}（目安 {m['wave_height_m']}m） {m['wind_kind']} score {m['score']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
