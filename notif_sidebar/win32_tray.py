"""Pure ctypes Win32 system tray icon and global hotkey controller."""

from __future__ import annotations

import ctypes
import threading
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

_WM_NULL = 0x0000
_WM_DESTROY = 0x0002
_WM_CLOSE = 0x0010
_WM_COMMAND = 0x0111
_WM_HOTKEY = 0x0312
_WM_APP = 0x8000
_WM_TRAYICON = _WM_APP + 1

_WM_LBUTTONUP = 0x0202
_WM_LBUTTONDBLCLK = 0x0203
_WM_RBUTTONUP = 0x0205
_WM_CONTEXTMENU = 0x007B

_NIM_ADD = 0x00000000
_NIM_DELETE = 0x00000002
_NIF_MESSAGE = 0x00000001
_NIF_ICON = 0x00000002
_NIF_TIP = 0x00000004

_IDI_APPLICATION = 32512
_IMAGE_ICON = 1
_LR_LOADFROMFILE = 0x0010
_LR_DEFAULTSIZE = 0x0040
_MF_STRING = 0x00000000
_MF_SEPARATOR = 0x00000800
_TPM_RIGHTBUTTON = 0x0002
_TPM_RETURNCMD = 0x0100

_HOTKEY_ID = 1
_CMD_TOGGLE = 1001
_CMD_REFRESH = 1002
_CMD_DISMISS_ALL = 1003
_CMD_OPEN_CONFIG = 1004
_CMD_QUIT = 1005

_WNDPROC = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
)


class _WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", _WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", wintypes.HICON),
    ]


class _NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", ctypes.c_byte * 16),
        ("hBalloonIcon", wintypes.HICON),
    ]


_user32 = ctypes.windll.user32
_shell32 = ctypes.windll.shell32
_kernel32 = ctypes.windll.kernel32

_user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.DefWindowProcW.restype = ctypes.c_ssize_t
_user32.RegisterClassExW.argtypes = [ctypes.POINTER(_WNDCLASSEXW)]
_user32.RegisterClassExW.restype = wintypes.ATOM
_user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
_user32.CreateWindowExW.restype = wintypes.HWND
_user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
_user32.LoadIconW.restype = wintypes.HICON
_user32.LoadImageW.argtypes = [
    wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
    ctypes.c_int, ctypes.c_int, wintypes.UINT,
]
_user32.LoadImageW.restype = wintypes.HANDLE
_user32.DestroyIcon.argtypes = [wintypes.HICON]
_user32.DestroyIcon.restype = wintypes.BOOL
_user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
_user32.RegisterHotKey.restype = wintypes.BOOL
_user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.UnregisterHotKey.restype = wintypes.BOOL
_user32.CreatePopupMenu.restype = wintypes.HMENU
_user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
_user32.AppendMenuW.restype = wintypes.BOOL
_user32.TrackPopupMenu.argtypes = [
    wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, wintypes.HWND, ctypes.c_void_p,
]
_user32.TrackPopupMenu.restype = wintypes.BOOL
_user32.DestroyMenu.argtypes = [wintypes.HMENU]
_user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
_user32.SetForegroundWindow.argtypes = [wintypes.HWND]
_user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
_user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
_user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
_user32.PostQuitMessage.argtypes = [ctypes.c_int]
_shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(_NOTIFYICONDATAW)]
_shell32.Shell_NotifyIconW.restype = wintypes.BOOL


