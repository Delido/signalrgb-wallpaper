"""Settings defaults, key lists and the widget catalogue."""

from __future__ import annotations

import mimetypes

from .version import ENABLE_NOWPLAYING


MAX_SCREEN_INDEX = 7  # generous upper bound; plugin caps at 3 (4 screens)
N_SCREENS = 4

CONFIG_VERSION = 1
DEFAULT_SCREEN_SETTINGS = {
    "bgImage":      "",
    "bgImageUrl":   "",
    "bgFit":        "cover",
    # Pattern scale for the tile / tile-x / tile-y bgFit modes (10-200,
    # percent). 100 = native source size. Ignored when bgFit is
    # cover/contain/fill since those modes already define the
    # background-size implicitly.
    "bgTileScale":  100,
    "bgDim":        0,
    # v2.5.2-beta.1: drop the page's background entirely so nothing sits
    # between the glow and the panel. Built for ambilight setups: the
    # wallpaper is a light source, not a picture.
    #
    # Two things fight that by default. The body paints a radial
    # gradient (#0a0a14 -> #000), which is lighter than black at the
    # centre and visibly greys out a dim glow; and #bg sits at z-index 2,
    # ON TOP of the glow at z-index 1, so any image dilutes it. Users
    # were working around both by uploading a 1x1 transparent PNG.
    "ambientMode":  False,
    "barLayout":    "lay-grid",
    "showBars":     True,
    "glowStrength": 100,
    # v2.5.2-beta.5: actual output brightness, 10-100 %.
    #
    # Distinct from glowStrength despite the similar name: that one
    # scales the BLUR RADIUS (hence the "Spread" label since v2.5.0)
    # and never affected brightness at all. Requested for ambilight
    # setups, where a screen used as a light source beside a film at
    # night wants far less output than it does under music.
    #
    # Floor is 10, not 0: a zero here is indistinguishable from a
    # broken install, and "Hidden (image only)" already exists for
    # switching the glow off deliberately.
    "glowBrightness": 100,
    "gridBlur":     30,
    # v1.2.12: which grid-layout renderer the wallpaper page should
    # use — "dom" (one solid-colour <div> per zone) or "canvas"
    # (single <canvas> + putImageData). v1.5.0-beta switches the
    # default to "canvas" after a real-hardware perf trace from a
    # 5120×1440 user showed the DOM path producing 1.3 M Paint
    # events in 7.8 s (~115 k paints/sec — 3,800+ DIV zones at the
    # broadcast rate). Canvas is one putImageData per frame
    # regardless of grid size, so it scales cleanly with the
    # SignalRGB grid resolution. Users on tiny grids or specific
    # dGPU setups where DOM was cheaper can still flip back in
    # the Configurator's per-screen Glow card.
    #
    # v2.4.6 added a "canvas-prescale" value — larger backing buffer,
    # proportionally smaller CSS blur — on the strength of a -23 %
    # Canvas 2D benchmark. Measured on the real page it made no
    # difference at all (median 5.3 % vs 4.5 %, inside the run-to-run
    # spread), because the shipped blur is a CSS filter on a composited
    # layer and Chromium already downsamples wide radii internally.
    # v2.4.7 removed it again. The grid blur turned out not to cost
    # anything measurable in the first place: switching the whole glow
    # grid off on a 5120×1440 span moved the needle 2.24 % -> 2.42 %,
    # i.e. not at all.
    "gridRenderer": "canvas",
    # v1.2.12: render-rate cap shared by the bridge's outgoing
    # broadcast and the wallpaper page's renderFrame gate. SignalRGB
    # sends UDP at whatever rate it can compute (often 100-200 fps
    # for cheap effects); for a blurred glow layer 30 Hz is
    # perceptually identical to 60 Hz, so capping there saves both
    # halves of the pipeline. Three buckets:
    #   20 → "Performance" — biggest CPU win, slight latency
    #   30 → "Balanced" (default) — visually indistinguishable from
    #        60 Hz on the blurred glow layer
    #   60 → "Quality"     — matches the plugin's typical rate
    "frameRate": 30,
    # v1.6.3-beta: effect-canvas quality bucket. Controls the backing-
    # buffer resolution + DPR of the three full-viewport effect
    # canvases (#ambient-canvas, #pixelfx-canvas, #audioglow-canvas).
    # The v1.6.1-beta GPU sweep dropped DPR to 1 + halved the ambient
    # resolution to reach 0% idle on a 5120×1440 setup — that's the
    # right floor for "I'm idle, don't burn the GPU", but users on
    # heavier hardware want the option to crank the quality back up
    # for active sessions. Three buckets:
    #   "performance" → 0.5× ambient backing, DPR 1, 30 Hz cap.
    #                   Matches v1.6.1-beta's GPU sweep defaults.
    #   "balanced"    → 0.75× ambient backing, DPR 1, 30 Hz.
    #                   Middle ground; softer than performance,
    #                   ~half the GPU of quality.
    #   "quality"     → 1.0× ambient backing, DPR up to 2, 60 Hz.
    #                   Pre-v1.6.1-beta visual fidelity; expect 3-4×
    #                   the GPU of performance on a 5120×1440 surface.
    # Stays "performance" for new installs so the perf-sweep gains
    # don't regress silently when users upgrade.
    "effectQuality": "performance",
    # v1.2.12: glass-tile backdrop-filter quality. Per-widget
    # backdrop-filter is the single most expensive GPU op on the
    # page; the radius cost is quadratic. Three buckets:
    #   • "low"    → backdrop-filter: none + slightly higher alpha
    #     on the bg so the glass shape still reads. Saves the most
    #     GPU; visual is solid-tinted.
    #   • "medium" → backdrop-filter: blur(6px) saturate(140%).
    #     Default. Drops cost ~4× from v1.2.11's 12px while keeping
    #     the glassy feel.
    #   • "high"   → backdrop-filter: blur(12px) saturate(140%).
    #     Restores pre-v1.2.12 quality for users on heavy GPUs.
    # Only applies when a widget is in the Glass tile style.
    "glassQuality": "medium",
    "stripesBlur":  60,
    "barHeight":    38,
    "barWidth":     14,
    "showStatus":   False,
    # Placeable HTML widgets (clock / calendar / weather, more coming).
    # Each entry: {"id":"w_<int>", "type":"clock|calendar|weather",
    #              "x":int, "y":int, "w":int, "h":int,
    #              "options": {…}}. Positions are CSS pixels relative to
    #              the wallpaper page's viewport.
    "widgets":         [],
    # When True the wallpaper renders widgets read-only. When False the
    # wallpaper attaches drag/resize handles (via interact.js) and pushes
    # position updates back over the WS as widget-update messages.
    "widgetsLocked":   True,
    # Optional unified "tile" shell wrapping every widget (post-v1.0
    # design-system refresh). One of "off" | "glass" | "solid" | "clear".
    # Default "off" preserves the v1.0 transparent-overlay look every
    # existing user is already running.
    "widgetTileStyle": "off",
    # v1.6.0-beta: theme palette applied across every widget. Each
    # theme is a set of CSS variables (background, border, primary
    # text, secondary text, accent, font stack) defined under a
    # body.theme-<name> class in wallpaper/index.html. Stacks with
    # widgetTileStyle (style = container chrome; theme = colours +
    # typography). One of:
    #   "default" | "dracula" | "nord" | "tokyo-night" |
    #   "catppuccin" | "solarized" | "vintage-crt" | "light"
    "widgetTheme":     "default",
    # Full-canvas ambient effect (Phase 2). One of:
    #   "off" | "snow" | "rain" | "sparks" | "aurora"
    "ambientEffect":   "off",
    # When True the ambient effect samples the live glow colour and tints
    # particles accordingly (snow → wallpaper-coloured, etc.). Off by default
    # so snow stays white / rain stays bluish.
    "ambientTint":     False,
    # 1..100 — relative particle count / saturation knob.
    "ambientDensity":  60,
    # v2.3.3-beta: when True, the Weather widget's WMO code overrides
    # the ambient preset at runtime — rain code → rain particles, snow
    # code → snow, thunderstorm → storm. The override is presentation-
    # only; ambientEffect (the user's pick) stays untouched and is
    # restored the moment this is flipped back off.
    "weatherReactiveAmbient": False,
    # Cursor / click eye-candy (Phase 4). One of:
    #   "off" | "trail" | "glow" | "ripple" | "all"
    # Position arrives via Lively's livelyCurrentCursorPos callback so the
    # trail works even with click-through enabled; ripples need real clicks
    # (Lively interaction must be on).
    "pixelfx":         "off",
    # v1.6.0-beta: stackable mouse-driven distortion effects, parallel
    # to the existing pixelfx single-select. Array of any of:
    #   "repulsion"       — widgets ease away from the cursor
    #   "chromatic"       — glow zones near the cursor split R/G/B
    #   "spotlight"       — radial cone follows cursor (vignette inverse)
    #   "ripple"          — SVG feDisplacementMap-driven liquid distortion
    # All four can run concurrently — each one is opt-in and uses its
    # own rAF chain or static SVG filter. Empty array = none active.
    "mouseEffects":    [],
    # Parallax 3D — when > 0 the background image translates a fraction
    # of the cursor offset (smooth lerp), creating a fake-depth effect.
    # Value is the maximum displacement in CSS pixels at the cursor's
    # most extreme corner. 0 = off (default). 30 is gentle, 80 is strong.
    "parallax3d":      0,
    # Whole-screen audio-reactive glow layer. Driven by the same FFT data
    # the audio-spectrum widget already drains (Lively's
    # livelyAudioListener / WE's wallpaperRegisterAudioListener).
    # Modes: "off" | "pulse" | "spectrum" | "wave".
    "audioGlow":            "off",
    "audioGlowIntensity":   60,    # 0..100
    "audioGlowTint":        False, # tint with the live glow-feed average
    # Last known viewport reported by the wallpaper page itself (in CSS
    # pixels). The bridge can't ask Windows directly because each page
    # lives on whichever monitor Lively / WE assigns it; the page knows.
    # Used by the configurator's layout-preview to scale to the real
    # screen instead of guessing FullHD. 0 = not yet reported.
    "viewportW":       0,
    "viewportH":       0,
    # Per-screen preset slots. Each slot is either None (empty) or a
    # snapshot dict of every settable screen key (see PRESET_SNAPSHOT_KEYS
    # below). The Configurator surfaces N slot buttons; Save captures the
    # current state, Apply writes the snapshot back into the screen's
    # settings, Clear sets the slot to None.
    "presets":         [None, None, None, None],
    # v2.6.0-beta.2: the state a screen had before the last Quick Look,
    # for "Undo last Quick Look". Deliberately NOT a preset slot: until
    # this, every Quick Look overwrote Preset slot 1, silently replacing
    # whatever the user had saved there -- and any per-app profile
    # pointing at slot 1 then restored the auto-snapshot instead.
    "lookUndo":        None,
    # Mirror mode: when set to another screen index, this screen's settings
    # are kept in lockstep with that screen's. The bridge:
    #   - copies all mirrorable keys from the source on activation
    #   - replicates every per-screen mutation of the source to the mirror
    #   - rejects direct mutations of the mirror (read-only)
    # `None` means "not mirroring". Self-mirror and chains (A→B→C) are
    # rejected at the WS / HTTP entry point.
    "mirrorOf":        None,
    # Auto-cycle through library entries on a schedule. When enabled,
    # CycleScheduler picks the next pool entry every `intervalMin` minutes
    # and applies it as the screen's background via _update_background.
    # `pool` is one of "all" | "pinned"; `order` is "sequential" | "random".
    # `lastApplyMs` / `nextIdx` are managed by the scheduler — exposed in
    # the config so they survive a restart.
    "cycle":           {
        "enabled":     False,
        "intervalMin": 10,
        "pool":        "all",
        "order":       "sequential",
        "lastApplyMs": 0,
        "nextIdx":     0,
    },
    # v1.2.8: Builder Monitor-Setup. Declares how the bridge-reported
    # viewport actually splits into physical monitors so the Builder's
    # Wall + composite-Apply use the right per-tile dimensions.
    #   mode          "single" | "span-h" | "span-v"
    #   orientations  per sub-tile, either "landscape" or "portrait".
    #                 Length always matches mode's tile count (1 for
    #                 single, 2 for span-h/-v). Portrait sub-tiles get
    #                 a 90° CW rotation when composited into the bridge
    #                 slot. Single mode is always landscape (no swap).
    # Editable from the Configurator's screen-popover; Builder reads
    # it via the WS settings push instead of its old localStorage copy.
    "monitorSetup":    {
        "mode":         "single",
        "orientations": ["landscape"],
    },
}

