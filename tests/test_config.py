"""Unit tests for notif_sidebar.config."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from notif_sidebar.config import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_NOREPEAT,
    MOD_SHIFT,
    SidebarConfig,
    load_config,
    parse_hotkey,
)


class TestConfig(unittest.TestCase):
    """Tests for configuration loading and hotkey parsing."""

    def test_load_missing_returns_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(Path(tmp) / "missing.json")
            self.assertEqual(cfg, SidebarConfig())

    def test_load_invalid_json_returns_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "config.json"
            p.write_text("{broken", encoding="utf-8")
            cfg = load_config(p)
            self.assertEqual(cfg, SidebarConfig())

    def test_load_clamps_out_of_bounds_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "config.json"
            p.write_text(
                json.dumps(
                    {
                        "width_px": 50,
                        "poll_interval_ms": 10,
                        "hotkey": "ctrl+shift+k",
                        "start_visible": False,
                        "always_on_top": True,
                        "max_notifications": 999,
                    }
                ),
                encoding="utf-8",
            )
            cfg = load_config(p)
            self.assertEqual(cfg.width_px, 180)
            self.assertEqual(cfg.poll_interval_ms, 500)
            self.assertEqual(cfg.hotkey, "ctrl+shift+k")
            self.assertFalse(cfg.start_visible)
            self.assertTrue(cfg.always_on_top)
            self.assertEqual(cfg.max_notifications, 200)

    def test_parse_hotkey_ctrl_alt_n(self) -> None:
        mods, vk = parse_hotkey("ctrl+alt+n")
        self.assertEqual(mods, MOD_NOREPEAT | MOD_CONTROL | MOD_ALT)
        self.assertEqual(vk, ord("N"))

    def test_parse_hotkey_shift_f12(self) -> None:
        mods, vk = parse_hotkey("shift+f12")
        self.assertEqual(mods, MOD_NOREPEAT | MOD_SHIFT)
        self.assertEqual(vk, 0x7B)

    def test_parse_hotkey_rejects_invalid(self) -> None:
        with self.assertRaises(ValueError):
            parse_hotkey("n")
        with self.assertRaises(ValueError):
            parse_hotkey("ctrl+unknownkey")


if __name__ == "__main__":
    unittest.main()
