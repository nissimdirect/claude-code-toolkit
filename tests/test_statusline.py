#!/usr/bin/env python3
"""Tests for the usage line of ~/.claude/statusline.py."""

import importlib.util
import re
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "statusline", Path.home() / ".claude" / "statusline.py"
)
sl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sl)


def plain(text):
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


FABLE = {
    "kind": "weekly_scoped",
    "group": "weekly",
    "percent": 7,
    "percent_precise": 6.1,
    "scope": {"model": {"id": None, "display_name": "Fable"}, "surface": None},
    "is_active": True,
    "scope_key": "fable",
}
WEEKLY_ALL = {"kind": "weekly_all", "group": "weekly", "percent": 4, "scope": None}


class TestUsageLine(unittest.TestCase):
    def test_real_shape_shows_scoped_limit_and_hides_null_5h(self):
        usage = {
            "five_hour": None,
            "seven_day": {"utilization": 4.0},
            "extra_usage": {"is_enabled": False},
            "limits": [WEEKLY_ALL, FABLE],
        }
        self.assertEqual(plain(sl.build_usage_line(usage, 10)), "7d: 4% | Fable 7d: 7%")

    def test_5h_shown_when_present(self):
        usage = {
            "five_hour": {"utilization": 42.0, "resets_at": "bad"},
            "seven_day": {"utilization": 4.0},
        }
        self.assertEqual(plain(sl.build_usage_line(usage, 10)), "5h: 42% (?) | 7d: 4%")

    def test_empty_usage(self):
        self.assertEqual(plain(sl.build_usage_line({}, float("inf"))), "7d: -- stale")

    def test_stale_tag_once(self):
        usage = {"seven_day": {"utilization": 4.0}, "limits": [FABLE]}
        self.assertEqual(
            plain(sl.build_usage_line(usage, 1000)), "7d: 4% | Fable 7d: 7% stale"
        )

    def test_errors_and_extra(self):
        usage = {
            "seven_day": {"utilization": 90},
            "extra_usage": {"is_enabled": True, "used_credits": 5.0, "monthly_limit": 20},
            "consecutive_errors": 3,
            "last_error": "HTTP 429",
        }
        out = plain(sl.build_usage_line(usage, 10))
        self.assertIn("Extra: $5/$20", out)
        self.assertIn("HTTP 429", out)

    def test_malformed_limits_never_raise(self):
        bad_lists = [
            None, "x", 7, {}, [None], ["x"], [[]], [{}],
            [{"kind": "weekly_scoped"}],
            [{"kind": "weekly_scoped", "percent": "7", "scope_key": "fable"}],
            [{"kind": "weekly_scoped", "percent": True, "scope_key": "fable"}],
            [{"kind": "weekly_scoped", "percent": None, "scope": {"model": None}}],
            [{"percent": 7, "scope": "x", "scope_key": 5, "kind": None}],
        ]
        for limits in bad_lists:
            usage = {"seven_day": {"utilization": 4.0}, "limits": limits}
            self.assertEqual(plain(sl.build_usage_line(usage, 10)), "7d: 4%", limits)

    def test_malformed_top_level_never_raises(self):
        for usage in (
            {"five_hour": "x", "seven_day": [], "extra_usage": "y", "limits": 3},
            {"five_hour": {"utilization": "9"}, "seven_day": {"utilization": None}},
            {"consecutive_errors": None, "extra_usage": {"is_enabled": True}},
        ):
            self.assertIn("7d: --", plain(sl.build_usage_line(usage, 10)))

    def test_fallback_names_and_odd_values(self):
        limits = [
            {"kind": "weekly_scoped", "group": "weekly", "percent": 150, "scope_key": "opus"},
            {"kind": "session", "group": None, "percent": -5},
            {"kind": "k", "group": "weekly", "percent": 1,
             "scope": {"model": {"display_name": "A" * 500}}},
        ]
        out = plain(sl.build_usage_line({"limits": limits}, 10))
        self.assertEqual(out, "7d: -- | opus 7d: 150% | session: -5% | " + "A" * 16 + " 7d: 1%")


if __name__ == "__main__":
    unittest.main()