# Keys that get replicated to mirror screens. Per-screen physical
# attributes (viewport, mirrorOf itself) stay independent, otherwise
# the mirror would lose its identity. Presets aren't mirrored because
# they're user-curated per-screen scratch space. `cycle` isn't mirrored
# — only the source's cycle runs; the mirror inherits the resulting
# bgImage change through the existing replication path.
_NON_MIRRORED_KEYS = frozenset({
    "viewportW", "viewportH", "mirrorOf", "presets", "cycle",
    # v2.6.0-beta.2: the Quick Look undo state is per-screen scratch like
    # presets; a mirror cannot run a Quick Look, so it has nothing to undo.
    "lookUndo",
    # monitorSetup describes the *physical* monitor layout per bridge
    # screen — it's a property of the user's hardware, not a display
    # setting. Mirroring would copy the source's span declaration onto
    # the mirror, which has its own physical wiring.
    "monitorSetup",
})

# Keys that get rolled up into a preset snapshot. Excludes anything the
# wallpaper page reports back (viewports), anything transient (locks), and
# the preset list itself (so a preset can't recursively contain its
# siblings).
PRESET_SNAPSHOT_KEYS = (
    "bgImage", "bgImageUrl", "bgFit", "bgTileScale", "bgDim",
    "barLayout", "showBars", "glowStrength", "ambientMode",
    "glowBrightness",
    "gridBlur", "stripesBlur", "barHeight", "barWidth",
    "showStatus",
    "widgets", "widgetTileStyle",
    # v1.6.1-beta R2.2: v1.6 aesthetic settings that the audit caught
    # as silently dropped from save/apply. widgetTheme = palette
    # (Dracula / Nord / CRT / …); mouseEffects = the stackable
    # cursor-driven distortion array (repulsion / chromatic / spotlight
    # / ripple). Older saved presets simply don't carry these keys —
    # apply_preset's `if k in snapshot` guard leaves the live value
    # alone, so existing slots stay valid.
    "widgetTheme", "mouseEffects",
    # v1.6.3-beta hotfix1: effectQuality bucket. Travels with
    # presets so a user's "Cinema preset = Quality" / "Idle preset =
    # Performance" intent survives Save/Apply. frameRate / glassQuality
    # / gridRenderer stay excluded — those are hardware-perf knobs
    # the user picks once for their machine; effectQuality is the
    # aesthetic-perf trade and reasonably scoped per preset.
    "effectQuality",
    "ambientEffect", "ambientTint", "ambientDensity",
    "pixelfx", "parallax3d",
    "audioGlow", "audioGlowIntensity", "audioGlowTint",
)
# v2.5.2-beta.2: the keys a Quick Look owns.
#
# quick_look_apply resets every one of these that the bundle does not
# mention back to its default, so a look defines a complete visual state
# instead of layering on top of whatever the last one left behind.
#
# What is NOT here matters as much as what is:
#   * bg* keys        -- the user's wallpaper survives a look (the
#                        SKIP_BG_KEYS filter in the Configurator makes
#                        the same promise from the other side).
#   * gridRenderer, glassQuality, frameRate -- hardware-perf choices,
#     owned by the user, already in _BUNDLE_FORBIDDEN_KEYS.
#   * widgets, presets, cycle, mirrorOf, monitorSetup -- structural
#     state with its own dispatch paths.
#
# Adding a visual setting to a bundle means adding it here too, or it
# will stick when the user switches away. test_quick_look_reset.py
# fails if a bundle names a key this tuple does not carry.
# Kept to exactly the keys the bundles actually set. Adding one
# "just in case" is not free: it would silently reset a setting the
# user configured and no look ever touches. effectQuality, mouseEffects,
# widgetTheme, barHeight/barWidth and stripesBlur are all in that
# category -- they travel with PRESETS, which is a different thing from
# a Quick Look, and effectQuality in particular is documented as the
# user's own perf trade-off.
QUICK_LOOK_VISUAL_KEYS = (
    "ambientMode",
    "glowStrength", "glowBrightness", "gridBlur",
    "barLayout", "showBars",
    "ambientEffect", "ambientTint", "ambientDensity",
    "pixelfx", "parallax3d",
    "audioGlow", "audioGlowIntensity", "audioGlowTint",
    "widgetTileStyle",
)

