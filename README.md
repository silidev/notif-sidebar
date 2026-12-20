# notif-sidebar

Windows' built-in Action Center closes as soon as you click into another window—and even if forced to stay open, it is wide and covers maximized windows. **notif-sidebar** keeps your Windows notifications visible in a narrow, drag-resizable sidebar on the right edge of the screen while docking as a native Windows AppBar so maximized windows automatically shrink around it and nothing gets covered.

## Requirements

- Windows 10 or Windows 11 (tested on Windows 10 Pro 22H2, build 19045, with Python 3.11.9)
- Python 3.10+ (standard library only, no `pip install` needed)

## Usage

Start with a console window:

```powershell
python -m notif_sidebar
```

Start silently in the background (ideal for shortcuts or Windows Startup):

```powershell
pythonw run.pyw
```

## Controls

- **Toggle visibility:** Left-click the tray icon or press `Ctrl+Alt+N` (configurable). When hidden, the full desktop work area is restored immediately.
- **Resize:** Drag the left edge of the sidebar (`100–600 px`); the width is saved automatically to `config.json`.
- **Tray menu (right-click):** Show/Hide Sidebar, Refresh, Dismiss All (Local), Open `config.json`, Quit.
- **Per notification:** Click `×` to dismiss locally, `Copy` to copy the text, or `Open link` if a URL is detected.

## Configuration

Edit [config.json](config.json) and restart the app:

- `width_px`: Sidebar width in pixels (default `140`, range `100`–`600`).
- `poll_interval_ms`: Refresh interval in milliseconds (default `2000`).
- `hotkey`: Global toggle shortcut (default `"ctrl+alt+n"`).
- `start_visible`: Whether the sidebar docks immediately on launch (`true` / `false`).
- `always_on_top`: Keep the sidebar above other windows (`false` by default).
- `max_notifications`: Maximum number of notifications to display (default `50`).

## Limitations

Windows does not allow third-party desktop apps without MSIX/Store package identity to trigger native toast action buttons or delete individual notifications from the Windows Action Center. Dismissing in `notif-sidebar` hides items locally in the sidebar.

## More Antigravity Tools

This project is part of [agyTools](https://github.com/silidev/agyTools) — a collection of tools and plugins for Google Antigravity. Check out the full list there for more utilities.
- Searchable web catalog: [silidev.github.io](https://silidev.github.io/#antigravity)
