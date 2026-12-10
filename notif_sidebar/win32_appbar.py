"""Win32 AppBar integration to reserve screen space on the right desktop edge."""

from __future__ import annotations

import atexit
import ctypes
from ctypes import wintypes

_ABM_NEW = 0x00000000
_ABM_REMOVE = 0x00000001
_ABM_QUERYPOS = 0x00000002
_ABM_SETPOS = 0x00000003
_ABE_RIGHT = 2

_SM_CXSCREEN = 0
_SM_CYSCREEN = 1

_GWL_EXSTYLE = -20
_WS_EX_TOOLWINDOW = 0x00000080
_WS_EX_APPWINDOW = 0x00040000
_DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_ssize_t(-4)


class _APPBARDATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uCallbackMessage", wintypes.UINT),
        ("uEdge", wintypes.UINT),
        ("rc", wintypes.RECT),
        ("lParam", wintypes.LPARAM),
    ]


_user32 = ctypes.windll.user32
_shell32 = ctypes.windll.shell32

_shell32.SHAppBarMessage.argtypes = [wintypes.DWORD, ctypes.POINTER(_APPBARDATA)]
_shell32.SHAppBarMessage.restype = ctypes.c_size_t

_user32.GetSystemMetrics.argtypes = [ctypes.c_int]
_user32.GetSystemMetrics.restype = ctypes.c_int

_user32.GetParent.argtypes = [wintypes.HWND]
_user32.GetParent.restype = wintypes.HWND

_user32.MoveWindow.argtypes = [
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.BOOL,
]
_user32.MoveWindow.restype = wintypes.BOOL

_user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t

_user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
_user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t


def enable_dpi_awareness() -> None:
    """Enable per-monitor DPI awareness before creating any Tkinter window."""
    try:
        fn = _user32.SetProcessDpiAwarenessContext
        fn.argtypes = [ctypes.c_ssize_t]
        fn.restype = wintypes.BOOL
        if fn(_DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2):
            return
    except AttributeError:
        pass
    try:
        _user32.SetProcessDPIAware()
    except AttributeError:
        pass


def get_top_level_hwnd(tk_widget_id: int) -> int:
    """Resolve the outer Win32 HWND for an overrideredirect Tkinter window."""
    parent = _user32.GetParent(tk_widget_id)
    return int(parent) if parent else int(tk_widget_id)


def configure_tool_window(hwnd: int) -> None:
    """Hide the sidebar window from the taskbar and Alt+Tab switcher."""
    ex_style = _user32.GetWindowLongPtrW(hwnd, _GWL_EXSTYLE)
    new_style = (ex_style | _WS_EX_TOOLWINDOW) & ~_WS_EX_APPWINDOW
    _user32.SetWindowLongPtrW(hwnd, _GWL_EXSTYLE, new_style)


class DesktopAppBar:
    """Manages a right-edge Win32 AppBar registration for a window."""

    def __init__(self) -> None:
        self._hwnd: int = 0
        self._registered: bool = False
        self._last_rect: tuple[int, int, int, int] | None = None
        atexit.register(self.unregister)

    @property
    def is_registered(self) -> bool:
        """Return True while the AppBar is actively reserving desktop space."""
        return self._registered

    def register(self, hwnd: int, width_px: int) -> tuple[int, int, int, int]:
        """Register (or reposition) the AppBar on the right edge and return (x, y, w, h)."""
        self._hwnd = hwnd
        if not self._registered:
            abd_new = _APPBARDATA()
            abd_new.cbSize = ctypes.sizeof(_APPBARDATA)
            abd_new.hWnd = hwnd
            abd_new.uCallbackMessage = 0
            _shell32.SHAppBarMessage(_ABM_NEW, ctypes.byref(abd_new))
            self._registered = True

        screen_w = _user32.GetSystemMetrics(_SM_CXSCREEN)
        screen_h = _user32.GetSystemMetrics(_SM_CYSCREEN)

        abd = _APPBARDATA()
        abd.cbSize = ctypes.sizeof(_APPBARDATA)
        abd.hWnd = hwnd
        abd.uEdge = _ABE_RIGHT
        abd.rc.left = max(0, screen_w - width_px)
        abd.rc.top = 0
        abd.rc.right = screen_w
        abd.rc.bottom = screen_h

        _shell32.SHAppBarMessage(_ABM_QUERYPOS, ctypes.byref(abd))
        abd.rc.left = max(0, abd.rc.right - width_px)
        _shell32.SHAppBarMessage(_ABM_SETPOS, ctypes.byref(abd))

        x = int(abd.rc.left)
        y = int(abd.rc.top)
        w = max(1, int(abd.rc.right - abd.rc.left))
        h = max(1, int(abd.rc.bottom - abd.rc.top))
        self._last_rect = (int(abd.rc.left), int(abd.rc.top), int(abd.rc.right), int(abd.rc.bottom))
        _user32.MoveWindow(hwnd, x, y, w, h, True)
        return x, y, w, h

    def preview_width(self, hwnd: int, width_px: int) -> None:
        """Resize the window smoothly during drag without spamming ABM_SETPOS."""
        if self._last_rect is None:
            return
        _left, top, right, bottom = self._last_rect
        w = max(1, int(width_px))
        x = max(0, right - w)
        _user32.MoveWindow(hwnd, x, top, w, max(1, bottom - top), True)

    def unregister(self) -> None:
        """Unregister the AppBar so Windows restores the full desktop work area."""
        if not self._registered or not self._hwnd:
            return
        abd = _APPBARDATA()
        abd.cbSize = ctypes.sizeof(_APPBARDATA)
        abd.hWnd = self._hwnd
        _shell32.SHAppBarMessage(_ABM_REMOVE, ctypes.byref(abd))
        self._registered = False
