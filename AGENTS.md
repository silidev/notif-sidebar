# AGENTS.md — notif-sidebar

## Project Constraints
- Potentially public GitHub repo: keep all tracked files, comments, docs, and commits in English.
- Zero third-party dependencies (Python stdlib only, no MSIX/certificates, no `.NET SDK`).
- Notification source is intentionally read-only `%LOCALAPPDATA%\Microsoft\Windows\Notifications\wpndatabase.db` (verified on Windows 10 Pro 22H2 build `19045.7846` without admin); `UserNotificationListener` was rejected due to MSIX/cert friction.
- Must reserve desktop space via Win32 AppBar (`ABE_RIGHT`) so maximized windows are never covered; narrow default (`140 px`), left-edge drag-to-resize (`100–600 px`, saved to `config.json`), custom bell icon at `notif_sidebar/assets/tray.ico`.

## Host & Win32 Quirks
- **Never force-kill (`Stop-Process -Force`) a running instance:** skipping `ABM_REMOVE` leaves an orphaned Explorer AppBar gap on the right edge that `ABM_QUERYPOS` does not prune (recovery requires restarting `explorer.exe`). To restart cleanly, launch `run.pyw` on `WinSta0\Default` — `.appbar_hwnd` triggers `WM_CLOSE` + `ABM_REMOVE` on the prior instance automatically.
- **Desktop isolation:** Agent shell commands run on `exebox-*` desktops and cannot see `WinSta0\Default` windows (`FindWindowW`/`EnumWindows` return empty). Launch live GUI via `L:\Dropbox\Prog\antigravity\antigravity-GUI-viewer\scripts\start-visible.ps1 -NoConsole -Wait "C:\Python311\pythonw.exe" "L:\Dropbox\Prog\antigravity\notif-sidebar\run.pyw"` (`IsDaemon: true`).
- **Host display/runtime:** `2560x1440` (`WorkArea` bottom `1400`), `C:\Python311\python.exe` / `pythonw.exe` (no `dotnet`, no `pystray`/`PIL`/`pywin32`). `SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2)` must run before `tk.Tk()`.

## Verification
- Tests: `C:\Python311\python.exe -m unittest discover -s tests -v`
