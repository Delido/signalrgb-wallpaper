"""Background cycle, preset hotkeys and process-based profiles."""

from __future__ import annotations

import copy
import ctypes
import json
import os
import random
import threading
import time

from .config import save_config
from .library import library_dir
from .schema import (
    DEFAULT_SCREEN_SETTINGS,
    PRESET_CYCLE_SUBKEYS,
    PRESET_SLOTS,
    PRESET_SNAPSHOT_KEYS,
)
from .win_state import _user32, wintypes


class CycleScheduler:
    """Per-screen background poller that flips the active wallpaper to
    the next library entry every `cycle.intervalMin` minutes when
    enabled. Runs as a single thread that wakes every 30 s and walks
    every active screen — cheap because each screen's check is just a
    config read and a wall-clock compare.

    Mirror screens are skipped explicitly: the source's cycle drives
    their bgImage via the existing `_replicate_to_mirrors` path, so
    running the cycle twice would just thrash the mirror with extra
    file writes.
    """

    POLL_INTERVAL_S = 30.0

    def __init__(self, bridge_runtime):
        self.bridge = bridge_runtime
        self._stop  = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="cycle-scheduler")
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _run(self):
        # First tick fires after one POLL_INTERVAL so a freshly-started
        # bridge doesn't immediately shuffle on top of whatever the
        # user last set manually.
        while not self._stop.wait(self.POLL_INTERVAL_S):
            try:
                self._tick()
            except Exception as e:
                print(f"[cycle] tick crashed: {e}")

    def _tick(self):
        now_ms = int(time.time() * 1000)
        # v2.3.0-beta hotfix: the BridgeRuntime API is _get_screen_count
        # (underscored). Pre-2.3.0-beta this method was never reached
        # because the cycle scheduler started disabled — the moment the
        # user enabled cycle.enabled on any screen, the next 30 s tick
        # crashed with `AttributeError: 'BridgeRuntime' object has no
        # attribute 'get_screen_count'`. Logs in
        # %LOCALAPPDATA%\SignalRGBWallpaper\logs surfaced the
        # `[cycle] tick crashed` line for users who hit fullscreen
        # pause / resume edges that touched the scheduler path.
        screen_count = int(self.bridge._get_screen_count())
        for i in range(screen_count):
            try:
                with self.bridge.config_lock:
                    s = self.bridge.config.get("screens", {}).get(str(i))
                    if not isinstance(s, dict):
                        continue
                    cycle = s.get("cycle") or {}
                    if not cycle.get("enabled"):
                        continue
                    if s.get("mirrorOf") is not None:
                        continue
                    interval_ms = max(60_000,
                                      int(cycle.get("intervalMin", 10)) * 60_000)
                    last_ms     = int(cycle.get("lastApplyMs") or 0)
                    if last_ms > 0 and (now_ms - last_ms) < interval_ms:
                        continue
                    pool_name = cycle.get("pool", "all")
                    order     = cycle.get("order", "sequential")
                    next_idx  = int(cycle.get("nextIdx") or 0)
                self._cycle_screen(i, pool_name, order, next_idx, now_ms)
            except Exception as e:
                print(f"[cycle] screen={i} failed: {e}")

    def _cycle_screen(self, screen: int, pool_name: str, order: str,
                      next_idx: int, now_ms: int) -> None:
        lib = library_dir()
        cat_path = lib / "library.json"
        if not cat_path.exists():
            return
        try:
            cat = json.loads(cat_path.read_text(encoding="utf-8"))
        except Exception:
            return
        items = cat.get("items", [])
        # v1.6.1-beta library categories: "backgrounds" pool only
        # picks items the user has flagged as Background or Both —
        # Templates (Builder source material) stay out of the
        # auto-cycle rotation. "pinned" filter is unchanged (orthogonal
        # to category). Default "all" still considers every entry so
        # an existing user who has never set a category sees the
        # same behaviour they had before.
        if pool_name == "pinned":
            items = [it for it in items if isinstance(it, dict) and it.get("pinned")]
        elif pool_name == "backgrounds":
            items = [it for it in items if isinstance(it, dict) and "file" in it
                     and (it.get("category") or "both") in ("background", "both")]
        else:
            items = [it for it in items if isinstance(it, dict) and "file" in it]
        if not items:
            return
        if order == "random":
            # Pick any item except the one currently showing if we can
            # tell from the current bgImage path.
            with self.bridge.config_lock:
                s = self.bridge.config["screens"].get(str(screen), {})
                cur_path = str(s.get("bgImage") or "")
            cur_name = os.path.basename(cur_path)
            choices = [it for it in items if it.get("file") != cur_name] or items
            pick = random.choice(choices)
            chosen_idx = items.index(pick)
        else:
            chosen_idx = next_idx % len(items)
            pick = items[chosen_idx]
        file = pick.get("file")
        if not file:
            return
        fp = lib / file
        if not fp.is_file():
            return
        try:
            data = fp.read_bytes()
        except Exception as e:
            print(f"[cycle] read {fp} failed: {e}")
            return
        # _update_background handles bgImage path + replication to
        # mirrors + the new-config-pushed-to-WS dance.
        ok = self.bridge._update_background(screen, data)
        if not ok:
            return
        # Bookkeeping: record when we fired + advance the sequential
        # pointer. These live inside `cycle` so they're persisted.
        with self.bridge.config_lock:
            s = self.bridge.config.get("screens", {}).get(str(screen))
            if isinstance(s, dict):
                cy = s.setdefault("cycle", {})
                cy["lastApplyMs"] = now_ms
                cy["nextIdx"] = (chosen_idx + 1) % len(items)
                cfg_snapshot = json.loads(json.dumps(self.bridge.config))
        try:
            save_config(cfg_snapshot)
        except Exception as e:
            print(f"[cycle] save_config failed: {e}")
        print(f"[cycle] screen={screen} -> {file} (pool={pool_name}, order={order})")


