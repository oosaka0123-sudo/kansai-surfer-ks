#!/usr/bin/env python3
"""Tests for scripts/daily_wave_snapshot.py (no network)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import daily_wave_snapshot as snap  # noqa: E402

DAY = "2026-12-12"
HOURS = [f"{DAY}T{h:02d}:00" for h in range(24)]


def payload(h, period=9, ws=2.0, wd=0, sd=180, times=HOURS):
    n = len(times)
    return {
        "updated_at": f"{DAY} 06:10:00",
        "marine": {"hourly": {"time": times, "wave_height": [h] * n, "wave_period": [period] * n,
                              "swell_wave_direction": [sd] * n}},
        "weather": {"hourly": {"time": times, "wind_speed_10m": [ws] * n, "wind_direction_10m": [wd] * n}},
    }


class SnapshotTest(unittest.TestCase):
    def test_size_labels(self):
        self.assertEqual(snap.size_label(0.1), "フラット〜スネ")
        self.assertEqual(snap.size_label(0.9), "コシ〜ハラ")
        self.assertEqual(snap.size_label(2.4), "アタマ以上")
        self.assertIsNone(snap.size_label(None))

    def test_all_nine_ranked(self):
        heights = {"isonoura": 1.1, "hakuto": 0.3}
        def loader(url):
            key = url.rsplit("spot_", 1)[1][:-5]
            return payload(heights.get(key, 0.6))
        out = snap.build(DAY, 7, loader)
        self.assertTrue(out["complete"])
        self.assertEqual(len(out["spots"]), 9)
        self.assertEqual([r["rank"] for r in out["spots"]], list(range(1, 10)))
        self.assertEqual(out["spots"][0]["spot"], "磯ノ浦")
        self.assertEqual(out["spots"][-1]["spot"], "白兎")
        top = out["spots"][0]
        self.assertEqual(top["main"]["size"], "ハラ〜ムネ")
        self.assertEqual(set(top["hours"]), {"06:00", "09:00", "12:00", "15:00"})
        self.assertIn("目安", out["basis"])

    def test_failed_spot_is_reported_not_invented(self):
        def loader(url):
            if "hakuto" in url:
                raise OSError("down")
            return payload(0.7)
        out = snap.build(DAY, 7, loader)
        self.assertFalse(out["complete"])
        self.assertEqual(len(out["spots"]), 8)
        self.assertEqual(out["failed"][0]["spot"], "白兎")

    def test_stale_data_is_not_used(self):
        old = [f"2026-12-10T{h:02d}:00" for h in range(24)]
        out = snap.build(DAY, 7, lambda url: payload(0.7, times=old))
        self.assertEqual(out["spots"], [])
        self.assertEqual(len(out["failed"]), 9)

    def test_offshore_label(self):
        # 磯ノ浦: offshore 340-60 deg.
        out = snap.build(DAY, 7, lambda url: payload(0.7, ws=3, wd=10))
        iso = next(r for r in out["spots"] if r["key"] == "isonoura")
        self.assertEqual(iso["main"]["wind_kind"], "オフショア")


if __name__ == "__main__":
    unittest.main(verbosity=1)
