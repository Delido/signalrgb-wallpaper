"""Windows state: fullscreen detection and autostart. No-ops elsewhere."""

from __future__ import annotations

import ctypes
import sys
import threading


if sys.platform == "win32":
    from ctypes import wintypes
else:
    # ctypes.wintypes raises ValueError at import time off Windows, so it
    # cannot sit at module scope unguarded — it would kill the process
    # before anything else runs. Everything that dereferences it is
    # already behind `if not _user32: return`, so a placeholder keeps the
    # module importable and the Win32 paths unreachable rather than
    # subtly wrong.
    wintypes = None  # type: ignore[assignment]


# ============================================================================
# Fullscreen detection (Win32)
# ============================================================================

_user32 = ctypes.windll.user32 if sys.platform == "win32" else None


if wintypes is not None:
    class _MONITORINFO(ctypes.Structure):
        # _fields_ is evaluated when the class body runs, i.e. at import
        # time — so this is the second and last thing in the module that
        # a non-Windows interpreter cannot get past. Its only caller,
        # _is_fullscreen_active(), returns early when _user32 is None,
        # which is exactly the platforms where the name is absent.
        _fields_ = [
            ("cbSize",    wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork",    wintypes.RECT),
            ("dwFlags",   wintypes.DWORD),
        ]
else:
    _MONITORINFO = None  # type: ignore[assignment,misc]


def _fullscreen_on_any_monitor() -> bool:
    """True if ANY visible window covers a whole monitor, not just the
    focused one.

    v2.4.4-beta.27. `_is_fullscreen_active()` only looks at the
    foreground window, which is the right question for "should the
    bridge pause?" — but the wrong one for "is a screen legitimately
    without a wallpaper page?".

    Lively pauses per monitor and closes the wallpaper page on the
    screen a fullscreen app occupies, whether or not that app has
    focus. Alt-tab to a browser on the other monitor and the page stays
    closed while the foreground window is now an ordinary window: the
    bridge reports paused=False, pages_per_screen shows a zero, and the
    setup banner calls a working install broken.

    Only used to suppress that banner. The pause behaviour itself still
    keys off the foreground window, because pausing the whole wallpaper
    because a video is fullscreen on a monitor nobody is looking at
    would be wrong.
    """
    if not _user32 or _MONITORINFO is None:
        return False
    try:
        shell = _user32.GetShellWindow()
        hits = []

        def _cb(hwnd, _lparam):
            try:
                if hwnd == shell or not _user32.IsWindowVisible(hwnd):
                    return True
                rect = wintypes.RECT()
                if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    return True
                hmon = _user32.MonitorFromWindow(hwnd, 2)
                if not hmon:
                    return True
                mi = _MONITORINFO()
                mi.cbSize = ctypes.sizeof(mi)
                if not _user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                    return True
                # A couple of pixels of slack. Exact equality looks
                # right and is not: a fullscreen browser video reports
                # 2560x1439 on a 2560x1440 monitor, and the NVIDIA
                # overlay 2559 wide. Both are fullscreen as far as
                # Lively is concerned, and both were missed. 4px is
                # comfortably below any real window decoration.
                SLACK = 4
                if (abs(rect.left   - mi.rcMonitor.left)   <= SLACK and
                        abs(rect.top    - mi.rcMonitor.top)    <= SLACK and
                        abs(rect.right  - mi.rcMonitor.right)  <= SLACK and
                        abs(rect.bottom - mi.rcMonitor.bottom) <= SLACK):
                    # Untitled windows are shell surfaces; skip them.
                    buf = ctypes.create_unicode_buffer(256)
                    _user32.GetWindowTextW(hwnd, buf, 256)
                    if not buf.value.strip():
                        return True
                    # ...but a title is not enough. "Windows Input
                    # Experience" (Windows.UI.Core.CoreWindow) is
                    # monitor-sized, titled, and reports as visible on
                    # an idle desktop — it would make this return True
                    # permanently and quietly disable the setup banner.
                    # DWM knows better: cloaked != 0 means the window is
                    # composited away and not actually on screen.
                    cloaked = ctypes.c_int(0)
                    try:
                        ctypes.windll.dwmapi.DwmGetWindowAttribute(
                            hwnd, 14,  # DWMWA_CLOAKED
                            ctypes.byref(cloaked), ctypes.sizeof(cloaked))
                    except Exception:
                        cloaked = ctypes.c_int(0)
                    if cloaked.value != 0:
                        return True
                    # Overlays announce themselves through the extended
                    # style. WS_EX_TOOLWINDOW marks a window that is
                    # not a taskbar application, and WS_EX_NOACTIVATE
                    # one that never takes focus: the NVIDIA GeForce
                    # Overlay is both, sits at full monitor size the
                    # whole time the driver runs, and would otherwise
                    # pin this to True permanently — disabling the
                    # setup banner as effectively as the cloaked case.
                    ex_style = _user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
                    WS_EX_TOOLWINDOW = 0x00000080
                    WS_EX_NOACTIVATE = 0x08000000
                    if ex_style & (WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE):
                        return True
                    hits.append(hwnd)
            except Exception:
                pass
            return True

        proto = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        _user32.EnumWindows(proto(_cb), 0)
        return bool(hits)
    except Exception:
        return False


def _is_fullscreen_active() -> bool:
    """True if the foreground window covers its entire monitor and isn't
    the shell/desktop. Catches both exclusive fullscreen and borderless-
    fullscreen games / video players. Cheap to call (a few syscalls)."""
    if not _user32:
        return False
    try:
        hwnd = _user32.GetForegroundWindow()
        if not hwnd:
            return False
        shell = _user32.GetShellWindow()
        if hwnd == shell:
            return False
        rect = wintypes.RECT()
        if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return False
        hmon = _user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
        if not hmon:
            return False
        mi = _MONITORINFO()
        mi.cbSize = ctypes.sizeof(mi)
        if not _user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            return False
        return (rect.left   == mi.rcMonitor.left  and
                rect.top    == mi.rcMonitor.top   and
                rect.right  == mi.rcMonitor.right and
                rect.bottom == mi.rcMonitor.bottom)
    except Exception:
        return False


class FullscreenWatcher:
    """Polls _is_fullscreen_active() every second and fires a callback
    when the boolean flips. Runs on its own daemon thread; respects an
    `is_enabled` callable so the user's "pause on fullscreen" toggle in
    the tray can disable the feature without restarting the bridge."""

    def __init__(self, on_state_change, is_enabled, on_anywhere_change=None):
        self._on = on_state_change   # callable(active: bool)
        self._enabled = is_enabled   # callable() -> bool
        # v2.5.1: a SECOND, independent observation on the same poll.
        # `_last` answers "should the bridge pause?" (foreground only).
        # `_last_anywhere` answers "is a fullscreen app running at all?",
        # which is what decides whether a starved wallpaper page is
        # worth complaining about. Deliberately not merged: pausing
        # because a video is fullscreen on a monitor nobody is looking
        # at would be wrong, but blaming SignalRGB for it is worse.
        self._on_anywhere = on_anywhere_change   # callable(active: bool)|None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="fullscreen-watcher")
        self._last = False
        self._last_anywhere = False

    def start(self):
        if self._thread.is_alive():
            return
        self._thread.start()

    def stop(self):
        self._stop.set()

    @property
    def is_paused(self) -> bool:
        return self._last

    def _run(self):
        while not self._stop.wait(1.0):
            try:
                # The anywhere-check runs even when auto-pause is off:
                # a user who disabled pausing still must not be told
                # that SignalRGB stopped sending when a game merely
                # took over a monitor.
                self._poll_anywhere()
                if not self._enabled():
                    if self._last:
                        self._last = False
                        self._on(False)
                    continue
                current = _is_fullscreen_active()
                if current != self._last:
                    self._last = current
                    self._on(current)
            except Exception as e:
                print(f"[fullscreen] watch error: {e}")

    def _poll_anywhere(self):
        """Edge-detect a fullscreen app on ANY monitor and report it.
        Kept in its own try so an enumeration failure cannot stop the
        pause watcher, which is the more important of the two."""
        if self._on_anywhere is None:
            return
        try:
            now = _fullscreen_on_any_monitor()
        except Exception:
            return
        if now != self._last_anywhere:
            self._last_anywhere = now
            try:
                self._on_anywhere(now)
            except Exception as e:
                print(f"[fullscreen] anywhere notify failed: {e}")

# ============================================================================
# Autostart (HKCU Run key)
# ============================================================================
# v2.6.1: the installer's `autostart` task used to be the only way to
# set this, and a winget install could end up without it. The bridge
# runs as the logged-on user, so it owns the same HKCU Run value the
# installer writes ([Registry] in signalrgb-wallpaper.iss) and the
# Configurator can flip it any time.

_AUTOSTART_RUN_KEY      = r"Software\Microsoft\Windows\CurrentVersion\Run"
_AUTOSTART_APPROVED_KEY = (r"Software\Microsoft\Windows\CurrentVersion"
                           r"\Explorer\StartupApproved\Run")
_AUTOSTART_VALUE        = "SignalRGBWallpaperBridge"


def autostart_supported() -> bool:
    # Only the frozen exe has a stable path worth registering; a dev
    # run would register python.exe + a script path.
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def autostart_enabled() -> bool:
    """True when the Run value exists AND Task Manager's Startup tab
    hasn't disabled it (StartupApproved byte 0 odd = disabled)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_RUN_KEY) as k:
            winreg.QueryValueEx(k, _AUTOSTART_VALUE)
    except Exception:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_APPROVED_KEY) as k:
            data, _ = winreg.QueryValueEx(k, _AUTOSTART_VALUE)
            if isinstance(data, bytes) and data and (data[0] & 1):
                return False
    except Exception:
        pass
    return True


def set_autostart(enabled: bool) -> bool:
    """Write / remove the Run value. Returns True on success."""
    if not autostart_supported():
        return False
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_RUN_KEY) as k:
            if enabled:
                winreg.SetValueEx(k, _AUTOSTART_VALUE, 0, winreg.REG_SZ,
                                  f'"{sys.executable}"')
            else:
                try: winreg.DeleteValue(k, _AUTOSTART_VALUE)
                except FileNotFoundError: pass
        # Drop a Task-Manager "disabled" marker so enabling here
        # actually takes effect on next logon.
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_APPROVED_KEY,
                                0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, _AUTOSTART_VALUE)
        except FileNotFoundError:
            pass
        return True
    except Exception as e:
        print(f"[autostart] registry write failed: {e}")
        return False
