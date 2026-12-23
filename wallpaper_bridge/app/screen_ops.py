"""What can be done to one screen: background, widgets, looks, presets,
profiles. A mixin of BridgeRuntime."""

from __future__ import annotations

import copy
import json
import time

from .config import save_config, screens_dir
from .schema import (
    BUNDLE_FORBIDDEN_KEYS,
    DEFAULT_SCREEN_SETTINGS,
    N_SCREENS,
    PRESET_CYCLE_SUBKEYS,
    PRESET_SLOTS,
    PRESET_SNAPSHOT_KEYS,
    QUICK_LOOK_VISUAL_KEYS,
    SETTABLE_SCREEN_KEYS,
    WIDGET_DEFAULTS,
    _NON_MIRRORED_KEYS,
)


class ScreenOps:
    """Changes to one screen. Mixed into ScreenOps."""


    @staticmethod
    def _sniff_bg_ext(data: bytes) -> str:
        """Magic-byte → file extension for a screen-background upload.
        v1.2.6: pre-v1.2.6 every upload was saved as `.png` regardless
        of content. A video uploaded as a screen bg therefore landed as
        `screen-N-<ms>.png` holding MP4 bytes — and the wallpaper page's
        VIDEO_BG_EXTS detection keys off the URL extension, so it never
        recognised the file as a video and tried to render it as a still
        image. Sniffing the real container + saving the right extension
        is what makes video screen-backgrounds actually play."""
        if data[:8] == b"\x89PNG\r\n\x1a\n":                  return ".png"
        if data[:3] == b"\xff\xd8\xff":                        return ".jpg"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":      return ".webp"
        if data[:6] in (b"GIF87a", b"GIF89a"):                 return ".gif"
        if data[:4] == b"\x1aE\xdf\xa3":                       return ".webm"
        if len(data) > 12 and data[4:8] == b"ftyp":
            sub = data[8:12]
            if   sub == b"qt  ":                               return ".mov"
            elif sub.startswith(b"M4V"):                       return ".m4v"
            else:                                              return ".mp4"
        return ".png"   # default — the builder always sends PNG

    def _update_background(self, screen: int, png_bytes: bytes) -> bool:
        """Persist an uploaded background + point the screen's bgImage
        at it. Unique-timestamped filename so the wallpaper page sees a
        new URL and refetches (avoids stale-cache hits). Old
        screen-N-* files (any extension) are deleted so the screens/
        folder doesn't bloat over many edits.

        v1.2.6: the file extension is now sniffed from the bytes
        (image OR video container) instead of hard-coded `.png`, so
        video backgrounds get a `.mp4` / `.webm` / … name the wallpaper
        page recognises and plays through its <video> element.

        Note: called from the asyncio loop's HTTP handler with sync
        file I/O. PNG writes are small; a video write can be tens of
        MB but uploads are infrequent (one per Apply), so the brief
        loop block is acceptable vs. thread-pool overhead."""
        if self._block_if_mirror(screen, "background-upload"):
            return False
        try:
            millis = int(time.time() * 1000)
            ext = self._sniff_bg_ext(png_bytes)
            target = screens_dir() / f"screen-{screen}-{millis}{ext}"
            target.write_bytes(png_bytes)
            # Delete every prior screen-N-* file regardless of extension
            # (a screen could switch from a .png still to a .mp4 video).
            for old in screens_dir().glob(f"screen-{screen}-*"):
                if old != target and old.is_file():
                    try: old.unlink()
                    except OSError: pass
            with self.config_lock:
                self.config["screens"][str(screen)]["bgImage"] = str(target)
                # v1.2.14: a manual background upload re-arms the
                # auto-cycle clock so the cycle doesn't immediately
                # roll back to whatever was scheduled. Without this,
                # uploading a custom background to a cycle-enabled
                # screen would silently get overwritten on the next
                # CycleScheduler tick.
                cycle = self.config["screens"][str(screen)].get("cycle")
                if isinstance(cycle, dict):
                    cycle["lastApplyMs"] = int(time.time() * 1000)
                cfg_snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(cfg_snapshot)
            except Exception as e:
                print(f"[bg] save_config failed: {e}")
            print(f"[bg] screen={screen} saved {target.name} ({len(png_bytes)} bytes)")
            # Replicate the new bgImage path to every mirroring screen.
            # The PNG file itself is shared (mirrors point at the same
            # screen-N-*.png), so no per-mirror copy is needed.
            self._replicate_to_mirrors(screen)
            return True
        except Exception as e:
            print(f"[bg] update failed: {e}")
            return False

    # ── Mirror replication helpers ───────────────────────────────────────
    # Any time a per-screen mutation runs against a screen that has
    # mirrors, the same change has to land on each mirror so the
    # invariant "mirror == source" holds. Single-key changes use the
    # cheaper key path; widget-array / preset / background changes use
    # the full snapshot path because the mutation isn't a single
    # key-value pair.

    def _block_if_mirror(self, screen: int, what: str) -> bool:
        if self._is_mirror(screen):
            print(f"[mirror] screen {screen} is a mirror; ignoring {what}")
            return True
        return False

    def _replicate_to_mirrors(self, source: int) -> None:
        """Copy every mirrorable key from `source` into each screen
        mirroring it, then push the new settings to those mirrors' WS
        clients. Used after widget-array mutations and background
        uploads where a single-key replicate isn't enough."""
        mirrors = self._get_mirrors_of(source)
        if not mirrors:
            return
        with self.config_lock:
            src = self.config.get("screens", {}).get(str(source))
            if not isinstance(src, dict):
                return
            src_copy = json.loads(json.dumps(src))
        for m in mirrors:
            def mutate(s, sc=src_copy):
                for k, v in sc.items():
                    if k in _NON_MIRRORED_KEYS:
                        continue
                    s[k] = v
            snap = self._mutate_screen(m, mutate)
            if snap is not None:
                self.push_settings(m, snap)

    # ── Widget CRUD ──────────────────────────────────────────────────────
    # All four entry points share the same shape: mutate the in-memory
    # config under config_lock, write it to disk, then push the fresh
    # settings to every WS client on the affected screen so the wallpaper
    # page re-renders. Tray controls and wallpaper-page drag both flow
    # through these.

    def _mutate_screen(self, screen: int, mutator) -> dict | None:
        """Apply `mutator(screen_dict)` under lock, persist, return a snapshot
        of the new screen settings. Returns None if the screen index is bad."""
        with self.config_lock:
            screens = self.config.get("screens", {})
            s = screens.get(str(screen))
            if s is None:
                return None
            mutator(s)
            snapshot   = json.loads(json.dumps(s))
            full_snap  = json.loads(json.dumps(self.config))
        try:
            save_config(full_snap)
        except Exception as e:
            print(f"[widgets] save_config failed: {e}")
        return snapshot

    def add_widget(self, screen: int, widget_type: str,
                   x: int | None = None, y: int | None = None,
                   w: int | None = None, h: int | None = None,
                   options: dict | None = None) -> dict | None:
        # v1.5.0-beta plugin API: widget types of the form
        # "plugin/<name>" are looked up dynamically from the plugin
        # registry. Defaults come from the plugin's manifest (label,
        # size, options), so a plugin can ship with sensible initial
        # values without our static catalogue knowing about it.
        defaults = None
        if widget_type.startswith("plugin/"):
            reg = getattr(self, "plugin_registry", None)
            plug_name = widget_type.split("/", 1)[1]
            plug = reg.get(plug_name) if reg else None
            if plug is None:
                print(f"[widgets] unknown plugin: {plug_name!r}")
                return None
            size = plug.get("defaultSize") or {}
            defaults = {
                "x": 60, "y": 60,
                "w": int(size.get("w") or 320),
                "h": int(size.get("h") or 200),
                "options": dict(plug.get("defaultOptions") or {}),
                "label": plug.get("label") or plug_name,
            }
        elif widget_type in WIDGET_DEFAULTS:
            defaults = WIDGET_DEFAULTS[widget_type]
        else:
            print(f"[widgets] unknown type: {widget_type!r}")
            return None
        if self._block_if_mirror(screen, "widget-add"): return None

        def mutate(s):
            existing = s.setdefault("widgets", [])
            # v1.2.13: per-screen monotonic counter persisted in
            # config so IDs stay collision-free even when two screens
            # rapid-add widgets in the same millisecond (Quick Looks
            # was a real culprit). Falls back to the ms-time scheme
            # only when the counter is missing for some reason.
            counter = int(s.get("_widgetIdSeq", 0)) + 1
            s["_widgetIdSeq"] = counter
            new_id = f"w_s{screen}_{counter}"
            # Merge bundle options over defaults so callers (Look bundles)
            # can override just the fields they care about; everything else
            # stays at the type's defaults.
            merged_opts = dict(defaults["options"])
            if isinstance(options, dict):
                merged_opts.update(options)
            entry = {
                "id":      new_id,
                "type":    widget_type,
                "x":       defaults["x"] if x is None else int(x),
                "y":       defaults["y"] if y is None else int(y),
                "w":       defaults["w"] if w is None else int(w),
                "h":       defaults["h"] if h is None else int(h),
                "options": merged_opts,
            }
            existing.append(entry)
            # Adding a widget via the "Add widget" button (no
            # explicit position) implicitly unlocks the page so the
            # user can find / move the freshly-added one. Bundle adds
            # come with explicit x/y/w/h already, so leave the lock
            # state alone in that path — Quick Looks should land in
            # a clean read-mode, not edit-mode.
            if x is None and y is None:
                s["widgetsLocked"] = False

        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            self._replicate_to_mirrors(screen)
        return snap

    def remove_widget(self, screen: int, widget_id: str) -> dict | None:
        if self._block_if_mirror(screen, "widget-remove"): return None
        def mutate(s):
            s["widgets"] = [w for w in s.get("widgets", []) if w.get("id") != widget_id]
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            self._replicate_to_mirrors(screen)
        return snap

    def quick_look_apply(self, screen: int,
                         undo_snapshot=True, settings=None, widgets=None) -> dict | None:
        """v1.2.16: atomic Quick Look apply. All three sub-ops
        (snapshot current state → preset slot, replace widget array,
        merge non-bg settings) happen inside one _mutate_screen call
        so they share a single config_lock acquisition. Pre-v1.2.16
        each was its own WS message → its own worker thread → its own
        lock acquire, and the bridge's free-threaded dispatch meant
        the snapshot could land AFTER the bundle's setting-updates
        had already mutated the live state, capturing post-bundle
        mixed state instead of pre-bundle."""
        if self._block_if_mirror(screen, "quick-look-apply"): return None
        if not isinstance(settings, dict): settings = {}
        if not isinstance(widgets, list):  widgets  = []
        def mutate(s):
            # 1. Remember the CURRENT state for "Undo last Quick Look".
            # v2.6.0-beta.2: into `lookUndo`, never into a preset slot --
            # that overwrote Preset 1 on every Quick Look. Presets are
            # only ever written by the user.
            if undo_snapshot:
                s["lookUndo"] = self._capture_state(s)
            # 1b. v2.5.2-beta.2: fill in the VISUAL keys the bundle
            # does not mention, from the defaults.
            #
            # A Quick Look is meant to define the whole visual identity
            # of a screen. Applying only the keys a bundle happens to
            # list means anything the previous look set and this one
            # does not stays behind, so the result depends on the order
            # the user clicked -- "Cyberpunk after Ambilight" and
            # "Cyberpunk on a fresh screen" produce different screens.
            #
            # Reported for ambientMode: switching away from Ambilight
            # left the background pure black, because no other bundle
            # names that key. The same was true of gridBlur (260 px)
            # and pixelfx, and would silently be true of every future
            # key added to one bundle.
            #
            # Scope is deliberately narrow. Only keys that already
            # appear in some bundle are reset, so this cannot reach
            # settings Quick Looks were never about. Background and
            # hardware-perf keys are excluded for the reasons their
            # own lists document -- the user's wallpaper and their
            # renderer choice are not part of a look.
            for key in QUICK_LOOK_VISUAL_KEYS:
                if key in settings or key not in DEFAULT_SCREEN_SETTINGS:
                    continue
                settings[key] = copy.deepcopy(DEFAULT_SCREEN_SETTINGS[key])
            # 2. Apply non-widget settings. Bridge-side whitelist
            # mirrors what setting-update would accept; unknown keys
            # are ignored. monitorSetup goes through the dedicated
            # sanitiser to keep its invariants.
            for key, value in settings.items():
                if key not in SETTABLE_SCREEN_KEYS:
                    continue
                if key in ("widgets", "mirrorOf", "cycle"):
                    # widgets is handled below; mirror toggle + cycle
                    # need their own dispatch paths — not safe to
                    # cram into a Quick Look.
                    continue
                # v1.2.12: hardware-perf preferences (gridRenderer,
                # glassQuality) belong to the user, not the bundle —
                # a "Cyberpunk Vibes" Look should not flip the DOM/
                # Canvas renderer or kill the glass blur because the
                # bundle author happened to have a strong CPU.
                if key in BUNDLE_FORBIDDEN_KEYS:
                    continue
                if key == "monitorSetup":
                    value = self._sanitise_monitor_setup(value)
                s[key] = value
            # 3. Replace widgets atomically.
            counter = int(s.get("_widgetIdSeq", 0))
            built = []
            for raw in widgets:
                if not isinstance(raw, dict): continue
                wt = str(raw.get("type") or "")
                if wt not in WIDGET_DEFAULTS:
                    continue
                defaults = WIDGET_DEFAULTS[wt]
                counter += 1
                merged_opts = dict(defaults["options"])
                if isinstance(raw.get("options"), dict):
                    merged_opts.update(raw["options"])
                built.append({
                    "id":      f"w_s{screen}_{counter}",
                    "type":    wt,
                    "x":       defaults["x"] if raw.get("x") is None else int(raw["x"]),
                    "y":       defaults["y"] if raw.get("y") is None else int(raw["y"]),
                    "w":       defaults["w"] if raw.get("w") is None else int(raw["w"]),
                    "h":       defaults["h"] if raw.get("h") is None else int(raw["h"]),
                    "options": merged_opts,
                })
            s["widgets"] = built
            s["_widgetIdSeq"] = counter
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            self._replicate_to_mirrors(screen)
        return snap

    def replace_widgets(self, screen: int, incoming) -> dict | None:
        """v1.2.16: atomically replace the screen's widgets array with
        the bundle-provided list. Each incoming entry must carry a
        `type`; the bridge assigns IDs (so client-side ID collisions
        can't happen) and merges options with the type's defaults the
        same way `add_widget` does. Geometry (x/y/w/h) falls back to
        the type's defaults when missing. Used by Quick Looks apply
        and any future "import preset" flow."""
        if self._block_if_mirror(screen, "widgets-set"): return None
        if not isinstance(incoming, list):
            print("[widgets-set] payload must be a list")
            return None
        def mutate(s):
            built = []
            counter = int(s.get("_widgetIdSeq", 0))
            for raw in incoming:
                if not isinstance(raw, dict): continue
                wt = str(raw.get("type") or "")
                if wt not in WIDGET_DEFAULTS:
                    print(f"[widgets-set] skip unknown type: {wt!r}")
                    continue
                defaults = WIDGET_DEFAULTS[wt]
                counter += 1
                merged_opts = dict(defaults["options"])
                if isinstance(raw.get("options"), dict):
                    merged_opts.update(raw["options"])
                built.append({
                    "id":      f"w_s{screen}_{counter}",
                    "type":    wt,
                    "x":       defaults["x"] if raw.get("x") is None else int(raw["x"]),
                    "y":       defaults["y"] if raw.get("y") is None else int(raw["y"]),
                    "w":       defaults["w"] if raw.get("w") is None else int(raw["w"]),
                    "h":       defaults["h"] if raw.get("h") is None else int(raw["h"]),
                    "options": merged_opts,
                })
            s["widgets"] = built
            s["_widgetIdSeq"] = counter
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            self._replicate_to_mirrors(screen)
        return snap

    def update_widget(self, screen: int, widget_id: str, fields: dict) -> dict | None:
        if self._block_if_mirror(screen, "widget-update"): return None
        # Whitelist mutable fields — never let a wallpaper-page bug bleed
        # arbitrary keys into our config file.
        allowed = {"x", "y", "w", "h", "options"}
        def mutate(s):
            for entry in s.get("widgets", []):
                if entry.get("id") != widget_id:
                    continue
                for k in allowed:
                    if k not in fields:
                        continue
                    if k == "options" and isinstance(fields[k], dict):
                        entry.setdefault("options", {}).update(fields[k])
                    else:
                        entry[k] = fields[k]
                break
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            self._replicate_to_mirrors(screen)
        return snap

    # ----- Preset slots -----

    @staticmethod
    def _capture_state(s: dict) -> dict:
        """Deep copy of everything a preset or the Quick Look undo
        restores. `cycle` carries only its user-config sub-keys, so a
        restore never rewinds the rotation's runtime state."""
        snapshot = {k: copy.deepcopy(s.get(k, DEFAULT_SCREEN_SETTINGS.get(k)))
                    for k in PRESET_SNAPSHOT_KEYS}
        live_cycle = s.get("cycle") or {}
        default_cycle = DEFAULT_SCREEN_SETTINGS["cycle"]
        snapshot["cycle"] = {
            k: copy.deepcopy(live_cycle.get(k, default_cycle.get(k)))
            for k in PRESET_CYCLE_SUBKEYS
        }
        return snapshot

    @staticmethod
    def _restore_state(s: dict, snapshot: dict) -> None:
        """Write a captured state back. Whitelisted keys only, so a
        malformed snapshot cannot sneak other fields into the config."""
        for k in PRESET_SNAPSHOT_KEYS:
            if k in snapshot:
                s[k] = copy.deepcopy(snapshot[k])
        if isinstance(snapshot.get("cycle"), dict):
            s.setdefault("cycle", copy.deepcopy(DEFAULT_SCREEN_SETTINGS["cycle"]))
            for k in PRESET_CYCLE_SUBKEYS:
                if k in snapshot["cycle"]:
                    s["cycle"][k] = snapshot["cycle"][k]

    def undo_quick_look(self, screen: int) -> dict | None:
        """Restore the state saved by the last Quick Look, then forget
        it -- a second click must not bounce between two states."""
        if self._block_if_mirror(screen, "quick-look-undo"): return None
        restored = []
        def mutate(s):
            snap = s.get("lookUndo")
            if not isinstance(snap, dict):
                return
            self._restore_state(s, snap)
            s["lookUndo"] = None
            restored.append(True)
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            self._replicate_to_mirrors(screen)
            print(f"[looks] undo screen={screen} restored={bool(restored)}")
        return snap

    def save_preset(self, screen: int, slot: int,
                    thumbnail: str | None = None) -> dict | None:
        """Capture the screen's current state into preset slot `slot`.
        The snapshot is a deep copy of every PRESET_SNAPSHOT_KEYS value,
        so later mutations to the live settings don't drift into the
        saved slot. `cycle` is special-cased so only the user-config
        sub-keys travel (runtime state stays live). When `thumbnail`
        is supplied (base64 data-URL from the configurator's synthetic
        renderer) it goes alongside the snapshot for the preset-slot
        button to render."""
        if not (0 <= slot < PRESET_SLOTS):
            print(f"[preset] bad slot: {slot}")
            return None
        def mutate(s):
            snapshot = self._capture_state(s)
            if thumbnail:
                snapshot["_thumb"] = thumbnail
            presets = list(s.get("presets") or [None] * PRESET_SLOTS)
            while len(presets) < PRESET_SLOTS:
                presets.append(None)
            presets[slot] = snapshot
            s["presets"] = presets
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            print(f"[preset] saved screen={screen} slot={slot}")
        return snap

    def apply_preset(self, screen: int, slot: int) -> dict | None:
        """Write a saved snapshot back into the screen's live settings.
        Whitelist the keys so a malformed slot can't sneak unexpected
        fields into the config."""
        if not (0 <= slot < PRESET_SLOTS):
            print(f"[preset] bad slot: {slot}")
            return None
        if self._block_if_mirror(screen, "preset-apply"): return None
        with self.config_lock:
            screen_cfg = self.config.get("screens", {}).get(str(screen))
            if not screen_cfg:
                return None
            presets = screen_cfg.get("presets") or []
            if slot >= len(presets) or presets[slot] is None:
                print(f"[preset] empty slot: screen={screen} slot={slot}")
                return None
            snapshot = copy.deepcopy(presets[slot])
        def mutate(s):
            self._restore_state(s, snapshot)
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            self._replicate_to_mirrors(screen)
            print(f"[preset] applied screen={screen} slot={slot}")
        return snap

    def clear_preset(self, screen: int, slot: int) -> dict | None:
        if not (0 <= slot < PRESET_SLOTS):
            return None
        def mutate(s):
            presets = list(s.get("presets") or [None] * PRESET_SLOTS)
            while len(presets) < PRESET_SLOTS:
                presets.append(None)
            presets[slot] = None
            s["presets"] = presets
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            print(f"[preset] cleared screen={screen} slot={slot}")
        return snap

    def set_widgets_locked(self, screen: int, locked: bool) -> dict | None:
        if self._block_if_mirror(screen, "widgets-lock"): return None
        def mutate(s):
            s["widgetsLocked"] = bool(locked)
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            self._replicate_to_mirrors(screen)
        return snap

    # ── Profile rules CRUD ───────────────────────────────────────────────
    def _persist_profiles(self):
        """Save config + push every screen's current settings so any
        connected Configurator tab sees the new profile list (profiles
        ride in the settings payload as a top-level field)."""
        with self.config_lock:
            snapshot = json.loads(json.dumps(self.config))
        try:
            save_config(snapshot)
        except Exception as e:
            print(f"[profiles] save_config failed: {e}")
        # Re-push settings to every active screen so the Configurator
        # picks up the new profiles list on its current WS frame.
        for i in range(N_SCREENS):
            try:
                self.push_settings(i, snapshot["screens"][str(i)])
            except Exception:
                pass

    def add_profile(self, exe: str, label: str | None,
                    screen, preset_slot: int) -> dict | None:
        exe = (exe or "").strip().lower()
        if not exe:
            return None
        try:
            preset_slot = int(preset_slot)
        except (TypeError, ValueError):
            return None
        if not (0 <= preset_slot < PRESET_SLOTS):
            return None
        # Normalise screen target: None / "all" → null (= all screens),
        # otherwise integer 0..N-1.
        if screen in (None, "", "all"):
            screen_val = None
        else:
            try:
                n = int(screen)
                screen_val = n if 0 <= n < N_SCREENS else None
            except (TypeError, ValueError):
                screen_val = None
        rid = f"p_{int(time.time() * 1000) % 10_000_000}"
        rule = {
            "id":         rid,
            "enabled":    True,
            "exe":        exe,
            "label":      (label or "").strip() or exe,
            "screen":     screen_val,
            "presetSlot": preset_slot,
        }
        with self.config_lock:
            self.config.setdefault("profiles", []).append(rule)
        self._persist_profiles()
        return rule

    def update_profile(self, rid: str, fields: dict) -> dict | None:
        allowed = {"enabled", "exe", "label", "screen", "presetSlot"}
        target = None
        with self.config_lock:
            for r in self.config.get("profiles", []):
                if r.get("id") == rid:
                    target = r
                    break
            if target is None:
                return None
            for k, v in fields.items():
                if k not in allowed:
                    continue
                if k == "enabled":
                    target["enabled"] = bool(v)
                elif k == "exe":
                    target["exe"] = str(v or "").strip().lower()
                elif k == "label":
                    target["label"] = str(v or "").strip()
                elif k == "screen":
                    if v in (None, "", "all"):
                        target["screen"] = None
                    else:
                        try:
                            n = int(v)
                            target["screen"] = n if 0 <= n < N_SCREENS else None
                        except (TypeError, ValueError):
                            target["screen"] = None
                elif k == "presetSlot":
                    try:
                        n = int(v)
                        if 0 <= n < PRESET_SLOTS:
                            target["presetSlot"] = n
                    except (TypeError, ValueError):
                        pass
            updated = json.loads(json.dumps(target))
        self._persist_profiles()
        return updated

    def remove_profile(self, rid: str) -> bool:
        with self.config_lock:
            before = list(self.config.get("profiles", []))
            after = [r for r in before if r.get("id") != rid]
            if len(after) == len(before):
                return False
            self.config["profiles"] = after
        # If the removed rule was the currently-active one, ProfileWatcher's
        # next tick (empty match) will revert on its own.
        self._persist_profiles()
        return True
