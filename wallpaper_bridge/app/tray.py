"""Tray icon with its About and Status windows."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from io import BytesIO
from pathlib import Path
from PIL import Image
from PIL import ImageDraw

from .config import config_path, load_config, save_config, screens_dir
from .env import BRIDGE_DIR, WS_HOST, WS_PORT
from .i18n import tr
from .library import library_dir
from .runtime import BridgeRuntime
from .schema import N_SCREENS, WIDGET_DEFAULTS
from .updater import UPDATE_RELEASES_HTML, UpdateChecker
from .version import (
    APP_AUTHOR,
    APP_AUTHOR_URL,
    APP_CREDITS_URL,
    APP_DONATE_URL,
    APP_GITHUB_USER,
    APP_NAME,
    APP_REPO,
    APP_VERSION,
)


# The tray icon and its tkinter dialogs are the only consumers of these
# four names, and every one of them lives in TrayApp /
# AboutDialog / SystemStatusDialog — nothing in the broadcaster, the
# runtime or the data plane touches them.
#
# On Windows they are always present and this is a plain import. On
# Linux they are a real system dependency (tkinter ships as python3-tk;
# pystray needs a GTK or X11 backend) and the port is meant to run
# headless anyway, so a missing GUI stack degrades to "no tray" instead
# of refusing to start. _HAS_TRAY lets main() make that decision
# explicitly rather than crashing 11 000 lines earlier.
try:
    import tkinter as tk
    from tkinter import ttk
    import pystray
    from PIL import ImageTk
    _HAS_TRAY = True
    _TRAY_IMPORT_ERROR = None
except Exception as _tray_err:   # ImportError, or tkinter's TclError
    tk = ttk = pystray = ImageTk = None  # type: ignore[assignment]
    _HAS_TRAY = False
    _TRAY_IMPORT_ERROR = _tray_err


# ============================================================================
# About dialog
# ============================================================================

class AboutDialog:
    """Standalone Tk window with version info, author block + avatar, and
    quick links. The full open-source attributions live in docs/credits.md
    on GitHub now — the dialog links to them instead of embedding the wall
    of text. Spawned per tray click, on its own daemon thread."""

    # Class-level cache so a second About-open during the same process
    # doesn't re-hit GitHub for the avatar.
    _avatar_pil_cached: "Image.Image | None" = None

    def _get_avatar(self) -> "Image.Image | None":
        if AboutDialog._avatar_pil_cached is not None:
            return AboutDialog._avatar_pil_cached
        try:
            req = urllib.request.Request(
                f"https://github.com/{APP_GITHUB_USER}.png?size=128",
                headers={"User-Agent": f"SignalRGBWallpaper-About/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=5) as r:
                data = r.read()
            img = Image.open(BytesIO(data)).convert("RGBA")
            img.thumbnail((96, 96), Image.LANCZOS)
            AboutDialog._avatar_pil_cached = img
            return img
        except Exception as e:
            print(f"[about] avatar fetch failed: {e}")
            return None

    def show(self):
        root = tk.Tk()
        root.title(tr("about.title", app=APP_NAME))
        root.geometry("520x420")
        root.minsize(480, 380)

        # Title block
        ttk.Label(root, text=APP_NAME,
                  font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=18, pady=(18, 0))
        ttk.Label(root, text=tr("about.version", ver=APP_VERSION),
                  foreground="#666").pack(anchor="w", padx=18, pady=(0, 12))

        # Author card: avatar (left) + name + GitHub handle + copyright (right)
        author = ttk.Frame(root)
        author.pack(fill="x", padx=18, pady=(0, 6))

        avatar_img = self._get_avatar()
        if avatar_img is not None:
            try:
                photo = ImageTk.PhotoImage(avatar_img, master=root)
                avatar_lbl = ttk.Label(author, image=photo)
                avatar_lbl.image = photo   # keep a ref so Tk doesn't GC it
                avatar_lbl.pack(side="left", padx=(0, 14))
            except Exception as e:
                print(f"[about] tk image failed: {e}")

        text_col = ttk.Frame(author)
        text_col.pack(side="left", fill="x", expand=True)
        ttk.Label(text_col, text=APP_AUTHOR,
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        handle_text = tr("about.github_handle", user=APP_GITHUB_USER)
        handle_lbl = ttk.Label(text_col, text=handle_text,
                               foreground="#3a6ba8", cursor="hand2")
        handle_lbl.pack(anchor="w")
        handle_lbl.bind("<Button-1>", lambda _e: webbrowser.open(APP_AUTHOR_URL))
        ttk.Label(text_col,
                  text=tr("about.copyright", author=APP_AUTHOR),
                  foreground="#666").pack(anchor="w", pady=(8, 0))

        # One-line tagline
        ttk.Separator(root).pack(fill="x", padx=18, pady=(14, 12))
        ttk.Label(root, text=tr("about.tagline"),
                  wraplength=460, foreground="#444"
                  ).pack(anchor="w", padx=18, pady=(0, 14))

        # Quick links
        links = ttk.Frame(root)
        links.pack(fill="x", padx=18, pady=(0, 6))
        ttk.Button(links, text=tr("about.btn.github"),
                   command=lambda: webbrowser.open(APP_REPO)).pack(side="left")
        ttk.Button(links, text=tr("about.btn.license"),
                   command=lambda: webbrowser.open(APP_REPO + "/blob/main/LICENSE")
                   ).pack(side="left", padx=(6, 0))
        ttk.Button(links, text=tr("about.btn.credits"),
                   command=lambda: webbrowser.open(APP_CREDITS_URL)
                   ).pack(side="left", padx=(6, 0))

        donate = ttk.Frame(root)
        donate.pack(fill="x", padx=18, pady=(2, 6))
        ttk.Button(donate, text=tr("about.btn.donate"),
                   command=lambda: webbrowser.open(APP_DONATE_URL)).pack(side="left")

        # Footer / close
        btn_row = ttk.Frame(root)
        btn_row.pack(fill="x", padx=18, pady=(16, 14), side="bottom")
        ttk.Button(btn_row, text=tr("about.btn.close"),
                   command=root.destroy).pack(side="right")

        root.protocol("WM_DELETE_WINDOW", root.destroy)
        root.mainloop()


# ============================================================================
# System Status dialog
# ============================================================================

class SystemStatusDialog:
    """Tk dialog that shows green/red rows for each "is the install
    actually working?" signal and offers a one-click *Fix this…* button
    per red row. Spawned per tray click on a daemon thread."""

    def __init__(self, bridge: BridgeRuntime):
        self.bridge = bridge

    def show(self):
        status = self.bridge.get_health_status()
        root = tk.Tk()
        root.title(tr("status.title"))
        root.geometry("520x360")
        root.minsize(460, 320)

        ttk.Label(root, text=tr("status.title"),
                  font=("Segoe UI", 13, "bold")).pack(
                      anchor="w", padx=18, pady=(16, 0))
        ttk.Label(root, text=tr("status.subtitle"),
                  foreground="#666").pack(
                      anchor="w", padx=18, pady=(0, 12))

        rows = ttk.Frame(root)
        rows.pack(fill="both", expand=True, padx=18, pady=(0, 8))

        # Build each status row. `(ok, label, fix_label, fix_action)`.
        # `fix_action` is None when there's nothing useful to do — the
        # row still renders a red dot but no button.
        def open_plugin_dir():
            try:
                Path(status["plugin_dir"]).mkdir(parents=True, exist_ok=True)
                os.startfile(status["plugin_dir"])
            except Exception as e:
                print(f"[status] open plugin dir failed: {e}")

        def open_signalrgb_dl():
            webbrowser.open("https://signalrgb.com/")

        def open_lhm_dl():
            webbrowser.open("https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases")

        def open_help_pages():
            try: webbrowser.open(f"http://{WS_HOST}:{WS_PORT}/help")
            except Exception: pass

        # Glimmer needs no plugin file; "blocked" means it has stepped back
        # because SignalRGB (or a similar app) is in charge.
        glimmer = status["glimmer_running"] and status["glimmer_status"] != "blocked"
        entries = [
            (status["plugin_present"] or glimmer,
             tr("status.plugin"),
             tr("status.btn.open_plugins"),
             open_plugin_dir),
            (status["signalrgb_running"] or glimmer,
             tr("status.glimmer" if glimmer and not status["signalrgb_running"]
                else "status.signalrgb"),
             tr("status.btn.get_signalrgb"),
             open_signalrgb_dl),
            (True,
             tr("status.bridge", host=WS_HOST, port=WS_PORT),
             None, None),  # if this dialog renders, the bridge is up
            (status["pages_connected"] > 0,
             tr("status.pages", n=status["pages_connected"]),
             tr("status.btn.help"),
             open_help_pages),
        ]
        # LHM row only appears if a Hardware-sensor widget is in use —
        # otherwise its status is irrelevant.
        if status["lhm_widget_present"]:
            entries.append((
                status["lhm_online"],
                tr("status.lhm", n=status["lhm_count"]),
                tr("status.btn.get_lhm"),
                open_lhm_dl,
            ))

        for ok, label, fix_label, fix_action in entries:
            row = ttk.Frame(rows)
            row.pack(fill="x", pady=4)
            dot = tk.Label(row, text="●", font=("Segoe UI", 16),
                           fg=("#3aa86d" if ok else "#cc4a4a"))
            dot.pack(side="left", padx=(0, 10))
            ttk.Label(row, text=label,
                      wraplength=320, justify="left").pack(
                          side="left", fill="x", expand=True)
            if not ok and fix_action is not None and fix_label:
                ttk.Button(row, text=fix_label,
                           command=fix_action).pack(side="right")

        # Footer
        btn_row = ttk.Frame(root)
        btn_row.pack(fill="x", padx=18, pady=(8, 14), side="bottom")
        ttk.Button(btn_row, text=tr("status.btn.refresh"),
                   command=lambda: (root.destroy(),
                                    SystemStatusDialog(self.bridge).show())
                  ).pack(side="left")
        ttk.Button(btn_row, text=tr("about.btn.close"),
                   command=root.destroy).pack(side="right")

        root.protocol("WM_DELETE_WINDOW", root.destroy)
        root.mainloop()


# ============================================================================
# Tray icon
# ============================================================================

def build_tray_image() -> Image.Image:
    """Generate a 64x64 tray icon: monitor with five RGB pads underneath."""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Monitor body
    d.rounded_rectangle((6, 8, 58, 42), radius=3, outline=(74, 81, 96, 255), width=2, fill=(27, 31, 42, 255))
    d.rectangle((10, 12, 54, 38), fill=(5, 6, 8, 255))
    # Stand
    d.rectangle((26, 46, 38, 49), fill=(74, 81, 96, 255))
    d.rectangle((20, 50, 44, 52), fill=(74, 81, 96, 255))
    # Five RGB pads under the screen edge
    pad_colors = [(255, 45, 106), (255, 143, 45), (255, 233, 45), (66, 255, 133), (45, 180, 255)]
    centers = [17, 25, 33, 41, 49]
    for cx, color in zip(centers, pad_colors):
        d.ellipse((cx - 3, 25, cx + 3, 31), fill=color + (255,))
    return img


class TrayApp:
    def __init__(self, bridge: BridgeRuntime, config: dict, config_lock: threading.Lock):
        self.bridge = bridge
        self.config = config
        self.config_lock = config_lock
        self.icon: pystray.Icon | None = None
        # Background update checker — polls GitHub releases daily + on demand.
        # Callbacks refresh the tray menu so the "Update available" entry
        # and "last checked" timestamps stay live without a restart.
        self.update_checker = UpdateChecker(
            config, config_lock,
            on_update_available=self._on_update_available,
            on_check_done=self._on_update_check_done,
        )

    def run(self):
        # Top-level menu is dynamic so the "Update available…" entry can
        # appear / disappear based on the checker's state without
        # rebuilding the Icon.
        menu = pystray.Menu(self._build_top_menu)
        self.icon = pystray.Icon(
            name="SignalRGBWallpaper",
            icon=build_tray_image(),
            title="SignalRGB Wallpaper Bridge",
            menu=menu,
        )
        self.update_checker.start()
        self.icon.run()

    def _build_top_menu(self):
        items = []
        avail = self.update_checker.available()
        if avail:
            tag, _ = avail
            has_installer = self.update_checker.available_asset() is not None
            items.append(pystray.MenuItem(
                tr("updates.available_top", tag=tag),
                self._open_update_page))
            # Only offer the one-click install when the release ships
            # an installer asset (older betas didn't always).
            if has_installer:
                items.append(pystray.MenuItem(
                    tr("updates.install_now", tag=tag),
                    self._download_and_install_update))
            items.append(pystray.Menu.SEPARATOR)
        # Cheap snapshot of the lock state across active screens so the
        # Lock/Unlock entry can switch label without opening a submenu.
        any_unlocked = self._any_screen_unlocked()
        items.extend([
            pystray.MenuItem(tr("tray.configurator"), self._open_configurator, default=True),
            pystray.MenuItem(tr("tray.builder"),      self._open_builder),
            pystray.MenuItem(tr("tray.help"),         self._open_help),
            pystray.MenuItem(tr("tray.status"),       self._open_status),
            pystray.MenuItem(
                tr("tray.lock_all") if any_unlocked else tr("tray.unlock_all"),
                self._toggle_widgets_lock_all),
            # v1.2.3: manual Pause / Resume. Independent of the
            # fullscreen-watcher auto-pause; freezes glow + animations
            # on every screen on demand (e.g. to save GPU while AFK
            # without launching a fullscreen app). Checkmark reflects
            # the current manual state.
            pystray.MenuItem(
                tr("tray.pause"),
                self._toggle_manual_pause,
                checked=lambda _i: self.bridge.is_manual_paused()),
            pystray.Menu.SEPARATOR,
            # v1.2.1: most of the old "Advanced" submenu moved into the
            # Configurator's new System section. What stays here are the
            # screen-scoped quick-mutation menus (Add widget / Quick
            # effects per screen) — those are deliberately per-screen and
            # don't fit the Configurator's "you're editing one screen at a
            # time" model. Toggles + maintenance buttons live in the
            # Configurator now to keep one source of truth.
            pystray.MenuItem(tr("tray.advanced"), pystray.Menu(
                pystray.MenuItem(tr("tray.quick_add_widget"), pystray.Menu(self._widget_menu_items)),
                pystray.MenuItem(tr("tray.quick_effects"),    pystray.Menu(self._effects_menu_items)),
                # v2.2.0-beta: shortcut into %LOCALAPPDATA%\…\library\
                # — the path the manual pack-extract instructions tell
                # users to drop ZIP contents into.
                pystray.MenuItem(tr("tray.open_library_folder"), self._open_library_folder),
                pystray.MenuItem(tr("tray.export_diagnostics"), self._export_diagnostics),
            )),
            pystray.MenuItem(tr("tray.updates"), pystray.Menu(self._update_menu_items)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tr("tray.about"), self._open_about),
            pystray.MenuItem(tr("tray.quit"),  self._quit),
        ])
        return items

    def _open_configurator(self, icon, item):
        url = f"http://{WS_HOST}:{WS_PORT}/configurator"
        try: webbrowser.open(url, new=2)
        except Exception as e: print(f"[tray] open configurator failed: {e}")

    # ── Top-level Lock / Unlock toggle ─────────────────────────────────
    # Picks the dominant state across all active screens — if any screen
    # is currently unlocked, the toggle locks them all; otherwise unlocks
    # them all. Keeps the per-screen Configurator + tray-Advanced flow
    # intact for users who need fine-grained control.

    def _any_screen_unlocked(self) -> bool:
        with self.config_lock:
            n = max(1, min(N_SCREENS, int(self.config.get("screenCount", 1))))
            for i in range(n):
                s = self.config["screens"].get(str(i), {})
                if s.get("widgetsLocked") is False:
                    return True
        return False

    def _toggle_manual_pause(self, icon, item):
        new_state = not self.bridge.is_manual_paused()
        self.bridge.set_manual_pause(new_state)
        try: icon.update_menu()
        except Exception: pass
        print(f"[tray] manual pause -> {new_state}")

    def _toggle_widgets_lock_all(self, icon, item):
        target_locked = self._any_screen_unlocked()    # if any unlocked → lock everything
        with self.config_lock:
            n = max(1, min(N_SCREENS, int(self.config.get("screenCount", 1))))
        for i in range(n):
            self.bridge.set_widgets_locked(i, target_locked)
        print(f"[tray] all screens widgetsLocked → {target_locked}")

    # -- menu callbacks (fire on pystray's worker thread) -------------------

    def _open_about(self, icon, item):
        threading.Thread(target=self._show_about_dialog, daemon=True,
                         name="about-dialog").start()

    def _show_about_dialog(self):
        try:
            AboutDialog().show()
        except Exception as e:
            print(f"[tray] about dialog crashed: {e}")

    def _open_status(self, icon, item):
        threading.Thread(target=self._show_status_dialog, daemon=True,
                         name="status-dialog").start()

    def _show_status_dialog(self):
        try:
            SystemStatusDialog(self.bridge).show()
        except Exception as e:
            print(f"[tray] status dialog crashed: {e}")

    def _open_builder(self, icon, item):
        # Open the bundled HTML wallpaper builder in the user's default
        # browser. The bridge serves it at /builder on the same port the
        # WS / image proxy listen on, so the URL is always reachable when
        # the bridge is running.
        url = f"http://{WS_HOST}:{WS_PORT}/builder"
        try:
            webbrowser.open(url, new=2)
        except Exception as e:
            print(f"[tray] failed to open browser: {e}")

    def _resolve_desktop_path(self) -> Path:
        """Find the user's real Desktop folder. On OneDrive-synced
        accounts the in-explorer "Desktop" is actually at
        `%USERPROFILE%\\OneDrive\\Desktop`, not `%USERPROFILE%\\Desktop`,
        so a naive `Path.home() / "Desktop"` writes into the wrong
        place (or a shadow folder the user never opens). Check the
        Windows known-folder registry value first; fall back to the
        OneDrive candidate, then to the legacy home/Desktop, then to
        home itself."""
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as k:
                val, _ = winreg.QueryValueEx(k, "Desktop")
                p = Path(os.path.expandvars(val))
                if p.exists():
                    return p
        except Exception:
            pass
        for candidate in (
            Path.home() / "OneDrive" / "Desktop",
            Path.home() / "Desktop",
            Path.home(),
        ):
            if candidate.exists():
                return candidate
        return Path.home()

    def _export_diagnostics(self, icon, item):
        """v1.2.14: bundle the bridge config + last-known errors +
        screen / library / install paths into a single ZIP on the
        user's Desktop so bug reports stop needing five round-trips
        of 'paste your config' / 'paste the log' / etc. Secrets-redacted:
        the only field we knowingly carry that could leak anything is
        bgImage absolute paths — those stay because they're useful for
        diagnosing path issues.

        v1.2.15: harden the Desktop resolution for OneDrive-synced
        setups + open Explorer with the ZIP pre-selected so the user
        immediately sees where it landed (the tray balloon alone was
        easy to miss)."""
        import zipfile, subprocess, traceback
        try:
            desktop = self._resolve_desktop_path()
            stamp = time.strftime("%Y%m%d-%H%M%S")
            out = desktop / f"signalrgb-wallpaper-diagnostics-{stamp}.zip"
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
                # config.json (redacted copy)
                try:
                    with self.config_lock:
                        cfg = json.loads(json.dumps(self.config))
                    zf.writestr("config.json", json.dumps(cfg, indent=2, ensure_ascii=False))
                except Exception as e:
                    zf.writestr("config.json.error", f"snapshot failed: {e}")
                # Version + platform + paths summary
                summary = {
                    "app_version":    APP_VERSION,
                    "python_version": sys.version,
                    "platform":       sys.platform,
                    "config_path":    str(config_path()),
                    "screens_dir":    str(screens_dir()),
                    "library_dir":    str(library_dir()),
                    "frozen":         bool(getattr(sys, "frozen", False)),
                    "executable":     str(getattr(sys, "executable", "")),
                    "exported_at":    stamp,
                }
                zf.writestr("summary.json", json.dumps(summary, indent=2))
                # library.json — useful for catalogue + cycle debugging
                try:
                    cat = library_dir() / "library.json"
                    if cat.exists():
                        zf.writestr("library.json", cat.read_text(encoding="utf-8"))
                except Exception as e:
                    zf.writestr("library.json.error", str(e))
                # Re-import log (last run)
                try:
                    reimport_log = Path(os.environ.get("TEMP",
                        str(Path.home() / "AppData" / "Local" / "Temp"))) / "signalrgb-reimport.log"
                    if reimport_log.exists():
                        zf.writestr("reimport.log", reimport_log.read_text(encoding="utf-8", errors="replace"))
                except Exception as e:
                    zf.writestr("reimport.log.error", str(e))
                # v1.2.13: persistent bridge log + its rotated siblings.
                try:
                    log_dir = Path(os.environ.get("LOCALAPPDATA",
                        str(Path.home() / "AppData" / "Local"))) \
                        / "SignalRGBWallpaper" / "logs"
                    for entry in sorted(log_dir.glob("bridge.log*")):
                        try:
                            zf.writestr(f"logs/{entry.name}",
                                        entry.read_text(encoding="utf-8",
                                                        errors="replace"))
                        except Exception as e:
                            zf.writestr(f"logs/{entry.name}.error", str(e))
                except Exception as e:
                    zf.writestr("logs.error", str(e))
            print(f"[diagnostics] exported {out}")
            # Pop Explorer with the file pre-selected so the user can't
            # miss where the bundle landed.
            try:
                CREATE_NO_WINDOW = 0x08000000
                subprocess.Popen(["explorer.exe", "/select,", str(out)],
                                 creationflags=CREATE_NO_WINDOW)
            except Exception as e:
                print(f"[diagnostics] explorer popup failed: {e}")
            self._tray_notify(tr("diagnostics.done", path=str(out)),
                              tr("tray.export_diagnostics"))
        except Exception as e:
            tb = traceback.format_exc()
            print(f"[diagnostics] export failed: {e}\n{tb}")
            self._tray_notify(tr("diagnostics.failed", msg=str(e)),
                              tr("tray.export_diagnostics"))

    def _open_help(self, icon, item):
        # Help page — scenario walkthroughs (1/2/3/4 monitors × Lively /
        # Wallpaper Engine) plus a Tips section. Same browser-served
        # pattern as Configurator / Builder.
        url = f"http://{WS_HOST}:{WS_PORT}/help"
        try:
            webbrowser.open(url, new=2)
        except Exception as e:
            print(f"[tray] failed to open browser: {e}")

    # ── Updates submenu ────────────────────────────────────────────────
    # Manual trigger + the two toggles + a status line ("up-to-date /
    # last error / pending"). Rebuilt on every open so the status reflects
    # the latest poll without any push from the checker side.

    def _update_menu_items(self):
        with self.config_lock:
            enabled = bool(self.config.get("updateCheckEnabled", True))
            beta    = bool(self.config.get("allowBetas", False))
        avail   = self.update_checker.available()
        last_t  = self.update_checker.last_checked()
        err     = self.update_checker.last_error()
        items = [
            pystray.MenuItem(tr("updates.check_now"),  self._check_updates_now),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tr("updates.enable"),     self._toggle_update_enabled,
                             checked=lambda _it, _e=enabled: _e),
            pystray.MenuItem(tr("updates.allow_beta"), self._toggle_allow_betas,
                             checked=lambda _it, _b=beta: _b),
            pystray.Menu.SEPARATOR,
        ]
        if avail:
            tag, _ = avail
            items.append(pystray.MenuItem(
                tr("updates.latest", tag=tag),
                self._open_update_page))
        elif err:
            short = (err[:48] + "…") if len(err) > 48 else err
            items.append(pystray.MenuItem(tr("updates.last_failed", err=short),
                                          None, enabled=False))
        elif last_t > 0:
            ago = max(0, int(time.time() - last_t))
            if   ago < 60:   ago_s = tr("ago.s", n=ago)
            elif ago < 3600: ago_s = tr("ago.m", n=ago // 60)
            else:            ago_s = tr("ago.h", n=ago // 3600)
            items.append(pystray.MenuItem(tr("updates.up_to_date", ago=ago_s),
                                          None, enabled=False))
        else:
            items.append(pystray.MenuItem(tr("updates.not_checked"),
                                          None, enabled=False))
        items.append(pystray.MenuItem(tr("updates.installed", ver=APP_VERSION),
                                      None, enabled=False))
        return items

    def _check_updates_now(self, icon, item):
        self.update_checker.check_now()

    def _open_update_page(self, icon, item):
        avail = self.update_checker.available()
        url = avail[1] if avail else UPDATE_RELEASES_HTML
        try: webbrowser.open(url, new=2)
        except Exception as e: print(f"[tray] open release page failed: {e}")

    def _open_library_folder(self, icon, item):
        """v1.2.13: pop an Explorer window at the library folder so
        the user can drop several backgrounds in / clean up old ones
        without going through the Configurator's `Choose image…`
        picker one at a time. Triggered from the new Configurator
        button via a `system-action`.

        v1.2.13.1: switched the spawn from
        `subprocess.Popen(["explorer.exe", path], CREATE_NO_WINDOW)`
        to `os.startfile(path)` — the Popen path silently no-op'd for
        at least one user, likely because explorer.exe with
        CREATE_NO_WINDOW + no parent console on some Windows
        configurations exits immediately. `os.startfile` is the
        canonical "open this in the default shell handler" call and
        always lands Explorer for a directory path."""
        try:
            lib = library_dir()
            lib.mkdir(parents=True, exist_ok=True)
            try:
                os.startfile(str(lib))   # type: ignore[attr-defined]
            except AttributeError:
                # Non-Windows fallback — covers dev runs on Linux/macOS.
                subprocess.Popen(["xdg-open", str(lib)])
        except Exception as e:
            print(f"[tray] open library folder failed: {e}")

    def _download_and_install_update(self, icon, item):
        """Tray entry: download the pending update's installer to %TEMP%
        and launch it silently. The bridge exits once the installer is
        running so it can replace SignalRGBBridge.exe in place; the
        installer's [Run] section re-launches the new bridge."""
        avail = self.update_checker.available()
        if not avail:
            return
        tag = avail[0]
        # Use a tiny Tk window for progress so the user knows the
        # download is happening (the installer asset is ~20 MB so a
        # cold-cache download can take a few seconds). Falls back to a
        # console-only path if Tk isn't available for some reason.
        def show_progress_window():
            root = tk.Tk()
            root.title(tr("updates.installing_title", tag=tag))
            root.geometry("440x140")
            root.resizable(False, False)
            label_var = tk.StringVar(value=tr("updates.installing_start"))
            ttk.Label(root, textvariable=label_var,
                      wraplength=400, justify="left").pack(
                          anchor="w", padx=18, pady=(18, 6))
            pb = ttk.Progressbar(root, mode="determinate", length=400, maximum=100)
            pb.pack(padx=18, pady=6)
            ttk.Label(root, text=tr("updates.installing_hint"),
                      foreground="#888",
                      wraplength=400).pack(anchor="w", padx=18, pady=(0, 10))
            def on_progress(done, total):
                pct = (done * 100 / total) if total > 0 else 0
                root.after(0, lambda: (
                    pb.configure(value=pct),
                    label_var.set(tr("updates.installing_progress",
                                     pct=int(pct),
                                     done_mb=done // (1024*1024),
                                     total_mb=(total // (1024*1024)) if total else 0))
                ))
            def on_done(path, err):
                root.after(0, lambda: (
                    label_var.set(tr("updates.installing_done") if path
                                  else tr("updates.installing_failed", msg=err or "")),
                ))
                # Don't auto-close — the os._exit kills this window too
                # when the bridge dies.
            self.update_checker.download_and_install(on_progress, on_done)
            root.mainloop()
        threading.Thread(target=show_progress_window, daemon=True,
                         name="update-progress").start()

    def _toggle_update_enabled(self, icon, item):
        with self.config_lock:
            cur = bool(self.config.get("updateCheckEnabled", True))
            self.config["updateCheckEnabled"] = not cur
            snap = json.loads(json.dumps(self.config))
        try: save_config(snap)
        except Exception as e: print(f"[tray] save_config failed: {e}")
        if not cur:    # we just enabled it → check now
            self.update_checker.check_now()

    def _toggle_allow_betas(self, icon, item):
        with self.config_lock:
            cur = bool(self.config.get("allowBetas", False))
            self.config["allowBetas"] = not cur
            snap = json.loads(json.dumps(self.config))
        try: save_config(snap)
        except Exception as e: print(f"[tray] save_config failed: {e}")
        # Re-check immediately so the user sees the effect of flipping
        # the prerelease filter without waiting a day.
        self.update_checker.check_now()

    def _on_update_available(self, tag: str, url: str):
        # Balloon notification — fires once per detected version bump.
        try:
            if self.icon:
                self.icon.notify(
                    tr("updates.balloon_msg", tag=tag),
                    tr("updates.balloon_title"),
                )
        except Exception as e:
            print(f"[tray] notify failed: {e}")
        # Force a menu rebuild so the "Update available" entry appears.
        try:
            if self.icon: self.icon.update_menu()
        except Exception: pass

    def _on_update_check_done(self, found: bool, error: str | None):
        # Refresh menu so the "last checked …s ago" status updates.
        try:
            if self.icon: self.icon.update_menu()
        except Exception: pass

    # ── Effects submenu ────────────────────────────────────────────────
    # Per-screen ambient preset / pixelfx mode / tint toggle. Live-pushed
    # to the wallpaper via the existing settings-broadcast pipeline.

    # i18n keys instead of raw labels — the actual text comes from tr() at
    # menu-build time, so a language change after first render reflects on
    # the next open.
    AMBIENT_PRESETS_TRAY = [
        ("off",    "ambient.off"),
        ("snow",   "ambient.snow"),
        ("rain",   "ambient.rain"),
        ("sparks", "ambient.sparks"),
        ("aurora", "ambient.aurora"),
    ]
    PIXELFX_MODES_TRAY = [
        ("off",    "pixelfx.off"),
        ("trail",  "pixelfx.trail"),
        ("glow",   "pixelfx.glow"),
        ("ripple", "pixelfx.ripple"),
        ("water",  "pixelfx.water"),
    ]

    def _effects_menu_items(self):
        with self.config_lock:
            n = max(1, min(N_SCREENS, int(self.config.get("screenCount", 1))))
        return [
            pystray.MenuItem(tr("tray.screen_n", n=i + 1),
                             pystray.Menu(self._effects_screen_items_factory(i)))
            for i in range(n)
        ]

    def _effects_screen_items_factory(self, screen: int):
        def items():
            with self.config_lock:
                s = self.config["screens"].get(str(screen), {})
                current_ambient = s.get("ambientEffect", "off")
                tint            = bool(s.get("ambientTint", False))
                current_pixelfx = s.get("pixelfx", "off")
            menu = []
            # Ambient preset radio list
            menu.append(pystray.MenuItem(tr("effects.ambient_label"),
                                         None, enabled=False))
            for value, key in self.AMBIENT_PRESETS_TRAY:
                menu.append(pystray.MenuItem(
                    "  " + tr(key),
                    self._set_ambient_factory(screen, value),
                    checked=lambda _it, _v=value, _c=current_ambient: _v == _c,
                    radio=True,
                ))
            menu.append(pystray.Menu.SEPARATOR)
            menu.append(pystray.MenuItem(
                tr("effects.tint_with_glow"),
                self._toggle_ambient_tint_factory(screen),
                checked=lambda _it, _t=tint: _t,
            ))
            menu.append(pystray.Menu.SEPARATOR)
            menu.append(pystray.MenuItem(tr("effects.pixelfx_label"),
                                         None, enabled=False))
            for value, key in self.PIXELFX_MODES_TRAY:
                menu.append(pystray.MenuItem(
                    "  " + tr(key),
                    self._set_pixelfx_factory(screen, value),
                    checked=lambda _it, _v=value, _c=current_pixelfx: _v == _c,
                    radio=True,
                ))
            return menu
        return items

    def _set_ambient_factory(self, screen: int, value: str):
        def handler(icon, item):
            with self.config_lock:
                s = self.config["screens"].setdefault(str(screen), {})
                s["ambientEffect"] = value
                snap = json.loads(json.dumps(s))
                full_snap = json.loads(json.dumps(self.config))
            try: save_config(full_snap)
            except Exception as e: print(f"[tray] save_config failed: {e}")
            self.bridge.push_settings(screen, snap)
            print(f"[tray] screen={screen} ambientEffect → {value}")
        return handler

    def _set_pixelfx_factory(self, screen: int, value: str):
        def handler(icon, item):
            with self.config_lock:
                s = self.config["screens"].setdefault(str(screen), {})
                s["pixelfx"] = value
                snap = json.loads(json.dumps(s))
                full_snap = json.loads(json.dumps(self.config))
            try: save_config(full_snap)
            except Exception as e: print(f"[tray] save_config failed: {e}")
            self.bridge.push_settings(screen, snap)
            print(f"[tray] screen={screen} pixelfx → {value}")
        return handler

    def _toggle_ambient_tint_factory(self, screen: int):
        def handler(icon, item):
            with self.config_lock:
                s = self.config["screens"].setdefault(str(screen), {})
                s["ambientTint"] = not bool(s.get("ambientTint", False))
                snap = json.loads(json.dumps(s))
                full_snap = json.loads(json.dumps(self.config))
            try: save_config(full_snap)
            except Exception as e: print(f"[tray] save_config failed: {e}")
            self.bridge.push_settings(screen, snap)
            print(f"[tray] screen={screen} ambientTint → {s['ambientTint']}")
        return handler

    # ── Widgets submenu ────────────────────────────────────────────────
    # Two layers of dynamic menus: outer = one entry per active screen
    # (driven by current screenCount), inner = Edit-toggle + per-type
    # Add items. Both rebuild on every menu open so screenCount changes
    # land without restarting the tray.

    def _widget_menu_items(self):
        with self.config_lock:
            n = max(1, min(N_SCREENS, int(self.config.get("screenCount", 1))))
        items = []
        for i in range(n):
            items.append(pystray.MenuItem(
                tr("tray.screen_n", n=i + 1),
                pystray.Menu(self._widget_screen_items_factory(i)),
            ))
        return items

    def _widget_screen_items_factory(self, screen: int):
        def items():
            with self.config_lock:
                s = self.config["screens"].get(str(screen), {})
                locked = bool(s.get("widgetsLocked", True))
                count  = len(s.get("widgets", []))
            state = tr("widgets.state.locked") if locked else tr("widgets.state.edit")
            menu = [
                pystray.MenuItem(
                    tr("widgets.edit_toggle", state=state),
                    self._toggle_widgets_lock_factory(screen),
                    checked=lambda _it, _locked=locked: not _locked,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(tr("widgets.placed_count", n=count),
                                 None, enabled=False),
                pystray.Menu.SEPARATOR,
            ]
            # Generate one "Add <Label>" entry per registered widget type.
            # Widget labels stay in English for now — they're proper nouns
            # ("Clock", "Calendar", …) and changing them per locale would
            # diverge from the labels shown in the in-browser picker.
            for wtype, cfg in WIDGET_DEFAULTS.items():
                label = cfg.get("label", wtype.title())
                menu.append(pystray.MenuItem(tr("widgets.add_x", label=label),
                                             self._add_widget_factory(screen, wtype)))
            return menu
        return items

    def _toggle_widgets_lock_factory(self, screen: int):
        def handler(icon, item):
            with self.config_lock:
                s = self.config["screens"].get(str(screen), {})
                new_locked = not bool(s.get("widgetsLocked", True))
            self.bridge.set_widgets_locked(screen, new_locked)
            print(f"[tray] screen={screen} widgetsLocked → {new_locked}")
        return handler

    def _add_widget_factory(self, screen: int, widget_type: str):
        def handler(icon, item):
            self.bridge.add_widget(screen, widget_type)
            print(f"[tray] screen={screen} added widget: {widget_type}")
        return handler

    def _reload_config(self, icon, item):
        try:
            reloaded = load_config()
            with self.config_lock:
                self.config.clear()
                self.config.update(reloaded)
            # Push to every screen so live wallpapers refresh
            for n in range(N_SCREENS):
                self.bridge.push_settings(n, reloaded["screens"][str(n)])
            print("[tray] config reloaded from disk")
        except Exception as e:
            print(f"[tray] reload failed: {e}")

    def _reload_wallpapers(self, icon, item):
        """Push a `reload` WS frame to every connected wallpaper page.
        Skips configurator clients (won't yank an open settings tab).
        Hot-reload path so a v0.X.Y → v0.X.Y+1 update with new
        wallpaper-page code lands without manually re-importing the
        Lively / WE bundle. Caveat: only works once the *previous*
        version is at least v0.9.13-beta (older versions don't have
        the reload listener yet) — Lively's cached extract still has
        to be refreshed manually that one time."""
        try:
            self.bridge.broadcaster.push_reload_all_threadsafe()
        except Exception as e:
            print(f"[tray] reload-wallpapers failed: {e}")

    def _reimport_bundles(self, icon, item):
        """Invoke the installer-side PowerShell helper that re-imports
        the SignalRGB Glow ZIPs into Lively (via its CLI) and bumps
        the WE project's `version` field so WE invalidates its cache
        on next apply.

        This is the user-facing fix for the long-standing pain point
        that the tray auto-update *only* updates the bridge — Lively
        and WE both cache the wallpaper-page bundle and don't pick
        up new JS / HTML until the user manually re-imports. The
        helper script automates that re-import end-to-end.

        Log lands at %TEMP%\\signalrgb-reimport.log for post-mortem."""
        import subprocess
        # The PowerShell script lives next to bridge.py in dev / next
        # to the exe in PyInstaller builds. Search both candidates.
        script_candidates = [
            BRIDGE_DIR.parent / "installer" / "reimport-wallpaper-bundles.ps1",
            Path(getattr(sys, "_MEIPASS", "")) / "installer" / "reimport-wallpaper-bundles.ps1",
            Path(getattr(sys, "executable", "")).parent / "reimport-wallpaper-bundles.ps1",
        ]
        script = next((p for p in script_candidates if p and p.exists()), None)
        if not script:
            print("[tray] reimport-bundles: helper script not found in any expected location")
            self._toast_unavailable("re-import helper script missing")
            return
        log_path = Path(os.environ.get("TEMP", str(Path.home() / "AppData" / "Local" / "Temp"))) / "signalrgb-reimport.log"
        app_dir = Path(getattr(sys, "executable", "")).parent if getattr(sys, "frozen", False) else BRIDGE_DIR.parent
        try:
            # `pwsh` (PowerShell 7) preferred, fall back to `powershell`
            # (Windows-shipped PS 5.1) so the helper works regardless of
            # whether the user installed the newer pwsh.
            #
            # CREATE_NO_WINDOW = 0x08000000 — suppresses the PowerShell
            # console flash users were seeing post-update. The script's
            # stdout is captured into the log file anyway; no reason to
            # show a console for the seconds it runs.
            CREATE_NO_WINDOW = 0x08000000
            ps_exe = "pwsh"
            try:
                subprocess.run([ps_exe, "-Version"], check=True,
                               capture_output=True, timeout=5,
                               creationflags=CREATE_NO_WINDOW)
            except Exception:
                ps_exe = "powershell"
            args = [
                ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-WindowStyle", "Hidden",
                "-File", str(script),
                "-AppDir", str(app_dir),
            ]
            print(f"[tray] reimport-bundles: invoking {' '.join(args)}")
            result = subprocess.run(
                args, capture_output=True, text=True, timeout=60,
                creationflags=CREATE_NO_WINDOW)
            try:
                with open(log_path, "w", encoding="utf-8") as fh:
                    fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] reimport invoked\n")
                    fh.write(f"  script: {script}\n")
                    fh.write(f"  app_dir: {app_dir}\n")
                    fh.write(f"  exit: {result.returncode}\n")
                    fh.write("─ stdout ─\n")
                    fh.write(result.stdout or "(empty)\n")
                    fh.write("─ stderr ─\n")
                    fh.write(result.stderr or "(empty)\n")
            except Exception:
                pass
            # Toast user via the tray icon's notify API — the WS
            # broadcast is only useful when wallpaper pages are
            # connected, and they likely aren't right after an
            # update.
            if result.returncode == 0:
                self._tray_notify(tr("tray.reimport_bundles.toast.ok"), tr("tray.reimport_bundles"))
            elif result.returncode == 4:
                # v2.4.3: nothing failed — the user's only WE copy is a
                # Steam Workshop subscription, which we can't update.
                self._tray_notify(tr("tray.reimport_bundles.toast.workshop"),
                                  tr("tray.reimport_bundles"))
            elif result.returncode in (2, 3):
                self._tray_notify(tr("tray.reimport_bundles.toast.partial"), tr("tray.reimport_bundles"))
            else:
                self._tray_notify(tr("tray.reimport_bundles.toast.fail"), tr("tray.reimport_bundles"))
        except Exception as e:
            print(f"[tray] reimport-bundles failed: {e}")
            self._tray_notify(tr("tray.reimport_bundles.toast.fail"), tr("tray.reimport_bundles"))

    def _tray_notify(self, message: str, title: str = "") -> None:
        """Best-effort tray balloon — falls back to console print
        if the icon isn't ready yet (some Windows / pystray
        combinations swallow the call silently before the first
        WM_TASKBARCREATED message)."""
        try:
            if getattr(self, "icon", None):
                self.icon.notify(message, title or "SignalRGB Wallpaper")
                return
        except Exception:
            pass
        print(f"[tray] notify (fallback): {title}: {message}")

    def _toast_unavailable(self, reason: str) -> None:
        self._tray_notify(
            tr("tray.reimport_bundles.toast.fail") + f"\n({reason})",
            tr("tray.reimport_bundles"))

    def _quit(self, icon, item):
        # Hard-kill the process immediately.
        # Why not icon.stop() + graceful return: in --noconsole PyInstaller
        # builds stdout is closed (print would raise OSError, swallowed by
        # pystray) and icon.stop() called from a callback thread sometimes
        # blocks on the message-pump drain — we'd hang with the tray icon
        # gone but the process still alive (exactly the bug the user hit).
        # We have nothing worth flushing here: config is persisted on every
        # Save, no in-flight writes. os._exit bypasses atexit and threads
        # cleanly.
        os._exit(0)