class TrayController:
    """Background Win32 message loop hosting the tray icon and global hotkey."""

    def __init__(
        self,
        tooltip: str,
        hotkey: tuple[int, int] | None,
        on_toggle: Callable[[], None],
        on_refresh: Callable[[], None],
        on_dismiss_all: Callable[[], None],
        on_open_config: Callable[[], None],
        on_quit: Callable[[], None],
        icon_path: Path | None = None,
    ) -> None:
        self._tooltip = tooltip[:127]
        self._hotkey = hotkey
        self._on_toggle = on_toggle
        self._on_refresh = on_refresh
        self._on_dismiss_all = on_dismiss_all
        self._on_open_config = on_open_config
        self._on_quit = on_quit
        self._icon_path = icon_path
        self._custom_hicon: int = 0
        self._hwnd: int = 0
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run_loop, name="TrayLoop", daemon=True)
        self._wndproc = _WNDPROC(self._handle_message)

    def start(self) -> None:
        """Start the tray icon and hotkey thread."""
        self._thread.start()
        self._ready.wait(timeout=3.0)

    def stop(self) -> None:
        """Remove the tray icon, unregister the hotkey, and exit the message loop."""
        if self._hwnd:
            _user32.PostMessageW(self._hwnd, _WM_CLOSE, 0, 0)
        if self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _run_loop(self) -> None:
        hinst = _kernel32.GetModuleHandleW(None)
        class_name = "NotifSidebarTrayWindow"

        wc = _WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = hinst
        wc.lpszClassName = class_name
        _user32.RegisterClassExW(ctypes.byref(wc))

        hwnd = _user32.CreateWindowExW(
            0, class_name, class_name, 0, 0, 0, 0, 0, None, None, hinst, None
        )
        self._hwnd = int(hwnd) if hwnd else 0
        if self._hwnd:
            self._add_tray_icon()
            if self._hotkey is not None:
                mods, vk = self._hotkey
                _user32.RegisterHotKey(self._hwnd, _HOTKEY_ID, mods, vk)

        self._ready.set()
        msg = wintypes.MSG()
        while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            _user32.TranslateMessage(ctypes.byref(msg))
            _user32.DispatchMessageW(ctypes.byref(msg))

    def _add_tray_icon(self) -> None:
        nid = self._make_nid()
        nid.uFlags = _NIF_MESSAGE | _NIF_ICON | _NIF_TIP
        nid.uCallbackMessage = _WM_TRAYICON
        hicon = 0
        if self._icon_path is not None and self._icon_path.is_file():
            loaded = _user32.LoadImageW(
                None,
                str(self._icon_path),
                _IMAGE_ICON,
                0,
                0,
                _LR_LOADFROMFILE | _LR_DEFAULTSIZE,
            )
            if loaded:
                hicon = int(loaded)
                self._custom_hicon = hicon
        nid.hIcon = hicon if hicon else _user32.LoadIconW(None, ctypes.cast(_IDI_APPLICATION, wintypes.LPCWSTR))
        nid.szTip = self._tooltip
        _shell32.Shell_NotifyIconW(_NIM_ADD, ctypes.byref(nid))

    def _remove_tray_icon(self) -> None:
        if not self._hwnd:
            return
        nid = self._make_nid()
        _shell32.Shell_NotifyIconW(_NIM_DELETE, ctypes.byref(nid))
        if self._custom_hicon:
            _user32.DestroyIcon(self._custom_hicon)
            self._custom_hicon = 0

    def _make_nid(self) -> _NOTIFYICONDATAW:
        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        return nid

    def _show_context_menu(self) -> None:
        menu = _user32.CreatePopupMenu()
        if not menu:
            return
        try:
            _user32.AppendMenuW(menu, _MF_STRING, _CMD_TOGGLE, "Show / Hide Sidebar")
            _user32.AppendMenuW(menu, _MF_STRING, _CMD_REFRESH, "Refresh")
            _user32.AppendMenuW(menu, _MF_STRING, _CMD_DISMISS_ALL, "Dismiss All (Local)")
            _user32.AppendMenuW(menu, _MF_STRING, _CMD_OPEN_CONFIG, "Open config.json")
            _user32.AppendMenuW(menu, _MF_SEPARATOR, 0, None)
            _user32.AppendMenuW(menu, _MF_STRING, _CMD_QUIT, "Quit")

            pt = wintypes.POINT()
            _user32.GetCursorPos(ctypes.byref(pt))
            _user32.SetForegroundWindow(self._hwnd)
            cmd = _user32.TrackPopupMenu(
                menu, _TPM_RIGHTBUTTON | _TPM_RETURNCMD, pt.x, pt.y, 0, self._hwnd, None
            )
            _user32.PostMessageW(self._hwnd, _WM_NULL, 0, 0)
            if cmd:
                self._dispatch_command(int(cmd))
        finally:
            _user32.DestroyMenu(menu)

    def _dispatch_command(self, cmd: int) -> None:
        if cmd == _CMD_TOGGLE:
            self._on_toggle()
        elif cmd == _CMD_REFRESH:
            self._on_refresh()
        elif cmd == _CMD_DISMISS_ALL:
            self._on_dismiss_all()
        elif cmd == _CMD_OPEN_CONFIG:
            self._on_open_config()
        elif cmd == _CMD_QUIT:
            self._on_quit()

    def _handle_message(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if msg == _WM_TRAYICON:
            if lparam in (_WM_LBUTTONUP, _WM_LBUTTONDBLCLK):
                self._on_toggle()
            elif lparam in (_WM_RBUTTONUP, _WM_CONTEXTMENU):
                self._show_context_menu()
            return 0
        if msg == _WM_HOTKEY and wparam == _HOTKEY_ID:
            self._on_toggle()
            return 0
        if msg == _WM_COMMAND:
            self._dispatch_command(wparam & 0xFFFF)
            return 0
        if msg == _WM_CLOSE:
            if self._hotkey is not None:
                _user32.UnregisterHotKey(hwnd, _HOTKEY_ID)
            self._remove_tray_icon()
            _user32.PostQuitMessage(0)
            return 0
        if msg == _WM_DESTROY:
            _user32.PostQuitMessage(0)
            return 0
        return int(_user32.DefWindowProcW(hwnd, msg, wparam, lparam))
