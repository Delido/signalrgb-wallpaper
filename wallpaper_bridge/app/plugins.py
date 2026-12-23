"""Widget plugins found on disk."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .config import config_path


# ============================================================================
# Plugin registry — third-party widget loader (v1.5.0-beta)
# ============================================================================

class PluginRegistry:
    """v1.5.0-beta: scans `%LOCALAPPDATA%\\SignalRGBWallpaper\\plugins\\`
    on startup and on demand, exposes the discovered plugins to the
    Configurator (catalogue), the wallpaper page (renderer +
    iframe sandbox), and the HTTP file-server (sandboxed serve of
    plugin assets under `/plugins/<name>/<path>`).

    Plugin layout:
        plugins/<name>/manifest.json   required
        plugins/<name>/widget.html     loaded into a sandboxed iframe
        plugins/<name>/icon.svg        optional, picker icon
        plugins/<name>/*               any other assets (css, js, png)

    Manifest schema (all string lengths clamped for safety):
        name            (string)  Stable identifier, used in URL paths
        version         (string)
        label           (string)  Human-readable, shown in the picker
        author          (string)
        description     (string)
        widgetHtml      (string)  Default: "widget.html"
        iconSvg         (string)  Inline SVG markup OR filename
        defaultSize     {w, h}
        defaultOptions  (object)  Initial options for new instances

    Security: the iframe gets `sandbox="allow-scripts"` (no
    same-origin / no top-nav / no forms) and a `Content-Security-
    Policy: default-src 'self'` header on every served file. Plugins
    can't read the main page's DOM, cookies, or the WS — they
    receive everything via postMessage from the wallpaper page."""

    def __init__(self):
        self._plugins: dict[str, dict] = {}
        self._last_scan_ts: float = 0.0
        self._last_error: str = ""
        self.rescan()

    @property
    def root(self) -> Path:
        return config_path().parent / "plugins"

    def rescan(self) -> None:
        d = self.root
        if not d.exists():
            try:
                d.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
            self._plugins = {}
            self._last_scan_ts = time.time()
            return
        out: dict[str, dict] = {}
        for sub in d.iterdir():
            if not sub.is_dir() or sub.name.startswith("."):
                continue
            manifest_path = sub / "manifest.json"
            if not manifest_path.exists():
                continue
            try:
                m = json.loads(manifest_path.read_text("utf-8"))
            except Exception as e:
                self._last_error = f"{sub.name}: {e}"
                print(f"[plugin] {sub.name} manifest load failed: {e}")
                continue
            # Stable identifier — strict alnum/_/- only, prevents
            # path-traversal via the manifest's `name`.
            name = re.sub(r'[^a-zA-Z0-9_-]', '',
                          str(m.get("name") or sub.name))
            if not name:
                continue
            entry = {
                "name":           name,
                "version":        str(m.get("version") or "0.0.0")[:32],
                "label":          str(m.get("label") or name)[:64],
                "author":         str(m.get("author") or "")[:64],
                "description":    str(m.get("description") or "")[:512],
                "widgetHtml":     str(m.get("widgetHtml") or "widget.html")[:128],
                "iconSvg":        str(m.get("iconSvg") or "")[:8192],
                "defaultSize":    m.get("defaultSize") or {"w": 320, "h": 200},
                "defaultOptions": m.get("defaultOptions") or {},
                "folder":         str(sub.resolve()),
            }
            # Sanity-check widgetHtml exists; we don't want a plugin
            # in the catalogue that can't be loaded.
            target = sub / entry["widgetHtml"]
            if not target.exists():
                self._last_error = f"{name}: widgetHtml not found"
                print(f"[plugin] {name}: {entry['widgetHtml']} missing")
                continue
            out[name] = entry
        self._plugins = out
        self._last_scan_ts = time.time()
        print(f"[plugin] scanned {len(out)} plugin(s) under {d}")

    def list_plugins(self) -> list:
        return list(self._plugins.values())

    def get(self, name: str) -> dict | None:
        return self._plugins.get(name)

    def get_status(self) -> dict:
        return {
            "available": True,
            "count":     len(self._plugins),
            "root":      str(self.root),
            "lastScan":  self._last_scan_ts,
            "lastError": self._last_error,
            "plugins":   self.list_plugins(),
        }

    def resolve_asset(self, name: str, rel: str) -> Path | None:
        """Resolve `<folder>/<rel>` for plugin `name`, refusing any
        path that escapes the plugin folder. Used by the HTTP
        `/plugins/<name>/<rel>` handler."""
        plug = self._plugins.get(name)
        if not plug:
            return None
        base = Path(plug["folder"])
        try:
            target = (base / rel).resolve()
            target.relative_to(base)
        except (ValueError, OSError):
            return None
        if not target.is_file():
            return None
        return target
