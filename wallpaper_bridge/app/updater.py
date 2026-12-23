"""GitHub update check, download and install."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import threading
import time
import urllib.request
from pathlib import Path

from .version import APP_VERSION
from .win_state import autostart_enabled


UPDATE_API_URL          = "https://api.github.com/repos/Delido/signalrgb-wallpaper/releases"
UPDATE_RELEASES_HTML    = "https://github.com/Delido/signalrgb-wallpaper/releases"
UPDATE_CHECK_INTERVAL_S = 24 * 3600    # daily background poll
UPDATE_STARTUP_DELAY_S  = 12           # let the bridge settle before the first call


def _prerelease_key(pre: str) -> tuple:
    """Sort key for a prerelease label such as 'beta.11'.

    v2.4.4-beta.13: the label used to be compared as a plain string, so
    'beta.9' sorted ABOVE 'beta.10' — "9" > "1" character by character.
    From beta.10 onwards the tray offered beta.9 as the newest build and
    the real latest release was invisible.

    Semver says identifiers are compared field by field, numeric ones
    numerically and always below alphanumeric ones. Each field becomes
    (0, n, "") when it is a number and (1, 0, text) otherwise, which
    orders 9 < 10 < 11 and keeps 'beta' < 'rc' intact.
    """
    if not pre:
        return ()
    out = []
    for field in re.split(r"[.]", pre):
        if field.isdigit():
            out.append((0, int(field), ""))
        else:
            out.append((1, 0, field))
    return tuple(out)


def _parse_version(s: str) -> tuple:
    """Parse 'v0.5.1', '0.5.1' or '0.5.1-beta' into a sortable tuple.

    Stable releases sort *after* any prerelease of the same MAJOR.MINOR.PATCH,
    which matches semver semantics ('1.0.0-beta' < '1.0.0'). Returns
    (major, minor, patch, channel, pre_key) where channel is 1 for stable
    and 0 for prerelease. Garbage strings sort to (0,0,0,…) so they never
    trigger a false-positive 'newer than current' result for a real version.
    """
    s = (s or "").strip().lstrip("vV")
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)(?:[-+](.+))?$", s)
    if not m:
        return (0, 0, 0, 0, ())
    major, minor, patch, pre = m.groups()
    return (int(major), int(minor), int(patch), 0 if pre else 1,
            _prerelease_key(pre or ""))


class UpdateChecker:
    """Polls the GitHub releases API once on startup (after a short delay)
    and once a day thereafter. Honours config flags:
      - updateCheckEnabled: master switch
      - allowBetas:         include prerelease tags in the comparison
    On detection of a newer version, calls on_update_available(tag, html_url).
    The tray menu queries available()/latest_url() between polls; check_now()
    triggers an immediate retry from the 'Check for updates now' menu entry."""

    def __init__(self, config: dict, config_lock: threading.Lock, on_update_available, on_check_done):
        self.config = config
        self.config_lock = config_lock
        self.on_update_available = on_update_available  # callable(tag, html_url)
        self.on_check_done = on_check_done              # callable(found: bool, error: str|None)
        self._stop = threading.Event()
        self._available_tag: str | None = None
        self._available_url: str | None = None
        # Direct download URL for the installer asset on the newer
        # release — lets the tray "Download + install" flow grab the
        # exe without re-querying the GitHub API.
        self._available_asset_url: str | None = None
        self._available_asset_size: int = 0
        self._last_checked_ts: float = 0.0
        self._last_error: str | None = None

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="update-checker").start()

    def stop(self):
        self._stop.set()

    # ── queried by the tray menu ────────────────────────────────────────
    def available(self) -> tuple[str, str] | None:
        if self._available_tag:
            return (self._available_tag, self._available_url or UPDATE_RELEASES_HTML)
        return None

    def available_asset(self) -> tuple[str, int] | None:
        """Direct URL + content-length for the newer release's installer
        asset, or None when no update is pending or the release didn't
        include an installer attachment."""
        if self._available_tag and self._available_asset_url:
            return (self._available_asset_url, self._available_asset_size)
        return None

    def last_checked(self) -> float:
        return self._last_checked_ts

    def last_error(self) -> str | None:
        return self._last_error

    def check_now(self):
        threading.Thread(target=self._safe_check, daemon=True, name="update-check-now").start()

    def download_and_install(self, on_progress=None, on_done=None) -> None:
        """Download the pending update's installer to %TEMP%, launch it
        silently with /VERYSILENT /SUPPRESSMSGBOXES, then exit the bridge
        so the installer can replace SignalRGBBridge.exe.

        on_progress(bytes_done, total_bytes) is called periodically.
        on_done(path | None, error | None) fires when the install spawn
        succeeds (path) or the flow aborts (error)."""
        threading.Thread(
            target=self._download_install_worker,
            args=(on_progress, on_done),
            daemon=True, name="update-install").start()

    def _download_install_worker(self, on_progress, on_done):
        asset = self.available_asset()
        if not asset:
            if on_done: on_done(None, "no installer asset on the latest release")
            return
        url, declared_size = asset
        try:
            tmp_dir  = Path(os.environ.get("TEMP", str(Path.home() / "AppData" / "Local" / "Temp")))
            tmp_dir.mkdir(parents=True, exist_ok=True)
            # Stamp the file with the version tag so a partial download
            # from a previous attempt doesn't masquerade as the new one.
            tag_clean = re.sub(r"[^A-Za-z0-9._-]", "", self._available_tag or "update")
            target = tmp_dir / f"SignalRGBWallpaperSetup-{tag_clean}.exe"
            if target.exists():
                try: target.unlink()
                except OSError: pass
            req = urllib.request.Request(
                url,
                headers={"User-Agent": f"SignalRGBWallpaper-Updater/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=30) as resp, open(target, "wb") as fp:
                total = int(resp.headers.get("Content-Length") or declared_size or 0)
                done = 0
                hasher = hashlib.sha256()
                while True:
                    chunk = resp.read(64 * 1024)
                    if not chunk:
                        break
                    fp.write(chunk)
                    hasher.update(chunk)
                    done += len(chunk)
                    if on_progress:
                        try: on_progress(done, total)
                        except Exception: pass
            local_sha256 = hasher.hexdigest()
            print(f"[update] downloaded {done:,} bytes → {target} (sha256={local_sha256})")
            # v2.2.2 anti-supply-chain check: each release publishes a
            # `<asset>.sha256` sidecar generated by installer\build.ps1
            # at the same time as the .exe. Fetch it, compare to what
            # we just hashed locally. If GitHub asset upload was
            # compromised, the .exe and the sidecar would need to be
            # tampered together AND by an attacker who has push
            # access to the release — strictly more work than swapping
            # the exe alone. Refuses to launch the installer on
            # mismatch / missing sidecar so a user who clicks "Update"
            # can't be silently downgraded to a malicious build.
            sidecar_url = url + ".sha256"
            try:
                sha_req = urllib.request.Request(
                    sidecar_url,
                    headers={"User-Agent": f"SignalRGBWallpaper-Updater/{APP_VERSION}"})
                with urllib.request.urlopen(sha_req, timeout=15) as sha_resp:
                    raw = sha_resp.read(256).decode("utf-8", errors="replace").strip()
            except Exception as e:
                try: target.unlink()
                except Exception: pass
                msg = (f"installer integrity check failed — no .sha256 "
                       f"sidecar at {sidecar_url} ({e}). Refusing to run "
                       f"an unverified installer; please report this and "
                       f"download the release manually.")
                print(f"[update] {msg}")
                if on_done: on_done(None, msg)
                return
            # Accept either a bare 64-char hex or the `sha256sum`
            # default format (`<hex>  <filename>`); take the first
            # token, lowercased.
            expected_sha256 = raw.split()[0].lower() if raw else ""
            if (len(expected_sha256) != 64
                    or any(c not in "0123456789abcdef" for c in expected_sha256)):
                try: target.unlink()
                except Exception: pass
                msg = (f"installer integrity check failed — .sha256 "
                       f"sidecar at {sidecar_url} did not parse as a "
                       f"sha256 hex digest (got {raw[:80]!r}).")
                print(f"[update] {msg}")
                if on_done: on_done(None, msg)
                return
            if expected_sha256 != local_sha256:
                try: target.unlink()
                except Exception: pass
                msg = (f"installer integrity check FAILED — downloaded "
                       f"sha256 {local_sha256} does not match published "
                       f"{expected_sha256}. Refusing to run; please "
                       f"report this immediately.")
                print(f"[update] {msg}")
                if on_done: on_done(None, msg)
                return
            print(f"[update] sha256 verified against {sidecar_url}")
        except Exception as e:
            print(f"[update] download failed: {e}")
            if on_done: on_done(None, str(e))
            return
        # Spawn the installer detached, then exit so it can replace our
        # exe. We use /SILENT (not /VERYSILENT) so the user sees an Inno
        # progress bar — they get visible confirmation the install is
        # really running, and any Inno error dialog is shown instead of
        # silently dropped. /SUPPRESSMSGBOXES still kills "are you sure?"
        # prompts. The bridge tray icon disappears; the installer's
        # [Run] section re-launches the new exe.
        #
        # Spawn strategy (Windows): use ShellExecuteW via ctypes rather
        # than subprocess.Popen with DETACHED_PROCESS, which had reports
        # of the spawned child dying together with the parent on some
        # Windows / SmartScreen configurations. ShellExecuteW goes
        # through the user shell so SmartScreen gets the right
        # provenance context and the child is a fully independent
        # process from the very first instruction.
        log_path = Path(os.environ.get("TEMP", str(Path.home() / "AppData" / "Local" / "Temp"))) / "signalrgb-update.log"
        def _log(line: str) -> None:
            try:
                with open(log_path, "a", encoding="utf-8") as fh:
                    fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {line}\n")
            except Exception:
                pass
        _log(f"download complete: {target} ({done:,} bytes)")
        # ── Auto-chain marker (v1.1.5+) ──
        # Drop a tiny marker file the newly-installed bridge picks up
        # on startup → triggers the wallpaper-bundle re-import once,
        # then deletes the marker. Removes the "two-click update"
        # friction (download+install, then re-import) so the user
        # just clicks once in the tray and both bridge + wallpaper
        # bundles refresh end-to-end.
        try:
            cfg_dir = Path(os.environ.get("LOCALAPPDATA",
                str(Path.home() / "AppData" / "Local"))) / "SignalRGBWallpaper"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            marker = cfg_dir / ".pending-reimport"
            marker.write_text(f"queued-at={time.time()}\n"
                              f"from-tag={self._available_tag or '?'}\n"
                              f"installer={target}\n", encoding="utf-8")
            _log(f"wrote re-import marker: {marker}")
        except Exception as e:
            _log(f"could not write re-import marker (non-fatal): {e}")
        launched = False
        try:
            if sys.platform == "win32":
                import ctypes
                # /MERGETASKS forces the auto-update installer to ALSO run
                # the host-bundle + plugin file-copy tasks. Without it,
                # `Flags: checkedonce` on those tasks defaults them OFF
                # during silent re-install — plugin / Lively ZIPs / WE
                # bundle would stay at the previous-install state.
                #
                # v1.7.2: `autostart` re-added. The v1.2.11 LoadLibrary
                # regression was caused by Inno's [Run] launching the
                # bridge via CreateProcess from the installer's process
                # context; the fix landed in
                # installer/signalrgb-wallpaper.iss by switching that
                # [Run] entry to the `shellexec` flag, which routes
                # the launch through ShellExecuteEx — the canonical
                # "as if launched from Explorer" path that gives the
                # bridge a fresh user-context token + the standard
                # shell DLL search path. Same mechanism our
                # `download_and_install` here already uses successfully
                # via ctypes ShellExecuteW. With that in place the
                # deferred-cmd relaunch hack we used to ship is gone —
                # no cmd, no fragile 40 s timeout, the installer itself
                # handles the bridge restart cleanly. Fixes the
                # "installer ran but new bridge never appeared" reports
                # from users whose AV or window manager killed the
                # standalone cmd-timeout window before it fired.
                #
                # autoinstall + openconfigurator deliberately omitted:
                # the former would re-download Lively every update,
                # the latter would pop a browser tab every update.
                #
                # v2.6.1: autostart follows the CURRENT Run-key state
                # (the Configurator can switch it off), and "!autostart"
                # deselects the previous install's choice so an update
                # doesn't silently turn it back on. /RELAUNCH=1 makes
                # the installer restart the bridge even without the
                # autostart task.
                mergetasks = (
                    "installplugin,"
                    "installlively,installlively\\autoimport,"
                    "installwallpaperengine,"
                    + ("autostart" if autostart_enabled() else "!autostart")
                )
                args = ('/SILENT /SUPPRESSMSGBOXES /NORESTART '
                        f'/MERGETASKS="{mergetasks}" /RELAUNCH=1')
                # nShowCmd=1 (SW_SHOWNORMAL) so the Inno progress
                # window is visible. ShellExecuteW returns >32 on
                # success; any value <=32 is a numeric error code.
                rc = ctypes.windll.shell32.ShellExecuteW(
                    None, "open", str(target), args, None, 1)
                _log(f"ShellExecuteW rc={rc}")
                if rc > 32:
                    launched = True
                else:
                    _log(f"ShellExecuteW failed (rc={rc}); falling back to subprocess")
            if not launched:
                import subprocess
                DETACHED_PROCESS = 0x00000008
                CREATE_NEW_PROCESS_GROUP = 0x00000200
                subprocess.Popen(
                    [str(target),
                     "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                     f"/MERGETASKS={mergetasks}", "/RELAUNCH=1"],
                    creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP)
                _log("subprocess.Popen fallback spawned")
                launched = True
            print(f"[update] installer spawned; exiting bridge to release file locks")
        except Exception as e:
            print(f"[update] installer spawn failed: {e}")
            _log(f"installer spawn failed: {e}")
            if on_done: on_done(None, str(e))
            return
        if on_done:
            try: on_done(str(target), None)
            except Exception: pass
        # v1.7.2: NO MORE deferred-cmd relaunch. Old flow spawned a
        # `cmd /c timeout 40 && start ""` window that survived our
        # process-exit thanks to CREATE_BREAKAWAY_FROM_JOB; users
        # reported the cmd window getting killed (by AV, by accidental
        # close, by window-manager edge cases) before its timeout
        # fired, leaving the installer's job done but no new bridge
        # running. Worse, the cmd flash was a visible 40-second hack
        # that looked unprofessional. Inno's [Run] entry now handles
        # the relaunch directly via `cmd /c start ""` (see the .iss);
        # `autostart` is back in MERGETASKS so the [Run] fires even
        # under silent /SILENT install.
        # Give the spawned installer a moment to grab its handles
        # before we kill the bridge process. Bumped from 1.5 s to 3 s
        # so AV real-time-scan of the just-downloaded exe has time to
        # complete before the parent process exits.
        time.sleep(3.0)
        _log("bridge exiting now (Inno [Run] entry will relaunch the new bridge)")
        # Hard-exit — graceful shutdown would let other threads block
        # the installer's overwrite of SignalRGBBridge.exe.
        os._exit(0)

    # ── internals ───────────────────────────────────────────────────────
    def _enabled(self) -> bool:
        with self.config_lock:
            return bool(self.config.get("updateCheckEnabled", True))

    def _allow_betas(self) -> bool:
        with self.config_lock:
            return bool(self.config.get("allowBetas", False))

    def _run(self):
        if self._stop.wait(UPDATE_STARTUP_DELAY_S):
            return
        while not self._stop.is_set():
            if self._enabled():
                self._safe_check()
            if self._stop.wait(UPDATE_CHECK_INTERVAL_S):
                return

    def _safe_check(self):
        try:
            self._check()
            self._last_error = None
            self.on_check_done(self._available_tag is not None, None)
        except Exception as e:
            self._last_error = str(e)
            print(f"[update] check failed: {e}")
            self.on_check_done(False, str(e))

    def _check(self):
        self._last_checked_ts = time.time()
        req = urllib.request.Request(UPDATE_API_URL, headers={
            "Accept":     "application/vnd.github+json",
            "User-Agent": f"SignalRGBWallpaper-Updater/{APP_VERSION}",
        })
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
        if not isinstance(data, list):
            raise RuntimeError("releases endpoint returned non-list payload")
        allow_betas = self._allow_betas()
        current = _parse_version(APP_VERSION)
        best: tuple = current
        best_tag = ""
        best_url = ""
        best_asset_url = ""
        best_asset_size = 0
        for rel in data:
            if not isinstance(rel, dict) or rel.get("draft"):
                continue
            if rel.get("prerelease") and not allow_betas:
                continue
            tag = rel.get("tag_name") or ""
            v = _parse_version(tag)
            if v > best:
                best = v
                best_tag = tag
                best_url = rel.get("html_url") or UPDATE_RELEASES_HTML
                # Find the installer asset on this release. Match by
                # the canonical filename prefix so we ignore zips,
                # source tarballs, and any future extra artefacts.
                assets = rel.get("assets") or []
                best_asset_url = ""
                best_asset_size = 0
                for a in assets:
                    if not isinstance(a, dict):
                        continue
                    name = (a.get("name") or "")
                    if (name.lower().startswith("signalrgbwallpapersetup")
                            and name.lower().endswith(".exe")):
                        best_asset_url  = a.get("browser_download_url") or ""
                        best_asset_size = int(a.get("size") or 0)
                        break
        if best > current:
            prev = self._available_tag
            self._available_tag        = best_tag
            self._available_url        = best_url
            self._available_asset_url  = best_asset_url or None
            self._available_asset_size = best_asset_size
            if prev != best_tag:    # only fire on first detection / new bump
                print(f"[update] newer release available: {best_tag} (current {APP_VERSION})")
                try: self.on_update_available(best_tag, best_url)
                except Exception as e: print(f"[update] notify failed: {e}")
        else:
            self._available_tag = None
            self._available_url = None
            self._available_asset_url = None
            self._available_asset_size = 0
            print(f"[update] no newer release; current {APP_VERSION} is up to date "
                  f"(allow_betas={allow_betas})")