# v1.6.1-beta R2.2: user-configuration subset of the `cycle` dict that
# travels with a preset. Runtime state (lastApplyMs, nextIdx) stays
# live across Apply so the rotation keeps its current position
# instead of jumping back to the snapshot's frozen index.
PRESET_CYCLE_SUBKEYS = ("enabled", "intervalMin", "pool", "order")
PRESET_SLOTS = 4

# Server-side schemas for widget option defaults — keep in sync with the
# wallpaper-page renderers. Tray "Add widget" uses these to seed a fresh
# entry; client-side options editor (later) writes back through the same
# WS protocol.
# Each entry: position + size at spawn, the type-specific options blob, and
# a tray-menu label. The wallpaper page mirrors the keys in its WIDGET_REGISTRY
# so the in-page picker and the tray "Add…" submenu both stay in sync.
# v2.6.0: Ring / Bar / Graph looks for the three sensor widgets. Mirrors
# SENSOR_SKIN_LIST in wallpaper/index.html and SENSOR_SKIN_OPTIONS in
# configurator.html; test_sensor_skins.mjs fails if the three drift.
SENSOR_SKINS = [
    {"id": "default", "label": "Classic"},
    {"id": "ring",    "label": "Ring"},
    {"id": "bar",     "label": "Bar"},
    {"id": "graph",   "label": "Graph"},
]

