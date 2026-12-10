"""Read-only reader for Windows Push Notification SQLite database (wpndatabase.db)."""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

_FILETIME_EPOCH_DIFF_US = 11644473600000000
_URL_RE = re.compile(r"https?://[^\s<>\"')]+")


@dataclass(frozen=True)
class NotificationItem:
    """Parsed Windows toast notification."""

    notif_id: int
    app_name: str
    raw_app_id: str
    title: str
    body: str
    arrival_time: datetime | None
    urls: tuple[str, ...]


def default_wpn_db_path() -> Path:
    """Return the default per-user Windows wpndatabase.db path."""
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    return Path(local_app_data) / "Microsoft" / "Windows" / "Notifications" / "wpndatabase.db"


def filetime_to_local_datetime(filetime: int | None) -> datetime | None:
    """Convert Windows FILETIME (100-ns ticks since 1601-01-01 UTC) to local datetime."""
    if filetime is None or filetime <= 0:
        return None
    try:
        unix_seconds = (filetime // 10 - _FILETIME_EPOCH_DIFF_US) / 1_000_000.0
        return datetime.fromtimestamp(unix_seconds, tz=timezone.utc).astimezone()
    except (OverflowError, OSError, ValueError):
        return None


def format_app_name(primary_id: str | None) -> str:
    """Format a Windows AUMID, executable path, or package ID into a readable app name."""
    if not primary_id or not primary_id.strip():
        return "Windows"
    raw = primary_id.strip()
    if "\\" in raw or "/" in raw:
        name = Path(raw.replace("\\", "/")).stem
        return name or raw
    if "!" in raw:
        raw = raw.split("!", 1)[0]
    if "_" in raw:
        raw = raw.split("_", 1)[0]
    if "." in raw:
        parts = [p for p in raw.split(".") if p]
        if parts:
            return parts[-1]
    return raw


def _extract_urls(texts: list[str], launch_attr: str | None) -> tuple[str, ...]:
    seen: list[str] = []
    candidates = list(texts)
    if launch_attr:
        candidates.append(launch_attr)
    for chunk in candidates:
        for match in _URL_RE.findall(chunk):
            cleaned = match.rstrip(".,;:!?")
            if cleaned not in seen:
                seen.append(cleaned)
    return tuple(seen)


def parse_toast_payload(payload: bytes | str | None) -> tuple[str, str, tuple[str, ...]]:
    """Extract (title, body, urls) from a Windows toast XML payload."""
    if payload is None:
        return "", "", ()
    xml_text = payload.decode("utf-8", errors="replace") if isinstance(payload, bytes) else str(payload)
    xml_text = xml_text.strip()
    if not xml_text:
        return "", "", ()

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        urls = _extract_urls([xml_text], None)
        return "", xml_text[:300], urls

    text_nodes = [
        "".join(el.itertext()).strip()
        for el in root.iter()
        if el.tag.split("}")[-1] == "text"
    ]
    lines = [line for line in text_nodes if line]
    title = lines[0] if lines else ""
    body = "\n".join(lines[1:]) if len(lines) > 1 else ""
    launch_attr = root.attrib.get("launch")
    urls = _extract_urls(lines, launch_attr)
    return title, body, urls


def _query_db(db_path: Path, max_items: int) -> list[tuple[int, str | None, int | None, bytes | str | None]]:
    uri = f"file:{db_path.as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=1.0)
    try:
        cur = con.cursor()
        rows = cur.execute(
            """
            SELECT n.Id, h.PrimaryId, n.ArrivalTime, n.Payload
            FROM Notification n
            LEFT JOIN NotificationHandler h ON n.HandlerId = h.RecordId
            WHERE n.Type = 'toast'
            ORDER BY n.ArrivalTime DESC
            LIMIT ?
            """,
            (max_items,),
        ).fetchall()
        return [(int(r[0]), r[1], r[2], r[3]) for r in rows]
    finally:
        con.close()


def _query_via_temp_copy(db_path: Path, max_items: int) -> list[tuple[int, str | None, int | None, bytes | str | None]]:
    with tempfile.TemporaryDirectory(prefix="notif_sidebar_") as tmp_dir:
        tmp_db = Path(tmp_dir) / db_path.name
        shutil.copy2(db_path, tmp_db)
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(db_path) + suffix)
            if sidecar.is_file():
                shutil.copy2(sidecar, Path(str(tmp_db) + suffix))
        return _query_db(tmp_db, max_items)


def read_notifications(db_path: Path, max_items: int = 50) -> list[NotificationItem]:
    """Read active toast notifications from wpndatabase.db."""
    if not db_path.is_file():
        return []
    try:
        rows = _query_db(db_path, max_items)
    except sqlite3.OperationalError:
        try:
            rows = _query_via_temp_copy(db_path, max_items)
        except (OSError, sqlite3.Error):
            return []
    except sqlite3.Error:
        return []

    items: list[NotificationItem] = []
    for notif_id, primary_id, arrival_raw, payload in rows:
        title, body, urls = parse_toast_payload(payload)
        raw_id = primary_id or ""
        items.append(
            NotificationItem(
                notif_id=notif_id,
                app_name=format_app_name(primary_id),
                raw_app_id=raw_id,
                title=title,
                body=body,
                arrival_time=filetime_to_local_datetime(arrival_raw),
                urls=urls,
            )
        )
    return items


class DismissedStore:
    """Persists locally dismissed notification IDs in a JSON file."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._ids: set[int] = self._load()

    def _load(self) -> set[int]:
        if not self._path.is_file():
            return set()
        try:
            data: object = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return set()
        if not isinstance(data, list):
            return set()
        return {x for x in data if isinstance(x, int) and not isinstance(x, bool)}

    def _save(self) -> None:
        try:
            self._path.write_text(json.dumps(sorted(self._ids)), encoding="utf-8")
        except OSError:
            pass

    def is_dismissed(self, notif_id: int) -> bool:
        """Return True if the notification ID was dismissed locally."""
        return notif_id in self._ids

    def dismiss(self, notif_id: int) -> None:
        """Mark a notification ID as locally dismissed."""
        if notif_id not in self._ids:
            self._ids.add(notif_id)
            self._save()

    def dismiss_many(self, notif_ids: list[int]) -> None:
        """Mark multiple notification IDs as locally dismissed."""
        changed = False
        for nid in notif_ids:
            if nid not in self._ids:
                self._ids.add(nid)
                changed = True
        if changed:
            self._save()

    def prune(self, active_ids: set[int]) -> None:
        """Remove dismissed IDs that are no longer present in wpndatabase.db."""
        pruned = self._ids & active_ids
        if pruned != self._ids:
            self._ids = pruned
            self._save()
