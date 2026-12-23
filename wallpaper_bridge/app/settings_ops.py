"""Settings writes: backup, reset, whitelists, mirroring, bridge-wide
settings, WebSocket commands. A mixin of BridgeRuntime."""

from __future__ import annotations

import copy
import json
import os
import secrets
import time

from .automation import HotkeyListener
from .config import config_path, save_config, screens_dir
from .i18n import current_lang, init_language
from .library import _library_rebuild_catalogue, library_dir
from .schema import DEFAULT_SCREEN_SETTINGS, N_SCREENS, _NON_MIRRORED_KEYS
from .win_state import set_autostart


class SettingsOps:
    """Settings writes. Mixed into BridgeRuntime."""


    # ── Backup + Restore ─────────────────────────────────────────────────
    def build_backup_zip(self) -> bytes:
        """Serialise every piece of user state worth re-installing into a
        single ZIP. Three roots:
          • `config.json` at the archive root
          • `library/*` — wallpapers + thumbs + library.json
          • `screens/*` — builder-uploaded backgrounds, one per screen
        Anything else under %LOCALAPPDATA%\\SignalRGBWallpaper is
        regenerated on demand and isn't worth carrying around."""
        import io, zipfile
        buf = io.BytesIO()
        with self.config_lock:
            cfg_snapshot = json.dumps(self.config, indent=2).encode("utf-8")
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("config.json", cfg_snapshot)
            lib = library_dir()
            if lib.exists():
                for p in lib.rglob("*"):
                    if p.is_file():
                        z.write(p, "library/" + p.relative_to(lib).as_posix())
            scr = screens_dir()
            if scr.exists():
                for p in scr.rglob("*"):
                    if p.is_file():
                        z.write(p, "screens/" + p.relative_to(scr).as_posix())
        return buf.getvalue()

    def restore_backup_zip(self, data: bytes) -> dict:
        """Replace the live config + library + screens contents from a
        previously-exported ZIP. Returns a small report dict so the
        caller can surface counts. Destructive: existing library and
        screens files NOT in the ZIP are kept (additive merge for files,
        full replace for config.json) — safer than nuking the folder
        when the user accidentally restores an old backup."""
        import io, zipfile
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile as e:
            raise ValueError(f"not a zip: {e}")
        if "config.json" not in zf.namelist():
            raise ValueError("backup is missing config.json")

        # Validate config.json parses + has the version field we expect.
        with zf.open("config.json") as f:
            cfg_text = f.read().decode("utf-8")
        try:
            new_cfg = json.loads(cfg_text)
        except json.JSONDecodeError as e:
            raise ValueError(f"config.json is not valid JSON: {e}")
        if not isinstance(new_cfg, dict) or "screens" not in new_cfg:
            raise ValueError("config.json is missing required keys")

        # Extract library/* and screens/* into their respective dirs.
        # Path-traversal guard: refuse anything that resolves outside
        # the target folder.
        lib_root = library_dir().resolve()
        scr_root = screens_dir().resolve()
        copied = {"library": 0, "screens": 0}
        for name in zf.namelist():
            if name in ("", "config.json") or name.endswith("/"):
                continue
            parts = name.split("/", 1)
            if len(parts) != 2:
                continue
            head, rel = parts
            if head == "library":
                target = (lib_root / rel).resolve()
                if not str(target).startswith(str(lib_root)):
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(name) as src, open(target, "wb") as dst:
                    dst.write(src.read())
                copied["library"] += 1
            elif head == "screens":
                target = (scr_root / rel).resolve()
                if not str(target).startswith(str(scr_root)):
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(name) as src, open(target, "wb") as dst:
                    dst.write(src.read())
                copied["screens"] += 1

        # Swap the live config in place. Persist + push to all clients.
        with self.config_lock:
            self.config.clear()
            self.config.update(new_cfg)
            snapshot = json.loads(json.dumps(self.config))
        try:
            save_config(snapshot)
        except Exception as e:
            print(f"[restore] save_config failed: {e}")
        # Rebuild library.json from the now-restored disk contents so
        # any catalogue drift gets fixed.
        try:
            _library_rebuild_catalogue(library_dir())
        except Exception as e:
            print(f"[restore] library rebuild failed: {e}")
        # Push every screen's new settings to connected wallpaper pages.
        for i in range(N_SCREENS):
            s = snapshot.get("screens", {}).get(str(i))
            if isinstance(s, dict):
                self.push_settings(i, s)
        return copied

    def reset_screen(self, screen: int) -> dict | None:
        """Reset every mirrorable setting on this screen back to its
        DEFAULT_SCREEN_SETTINGS value. Per-screen physical attributes
        (viewport, mirrorOf, presets) are preserved — the user's
        monitor identity and saved snapshots aren't lost when they
        ask for a clean slate."""
        if self._block_if_mirror(screen, "reset-screen"): return None
        def mutate(s):
            for k, v in DEFAULT_SCREEN_SETTINGS.items():
                if k in _NON_MIRRORED_KEYS:
                    continue
                # Deep-copy mutable defaults so a later mutation doesn't
                # bleed into the global DEFAULT_SCREEN_SETTINGS template.
                s[k] = copy.deepcopy(v)
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            self._replicate_to_mirrors(screen)
            print(f"[reset] screen={screen} restored to defaults")
        return snap

    def reset_all_screens(self) -> int:
        """Reset every screen to defaults, after saving a copy of the
        config next to it.

        v2.4.4-beta.21. reset_screen() has existed for a while but only
        ever applied to one screen, reachable from that screen's own
        card — so recovering from a thoroughly mangled multi-screen
        setup meant repeating it per screen, and there was no single
        "put it back how it was" for someone who had lost track.

        Deliberately narrower than a factory reset: presets, per-app
        profiles, the image library and every bridge-level option
        (language, update checks, OpenRGB/sACN/MQTT) are untouched.
        Those are the things that are laborious to recreate, and none
        of them is what someone means by "the wallpaper looks wrong
        now".

        The backup is a plain copy of config.json rather than a full
        backup ZIP: the ZIP carries the whole image library, which can
        be hundreds of megabytes, and none of it is at risk here.
        Failing to write it does not block the reset — it is a safety
        net, not a precondition — but it is reported either way.
        """
        backup = None
        try:
            src = config_path()
            stamp = time.strftime("%Y%m%d-%H%M%S")
            backup = src.with_name(f"config.before-reset-{stamp}.json")
            with self.config_lock:
                payload = json.dumps(self.config, indent=2)
            backup.write_text(payload, encoding="utf-8")
            print(f"[reset] config backed up to {backup}")
        except Exception as e:
            backup = None
            print(f"[reset] backup failed (continuing anyway): {e}")

        done = 0
        for sc in range(N_SCREENS):
            try:
                # Mirrored screens are skipped by reset_screen itself —
                # resetting one would immediately be overwritten by its
                # source, and _block_if_mirror already says so.
                if self.reset_screen(sc) is not None:
                    done += 1
            except Exception as e:
                print(f"[reset] screen={sc} failed: {e}")
        print(f"[reset] reset {done} screen(s) to defaults")
        return done

    # Keys the wallpaper page / configurator are allowed to set via the
    # generic `setting-update` WS command. Whitelisted so a buggy page
    # can't write arbitrary garbage into config.json — anything not on
    # this list is silently dropped (with a console warning).
    _SETTABLE_SCREEN_KEYS = {
        "bgImage", "bgImageUrl", "bgFit", "bgTileScale", "bgDim",
        "barLayout", "showBars", "glowStrength",
        "gridBlur", "stripesBlur", "barHeight", "barWidth",
        "gridRenderer", "glassQuality", "frameRate", "ambientMode",
        "glowBrightness",
        # v1.6.3-beta: effect-canvas quality bucket (performance /
        # balanced / quality). Controls ambient + pixelfx + audio-glow
        # canvas backing resolution + DPR + frame cap. Missing from
        # the whitelist → wallpaper never sees the user's pick.
        "effectQuality",
        "showStatus",
        "ambientEffect", "ambientTint", "ambientDensity",
        "pixelfx", "parallax3d",
        "audioGlow", "audioGlowIntensity", "audioGlowTint",
        "widgetsLocked", "widgetTileStyle",
        # v1.6.0-beta: theme palette + stackable mouse-distortion
        # effects. Need to be on this whitelist or the Configurator's
        # setting-update messages get silently dropped by
        # update_screen_setting → nothing happens on the wallpaper.
        "widgetTheme", "mouseEffects",
        # Mirror toggle — special-cased in update_screen_setting below
        # because activation copies the source's state onto self.
        "mirrorOf",
        # Auto-cycle settings — partial-merge in _update_cycle below so
        # the configurator can send just `enabled` or `intervalMin`
        # without resetting `lastApplyMs`/`nextIdx`.
        "cycle",
        # v1.2.8: Builder Monitor-Setup. Sanitised in the setter below
        # so a malformed payload can't poison the config.
        "monitorSetup",
    }

    # v1.2.12: keys that are settable via setting-update / monitor-pref
    # paths but should NOT travel inside a Look bundle. A Quick Look
    # captures the *visual* identity of a screen ("Cyberpunk Vibes"); the
    # hardware-perf preferences below are user-owned and survive bundles.
    _BUNDLE_FORBIDDEN_KEYS = frozenset({
        "gridRenderer",
        "glassQuality",
        "frameRate",
    })

    @staticmethod
    def _sanitise_monitor_setup(value):
        """Coerce a Configurator-sent monitorSetup payload into the
        known shape {mode, orientations[]}. Unknown modes fall back
        to "single"; orientations are clipped to the tile count and
        normalised to landscape unless explicitly "portrait"."""
        if not isinstance(value, dict):
            return {"mode": "single", "orientations": ["landscape"]}
        mode = value.get("mode")
        if mode not in ("single", "span-h", "span-v"):
            mode = "single"
        tile_count = 1 if mode == "single" else 2
        raw = value.get("orientations")
        out = []
        if isinstance(raw, list):
            for item in raw:
                out.append("portrait" if item == "portrait" else "landscape")
        # Pad / clip to the mode's tile count.
        while len(out) < tile_count:
            out.append("landscape")
        out = out[:tile_count]
        # Single mode never carries a portrait flag — the tile IS the
        # bridge's reported viewport, no rotation applies.
        if mode == "single":
            out = ["landscape"]
        return {"mode": mode, "orientations": out}

    def _get_mirrors_of(self, source: int) -> list[int]:
        """Return every screen index whose `mirrorOf` currently points
        at `source`. Read-only — used by the propagation paths to know
        where to fan a settings change out to."""
        out = []
        with self.config_lock:
            screens = self.config.get("screens", {})
            for k, s in screens.items():
                try:
                    idx = int(k)
                except ValueError:
                    continue
                if idx == source:
                    continue
                if isinstance(s, dict) and s.get("mirrorOf") == source:
                    out.append(idx)
        return out

    def _is_mirror(self, screen: int) -> bool:
        with self.config_lock:
            s = self.config.get("screens", {}).get(str(screen))
            return bool(isinstance(s, dict) and s.get("mirrorOf") is not None)

    def update_screen_setting(self, screen: int, key: str, value) -> dict | None:
        if key not in self._SETTABLE_SCREEN_KEYS:
            print(f"[settings] ignoring non-whitelisted key: {key!r}")
            return None
        # Mirror toggle has its own path: validate target, copy snapshot,
        # and don't replicate the toggle itself to other screens.
        if key == "mirrorOf":
            return self._set_mirror_of(screen, value)
        # Cycle is a partial-merge to preserve scheduler bookkeeping
        # (lastApplyMs / nextIdx) across config changes.
        if key == "cycle":
            return self._update_cycle(screen, value)
        # monitorSetup gets sanitised before persisting so a malformed
        # payload (wrong mode string, wrong orientation list length)
        # can't poison the config or break the Builder reading it back.
        if key == "monitorSetup":
            value = self._sanitise_monitor_setup(value)
        # Mutations on a mirror are rejected at the bridge as a safety
        # net — the Configurator already disables UI controls, but a
        # stale tab or a future REST client mustn't be able to drift
        # a mirror away from its source.
        # monitorSetup is the one exception: it's in _NON_MIRRORED_KEYS
        # because it describes physical hardware (not display config),
        # so a mirror screen still owns its own layout declaration.
        if key != "monitorSetup" and self._is_mirror(screen):
            print(f"[settings] screen {screen} is a mirror; ignoring {key!r}")
            return None
        def mutate(s):
            s[key] = value
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            if key not in _NON_MIRRORED_KEYS:
                for m in self._get_mirrors_of(screen):
                    msnap = self._mutate_screen(m, lambda s, k=key, v=value: s.__setitem__(k, v))
                    if msnap is not None:
                        self.push_settings(m, msnap)
        return snap

    def _set_mirror_of(self, screen: int, value) -> dict | None:
        """Activate / deactivate Mirror mode on `screen`. Validates the
        target index (no self-mirror, no mirroring an existing mirror),
        then on activation copies every mirrorable key from the source
        into self before flipping the flag."""
        # null / None → deactivate. Just clear the flag; leave the
        # current snapshot in place so the user can resume editing
        # whatever the mirror left behind.
        if value is None or value == "" or value is False:
            def deactivate(s):
                s["mirrorOf"] = None
            snap = self._mutate_screen(screen, deactivate)
            if snap is not None:
                self.push_settings(screen, snap)
            return snap
        try:
            tgt = int(value)
        except (TypeError, ValueError):
            print(f"[mirror] bad target: {value!r}")
            return None
        if not (0 <= tgt < N_SCREENS):
            print(f"[mirror] target {tgt} out of range")
            return None
        if tgt == screen:
            print(f"[mirror] refusing self-mirror on screen {screen}")
            return None
        # Chained mirrors get messy fast (A mirrors B which mirrors C).
        # Reject the inner step so the user has to break the chain first.
        if self._is_mirror(tgt):
            print(f"[mirror] refusing to mirror screen {tgt} (already a mirror)")
            return None
        # Snapshot the source's settable state, then overwrite self with
        # it (minus the per-screen-private keys) and flip the flag.
        with self.config_lock:
            src = self.config.get("screens", {}).get(str(tgt))
            if not isinstance(src, dict):
                return None
            src_copy = json.loads(json.dumps(src))
        def activate(s):
            for k, v in src_copy.items():
                if k in _NON_MIRRORED_KEYS:
                    continue
                s[k] = v
            s["mirrorOf"] = tgt
        snap = self._mutate_screen(screen, activate)
        if snap is not None:
            self.push_settings(screen, snap)
        return snap

    _CYCLE_USER_FIELDS = ("enabled", "intervalMin", "pool", "order")
    # v1.6.1-beta library categories: "backgrounds" picks items
    # flagged Background or Both — Template-only items (Builder
    # source material) stay out of the rotation.
    _CYCLE_ALLOWED_POOLS  = {"all", "pinned", "backgrounds"}
    _CYCLE_ALLOWED_ORDERS = {"sequential", "random"}

    def _update_cycle(self, screen: int, value) -> dict | None:
        """Merge a partial cycle dict into the current settings without
        clobbering the scheduler's own bookkeeping (lastApplyMs,
        nextIdx). Validates pool / order against whitelists so a
        misbehaving client can't write garbage. When the user flips
        enabled on, we reset lastApplyMs to 0 so the very first cycle
        tick triggers immediately rather than waiting a full interval."""
        if not isinstance(value, dict):
            return None
        def mutate(s):
            cur = s.get("cycle") or {}
            if not isinstance(cur, dict):
                cur = {}
            # Start from a fresh deep-copy of defaults to handle older
            # configs that never had cycle at all.
            base = copy.deepcopy(DEFAULT_SCREEN_SETTINGS["cycle"])
            base.update(cur)
            # Only merge user-settable fields; reject anything else.
            was_enabled = bool(base.get("enabled", False))
            for k in self._CYCLE_USER_FIELDS:
                if k not in value:
                    continue
                v = value[k]
                if k == "enabled":
                    base["enabled"] = bool(v)
                elif k == "intervalMin":
                    try:
                        base["intervalMin"] = max(1, min(720, int(v)))
                    except (TypeError, ValueError):
                        pass
                elif k == "pool":
                    if isinstance(v, str) and v in self._CYCLE_ALLOWED_POOLS:
                        base["pool"] = v
                elif k == "order":
                    if isinstance(v, str) and v in self._CYCLE_ALLOWED_ORDERS:
                        base["order"] = v
            # If the user just turned cycling on, kick the first tick
            # immediately by zeroing lastApplyMs.
            if base["enabled"] and not was_enabled:
                base["lastApplyMs"] = 0
            s["cycle"] = base
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
        return snap

    # Whitelist of global (bridge-scoped) keys the Configurator may set via
    # the `bridge-setting-update` WS command. Per-screen keys go through
    # `update_screen_setting` above; this is the global counterpart.
    _SETTABLE_BRIDGE_KEYS = {
        "screenCount", "presetHotkeysEnabled",
        # v1.2.1: tray-Advanced toggles migrated into the Configurator
        # System section. Same persisted keys the tray was already
        # writing — no new defaults / migration needed.
        "fullscreenPause", "updateCheckEnabled", "allowBetas",
        # v1.4.0-beta: whole OpenRGB-output sub-dict travels as a
        # single key. The handler below unpacks + validates the inner
        # leaves so a malformed Configurator push can't poison the
        # config.
        "openrgbOutput",
        # v1.5.0-beta: per-screen source picker + sACN output channel.
        # Both travel as their full sub-dict — same validation pattern
        # as openrgbOutput.
        "sources", "sacnOutput",
        # v1.5.0-beta: MQTT bridge config block.
        "mqttBridge",
        # v1.6.2-beta: OpenRGB-SDK server config block. Carries enabled
        # + host + port + per-screen matrix dims. Without the
        # whitelist entry the WS dispatch above silently drops every
        # setting-update for this key — symptom: clicking the Enabled
        # toggle in the Configurator does nothing.
        "openrgbSdkServer",
        # v2.3.1: bare version string the Configurator writes after
        # dismissing the "What's new" modal. Stored so the modal
        # doesn't re-fire on every Configurator open after the user
        # has seen the current version's notes.
        "lastSeenAppVersion",
        # v2.4.4-beta.19: UI language. The config field and the whole
        # i18n machinery have existed since v1.x, but nothing could
        # write the field — no control in the Configurator, no tray
        # item — so the only way to pick a language was editing
        # config.json by hand. Reported as "es sollte einstellbar sein
        # ob man deutsch oder englisch haben will".
        "language",
        # v2.6.1: HKCU Run key. Not persisted in config — the registry
        # is the source of truth, read back by _get_bridge_state.
        "autostart",
        # v2.7.0-beta.7: "single" (default) | "full" SignalRGB sensor reading.
        "signalrgbSensorMode",
        # v2.7.0-beta.10: hold back glow changes too small to see.
        "glowCoalesce",
    }

    def update_bridge_setting(self, key: str, value):
        """Mutate a top-level (non-per-screen) config field. Currently
        screenCount + presetHotkeysEnabled — the Configurator + tray
        use this to retire the legacy Tk dialog as the sole source
        of those knobs.

        Re-pushes every screen's settings so the live screenCount field
        in the settings payload propagates to all connected pages
        (and the Configurator's screen-count input stays in sync if
        multiple Configurator tabs are open)."""
        if key not in self._SETTABLE_BRIDGE_KEYS:
            print(f"[settings] ignoring non-whitelisted bridge key: {key!r}")
            return
        if key == "screenCount":
            try:
                n = max(1, min(N_SCREENS, int(value)))
            except (TypeError, ValueError):
                print(f"[settings] screenCount value not an int: {value!r}")
                return
            with self.config_lock:
                if self.config.get("screenCount") == n:
                    return
                self.config["screenCount"] = n
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            for s in range(N_SCREENS):
                try:
                    self.push_settings(s, snapshot["screens"][str(s)])
                except Exception as e:
                    print(f"[settings] push after screenCount failed: {e}")
            # v1.6.2-beta: rebuild the SDK-server device list so any
            # connected OpenRGB GUI sees the updated count on next
            # reconnect. replace_devices() drops current clients so
            # they re-enumerate against the fresh descriptor.
            try:
                if getattr(self, "openrgb_sdk", None) is not None:
                    self.openrgb_sdk.reload()
            except Exception as e:
                print(f"[settings] openrgb-sdk reload after screenCount failed: {e}")
            print(f"[settings] screenCount -> {n}")
        elif key == "presetHotkeysEnabled":
            enabled = bool(value)
            with self.config_lock:
                if bool(self.config.get("presetHotkeysEnabled", False)) == enabled:
                    return
                self.config["presetHotkeysEnabled"] = enabled
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            # Spin the listener up or down to match. New listener
            # instance after a stop so the daemon thread can fully
            # terminate before we re-register the hotkeys.
            if enabled:
                if not self.hotkey_listener.is_running():
                    self.hotkey_listener.start()
            else:
                self.hotkey_listener.stop()
                self.hotkey_listener = HotkeyListener(self)
            print(f"[settings] presetHotkeysEnabled -> {enabled}")
        elif key == "glowCoalesce":
            on = bool(value)
            with self.config_lock:
                if (self.config.get("glowCoalesce", True) is not False) == on:
                    return
                self.config["glowCoalesce"] = on
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            if self.broadcaster:
                self.broadcaster.coalesce_small_changes = on
            for s in range(N_SCREENS):
                try:
                    self.push_settings(s, snapshot["screens"][str(s)])
                except Exception:
                    pass
            print(f"[settings] glowCoalesce -> {on}")
        elif key == "signalrgbSensorMode":
            mode = str(value or "single")
            if mode not in ("single", "full"):
                return
            with self.config_lock:
                if str(self.config.get("signalrgbSensorMode") or "single") == mode:
                    return
                self.config["signalrgbSensorMode"] = mode
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            for s in range(N_SCREENS):
                try:
                    self.push_settings(s, snapshot["screens"][str(s)])
                except Exception:
                    pass
            print(f"[settings] signalrgbSensorMode -> {mode}")
        elif key == "autostart":
            ok = set_autostart(bool(value))
            print(f"[settings] autostart -> {bool(value)} ({'ok' if ok else 'failed'})")
            # Re-push either way: on failure the toggle snaps back to
            # the real registry state.
            for s in range(N_SCREENS):
                try:
                    self.push_settings(s, self.get_settings(s))
                except Exception:
                    pass
        elif key == "lastSeenAppVersion":
            # v2.3.1: the Configurator writes APP_VERSION here after
            # dismissing the "What's new" modal so it doesn't re-fire
            # on the next page load. Just persist — no side effects.
            v = str(value or "").strip()
            with self.config_lock:
                if str(self.config.get("lastSeenAppVersion", "")) == v:
                    return
                self.config["lastSeenAppVersion"] = v
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            print(f"[settings] lastSeenAppVersion -> {v!r}")
        elif key == "language":
            # "auto" follows the OS; "en"/"de" pin it. Anything else is
            # dropped rather than persisted, so a malformed push cannot
            # leave the UI in a language with no translation table.
            lang = str(value or "auto").lower()
            if lang not in ("auto", "en", "de"):
                print(f"[settings] language value not recognised: {value!r}")
                return
            with self.config_lock:
                if self.config.get("language") == lang:
                    return
                self.config["language"] = lang
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            # Re-resolve immediately: _CURRENT_LANG drives tray labels,
            # the standby card and every t() call server-side, and a
            # restart to apply a language change would be absurd.
            init_language(snapshot)
            # Push settings so every open Configurator and wallpaper
            # page picks up the new language field on the same message
            # they already listen to.
            for sc in range(N_SCREENS):
                try:
                    self.push_settings(sc, snapshot["screens"][str(sc)])
                except Exception:
                    pass
            print(f"[settings] language -> {lang} (resolved: {current_lang()})")
        elif key in ("fullscreenPause", "updateCheckEnabled", "allowBetas"):
            # Plain boolean settings the bridge consumes elsewhere
            # (fullscreen-watcher reads fullscreenPause every poll;
            # UpdateChecker reads updateCheckEnabled + allowBetas
            # before each scheduled check). No side-effects beyond
            # persisting + re-broadcasting — the consumer threads
            # pick up the change on their next iteration.
            enabled = bool(value)
            with self.config_lock:
                if bool(self.config.get(key, False)) == enabled:
                    return
                self.config[key] = enabled
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            # No screen-settings push needed — these are bridge-global.
            # The tray menu's checkbox state is re-read lazily on next
            # menu render so it stays in sync too.
            print(f"[settings] {key} -> {enabled}")
        elif key == "openrgbOutput":
            # v1.4.0-beta: validate + persist the OpenRGB output sub-
            # dict. The Configurator sends the whole block on every
            # toggle; we sanitise each leaf before commit so a typo'd
            # port can't disable the worker via TypeError later.
            if not isinstance(value, dict):
                print(f"[settings] openrgbOutput value not a dict: {type(value).__name__}")
                return
            try:
                # v1.5.0-beta spatial mapping: each device's normalised
                # (x, y) is validated + clamped here so a typo from
                # the Configurator can't push out-of-range floats into
                # the sampler.
                raw_mapping = value.get("deviceMapping") or {}
                if not isinstance(raw_mapping, dict):
                    raw_mapping = {}
                cleaned_mapping: dict[str, dict] = {}
                for dk, dv in raw_mapping.items():
                    try:
                        did = int(dk)
                        if not isinstance(dv, dict):
                            continue
                        x = max(0.0, min(1.0, float(dv.get("x", 0.5))))
                        y = max(0.0, min(1.0, float(dv.get("y", 0.5))))
                        entry: dict = {
                            "x": round(x, 4), "y": round(y, 4),
                        }
                        # v1.5.0-beta strip mode: optional line mapping.
                        # Recognised when `mode == "line"` AND both x2,
                        # y2 are present. Anything else collapses back to
                        # the v1.4-compatible point mode (single sample
                        # replicated across all LEDs).
                        mode = dv.get("mode")
                        if mode == "line" and "x2" in dv and "y2" in dv:
                            try:
                                x2 = max(0.0, min(1.0, float(dv["x2"])))
                                y2 = max(0.0, min(1.0, float(dv["y2"])))
                                entry["mode"] = "line"
                                entry["x2"] = round(x2, 4)
                                entry["y2"] = round(y2, 4)
                            except (TypeError, ValueError):
                                pass
                        cleaned_mapping[str(did)] = entry
                    except (TypeError, ValueError):
                        continue
                cleaned = {
                    "enabled":       bool(value.get("enabled", False)),
                    "host":          str(value.get("host") or "127.0.0.1")[:128],
                    "port":          max(1, min(65535, int(value.get("port") or 6742))),
                    "sourceScreen":  max(0, min(N_SCREENS - 1,
                                        int(value.get("sourceScreen") or 0))),
                    "deviceMapping": cleaned_mapping,
                }
            except (TypeError, ValueError) as e:
                print(f"[settings] openrgbOutput malformed: {e}")
                return
            with self.config_lock:
                prev = self.config.get("openrgbOutput") or {}
                if dict(prev) == cleaned:
                    return
                self.config["openrgbOutput"] = cleaned
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            # OpenRgbOutputManager re-reads its config each loop
            # iteration — no explicit kick needed; an enabled flip
            # is picked up within one second.
            print(f"[settings] openrgbOutput -> {cleaned}")
        elif key == "openrgbSdkServer":
            # v1.6.2-beta: SDK-server config. Same validate-and-persist
            # pattern as openrgbOutput; reload() is explicit because
            # the server lifecycle (TCP listen socket) needs to bind
            # to the new port immediately on enabled flip rather than
            # waiting for the next poll cycle.
            if not isinstance(value, dict):
                print(f"[settings] openrgbSdkServer value not a dict: "
                      f"{type(value).__name__}")
                return
            try:
                raw_matrix = value.get("matrix") or {}
                if not isinstance(raw_matrix, dict):
                    raw_matrix = {}
                cleaned_matrix: dict[str, list[int]] = {}
                for n in range(N_SCREENS):
                    m = raw_matrix.get(str(n)) or [32, 16]
                    if (not isinstance(m, (list, tuple)) or len(m) != 2
                            or not all(isinstance(v, int) and v > 0
                                        for v in m)):
                        m = [32, 16]
                    # Clamp to a sane range — matrix_size on the wire
                    # is uint16 (max 65535), and we encode 4 bytes per
                    # cell + 8-byte header, so absolute ceiling is
                    # ~16k cells. Pick 256×256 as a generous cap.
                    cleaned_matrix[str(n)] = [
                        max(1, min(256, int(m[0]))),
                        max(1, min(256, int(m[1]))),
                    ]
                cleaned = {
                    "enabled": bool(value.get("enabled", False)),
                    "host":    str(value.get("host") or "0.0.0.0")[:128],
                    "port":    max(1, min(65535,
                                int(value.get("port") or 6743))),
                    "matrix":  cleaned_matrix,
                }
            except (TypeError, ValueError) as e:
                print(f"[settings] openrgbSdkServer malformed: {e}")
                return
            with self.config_lock:
                prev = self.config.get("openrgbSdkServer") or {}
                if dict(prev) == cleaned:
                    return
                self.config["openrgbSdkServer"] = cleaned
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            # Explicit reload — the server's listen socket needs to
            # rebind / shut down based on the new enabled/port/matrix.
            try:
                if getattr(self, "openrgb_sdk", None) is not None:
                    self.openrgb_sdk.reload()
            except Exception as e:
                print(f"[settings] openrgb-sdk reload failed: {e}")
            print(f"[settings] openrgbSdkServer -> {cleaned}")
        elif key == "sources":
            # v1.5.0-beta: per-screen source picker. The Configurator
            # sends the whole `{screen_idx: {type, …}}` block on every
            # change; we validate per leaf so a typo can't poison the
            # routing table. Recognised types: signalrgb (default),
            # openrgb, sacn. Unknown types fall back to signalrgb.
            if not isinstance(value, dict):
                print(f"[settings] sources value not a dict: {type(value).__name__}")
                return
            cleaned: dict = {}
            for n in range(N_SCREENS):
                raw = value.get(str(n)) or value.get(n) or {}
                if not isinstance(raw, dict):
                    raw = {}
                t = raw.get("type") or "signalrgb"
                # v1.6.2-beta: "openrgb-sdk" added as a valid type so
                # users can route a screen's colour feed to the
                # SDK-server channel from the Configurator.
                if t not in ("signalrgb", "openrgb", "sacn", "openrgb-sdk"):
                    t = "signalrgb"
                entry = {"type": t}
                if t == "openrgb":
                    try:
                        entry["host"] = str(raw.get("host") or "127.0.0.1")[:128]
                        entry["port"] = max(1, min(65535, int(raw.get("port") or 6742)))
                        entry["deviceIndex"] = max(0, int(raw.get("deviceIndex") or 0))
                    except (TypeError, ValueError):
                        entry = {"type": "signalrgb"}
                elif t == "sacn":
                    try:
                        u = int(raw.get("universe") or 1)
                    except (TypeError, ValueError):
                        u = 1
                    entry["universe"] = max(1, min(63999, u))
                # openrgb-sdk has no per-screen extras — the server is
                # configured globally under config.openrgbSdkServer.
                cleaned[str(n)] = entry
            with self.config_lock:
                prev = self.config.get("sources") or {}
                if dict(prev) == cleaned:
                    return
                self.config["sources"] = cleaned
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            print(f"[settings] sources -> {cleaned}")
        elif key == "sacnOutput":
            # v1.5.0-beta: sACN output config block. Same shape-tolerant
            # pattern as openrgbOutput.
            if not isinstance(value, dict):
                print(f"[settings] sacnOutput value not a dict: {type(value).__name__}")
                return
            try:
                dest = str(value.get("destination") or "multicast")
                if dest not in ("multicast", "unicast"):
                    dest = "multicast"
                universes_in = value.get("universes") or {}
                if not isinstance(universes_in, dict):
                    universes_in = {}
                universes: dict[str, int] = {}
                for n in range(N_SCREENS):
                    try:
                        u = int(universes_in.get(str(n))
                                or universes_in.get(n)
                                or (n + 1))
                    except (TypeError, ValueError):
                        u = n + 1
                    universes[str(n)] = max(1, min(63999, u))
                cleaned = {
                    "enabled":     bool(value.get("enabled", False)),
                    "destination": dest,
                    "unicastHost": str(value.get("unicastHost") or "")[:128],
                    "priority":    max(0, min(200, int(value.get("priority") or 100))),
                    "universes":   universes,
                }
            except (TypeError, ValueError) as e:
                print(f"[settings] sacnOutput malformed: {e}")
                return
            with self.config_lock:
                prev = self.config.get("sacnOutput") or {}
                if dict(prev) == cleaned:
                    return
                self.config["sacnOutput"] = cleaned
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            print(f"[settings] sacnOutput -> {cleaned}")
        elif key == "mqttBridge":
            # v1.5.0-beta MQTT bridge — same shape-tolerant validation.
            if not isinstance(value, dict):
                print(f"[settings] mqttBridge value not a dict: {type(value).__name__}")
                return
            # Preserve the saved password when the incoming value is
            # the redacted sentinel ("***") — the Configurator never
            # sees the real password, so a settings-update that keeps
            # the field unchanged shouldn't wipe it.
            with self.config_lock:
                prev_pwd = str((self.config.get("mqttBridge") or {})
                                .get("password") or "")
            try:
                incoming_pwd = str(value.get("password") or "")
                if incoming_pwd in ("***", ""):
                    incoming_pwd = prev_pwd
                cleaned = {
                    "enabled":         bool(value.get("enabled", False)),
                    "host":            str(value.get("host") or "localhost")[:128],
                    "port":            max(1, min(65535, int(value.get("port") or 1883))),
                    "username":        str(value.get("username") or "")[:128],
                    "password":        incoming_pwd[:256],
                    "clientId":        str(value.get("clientId") or "signalrgb-wallpaper")[:64],
                    "topicPrefix":     str(value.get("topicPrefix") or "signalrgb-wallpaper")[:64],
                    "discoveryPrefix": str(value.get("discoveryPrefix")
                                            if value.get("discoveryPrefix") is not None
                                            else "homeassistant")[:64],
                }
            except (TypeError, ValueError) as e:
                print(f"[settings] mqttBridge malformed: {e}")
                return
            with self.config_lock:
                prev = self.config.get("mqttBridge") or {}
                if dict(prev) == cleaned:
                    return
                self.config["mqttBridge"] = cleaned
                snapshot = json.loads(json.dumps(self.config))
            try:
                save_config(snapshot)
            except Exception as e:
                print(f"[settings] save_config failed: {e}")
            print(f"[settings] mqttBridge -> {dict(cleaned, password='***')}")

    def _on_widget_command(self, screen: int, msg: dict):
        """Asyncio-thread callback bridging Broadcaster→BridgeRuntime. We
        defer the actual persistence + rebroadcast to a thread so the WS
        read loop never blocks on the config-file write."""
        def run():
            t = msg.get("type")
            if   t == "widget-update":
                fields = {k: msg[k] for k in ("x", "y", "w", "h", "options") if k in msg}
                self.update_widget(screen, str(msg.get("id", "")), fields)
            elif t == "widget-add":
                # widget-add gained optional x/y/w/h/options fields in
                # v1.2-dev for the Quick Looks bundle-apply path —
                # otherwise applying a 5-widget bundle would require
                # an add-then-update round-trip per widget. Existing
                # callers (the "Add widget" button) just pass
                # widgetType; backwards-compatible.
                self.add_widget(
                    screen,
                    str(msg.get("widgetType", "")),
                    x=msg.get("x"), y=msg.get("y"),
                    w=msg.get("w"), h=msg.get("h"),
                    options=msg.get("options"),
                )
            elif t == "widget-remove":
                self.remove_widget(screen, str(msg.get("id", "")))
            elif t == "widgets-set":
                # v1.2.16: atomic widget-array replace for Quick Looks.
                # Pre-v1.2.16 applyLookBundle did widget-remove × N
                # followed by widget-add × M as separate WS messages;
                # _on_widget_command spawns a worker thread per message
                # so the operations raced and bundle widgets ended up
                # interleaved with the old set. widgets-set wipes +
                # appends inside one mutate(s) call under the config
                # lock — no race.
                self.replace_widgets(screen, msg.get("widgets") or [])
            elif t == "quick-look-apply":
                # v1.2.16: all-in-one atomic Quick Look apply. Snapshot
                # the current state to a preset slot, replace widgets,
                # and set the bundle's non-widget settings — all under
                # one config_lock acquire so the auto-snapshot
                # captures the pre-bundle state regardless of which
                # threads race in. Earlier versions queued these as
                # three separate WS messages whose worker threads
                # raced.
                self.quick_look_apply(
                    screen,
                    undo_snapshot=bool(msg.get("undoSnapshot", True)),
                    settings=msg.get("settings") or {},
                    widgets=msg.get("widgets") or [],
                )
            elif t == "quick-look-undo":
                self.undo_quick_look(screen)
            elif t == "widgets-lock":
                self.set_widgets_locked(screen, bool(msg.get("locked", True)))
            elif t == "setting-update":
                self.update_screen_setting(screen, str(msg.get("key", "")),
                                           msg.get("value"))
            elif t == "bridge-setting-update":
                self.update_bridge_setting(str(msg.get("key", "")),
                                           msg.get("value"))
            elif t == "system-action":
                # v1.2.1: Configurator System-section trigger for
                # the maintenance commands the tray's Advanced
                # submenu used to own. Whitelisted action → tray
                # method, so the same code paths run regardless of
                # entry point. tray is set by main() after both
                # bridge + tray exist; bail silently if not yet
                # ready (shouldn't happen in practice).
                action = str(msg.get("action", ""))
                # v1.5.0-beta: bridge-runtime actions (token regen,
                # plugin rescan, open plugins folder) live OUTSIDE
                # the tray namespace because they touch
                # config/registry state directly.
                if action == "reset-all-screens":
                    self.reset_all_screens()
                elif action == "regenerate-api-token":
                    new_tok = secrets.token_urlsafe(32)
                    with self.config_lock:
                        self.config["apiToken"] = new_tok
                        snap = json.loads(json.dumps(self.config))
                    try: save_config(snap)
                    except Exception as e:
                        print(f"[system-action] save_config failed: {e}")
                    # Push the fresh token to every connected client
                    # so the Configurator's display updates without
                    # waiting for the next periodic settings round.
                    for s in range(N_SCREENS):
                        try:
                            self.push_settings(s, self.get_settings(s))
                        except Exception:
                            pass
                    print(f"[system-action] API token regenerated")
                elif action == "rescan-plugins":
                    reg = getattr(self.broadcaster, "plugin_registry", None)
                    if reg is not None:
                        try:
                            reg.rescan()
                        except Exception as e:
                            print(f"[system-action] rescan-plugins failed: {e}")
                    for s in range(N_SCREENS):
                        try:
                            self.push_settings(s, self.get_settings(s))
                        except Exception:
                            pass
                    print(f"[system-action] plugins rescanned")
                elif action == "open-plugins-folder":
                    reg = getattr(self.broadcaster, "plugin_registry", None)
                    folder = str(reg.root) if reg else ""
                    if folder:
                        try:
                            os.makedirs(folder, exist_ok=True)
                            os.startfile(folder)
                        except Exception as e:
                            print(f"[system-action] open plugins: {e}")
                elif self.tray is None:
                    print(f"[system-action] tray not wired up — dropping {action!r}")
                else:
                    handler = {
                        "reload-config":     self.tray._reload_config,
                        "reload-wallpapers": self.tray._reload_wallpapers,
                        "reimport-bundles":  self.tray._reimport_bundles,
                        "check-updates-now": self.tray._check_updates_now,
                        "open-releases":     self.tray._open_update_page,
                        # v1.2.13: opens %LOCALAPPDATA%\SignalRGBWallpaper\library
                        # in Explorer so the user can drop several images at
                        # once / cleanup / inspect — same handler the tray
                        # menu uses but routed through the WS so a button
                        # in the Configurator can trigger it.
                        "open-library-folder": self.tray._open_library_folder,
                    }.get(action)
                    if handler is None:
                        print(f"[system-action] unknown action: {action!r}")
                    else:
                        try:
                            handler(None, None)
                            print(f"[system-action] dispatched {action}")
                        except Exception as e:
                            print(f"[system-action] {action} failed: {e}")
            elif t == "viewport":
                self.update_viewport(screen, msg.get("w"), msg.get("h"))
            elif t == "preset-save":
                thumb = msg.get("thumbnail")
                if not isinstance(thumb, str):
                    thumb = None
                self.save_preset(screen, int(msg.get("slot", -1)),
                                 thumbnail=thumb)
            elif t == "preset-apply":
                self.apply_preset(screen, int(msg.get("slot", -1)))
            elif t == "preset-clear":
                self.clear_preset(screen, int(msg.get("slot", -1)))
            elif t == "screen-reset":
                self.reset_screen(screen)
            elif t == "profile-add":
                self.add_profile(
                    exe        = str(msg.get("exe", "")),
                    label      = msg.get("label"),
                    screen     = msg.get("screen"),
                    preset_slot= int(msg.get("presetSlot", 0)))
            elif t == "profile-update":
                rid = str(msg.get("id", ""))
                if rid:
                    fields = {k: msg[k] for k in
                              ("enabled", "exe", "label", "screen", "presetSlot")
                              if k in msg}
                    self.update_profile(rid, fields)
            elif t == "profile-remove":
                rid = str(msg.get("id", ""))
                if rid:
                    self.remove_profile(rid)
        # v1.2.8: previously this spawned a fresh OS thread per WS
        # command. Builder per-tile drag + Quick Looks fire 60-100
        # widget-update messages per drag and Configurator sliders
        # likewise stream setting-update at high rate — over a 12 h
        # session that meant thousands of thread spawns. Windows
        # commits thread stack pages lazily but the high-water marks
        # accumulate in the process commit charge even after the
        # threads exit, plus each thread's run() closure pinned the
        # message dict + _mutate_screen's deep-copied config in heap
        # until the disk write completed. Submitting to the loop's
        # default ThreadPoolExecutor (~32 workers, recycled) keeps
        # the off-loop file-write isolation but caps thread count.
        self.loop.run_in_executor(None, run)
