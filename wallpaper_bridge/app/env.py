"""Process environment: log file, resource paths, ports, optional psutil.

Must stay the first app module bridge.py imports, because importing it
redirects stdout / stderr into the log file."""

from __future__ import annotations

import os
import sys
from pathlib import Path


# psutil is optional at import time so a dev `python bridge.py` on a box
# without it still boots. When missing, the SysStats broadcaster simply
# stays disabled and the CPU / RAM / Net widgets render "n/a".
try:
    import psutil
    _HAS_PSUTIL = True
except ImportError:
    psutil = None
    _HAS_PSUTIL = False


# wallpaper_bridge/ — where the HTML files and the library sit in a dev run.
BRIDGE_DIR = Path(__file__).resolve().parent.parent


def _setup_persistent_logging() -> None:
    """v1.2.13: route `print()` to a rotating log file in
    %LOCALAPPDATA%\\SignalRGBWallpaper\\logs so a `--noconsole`
    bundled bridge has a paper trail. Previously stdout/stderr were
    discarded by PyInstaller's `--noconsole` and the diagnostic
    export only captured snapshot state — when a user reported "the
    bridge died silently" there was nothing to read. Now every
    print() (and stderr write) lands in `bridge.log` with a single
    1 MiB ringbuffer + 3 backups (4 MiB total disk cap), and the
    diagnostics export folds it in.

    Best-effort: if the dir can't be created or the file can't be
    opened (permissions, disk full) we just keep the original
    sys.stdout / sys.stderr so the rest of the bridge still runs."""
    try:
        log_dir = Path(os.environ.get("LOCALAPPDATA",
                                      str(Path.home() / "AppData" / "Local"))) \
                  / "SignalRGBWallpaper" / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / "bridge.log"
        from logging.handlers import RotatingFileHandler
        handler = RotatingFileHandler(
            log_path, maxBytes=1 * 1024 * 1024, backupCount=3,
            encoding="utf-8", delay=True,
        )
        # v2.4.3: stamp every line. Until now the log carried no time
        # information at all, which made the issue-#2 diagnosis far
        # harder than it needed to be: the reporter's bundle showed
        # what happened but not *when*, so "before the sleep" and
        # "after the resume" could only be guessed at from ordering.
        # Local time (not UTC) because these logs are read alongside a
        # user telling us "I woke it up around 7am".
        import logging as _lg
        handler.setFormatter(_lg.Formatter(
            fmt="%(asctime)s.%(msecs)03d %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        # Stream-like adapter so we can hand it to sys.stdout /
        # sys.stderr in place. Each print() lands as one record;
        # the handler does the rollover.
        class _LogStream:
            def __init__(self, h, level_tag):
                self._h = h
                self._tag = level_tag
                self._buf = ""
            def write(self, s):
                if not s: return 0
                self._buf += s
                while "\n" in self._buf:
                    line, self._buf = self._buf.split("\n", 1)
                    if line.strip():
                        import logging as _lg
                        rec = _lg.LogRecord(
                            name="bridge", level=_lg.INFO, pathname="",
                            lineno=0, msg=f"[{self._tag}] {line}",
                            args=None, exc_info=None,
                        )
                        try: self._h.emit(rec)
                        except Exception: pass
                return len(s)
            def flush(self):
                try: self._h.flush()
                except Exception: pass
            def isatty(self): return False
        sys.stdout = _LogStream(handler, "out")
        sys.stderr = _LogStream(handler, "err")
    except Exception:
        # Logging is a nice-to-have; if it fails we don't want to
        # take the bridge down with it.
        pass

_setup_persistent_logging()


def _resource_path(rel: str) -> Path:
    """Resolve a path that works both in dev runs and PyInstaller --onefile
    bundles. PyInstaller extracts bundled --add-data files into a temp dir
    pointed to by sys._MEIPASS; in dev the file sits next to bridge.py."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / rel
    return BRIDGE_DIR / rel

UDP_HOST = "127.0.0.1"
WS_HOST  = "127.0.0.1"


def _port_override(default=17320):
    """The bridge's port, overridable via SIGNALRGB_WP_PORT.

    v2.4.4-beta.14. The port was a hard-coded literal, so a second
    instance could never start: it found 17320 taken, failed to bind and
    exited. That makes a freshly built EXE untestable on a machine where
    the installed one is running — which is every developer machine,
    including the maintainer's. Verifying a build meant killing the
    running bridge and blanking the desktop.

    Deliberately an environment variable rather than a CLI flag: the
    tray, the installer and the Lively/WE bundles all launch the exe
    with no arguments, and a flag none of them pass would only be
    testable by hand. An env var also inherits into whatever the tray
    spawns.

    Out-of-range or non-numeric values fall back to the default instead
    of raising — a typo here should not stop the bridge from starting.
    Ports below 1024 are refused: they need elevation on Windows and
    would fail at bind time with a much less obvious error.
    """
    raw = os.environ.get("SIGNALRGB_WP_PORT", "").strip()
    if not raw:
        return default
    try:
        port = int(raw)
    except ValueError:
        print(f"[bridge] SIGNALRGB_WP_PORT={raw!r} is not a number — "
              f"using {default}")
        return default
    if not (1024 <= port <= 65535):
        print(f"[bridge] SIGNALRGB_WP_PORT={port} out of range 1024-65535 — "
              f"using {default}")
        return default
    print(f"[bridge] port overridden to {port} via SIGNALRGB_WP_PORT")
    return port


# UDP and WS share one port; both move together when overridden, and the
# CORS / WS-Origin allowlist below is built from WS_PORT, so a test
# instance keeps the same same-origin guarantees as the real one.
UDP_PORT = _port_override()
WS_PORT  = UDP_PORT