WIDGET_DEFAULTS = {
    "clock": {
        "label":   "Clock",
        "x": 60, "y": 60, "w": 220, "h": 220,
        "options": {"style": "analog", "format24h": True, "tintFromGlow": False},
    },
    "calendar": {
        "label":   "Calendar",
        "x": 60, "y": 320, "w": 260, "h": 240,
        "options": {"tintFromGlow": False, "weekStart": 1},   # 0=Sun, 1=Mon
    },
    "weather": {
        "label":   "Weather",
        "x": 60, "y": 600, "w": 240, "h": 140,
        # v2.3.4-beta: `skin` = "default" picks the redesigned layout
        # that shipped in v2.3.3-beta. "compact" / "hexagon" are the
        # bundled alternates — see WIDGET_REGISTRY.weather.skins in
        # wallpaper/index.html for the actual markup + render fns.
        "options": {"lat": 52.52, "lon": 13.405, "label": "Berlin",
                    "units": "metric", "skin": "default",
                    "tintFromGlow": False},
    },
    "sticky-note": {
        "label":   "Sticky note",
        "x": 340, "y": 60, "w": 220, "h": 180,
        "options": {"text": "Double-click in edit mode to write a note.",
                    "color": "yellow", "tintFromGlow": False},
    },
    "countdown": {
        "label":   "Countdown",
        "x": 340, "y": 280, "w": 240, "h": 140,
        # Target gets seeded by the wallpaper page on first render (we
        # can't sensibly hardcode a date in this Python file). Empty
        # string here means "use today + 30 days as default".
        "options": {"target": "", "label": "Event",
                    "units": "smart", "tintFromGlow": False},
    },
    "picture-frame": {
        "label":   "Picture frame",
        "x": 340, "y": 460, "w": 260, "h": 200,
        "options": {"url": "", "fit": "cover", "rounded": True,
                    "tintFromGlow": False},
    },
    "quote": {
        "label":   "Quote of the day",
        "x": 600, "y": 60,  "w": 320, "h": 180,
        "options": {"source": "quotable", "tintFromGlow": False},
    },
    "cpu-meter": {
        "label":   "CPU meter",
        "x": 600, "y": 260, "w": 200, "h": 140,
        "options": {"tintFromGlow": False},
    },
    "ram-meter": {
        "label":   "RAM meter",
        "x": 600, "y": 420, "w": 200, "h": 140,
        "options": {"tintFromGlow": False},
    },
    "audio-spectrum": {
        "label":   "Audio spectrum",
        "x": 820, "y": 440, "w": 280, "h": 120,
        "options": {"tintFromGlow": False},
    },
    # Generic LibreHardwareMonitor-driven sensor display. Empty
    # sensorPath = blank widget on the wallpaper; user opens the
    # Configurator's options modal to pick a sensor from the dropdown
    # populated by /hwmon/sensors. Decimals defaults to 1 (good for
    # temps in °C and most voltages); explicit label override is empty
    # so the widget falls back to the sensor's leaf-segment as label.
    "hardware-sensor": {
        "label":   "Hardware sensor",
        "x": 600, "y": 580, "w": 220, "h": 140,
        # v2.6.0-beta.2: sensorAuto picks a sensor by meaning (cpu-temp,
        # gpu-temp, gpu-load, liquid-temp, pump) when sensorPath is empty
        # -- how Quick Looks ship sensor widgets without knowing the PC.
        "options": {"sensorPath": "", "sensorAuto": "", "label": "",
                    "decimals": 1, "tintFromGlow": False},
    },
    # Now-playing widget — reads the live media session published by
    # NowPlayingPoller (Windows SMTC). Shows title + artist + a thin
    # progress bar; auto-hides itself when no media session is active.
    "now-playing": {
        "label":   "Now playing",
        "x": 1100, "y": 580, "w": 320, "h": 96,
        "options": {"showProgress": True, "showArtist": True,
                    "tintFromGlow": False},
    },
    # RSS / Atom feed reader. Fetches a user-configured feedUrl every
    # refreshMin minutes inside the wallpaper page (we don't proxy
    # through the bridge — the feed source's CORS / cache headers
    # apply directly). Defaults: empty URL = shows "Click ⚙ to set a
    # feed URL" placeholder; 15-min refresh; 8 visible items.
    "rss": {
        "label":   "RSS feed",
        "x": 1100, "y": 60, "w": 360, "h": 280,
        "options": {"feedUrl": "", "feedTitle": "",
                    "itemCount": 8, "refreshMin": 15,
                    "showDate": True, "tintFromGlow": False},
    },
    # v1.5.0-beta: generic HTTP widget. Polls a user-configured URL
    # every refreshMin minutes, parses JSON if the Content-Type says
    # so (else treats as text), and renders the value via a tiny
    # mustache-flavoured template (`{{path.to.field}}` substitutions).
    # Covers Discord-unread / stock-ticker / RSS-headline /
    # crypto-price / arbitrary REST API with ONE widget type instead
    # of one widget per service. Lives on the wallpaper page (no
    # bridge proxy) — the target's CORS + cache headers apply
    # directly, same as the RSS widget.
    "http": {
        "label":   "Custom HTTP",
        "x": 1100, "y": 360, "w": 360, "h": 160,
        "options": {
            "url":           "",
            "method":        "GET",
            "headers":       "",   # one "Key: value" pair per line
            "title":         "",
            "template":      "{{.}}",
            "refreshMin":    5,
            "tintFromGlow":  False,
        },
    },
}
if not ENABLE_NOWPLAYING:
    WIDGET_DEFAULTS.pop("now-playing", None)
WIDGET_TYPES = list(WIDGET_DEFAULTS.keys())

# Choices that must match the wallpaper HTML / CSS class names.
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".ico"}
# v1.2.6: the /image proxy must also serve the video containers the
# wallpaper page's <video> bg element plays — a video set as a screen
# background lands as screens\screen-N-*.mp4 and the wallpaper page
# routes it through /image?path= just like an image. Pre-v1.2.6 the
# proxy rejected these extensions with 415, so video backgrounds set
# via the Builder / library never actually loaded on the wallpaper.
VIDEO_EXTS = {".mp4", ".webm", ".mov", ".m4v", ".mkv"}
SERVABLE_EXTS = IMAGE_EXTS | VIDEO_EXTS
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("image/webp",   ".webp")
mimetypes.add_type("video/mp4",    ".m4v")
mimetypes.add_type("video/x-matroska", ".mkv")
mimetypes.add_type("video/quicktime",  ".mov")