class HotkeyListener:
    """Win32 global hotkey registration + dispatch. Registers
    Ctrl+Shift+1..4 to fire preset-apply on each screen's matching
    slot — one hotkey activates that slot's snapshot on every
    active screen at once, so the whole desktop's look swaps in a
    single keystroke.

    Implementation: each hotkey lives on this listener thread via
    `RegisterHotKey(NULL, id, MOD_CTRL|MOD_SHIFT, vk)`; the thread
    pumps GetMessage to receive WM_HOTKEY. Stop posts WM_QUIT so the
    blocking GetMessage returns and the loop exits.

    Disabled: Stop() unregisters the hotkeys so other apps can grab
    Ctrl+Shift+1..4 again. Re-enable by Start()ing a fresh listener.
    """

    # Modifier flags from WinUser.h.
    _MOD_SHIFT   = 0x0004
    _MOD_CONTROL = 0x0002
    _WM_HOTKEY   = 0x0312
    _WM_QUIT     = 0x0012

    # (hotkey-id, modifiers, virtual-key, preset-slot).
    _HOTKEYS = [
        (1, _MOD_CONTROL | _MOD_SHIFT, 0x31, 0),  # Ctrl+Shift+1 -> slot 0
        (2, _MOD_CONTROL | _MOD_SHIFT, 0x32, 1),  # Ctrl+Shift+2 -> slot 1
        (3, _MOD_CONTROL | _MOD_SHIFT, 0x33, 2),  # Ctrl+Shift+3 -> slot 2
        (4, _MOD_CONTROL | _MOD_SHIFT, 0x34, 3),  # Ctrl+Shift+4 -> slot 3
    ]

    def __init__(self, bridge_runtime):
        self.bridge   = bridge_runtime
        self._thread: threading.Thread | None = None
        self._tid     = 0
        self._enabled = False

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._enabled = True
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="hotkey-listener")
        self._thread.start()

    def stop(self):
        self._enabled = False
        if not self._thread or not self._tid:
            return
        try:
            user32 = ctypes.windll.user32
            # Post WM_QUIT to break the blocking GetMessage in _run.
            user32.PostThreadMessageW(self._tid, self._WM_QUIT, 0, 0)
        except Exception as e:
            print(f"[hotkey] stop post failed: {e}")

    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def _run(self):
        try:
            user32  = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
        except Exception as e:
            print(f"[hotkey] ctypes unavailable: {e}")
            return
        self._tid = kernel32.GetCurrentThreadId()
        registered: list[int] = []
        for hk_id, mods, vk, _slot in self._HOTKEYS:
            try:
                # `hwnd=None` registers the hotkey for the calling
                # thread; messages arrive in this thread's queue.
                if user32.RegisterHotKey(None, hk_id, mods, vk):
                    registered.append(hk_id)
                else:
                    print(f"[hotkey] register id={hk_id} failed "
                          f"(probably already in use by another app)")
            except Exception as e:
                print(f"[hotkey] register id={hk_id} crashed: {e}")
        if not registered:
            print("[hotkey] no hotkeys registered; listener idle")
            return
        print(f"[hotkey] active — Ctrl+Shift+1..{len(registered)} = preset slot 1..{len(registered)}")
        try:
            from ctypes import wintypes
            msg = wintypes.MSG()
            while self._enabled:
                # GetMessageW returns 0 on WM_QUIT, -1 on error, >0 otherwise.
                bret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if bret <= 0:
                    break
                if msg.message == self._WM_HOTKEY:
                    slot = self._slot_for_id(int(msg.wParam))
                    if slot is not None:
                        self._fire_preset(slot)
        finally:
            for hk_id in registered:
                try: user32.UnregisterHotKey(None, hk_id)
                except Exception: pass
            self._tid = 0

    def _slot_for_id(self, hk_id: int) -> int | None:
        for id_, _mods, _vk, slot in self._HOTKEYS:
            if id_ == hk_id:
                return slot
        return None

    def _fire_preset(self, slot: int) -> None:
        """Apply the matching preset slot on every active screen.
        Mirrors are already skipped by `apply_preset` via
        `_block_if_mirror`, so we don't double-fire there."""
        try:
            count = int(self.bridge._get_screen_count())
        except Exception:
            count = 1
        applied = 0
        for i in range(count):
            try:
                if self.bridge.apply_preset(i, slot) is not None:
                    applied += 1
            except Exception as e:
                print(f"[hotkey] apply_preset screen={i} slot={slot} failed: {e}")
        print(f"[hotkey] slot={slot} applied to {applied}/{count} screen(s)")


