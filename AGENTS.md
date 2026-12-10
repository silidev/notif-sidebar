# AGENTS.md — notif-sidebar

## Architecture

Dependency-free Python 3.10+ Windows desktop app (`tkinter` + `ctypes` + `sqlite3`):

- `notif_sidebar/win32_appbar.py`: Calls `SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2)` before `tk.Tk()`, resolves the outer HWND via `GetParent` for `overrideredirect(True)` windows, sets `WS_EX_TOOLWINDOW` (and clears `WS_EX_APPWINDOW`), and docks on `ABE_RIGHT` via `SHAppBarMessage`. Persists the active HWND in `.appbar_hwnd` so new launches cleanly close any running instance or remove orphaned AppBar reservations (`ABM_REMOVE`).
- `notif_sidebar/wpn_reader.py`: Reads `%LOCALAPPDATA%\Microsoft\Windows\Notifications\wpndatabase.db` in SQLite read-only URI mode (`?mode=ro`). If SQLite raises `OperationalError` (lock/WAL contention), copies `wpndatabase.db` plus `-wal`/`-shm` to a temporary directory and queries the snapshot.
- `notif_sidebar/win32_tray.py`: Runs a dedicated Win32 message-window thread (`Shell_NotifyIconW`, `TrackPopupMenu`, `RegisterHotKey`) and marshals callbacks to Tkinter via `root.after(0, ...)`.
- `notif_sidebar/ui.py`: Dark-mode scrollable card list with snapshot diffing to avoid flicker.
- `notif_sidebar/config.py`: Safe JSON config loader with bounds clamping and Win32 hotkey parser.

## Testing

Run unit tests without touching the live `wpndatabase.db` or GUI:

```powershell
python -m unittest discover -s tests -v
```
