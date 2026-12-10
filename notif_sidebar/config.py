"""Configuration loading and hotkey parsing for notif-sidebar."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

MIN_WIDTH_PX = 100
MAX_WIDTH_PX = 600

_MODIFIER_MAP: dict[str, int] = {
    "alt": MOD_ALT,
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "super": MOD_WIN,
}


@dataclass(frozen=True)
class SidebarConfig:
    """Runtime configuration for the notification sidebar."""

    width_px: int = 140
    poll_interval_ms: int = 2000
    hotkey: str = "ctrl+alt+n"
    start_visible: bool = True
    always_on_top: bool = False
    max_notifications: int = 50


def _clamp_int(value: object, default: int, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return max(minimum, min(maximum, value))


def _as_bool(value: object, default: bool) -> bool:
    return value if isinstance(value, bool) else default


def load_config(path: Path) -> SidebarConfig:
    """Load configuration from JSON, falling back to safe defaults."""
    defaults = SidebarConfig()
    if not path.is_file():
        return defaults
    try:
        raw: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaults
    if not isinstance(raw, dict):
        return defaults

    hotkey_raw = raw.get("hotkey")
    hotkey = hotkey_raw.strip() if isinstance(hotkey_raw, str) and hotkey_raw.strip() else defaults.hotkey

    return SidebarConfig(
        width_px=_clamp_int(raw.get("width_px"), defaults.width_px, MIN_WIDTH_PX, MAX_WIDTH_PX),
        poll_interval_ms=_clamp_int(raw.get("poll_interval_ms"), defaults.poll_interval_ms, 500, 60000),
        hotkey=hotkey,
        start_visible=_as_bool(raw.get("start_visible"), defaults.start_visible),
        always_on_top=_as_bool(raw.get("always_on_top"), defaults.always_on_top),
        max_notifications=_clamp_int(raw.get("max_notifications"), defaults.max_notifications, 5, 200),
    )


def _key_to_vk(key: str) -> int:
    if len(key) == 1 and "a" <= key <= "z":
        return ord(key.upper())
    if len(key) == 1 and "0" <= key <= "9":
        return ord(key)
    if key.startswith("f") and key[1:].isdigit():
        num = int(key[1:])
        if 1 <= num <= 12:
            return 0x70 + (num - 1)
    raise ValueError(f"Unsupported hotkey key: {key!r}")


def parse_hotkey(spec: str) -> tuple[int, int]:
    """Parse a hotkey string like 'ctrl+alt+n' into (modifiers, vk_code)."""
    parts = [p.strip().lower() for p in spec.split("+") if p.strip()]
    if len(parts) < 2:
        raise ValueError(f"Hotkey must include at least one modifier and one key: {spec!r}")

    modifiers = MOD_NOREPEAT
    for mod in parts[:-1]:
        if mod not in _MODIFIER_MAP:
            raise ValueError(f"Unknown hotkey modifier: {mod!r}")
        modifiers |= _MODIFIER_MAP[mod]

    vk_code = _key_to_vk(parts[-1])
    return modifiers, vk_code


def save_width(path: Path, width_px: int) -> None:
    """Persist the clamped sidebar width into config.json."""
    clamped = max(MIN_WIDTH_PX, min(MAX_WIDTH_PX, int(width_px)))
    data: dict[str, object] = {}
    if path.is_file():
        try:
            raw: object = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data = {str(k): v for k, v in raw.items()}
        except (OSError, ValueError):
            data = {}
    data["width_px"] = clamped
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