class ProfileWatcher:
    """Foreground-window watcher that swaps presets based on which exe
    is currently focused. Rule schema:

        {
          "id":         "p_…",   # unique
          "enabled":    True,
          "exe":        "cyberpunk2077.exe",   # case-insensitive
          "screen":     0,                     # 0..N-1 or None (= all)
          "presetSlot": 1,                     # 0..3
          "label":      "Cyberpunk 2077"       # user-friendly, optional
        }

    Stored under `config.profiles` (list). The watcher polls
    `GetForegroundWindow → QueryFullProcessImageName` every second,
    activates the first matching rule, and snapshots the previous
    per-screen state so deactivation restores it. Only one rule is
    active at a time — when the foreground changes to something else
    matched by a different rule, we revert + activate cleanly.

    Mirrored screens are handled implicitly: `apply_preset` rejects on
    mirrors, so the source's preset apply naturally fans out via
    `_replicate_to_mirrors`.
    """

    POLL_INTERVAL_S = 1.0

    def __init__(self, bridge_runtime):
        self.bridge   = bridge_runtime
        self._stop    = threading.Event()
        self._thread: threading.Thread | None = None
        self._active_rule_id: str | None = None
        # screen -> snapshot dict (full screen settings at activation time).
        # On revert we restore PRESET_SNAPSHOT_KEYS only — the same key
        # set save/apply_preset uses, so we don't drift fields the rule
        # didn't touch.
        self._stash: dict[int, dict] = {}

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="profile-watcher")
        self._thread.start()
        print("[profiles] watcher running (1 Hz)")

    def stop(self):
        self._stop.set()

    def _run(self):
        while not self._stop.wait(self.POLL_INTERVAL_S):
            try:
                self._tick()
            except Exception as e:
                print(f"[profiles] tick failed: {e}")

    def _tick(self):
        with self.bridge.config_lock:
            raw_rules = list(self.bridge.config.get("profiles", []) or [])
        enabled = [r for r in raw_rules
                   if isinstance(r, dict) and r.get("enabled") and r.get("exe")]
        if not enabled:
            if self._active_rule_id is not None:
                self._revert()
            return
        exe = self._foreground_exe()
        matched = None
        for r in enabled:
            target = str(r.get("exe", "")).strip().lower()
            if target and target == exe:
                matched = r
                break
        if matched is None:
            if self._active_rule_id is not None:
                self._revert()
            return
        rule_id = str(matched.get("id") or "")
        if rule_id == self._active_rule_id:
            return   # already active, nothing to do
        # Different rule → swap. Revert previous first so the stash
        # snapshot reflects the user's manual state, not the prior
        # rule's preset.
        if self._active_rule_id is not None:
            self._revert()
        self._activate(matched)

    def _foreground_exe(self) -> str:
        if not _user32:
            return ""
        try:
            kernel32 = ctypes.windll.kernel32
            hwnd = _user32.GetForegroundWindow()
            if not hwnd:
                return ""
            pid = wintypes.DWORD()
            _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return ""
            # PROCESS_QUERY_LIMITED_INFORMATION = 0x1000 — works on
            # processes the bridge can't fully open (e.g. system
            # processes), which is what we want for foreground check.
            h = kernel32.OpenProcess(0x1000, False, pid.value)
            if not h:
                return ""
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(len(buf))
                if not kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    return ""
                return os.path.basename(buf.value).lower()
            finally:
                kernel32.CloseHandle(h)
        except Exception:
            return ""

    def _screens_for_rule(self, rule: dict) -> list[int]:
        screen = rule.get("screen")
        count  = int(self.bridge._get_screen_count())
        if screen is None or screen == "" or screen == "all":
            return list(range(count))
        try:
            n = int(screen)
        except (TypeError, ValueError):
            return list(range(count))
        if 0 <= n < count:
            return [n]
        return []

    def _activate(self, rule: dict):
        slot = int(rule.get("presetSlot", 0) or 0)
        if not (0 <= slot < PRESET_SLOTS):
            return
        screens = self._screens_for_rule(rule)
        # Snapshot current state for each target screen BEFORE applying
        # so revert restores precisely what the user had.
        for s in screens:
            try:
                with self.bridge.config_lock:
                    cur = self.bridge.config.get("screens", {}).get(str(s)) or {}
                    self._stash[s] = copy.deepcopy(cur)
            except Exception:
                pass
        applied = 0
        for s in screens:
            if self.bridge.apply_preset(s, slot) is not None:
                applied += 1
        self._active_rule_id = str(rule.get("id") or "")
        label = rule.get("label") or rule.get("exe") or "(rule)"
        print(f"[profiles] activated {label!r} -> slot {slot} on {applied}/{len(screens)} screen(s)")

    def _revert(self):
        if not self._stash:
            self._active_rule_id = None
            return
        # Write back the snapshot's PRESET_SNAPSHOT_KEYS values to each
        # stashed screen + push the new settings.
        for s, stash in list(self._stash.items()):
            try:
                def mutate(cur, _snap=stash):
                    for k in PRESET_SNAPSHOT_KEYS:
                        if k in _snap:
                            cur[k] = copy.deepcopy(_snap[k])
                    # v1.6.1-beta R2.2: restore the stashed `cycle`'s
                    # user-config subset only so rotation runtime
                    # state (lastApplyMs / nextIdx) keeps moving
                    # while the profile was active.
                    snap_cycle = _snap.get("cycle")
                    if isinstance(snap_cycle, dict):
                        cur.setdefault("cycle",
                                       copy.deepcopy(DEFAULT_SCREEN_SETTINGS["cycle"]))
                        for k in PRESET_CYCLE_SUBKEYS:
                            if k in snap_cycle:
                                cur["cycle"][k] = snap_cycle[k]
                snap = self.bridge._mutate_screen(s, mutate)
                if snap is not None:
                    self.bridge.push_settings(s, snap)
                    self.bridge._replicate_to_mirrors(s)
            except Exception as e:
                print(f"[profiles] revert screen={s} failed: {e}")
        self._stash.clear()
        prior = self._active_rule_id
        self._active_rule_id = None
        print(f"[profiles] reverted (was {prior!r})")
