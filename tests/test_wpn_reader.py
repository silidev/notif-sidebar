"""Unit tests for notif_sidebar.wpn_reader."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from notif_sidebar.wpn_reader import (
    DismissedStore,
    filetime_to_local_datetime,
    format_app_name,
    parse_toast_payload,
    read_notifications,
)


class TestWpnReader(unittest.TestCase):
    """Tests for Windows notification DB parsing and dismissed persistence."""

    def test_format_app_name_variants(self) -> None:
        self.assertEqual(format_app_name(None), "Windows")
        self.assertEqual(format_app_name(r"C:\Windows\System32\powershell.exe"), "powershell")
        self.assertEqual(format_app_name("Microsoft.Windows.Shell.RunDialog"), "RunDialog")
        self.assertEqual(format_app_name("Slack_8wekyb3d8bbwe!Slack"), "Slack")

    def test_parse_toast_payload_extracts_text_and_urls(self) -> None:
        xml = (
            '<toast launch="https://example.com/open">'
            "<visual><binding template='ToastGeneric'>"
            "<text>Build finished</text>"
            "<text>See https://example.com/logs for details.</text>"
            "</binding></visual></toast>"
        )
        title, body, urls = parse_toast_payload(xml.encode("utf-8"))
        self.assertEqual(title, "Build finished")
        self.assertEqual(body, "See https://example.com/logs for details.")
        self.assertEqual(urls, ("https://example.com/logs", "https://example.com/open"))

    def test_parse_toast_payload_handles_malformed_xml(self) -> None:
        title, body, urls = parse_toast_payload("<toast><broken https://example.com/x")
        self.assertEqual(title, "")
        self.assertTrue("broken" in body)
        self.assertEqual(urls, ("https://example.com/x",))

    def test_filetime_conversion(self) -> None:
        self.assertIsNone(filetime_to_local_datetime(None))
        self.assertIsNone(filetime_to_local_datetime(0))
        dt = filetime_to_local_datetime(133000000000000000)
        self.assertIsNotNone(dt)

    def test_read_notifications_from_temp_sqlite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "wpndatabase.db"
            con = sqlite3.connect(db_path)
            con.execute("CREATE TABLE NotificationHandler (RecordId INTEGER PRIMARY KEY, PrimaryId TEXT)")
            con.execute(
                "CREATE TABLE Notification (Id INTEGER PRIMARY KEY, HandlerId INTEGER, Type TEXT, ArrivalTime INTEGER, Payload BLOB)"
            )
            con.execute("INSERT INTO NotificationHandler (RecordId, PrimaryId) VALUES (1, 'App.MyNotifier!App')")
            con.execute(
                "INSERT INTO Notification (Id, HandlerId, Type, ArrivalTime, Payload) VALUES (?, ?, ?, ?, ?)",
                (10, 1, "toast", 133000000000000000, b"<toast><visual><binding><text>Hello</text><text>World</text></binding></visual></toast>"),
            )
            con.execute(
                "INSERT INTO Notification (Id, HandlerId, Type, ArrivalTime, Payload) VALUES (?, ?, ?, ?, ?)",
                (11, 1, "tile", 133000000000000000, b"<tile/>"),
            )
            con.commit()
            con.close()

            items = read_notifications(db_path)
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0].notif_id, 10)
            self.assertEqual(items[0].app_name, "MyNotifier")
            self.assertEqual(items[0].title, "Hello")
            self.assertEqual(items[0].body, "World")

    def test_dismissed_store_persists_and_prunes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store_path = Path(tmp) / "dismissed.json"
            store = DismissedStore(store_path)
            store.dismiss(10)
            store.dismiss_many([20, 30])
            self.assertTrue(store.is_dismissed(10))
            self.assertTrue(store.is_dismissed(20))

            reloaded = DismissedStore(store_path)
            self.assertTrue(reloaded.is_dismissed(30))
            reloaded.prune({20})
            self.assertFalse(reloaded.is_dismissed(10))
            self.assertTrue(reloaded.is_dismissed(20))


if __name__ == "__main__":
    unittest.main()
