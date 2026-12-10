"""Main application controller for notif-sidebar."""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path

from notif_sidebar.config import SidebarConfig, load_config, parse_hotkey, save_width
from notif_sidebar.ui import SidebarUI
from notif_sidebar.win32_appbar import (
    DesktopAppBar,
    cleanup_previous_instance,
    configure_tool_window,
    enable_dpi_awareness,
    get_top_level_hwnd,
)
from notif_sidebar.win32_tray import TrayController
from notif_sidebar.wpn_reader import (
    DismissedStore,
    NotificationItem,
    default_wpn_db_path,
    read_notifications,
)


class NotificationSidebarApp:
    """Coordinates AppBar docking, tray icon, polling, and sidebar UI."""

    def __init__(self, base_dir: Path) -> None:
        self._base_dir = base_dir
        self._config_path = base_dir / "config.json"
        self._config: SidebarConfig = load_config(self._config_path)
        self._db_path = default_wpn_db_path()
        self._dismissed = DismissedStore(base_dir / "dismissed.json")
        state_path = base_dir / ".appbar_hwnd"
        cleanup_previous_instance(state_path)
        self._appbar = DesktopAppBar(state_path=state_path)
        self._visible = self._config.start_visible
        self._width_px = self._config.width_px
        self._current_items: list[NotificationItem] = []

        enable_dpi_awareness()
        self._root = tk.Tk()
        self._root.title("notif-sidebar")
        self._root.attributes("-topmost", self._config.always_on_top)
        self._root.protocol("WM_DELETE_WINDOW", self.quit)

        self._ui = SidebarUI(
            root=self._root,
            width_px=self._width_px,
            on_refresh=self.refresh_now,
            on_dismiss=self.dismiss_one,
            on_dismiss_all=self.dismiss_all,
            on_hide=self.hide,
            on_resize_preview=self._on_resize_preview,
            on_resize_commit=self._on_resize_commit,
        )

        self._root.update_idletasks()
        self._hwnd = get_top_level_hwnd(self._root.winfo_id())
        configure_tool_window(self._hwnd)

        if self._visible:
            self._appbar.register(self._hwnd, self._width_px)
        else:
            self._root.withdraw()

        try:
            hotkey = parse_hotkey(self._config.hotkey)
        except ValueError:
            hotkey = None

        icon_path = Path(__file__).resolve().parent / "assets" / "tray.ico"
        self._tray = TrayController(
            tooltip=f"notif-sidebar ({self._config.hotkey})",
            hotkey=hotkey,
            on_toggle=lambda: self._root.after(0, self.toggle_visibility),
            on_refresh=lambda: self._root.after(0, self.refresh_now),
            on_dismiss_all=lambda: self._root.after(0, self.dismiss_all),
            on_open_config=lambda: self._root.after(0, self.open_config),
            on_quit=lambda: self._root.after(0, self.quit),
            icon_path=icon_path,
        )
        self._tray.start()

    def run(self) -> None:
        """Start polling and enter the Tkinter main loop."""
        self.refresh_now()
        self._schedule_poll()
        try:
            self._root.mainloop()
        finally:
            self._cleanup()

    def _schedule_poll(self) -> None:
        self._root.after(self._config.poll_interval_ms, self._on_poll)

    def _on_poll(self) -> None:
        self.refresh_now()
        self._schedule_poll()

    def refresh_now(self) -> None:
        """Reload notifications from wpndatabase.db and update the UI."""
        raw_items = read_notifications(self._db_path, max_items=self._config.max_notifications)
        active_ids = {item.notif_id for item in raw_items}
        self._dismissed.prune(active_ids)
        visible_items = [item for item in raw_items if not self._dismissed.is_dismissed(item.notif_id)]
        self._current_items = visible_items
        self._ui.update_notifications(visible_items)

    def dismiss_one(self, notif_id: int) -> None:
        """Hide a single notification locally in the sidebar."""
        self._dismissed.dismiss(notif_id)
        self.refresh_now()

    def dismiss_all(self) -> None:
        """Hide all currently displayed notifications locally."""
        self._dismissed.dismiss_many([item.notif_id for item in self._current_items])
        self.refresh_now()

    def _on_resize_preview(self, width_px: int) -> None:
        if self._visible:
            self._appbar.preview_width(self._hwnd, width_px)

    def _on_resize_commit(self, width_px: int) -> None:
        self._width_px = width_px
        if self._visible:
            self._appbar.register(self._hwnd, width_px)
        save_width(self._config_path, width_px)
        self.refresh_now()

    def show(self) -> None:
        """Show the sidebar and reserve desktop space via AppBar."""
        if self._visible:
            return
        self._root.deiconify()
        self._root.update_idletasks()
        self._hwnd = get_top_level_hwnd(self._root.winfo_id())
        configure_tool_window(self._hwnd)
        self._appbar.register(self._hwnd, self._width_px)
        self._visible = True
        self.refresh_now()

    def hide(self) -> None:
        """Hide the sidebar and release the reserved desktop space."""
        if not self._visible:
            return
        self._appbar.unregister()
        self._root.withdraw()
        self._visible = False

    def toggle_visibility(self) -> None:
        """Toggle between docked visible state and hidden state."""
        if self._visible:
            self.hide()
        else:
            self.show()

    def open_config(self) -> None:
        """Open config.json in the default Windows editor."""
        if self._config_path.is_file():
            os.startfile(str(self._config_path))

    def quit(self) -> None:
        """Cleanly exit the application."""
        self._cleanup()
        self._root.quit()

    def _cleanup(self) -> None:
        self._appbar.unregister()
        self._tray.stop()


def main() -> None:
    """Entrypoint for notif-sidebar."""
    base_dir = Path(__file__).resolve().parent.parent
    app = NotificationSidebarApp(base_dir)
    app.run()
