"""Tkinter dark-mode UI for the Windows notification sidebar."""

from __future__ import annotations

import tkinter as tk
import webbrowser
from collections.abc import Callable

from notif_sidebar.config import MAX_WIDTH_PX, MIN_WIDTH_PX
from notif_sidebar.wpn_reader import NotificationItem

_BG = "#1c1c1c"
_CARD_BG = "#282828"
_CARD_BORDER = "#383838"
_BTN_BG = "#333333"
_BTN_HOVER = "#444444"
_TEXT = "#f3f3f3"
_MUTED = "#a8a8a8"
_ACCENT = "#4cc2ff"
_FONT = "Segoe UI"


class _Tooltip:
    """Lightweight hover tooltip for Tkinter buttons."""

    def __init__(self, widget: tk.Widget, text: str) -> None:
        self._widget = widget
        self._text = text
        self._tip: tk.Toplevel | None = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")

    def _show(self, _event: tk.Event[tk.Misc]) -> None:
        if self._tip is not None:
            return
        x = self._widget.winfo_rootx()
        y = self._widget.winfo_rooty() + self._widget.winfo_height() + 4
        tip = tk.Toplevel(self._widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{x}+{y}")
        label = tk.Label(
            tip,
            text=self._text,
            bg="#111111",
            fg=_TEXT,
            font=(_FONT, 8),
            padx=6,
            pady=3,
            relief=tk.SOLID,
            borderwidth=1,
        )
        label.pack()
        self._tip = tip

    def _hide(self, _event: tk.Event[tk.Misc]) -> None:
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None


class SidebarUI:
    """Renders the notification list inside a docked Tkinter window."""

    def __init__(
        self,
        root: tk.Tk,
        width_px: int,
        on_refresh: Callable[[], None],
        on_dismiss: Callable[[int], None],
        on_dismiss_all: Callable[[], None],
        on_hide: Callable[[], None],
        on_resize_preview: Callable[[int], None],
        on_resize_commit: Callable[[int], None],
    ) -> None:
        self._root = root
        self._width_px = width_px
        self._on_dismiss = on_dismiss
        self._on_resize_preview = on_resize_preview
        self._on_resize_commit = on_resize_commit
        self._drag_start_x = 0
        self._drag_start_width = width_px
        self._drag_current_width = width_px
        self._last_snapshot: tuple[tuple[int, str, str, str], ...] | None = None

        root.configure(bg=_BG)
        root.overrideredirect(True)

        self._grip = tk.Frame(root, bg="#2e2e2e", width=4, cursor="sb_h_double_arrow")
        self._grip.pack(side=tk.LEFT, fill=tk.Y)
        self._grip.pack_propagate(False)
        self._grip.bind("<Enter>", lambda _e: self._grip.configure(bg=_ACCENT))
        self._grip.bind("<Leave>", lambda _e: self._grip.configure(bg="#2e2e2e"))
        self._grip.bind("<ButtonPress-1>", self._on_drag_start)
        self._grip.bind("<B1-Motion>", self._on_drag_motion)
        self._grip.bind("<ButtonRelease-1>", self._on_drag_end)

        content = tk.Frame(root, bg=_BG)
        content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        header = tk.Frame(content, bg=_BG, padx=6, pady=6)
        header.pack(fill=tk.X)

        self._title_var = tk.StringVar(value="Notifs (0)")
        tk.Label(
            header,
            textvariable=self._title_var,
            bg=_BG,
            fg=_TEXT,
            font=(_FONT, 9, "bold"),
            anchor="w",
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        self._make_header_btn(header, "×", "Hide sidebar", on_hide).pack(side=tk.RIGHT, padx=(2, 0))
        self._make_header_btn(header, "⌫", "Dismiss all locally", on_dismiss_all).pack(side=tk.RIGHT, padx=(2, 0))
        self._make_header_btn(header, "↻", "Refresh notifications", on_refresh).pack(side=tk.RIGHT)

        tk.Frame(content, bg=_CARD_BORDER, height=1).pack(fill=tk.X)

        container = tk.Frame(content, bg=_BG)
        container.pack(fill=tk.BOTH, expand=True)

        self._canvas = tk.Canvas(container, bg=_BG, highlightthickness=0, borderwidth=0)
        self._scrollbar = tk.Scrollbar(container, orient=tk.VERTICAL, command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=self._scrollbar.set)
        self._canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._list_frame = tk.Frame(self._canvas, bg=_BG)
        self._window_id = self._canvas.create_window((0, 0), window=self._list_frame, anchor="nw")

        self._list_frame.bind("<Configure>", self._on_frame_configure)
        self._canvas.bind("<Configure>", self._on_canvas_configure)
        self._root.bind_all("<MouseWheel>", self._on_mousewheel)

    def _make_header_btn(
        self, parent: tk.Frame, text: str, tooltip: str, command: Callable[[], None]
    ) -> tk.Button:
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=_BTN_BG,
            fg=_TEXT,
            activebackground=_BTN_HOVER,
            activeforeground=_TEXT,
            relief=tk.FLAT,
            font=(_FONT, 8),
            padx=3,
            pady=1,
            cursor="hand2",
        )
        _Tooltip(btn, tooltip)
        return btn

    def _on_drag_start(self, event: tk.Event[tk.Misc]) -> None:
        self._drag_start_x = int(event.x_root)
        self._drag_start_width = self._width_px
        self._drag_current_width = self._width_px

    def _on_drag_motion(self, event: tk.Event[tk.Misc]) -> None:
        delta = self._drag_start_x - int(event.x_root)
        new_w = max(MIN_WIDTH_PX, min(MAX_WIDTH_PX, self._drag_start_width + delta))
        if new_w != self._drag_current_width:
            self._drag_current_width = new_w
            self._on_resize_preview(new_w)

    def _on_drag_end(self, _event: tk.Event[tk.Misc]) -> None:
        if self._drag_current_width != self._width_px:
            self.set_width(self._drag_current_width)
            self._on_resize_commit(self._drag_current_width)

    def set_width(self, width_px: int) -> None:
        """Update the stored width and force re-wrapping on next render."""
        self._width_px = max(MIN_WIDTH_PX, min(MAX_WIDTH_PX, int(width_px)))
        self._last_snapshot = None

    def _on_frame_configure(self, _event: tk.Event[tk.Misc]) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_configure(self, event: tk.Event[tk.Misc]) -> None:
        self._canvas.itemconfigure(self._window_id, width=event.width)

    def _on_mousewheel(self, event: tk.Event[tk.Misc]) -> None:
        self._canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def update_notifications(self, items: list[NotificationItem]) -> None:
        """Render the current notifications if the list changed."""
        snapshot = tuple((it.notif_id, it.app_name, it.title, it.body) for it in items)
        if snapshot == self._last_snapshot:
            return
        self._last_snapshot = snapshot
        self._title_var.set(f"Notifs ({len(items)})")

        for child in self._list_frame.winfo_children():
            child.destroy()

        if not items:
            tk.Label(
                self._list_frame,
                text="No notifications",
                bg=_BG,
                fg=_MUTED,
                font=(_FONT, 8),
                pady=20,
            ).pack(fill=tk.X)
            return

        wrap_len = max(70, self._width_px - 34)
        for item in items:
            self._build_card(item, wrap_len)

    def _build_card(self, item: NotificationItem, wrap_len: int) -> None:
        card = tk.Frame(
            self._list_frame,
            bg=_CARD_BG,
            highlightbackground=_CARD_BORDER,
            highlightthickness=1,
            padx=4,
            pady=4,
        )
        card.pack(fill=tk.X, padx=4, pady=(4, 0))

        top = tk.Frame(card, bg=_CARD_BG)
        top.pack(fill=tk.X)

        time_str = item.arrival_time.strftime("%H:%M") if item.arrival_time else ""
        meta = f"{item.app_name}  {time_str}".strip()
        tk.Label(
            top, text=meta, bg=_CARD_BG, fg=_ACCENT, font=(_FONT, 8, "bold"), anchor="w"
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        dismiss_btn = tk.Button(
            top,
            text="×",
            command=lambda nid=item.notif_id: self._on_dismiss(nid),
            bg=_CARD_BG,
            fg=_MUTED,
            activebackground=_BTN_HOVER,
            activeforeground=_TEXT,
            relief=tk.FLAT,
            font=(_FONT, 9, "bold"),
            padx=4,
            pady=0,
            cursor="hand2",
        )
        dismiss_btn.pack(side=tk.RIGHT)
        _Tooltip(dismiss_btn, "Dismiss from sidebar")

        if item.title:
            tk.Label(
                card,
                text=item.title,
                bg=_CARD_BG,
                fg=_TEXT,
                font=(_FONT, 9, "bold"),
                justify=tk.LEFT,
                anchor="w",
                wraplength=wrap_len,
            ).pack(fill=tk.X, pady=(3, 0))

        if item.body:
            tk.Label(
                card,
                text=item.body,
                bg=_CARD_BG,
                fg=_TEXT,
                font=(_FONT, 8),
                justify=tk.LEFT,
                anchor="w",
                wraplength=wrap_len,
            ).pack(fill=tk.X, pady=(2, 0))

        actions = tk.Frame(card, bg=_CARD_BG)
        actions.pack(fill=tk.X, pady=(5, 0))

        copy_text = "\n".join(part for part in (item.title, item.body) if part)
        copy_btn = tk.Button(
            actions,
            text="Copy",
            command=lambda txt=copy_text: self._copy_to_clipboard(txt),
            bg=_BTN_BG,
            fg=_MUTED,
            activebackground=_BTN_HOVER,
            activeforeground=_TEXT,
            relief=tk.FLAT,
            font=(_FONT, 8),
            padx=6,
            pady=1,
            cursor="hand2",
        )
        copy_btn.pack(side=tk.LEFT)
        _Tooltip(copy_btn, "Copy text to clipboard")

        for idx, url in enumerate(item.urls[:2], start=1):
            label = "Open link" if len(item.urls) == 1 else f"Link {idx}"
            link_btn = tk.Button(
                actions,
                text=label,
                command=lambda target=url: webbrowser.open(target),
                bg=_BTN_BG,
                fg=_ACCENT,
                activebackground=_BTN_HOVER,
                activeforeground=_ACCENT,
                relief=tk.FLAT,
                font=(_FONT, 8),
                padx=6,
                pady=1,
                cursor="hand2",
            )
            link_btn.pack(side=tk.LEFT, padx=(4, 0))
            _Tooltip(link_btn, url)

    def _copy_to_clipboard(self, text: str) -> None:
        self._root.clipboard_clear()
        self._root.clipboard_append(text)
