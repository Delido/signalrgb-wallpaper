// Widget catalogue and Quick Looks.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Widget catalog — label + icon SVG + option schema per type.
// Mirrors WIDGET_DEFAULTS in bridge.py and WIDGET_REGISTRY in the wallpaper
// page. Adding a new widget = one entry here + matching ones server-side
// and on the wallpaper page.
// ─────────────────────────────────────────────────────────────────────────────

// ─────────────────────────────────────────────────────────────────────────────
// Quick Looks (v1.2-dev) — pre-built screen configurations
//
// Each bundle is { settings: {...}, widgets: [...] }:
//   • settings    flat key-value pairs that map to setting-update WS msgs
//   • widgets     the new widget list (existing widgets removed first)
//   • tint        a representative colour for the card thumbnail (CSS rgb)
//
// Applying a bundle is a multi-message WS burst (one per setting key,
// one widget-remove per existing widget, one widget-add per bundle
// widget). The bridge processes these in order; the wallpaper page
// repaints after each setting change. UX-wise this means the user
// sees the wallpaper morph into the new look over ~1s — intentional;
// makes the "what's changing" obvious.
// ─────────────────────────────────────────────────────────────────────────────

// v2.3.13-beta: every bundle now carries i18n keys (`nameKey`,
// `descKey`) — renderLookBundles pipes them through `t()` so the
// tiles follow the active language. The literal `name` / `desc`
// fields remain as last-resort fallbacks if a translation row is
// missing.
const LOOK_BUNDLES = [
  {
    id: "cyberpunk",
    nameKey: "looks.cyberpunk.name",
    descKey: "looks.cyberpunk.desc",
    name: "Cyberpunk Streamer",
    desc: "Neon-cyan glow, constellation effect, glass widgets, big now-playing + minimal clock. Built for late-night streaming.",
    tint: "rgb(20, 220, 220)",
    // v1.2.12: bg-related keys removed from all bundles. applyLookBundle
    // skips them so the user's current wallpaper stays put; carrying
    // dead keys here is just clutter.
    settings: {
      glowStrength:    100,
      barLayout:       "lay-grid",
      showBars:        true,
      ambientEffect:   "constellation",
      ambientTint:     true,
      ambientDensity:  70,
      audioGlow:       "spectrum",
      audioGlowIntensity: 60,
      audioGlowTint:   true,
      widgetTileStyle: "glass",
      parallax3d:      15,
    },
    widgets: [
      // v1.2.13: clock loses the header strip. A 26px header inside a
      // 200×200 square squashes the analog face to a 200×174 oval.
      // Header off keeps the circle round.
      { type: "clock",       x:   50, y:   50, w: 200, h: 200,
        options: { style: "analog", format24h: true, tintFromGlow: true, showHeader: false } },
      { type: "now-playing", x:   50, y:  280, w: 380, h: 130,
        options: { tintFromGlow: true, showProgress: true, showHeader: true } },
      { type: "cpu-meter",   x:   50, y:  430, w: 180, h: 100,
        options: { tintFromGlow: true, showHeader: true } },
      { type: "ram-meter",   x:  250, y:  430, w: 180, h: 100,
        options: { tintFromGlow: true, showHeader: true } },
    ],
  },
  {
    id: "minimal",
    nameKey: "looks.minimal.name",
    descKey: "looks.minimal.desc",
    name: "Minimal Productivity",
    desc: "No effects, just clock + calendar + sticky note. The wallpaper-disappears-and-you-just-see-content look.",
    tint: "rgb(80, 80, 90)",
    settings: {
      glowStrength:    30,
      showBars:        false,
      ambientEffect:   "off",
      audioGlow:       "off",
      widgetTileStyle: "clear",
      parallax3d:      0,
    },
    widgets: [
      { type: "clock",        x:   50, y:   50, w: 280, h: 100,
        options: { style: "digital", format24h: true, showHeader: false, textScale: 1.5 } },
      { type: "calendar",     x:   50, y:  170, w: 280, h: 220,
        options: { weekStart: 1, showHeader: true } },
      { type: "sticky-note",  x:   50, y:  410, w: 280, h: 160,
        options: { text: "Today:\n• ", color: "yellow", showHeader: false } },
    ],
  },
  {
    id: "gaming",
    nameKey: "looks.gaming.name",
    descKey: "looks.gaming.desc",
    name: "Gaming",
    desc: "Vortex effect, only CPU/GPU/RAM meters in the corner. Stays out of the way of the game.",
    tint: "rgb(255, 80, 60)",
    settings: {
      glowStrength:    100,
      barLayout:       "lay-grid",
      showBars:        true,
      ambientEffect:   "vortex",
      ambientTint:     true,
      ambientDensity:  50,
      audioGlow:       "off",
      widgetTileStyle: "solid",
      parallax3d:      25,
    },
    // v1.2.12: meters moved from x=1700 (1920px-assumption, off-screen
    // on portrait or sub-FHD setups) to the top-left corner. Users on
    // wider screens can drag them right via the unlock-and-edit flow;
    // the bundle's job is to land somewhere visible on every screen.
    widgets: [
      { type: "cpu-meter",        x:  50, y:  50, w: 200, h: 90,
        options: { tintFromGlow: true, showHeader: true, textScale: 0.75 } },
      { type: "ram-meter",        x:  50, y: 150, w: 200, h: 90,
        options: { tintFromGlow: true, showHeader: true, textScale: 0.75 } },
      { type: "hardware-sensor",  x:  50, y: 250, w: 200, h: 90,
        options: { sensorPath: "", label: "GPU temp", decimals: 0,
                   tintFromGlow: true, showHeader: true, textScale: 0.75 } },
    ],
  },
  {
    id: "music",
    nameKey: "looks.music.name",
    descKey: "looks.music.desc",
    name: "Music Studio",
    desc: "Full-screen audio-reactive waveform, big now-playing + audio-spectrum widget. Made for headphones-on producers.",
    tint: "rgb(140, 100, 255)",
    settings: {
      glowStrength:    80,
      barLayout:       "lay-grid",
      showBars:        true,
      ambientEffect:   "waves",
      ambientTint:     true,
      ambientDensity:  50,
      audioGlow:       "waveform",
      audioGlowIntensity: 70,
      audioGlowTint:   true,
      widgetTileStyle: "glass",
      parallax3d:      0,
    },
    widgets: [
      { type: "now-playing",     x:   50, y:   50, w: 500, h: 150,
        options: { tintFromGlow: true, showProgress: true, showArtist: true,
                   showHeader: true, textScale: 1.25 } },
      { type: "audio-spectrum",  x:   50, y:  220, w: 500, h: 200,
        options: { tintFromGlow: true, showHeader: false } },
    ],
  },
  {
    id: "holiday",
    nameKey: "looks.holiday.name",
    descKey: "looks.holiday.desc",
    name: "Holiday Vibes",
    desc: "Snow + fireflies + just a clock. For end-of-year cozy mode.",
    tint: "rgb(220, 200, 100)",
    settings: {
      glowStrength:    60,
      barLayout:       "lay-grid",
      showBars:        true,
      ambientEffect:   "snow",
      ambientTint:     false,
      ambientDensity:  80,
      audioGlow:       "off",
      widgetTileStyle: "glass",
      parallax3d:      10,
    },
    widgets: [
      { type: "clock",     x:  120, y:  100, w: 320, h: 320,
        options: { style: "analog", format24h: false, tintFromGlow: false,
                   showHeader: false, textScale: 1.0 } },
    ],
  },
  // ── v1.2.3 bundles ──────────────────────────────────────────────────────
  // Home-office and news-junkie pre-builts that take advantage of the new
  // RSS widget (added in v1.2.1) — gives the bundle gallery a reason for
  // someone with an RSS-reading habit to glance at it.
  {
    id: "news",
    nameKey: "looks.news.name",
    descKey: "looks.news.desc",
    name: "News Desk",
    desc: "Aurora ambient + RSS feed + clock + weather, glass tile shell. Drop-in dashboard for the always-on second monitor.",
    tint: "rgb(110, 200, 255)",
    settings: {
      glowStrength:    50,
      barLayout:       "lay-grid",
      showBars:        true,
      ambientEffect:   "aurora",
      ambientTint:     true,
      ambientDensity:  40,
      audioGlow:       "off",
      widgetTileStyle: "glass",
      parallax3d:      0,
    },
    widgets: [
      { type: "clock",       x:   50, y:   50, w: 260, h:  90,
        options: { style: "digital", format24h: true, tintFromGlow: true,
                   showHeader: false, textScale: 1.2 } },
      { type: "weather",     x:  330, y:   50, w: 260, h:  90,
        options: { units: "metric", tintFromGlow: true, showHeader: true } },
      { type: "rss",         x:   50, y:  160, w: 540, h: 420,
        options: { feedUrl: "https://hnrss.org/frontpage",
                   feedTitle: "Hacker News",
                   itemCount: 12, refreshMin: 30, showDate: true,
                   tintFromGlow: true, showHeader: true } },
    ],
  },
  {
    id: "focus",
    nameKey: "looks.focus.name",
    descKey: "looks.focus.desc",
    name: "Focus Mode",
    desc: "No effects, single big countdown + sticky note. For deep-work blocks where the wallpaper has to disappear.",
    tint: "rgb(180, 180, 180)",
    settings: {
      glowStrength:    15,
      barLayout:       "lay-off",
      showBars:        false,
      ambientEffect:   "off",
      audioGlow:       "off",
      widgetTileStyle: "off",
      parallax3d:      0,
    },
    widgets: [
      { type: "countdown",   x:   80, y:  100, w: 420, h: 220,
        options: { label: "Focus block ends",
                   units: "hms",
                   tintFromGlow: false,
                   showHeader: false, textScale: 1.5 } },
      { type: "sticky-note", x:   80, y:  360, w: 420, h: 220,
        options: { text: "Top 3 today:\n• \n• \n• ",
                   color: "yellow",
                   showHeader: false } },
    ],
  },
  // ── v1.2.14 bundles ──────────────────────────────────────────────────────
  {
    id: "stream-overlay",
    nameKey: "looks.stream-overlay.name",
    descKey: "looks.stream-overlay.desc",
    name: "Stream Overlay",
    desc: "Now-playing pinned bottom-left, clock top-right, audio spectrum strip across the bottom. Transparent tiles so the bg shines through — built for OBS scenes that already have alpha.",
    tint: "rgb(120, 220, 180)",
    settings: {
      glowStrength:    70,
      barLayout:       "lay-grid",
      showBars:        true,
      ambientEffect:   "off",
      audioGlow:       "spectrum",
      audioGlowIntensity: 50,
      audioGlowTint:   true,
      widgetTileStyle: "clear",
      parallax3d:      0,
    },
    widgets: [
      { type: "clock",          x:  50, y:  50, w: 260, h:  90,
        options: { style: "digital", format24h: true, tintFromGlow: true,
                   showHeader: false, textScale: 1.1 } },
      { type: "now-playing",    x:  50, y: 800, w: 500, h: 110,
        options: { tintFromGlow: true, showProgress: true,
                   showHeader: false, textScale: 1.1 } },
      { type: "audio-spectrum", x: 600, y: 800, w: 600, h: 110,
        options: { tintFromGlow: true, showHeader: false } },
    ],
  },
  // v2.5.2-beta.1: for a screen used as a light source rather than as a
  // wallpaper -- typically the side monitors of a multi-screen setup,
  // with SignalRGB's own Soft Ambience picking up the main screen.
  //
  // No widgets on purpose: this is the only bundle whose widget list is
  // empty, because anything drawn on top of the panel is a dark patch
  // in the light it is supposed to cast. applyLookBundle handles an
  // empty array as "remove everything", which is what we want.
  {
    id: "ambilight",
    nameKey: "looks.ambilight.name",
    descKey: "looks.ambilight.desc",
    name: "Ambilight",
    desc: "Turns a screen into a light source: full-surface glow, heavy blur, black background, nothing else drawn. Built for side monitors next to the one you are actually watching.",
    tint: "rgb(150, 130, 255)",
    settings: {
      ambientMode:     true,
      glowStrength:    100,
      // Dimmed on purpose. A screen used as a light source sits in
      // peripheral vision beside the one being watched, usually at
      // night -- full output is glare rather than ambience. The user
      // who asked for this control can raise it for music.
      glowBrightness:  70,
      barLayout:       "lay-grid",
      showBars:        true,
      // Far above the old 120 ceiling. At a typical 32x32 SignalRGB
      // canvas the zones are large, and anything less leaves visible
      // cell edges on a wide panel -- the "pixelated glow" complaint.
      gridBlur:        260,
      // Everything that draws on top of the glow is off: each one is a
      // dark shape in what is meant to be flat light.
      ambientEffect:   "off",
      audioGlow:       "off",
      pixelfx:         "off",
      parallax3d:      0,
      widgetTileStyle: "clear",
    },
    widgets: [],
  },
  // v2.6.0-beta.2: the sensor dashboard, modelled on the screenshots
  // that prompted the Ring / Bar / Graph looks. Sensor widgets use
  // `sensorAuto` because a bundle cannot know this PC's sensor names.
  {
    id: "hardware-monitor",
    nameKey: "looks.hardware-monitor.name",
    descKey: "looks.hardware-monitor.desc",
    name: "Hardware Monitor",
    desc: "CPU and GPU load as rings, GPU temperature as a bar, CPU temperature as a graph, plus clock and calendar. Sensors are found automatically from SignalRGB.",
    tint: "rgb(255, 110, 160)",
    needsSensors: true,
    settings: {
      glowStrength:    70,
      barLayout:       "lay-grid",
      showBars:        true,
      ambientEffect:   "off",
      audioGlow:       "off",
      widgetTileStyle: "glass",
      parallax3d:      0,
    },
    widgets: [
      { type: "cpu-meter",       x:   50, y: 50, w: 200, h: 240,
        options: { skin: "ring", showHeader: false } },
      { type: "hardware-sensor", x:  270, y: 50, w: 240, h: 112,
        options: { skin: "bar", sensorAuto: "gpu-temp", label: "GPU Temp",
                   decimals: 0, showHeader: false } },
      { type: "hardware-sensor", x:  270, y: 178, w: 240, h: 112,
        options: { skin: "graph", sensorAuto: "cpu-temp", label: "CPU Temp",
                   decimals: 0, showHeader: false } },
      { type: "hardware-sensor", x:  530, y: 50, w: 200, h: 240,
        options: { skin: "ring", sensorAuto: "gpu-load", label: "GPU Load",
                   decimals: 0, showHeader: false } },
      { type: "clock",           x:  750, y: 50, w: 240, h: 240,
        options: { style: "analog", format24h: true, showHeader: false } },
      { type: "calendar",        x: 1010, y: 50, w: 260, h: 240,
        options: { weekStart: 1, showHeader: true } },
    ],
  },
  {
    id: "pomodoro",
    nameKey: "looks.pomodoro.name",
    descKey: "looks.pomodoro.desc",
    name: "Pomodoro",
    desc: "25-minute focus countdown + sticky note with the technique recap. Quote of the day for a context-shift between rounds.",
    tint: "rgb(255, 130, 100)",
    settings: {
      glowStrength:    40,
      barLayout:       "lay-off",
      showBars:        false,
      ambientEffect:   "off",
      audioGlow:       "off",
      widgetTileStyle: "glass",
      parallax3d:      0,
    },
    widgets: [
      { type: "countdown",   x:  60, y:  60, w: 480, h: 240,
        options: { label: "Pomodoro", units: "hms",
                   tintFromGlow: true,
                   showHeader: true, textScale: 1.5 } },
      { type: "sticky-note", x:  60, y: 330, w: 480, h: 200,
        options: { text: "Pomodoro\n• 25 min focus\n• 5 min break\n• 4 rounds → 15 min long break",
                   color: "pink", showHeader: false } },
      { type: "quote",       x:  60, y: 560, w: 480, h: 140,
        options: { tintFromGlow: true, showHeader: false } },
    ],
  },
  {
    id: "minimal-calendar",
    nameKey: "looks.minimal-calendar.name",
    descKey: "looks.minimal-calendar.desc",
    name: "Minimal Calendar",
    desc: "Just the date — a big analog clock + a tall calendar. No effects, no glow. For users who want the wallpaper to be the calendar.",
    tint: "rgb(170, 180, 200)",
    settings: {
      glowStrength:    10,
      barLayout:       "lay-off",
      showBars:        false,
      ambientEffect:   "off",
      audioGlow:       "off",
      widgetTileStyle: "clear",
      parallax3d:      0,
    },
    widgets: [
      { type: "clock",    x:  80, y:  80, w: 320, h: 320,
        options: { style: "analog", format24h: true, tintFromGlow: false,
                   showHeader: false } },
      { type: "calendar", x: 440, y:  80, w: 480, h: 380,
        options: { weekStart: 1, tintFromGlow: false, showHeader: false } },
    ],
  },
];

function renderLookBundles() {
  const grid = document.getElementById("looks-grid");
  if (!grid) return;
  grid.innerHTML = "";
  for (const bundle of LOOK_BUNDLES) {
    const card = document.createElement("div");
    card.className = "look-card";
    card.style.setProperty("--look-tint", bundle.tint);
    card.innerHTML =
      '<div class="look-thumb"></div>' +
      '<div class="look-title"></div>' +
      '<div class="look-desc"></div>';
    // v2.3.13-beta: route titles + descs through `t()`. data-i18n
    // attributes also set so applyI18n() picks up language toggles
    // without us having to re-render the grid.
    const titleEl = card.querySelector(".look-title");
    const descEl  = card.querySelector(".look-desc");
    if (bundle.nameKey) titleEl.setAttribute("data-i18n", bundle.nameKey);
    if (bundle.descKey) descEl.setAttribute("data-i18n", bundle.descKey);
    titleEl.textContent = bundle.nameKey ? t(bundle.nameKey) : bundle.name;
    descEl.textContent  = bundle.descKey ? t(bundle.descKey) : bundle.desc;
    card.addEventListener("click", () => applyLookBundle(bundle));
    grid.appendChild(card);
  }
}

// `skipConfirm` is passed by the first-run wizard, which has already
// asked the question in its own words — a second confirm() dialog on
// top of the wizard reads as an error rather than a safeguard.
function applyLookBundle(bundle, skipConfirm) {
  // v2.3.13-beta: localised screen label + bundle name in the
  // confirm prompt. Falls back to the original English literal
  // if the i18n keys aren't populated.
  const screenLabel = t("looks.screen_n", { n: activeScreen + 1 })
                      || ("Screen " + (activeScreen + 1));
  const localName = bundle.nameKey ? t(bundle.nameKey) : bundle.name;
  const msg = t("looks.confirm", { name: localName, screen: screenLabel })
            || `Apply "${localName}" to ${screenLabel}? This replaces effects, widget tile-style, and the widget layout. Existing widgets will be removed. The background stays as-is.`;
  if (!skipConfirm && !confirm(msg)) return;

  // v1.2.16: single atomic Quick Look apply. The bridge wraps the
  // current-state snapshot + non-widget settings + widget replace
  // inside ONE _mutate_screen call under the config lock so they
  // can't race each other. Pre-v1.2.16 each sub-op was its own WS
  // message, the bridge spawned a worker thread per message, and
  // the threads then raced for the lock in non-deterministic order:
  // sometimes the snapshot fired AFTER setting-updates had already
  // mutated state (capturing the post-bundle config as the
  // "revert" point), sometimes widget-remove × N completed AFTER
  // widget-add × M (leaving pre-bundle widgets alive alongside
  // bundle ones).
  //
  // v1.2.12 bg-skip: bgImage / bgImageUrl / bgFit / bgDim /
  // bgTileScale are filtered out so the user's current wallpaper
  // survives a Look apply.
  const SKIP_BG_KEYS = new Set(["bgImage", "bgImageUrl", "bgFit", "bgDim", "bgTileScale"]);
  const sentSettings = {};
  for (const [key, value] of Object.entries(bundle.settings || {})) {
    if (SKIP_BG_KEYS.has(key)) continue;
    sentSettings[key] = value;
  }
  sendCmd({
    type: "quick-look-apply",
    undoSnapshot: true,
    settings: sentSettings,
    widgets: bundle.widgets.map((w) => ({
      type: w.type, x: w.x, y: w.y, w: w.w, h: w.h,
      options: w.options || {},
    })),
  });
  // One toast, with Undo right on it. This used to fire two toasts back
  // to back into the single toast element, so the first one -- the only
  // hint that Preset slot 1 had just been overwritten -- was replaced
  // before anyone could read it.
  if (els.looksUndo) els.looksUndo.disabled = false;
  toast(t("looks.applied", { name: localName }) || ("Applied " + localName),
        "good", _undoLastLook);
  if (bundle.needsSensors) _warnIfNoSensors();
}

// v2.3.13-beta: every catalog entry gets a `labelKey` pointing
// at the i18n table. The `label` literal stays as fallback for
// safety. Use `_widgetLabel(def)` everywhere instead of reading
// `def.label` directly so language toggles take effect.
function _widgetLabel(def) {
  if (!def) return "";
  if (def.labelKey) {
    const tr = t(def.labelKey);
    // t() returns the key itself when a translation is missing;
    // fall back to the literal so we don't render "widget.foo.label".
    if (tr && tr !== def.labelKey) return tr;
  }
  return def.label || "";
}
// v2.6.0: skin catalogue for the three sensor widgets. Mirrors
// SENSOR_SKIN_LIST in wallpaper/index.html and the bridge's
// /widgets/skins catalogue; test_sensor_skins.mjs fails if they drift.
const SENSOR_SKIN_OPTIONS = [
  { value: "default", label: "Classic" },
  { value: "ring",    label: "Ring" },
  { value: "bar",     label: "Bar" },
  { value: "graph",   label: "Graph" },
];
// v2.6.0-beta.2: roles for `sensorAuto`. Mirrors SENSOR_AUTO_ROLES in
// wallpaper/index.html, which does the actual matching.
const SENSOR_AUTO_OPTIONS = [
  { value: "",            label: "(none)" },
  { value: "cpu-temp",    label: "CPU temperature" },
  { value: "gpu-temp",    label: "GPU temperature" },
  { value: "gpu-load",    label: "GPU load" },
  { value: "liquid-temp", label: "Liquid temperature" },
  { value: "pump",        label: "Pump speed" },
];
function _sensorAutoLabel(id) {
  const hit = SENSOR_AUTO_OPTIONS.find((x) => x.value === id);
  return hit ? hit.label : id;
}
function _sensorSkinLabel(o) {
  const id = (o && o.skin) || "default";
  const hit = SENSOR_SKIN_OPTIONS.find((x) => x.value === id);
  return hit ? hit.label : "Classic";
}

const WIDGET_CATALOG = {
  "clock": {
    labelKey: "widget.clock.label",
    label: "Clock",
    icon: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/>' +
          '<line x1="12" y1="7" x2="12" y2="12"/><line x1="12" y1="12" x2="16" y2="14"/></svg>',
    schema: [
      { key: "style",        label: "Style",                type: "select",
        options: [{value:"analog",label:"Analog"},{value:"digital",label:"Digital"}] },
      { key: "format24h",    label: "24-hour format",       type: "boolean" },
      { key: "tintFromGlow", label: "Tint with glow colour", type: "boolean" },
    ],
    describe: (o) => (o.style || "analog") + (o.format24h === false ? " · 12h" : ""),
  },
  "calendar": {
    labelKey: "widget.calendar.label",
    label: "Calendar",
    icon: '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="16" rx="1.5"/>' +
          '<line x1="3" y1="9" x2="21" y2="9"/><line x1="8" y1="3" x2="8" y2="6"/>' +
          '<line x1="16" y1="3" x2="16" y2="6"/></svg>',
    schema: [
      { key: "weekStart",    label: "Week start",            type: "select",
        options: [{value:0,label:"Sunday"},{value:1,label:"Monday"}] },
      { key: "tintFromGlow", label: "Tint with glow colour", type: "boolean" },
    ],
    describe: (o) => "week starts " + (o.weekStart === 0 ? "Sunday" : "Monday"),
  },
  "weather": {
    labelKey: "widget.weather.label",
    label: "Weather",
    icon: '<svg viewBox="0 0 24 24"><circle cx="9" cy="10" r="4"/>' +
          '<path d="M14 14h4a3 3 0 0 0 0-6 5 5 0 0 0-9.5-1.5"/></svg>',
    schema: [
      { key: "label",        label: "Location label",        type: "text" },
      { key: "lat",          label: "Latitude",              type: "number" },
      { key: "lon",          label: "Longitude",             type: "number" },
      { key: "units",        label: "Units",                 type: "select",
        options: [{value:"metric",label:"°C"},{value:"imperial",label:"°F"}] },
      // v2.3.4-beta: skin picker. WIDGET_SKIN_CATALOG below mirrors
      // wallpaper/index.html's SKIN_CATALOG_MIRROR — both lists kept
      // in sync manually for now (a future iteration can fetch via
      // GET /widgets/skins for auto-sync).
      { key: "skin",         label: "Skin",                  type: "select",
        options: [{value:"default",label:"Default"},{value:"compact",label:"Compact"},{value:"hexagon",label:"Hexagon"}] },
      { key: "tintFromGlow", label: "Tint with glow colour", type: "boolean" },
    ],
    describe: (o) => (o.label || "—") + " (" + (o.units === "imperial" ? "°F" : "°C") + ")",
  },
  "sticky-note": {
    labelKey: "widget.sticky-note.label",
    label: "Sticky note",
    icon: '<svg viewBox="0 0 24 24"><path d="M4 4h12l4 4v12H4z"/>' +
          '<line x1="16" y1="4" x2="16" y2="8"/><line x1="16" y1="8" x2="20" y2="8"/>' +
          '<line x1="7" y1="13" x2="15" y2="13"/><line x1="7" y1="17" x2="13" y2="17"/></svg>',
    schema: [
      { key: "text",  label: "Note text",   type: "textarea" },
      { key: "color", label: "Colour",      type: "select",
        options: [{value:"yellow",label:"Yellow"},{value:"blue",label:"Blue"},
                  {value:"pink",label:"Pink"},{value:"green",label:"Green"}] },
    ],
    describe: (o) => {
      const t = (o.text || "").trim();
      return t.length > 60 ? t.slice(0, 60) + "…" : (t || "—");
    },
  },
  "countdown": {
    labelKey: "widget.countdown.label",
    label: "Countdown",
    icon: '<svg viewBox="0 0 24 24"><circle cx="12" cy="13" r="8"/>' +
          '<line x1="12" y1="13" x2="12" y2="8"/><line x1="12" y1="13" x2="15" y2="14"/>' +
          '<line x1="9" y1="3" x2="15" y2="3"/></svg>',
    schema: [
      { key: "label",        label: "Label",                 type: "text" },
      { key: "target",       label: "Target (YYYY-MM-DD or ISO)", type: "text" },
      { key: "units",        label: "Format",                type: "select",
        options: [{value:"smart",label:"Smart"},{value:"days",label:"Days only"},
                  {value:"hms",label:"HH:MM:SS"}] },
      { key: "tintFromGlow", label: "Tint with glow colour", type: "boolean" },
    ],
    describe: (o) => (o.label || "Event") + " → " + (o.target || "(default +30d)"),
  },
  "picture-frame": {
    labelKey: "widget.picture-frame.label",
    label: "Picture",
    icon: '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="1.5"/>' +
          '<circle cx="9" cy="9" r="1.6"/><path d="M5 17l5-5 4 3 5-6 0 8z"/></svg>',
    schema: [
      { key: "url",          label: "URL / path",            type: "text" },
      { key: "fit",          label: "Fit",                   type: "select",
        options: [{value:"cover",label:"cover"},{value:"contain",label:"contain"},
                  {value:"fill",label:"fill"}] },
      { key: "rounded",      label: "Rounded corners",       type: "boolean" },
    ],
    describe: (o) => (o.url || "(no image)").split(/[\\/]/).pop(),
  },
  "quote": {
    labelKey: "widget.quote.label",
    label: "Quote",
    icon: '<svg viewBox="0 0 24 24"><path d="M6 7c-2 1-3 3-3 6v4h6v-6H6c0-1 1-3 3-4z"/>' +
          '<path d="M16 7c-2 1-3 3-3 6v4h6v-6h-3c0-1 1-3 3-4z"/></svg>',
    schema: [
      { key: "tintFromGlow", label: "Tint with glow colour", type: "boolean" },
    ],
    describe: () => "via Quotable",
  },
  "cpu-meter": {
    labelKey: "widget.cpu-meter.label",
    label: "CPU",
    icon: '<svg viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="1"/>' +
          '<line x1="9" y1="2" x2="9" y2="6"/><line x1="15" y1="2" x2="15" y2="6"/>' +
          '<line x1="9" y1="18" x2="9" y2="22"/><line x1="15" y1="18" x2="15" y2="22"/>' +
          '<line x1="2" y1="9" x2="6" y2="9"/><line x1="2" y1="15" x2="6" y2="15"/>' +
          '<line x1="18" y1="9" x2="22" y2="9"/><line x1="18" y1="15" x2="22" y2="15"/></svg>',
    schema: [
      { key: "skin",         label: "Look",                  type: "select",
        options: SENSOR_SKIN_OPTIONS },
      { key: "tintFromGlow", label: "Tint with glow colour", type: "boolean" },
    ],
    describe: (o) => _sensorSkinLabel(o),
  },
  "ram-meter": {
    labelKey: "widget.ram-meter.label",
    label: "RAM",
    icon: '<svg viewBox="0 0 24 24"><rect x="2" y="8" width="20" height="8" rx="1"/>' +
          '<line x1="6" y1="8" x2="6" y2="16"/><line x1="10" y1="8" x2="10" y2="16"/>' +
          '<line x1="14" y1="8" x2="14" y2="16"/><line x1="18" y1="8" x2="18" y2="16"/></svg>',
    schema: [
      { key: "skin",         label: "Look",                  type: "select",
        options: SENSOR_SKIN_OPTIONS },
      { key: "tintFromGlow", label: "Tint with glow colour", type: "boolean" },
    ],
    describe: (o) => _sensorSkinLabel(o),
  },
  "audio-spectrum": {
    labelKey: "widget.audio-spectrum.label",
    label: "Audio",
    icon: '<svg viewBox="0 0 24 24"><line x1="4"  y1="8"  x2="4"  y2="16"/>' +
          '<line x1="8"  y1="5"  x2="8"  y2="19"/><line x1="12" y1="9"  x2="12" y2="15"/>' +
          '<line x1="16" y1="3"  x2="16" y2="21"/><line x1="20" y1="10" x2="20" y2="14"/></svg>',
    schema: [
      { key: "tintFromGlow", label: "Tint with glow colour", type: "boolean" },
    ],
    describe: () => "Lively/WE audio FFT",
  },
  "hardware-sensor": {
    labelKey: "widget.hardware-sensor.label",
    label: "Hardware Sensor",
    icon: '<svg viewBox="0 0 24 24"><path d="M4 4h6v6H4z"/>' +
          '<path d="M14 4h6v6h-6z"/><path d="M4 14h6v6H4z"/>' +
          '<path d="M14 14h6v6h-6z"/></svg>',
    schema: [
      // sensorPath is populated dynamically from /hwmon/sensors. We
      // declare it as a select here so the form-modal renderer reaches
      // for the `options` field, then patch options in just before the
      // modal opens (see openOptionsModal hook below). When LHM isn't
      // running the dropdown shows a single "(LHM not detected)" entry
      // and the value stays blank.
      { key: "sensorPath",   label: "Sensor",   type: "select",
        options: [{ value: "", label: "(loading…)" }] },
      // v2.6.0-beta.2: used when no sensor is picked above. Resolved on
      // each PC, which is how the Hardware Monitor Quick Look works on
      // machines whose sensor names it cannot know.
      { key: "sensorAuto",   label: "Automatic sensor (if none picked)", type: "select",
        options: SENSOR_AUTO_OPTIONS },
      { key: "label",        label: "Label (override)",       type: "text" },
      { key: "decimals",     label: "Decimals", type: "select",
        options: [{ value: 0, label: "0" }, { value: 1, label: "1" },
                  { value: 2, label: "2" }] },
      { key: "skin",         label: "Look",                  type: "select",
        options: SENSOR_SKIN_OPTIONS },
      // v2.6.0: ceiling for Ring / Bar / Graph. Blank = automatic: the
      // sensor's own range when SignalRGB reports one, else 100 for % and
      // °C, else the recent peak.
      { key: "gaugeMax",     label: "Scale maximum (blank = auto)", type: "number" },
      { key: "tintFromGlow", label: "Tint with glow colour",  type: "boolean" },
    ],
    describe: (o) => o.sensorPath
      ? (o.label || o.sensorPath.split(" / ").pop()) + " · " + _sensorSkinLabel(o)
      : o.sensorAuto
        ? (o.label || _sensorAutoLabel(o.sensorAuto)) + " · auto · " + _sensorSkinLabel(o)
        : "(no sensor picked)",
  },
  "now-playing": {
    labelKey: "widget.now-playing.label",
    label: "Now playing",
    icon: '<svg viewBox="0 0 24 24"><path d="M9 18V5l12-2v13"/>' +
          '<circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>',
    schema: [
      { key: "showProgress", label: "Show progress bar",     type: "boolean" },
      { key: "showArtist",   label: "Show artist line",      type: "boolean" },
      { key: "tintFromGlow", label: "Tint with glow colour", type: "boolean" },
    ],
    describe: (o) => (o.showProgress === false ? "title + artist" : "title + artist + progress"),
  },
  "rss": {
    labelKey: "widget.rss.label",
    label: "RSS",
    icon: '<svg viewBox="0 0 24 24">' +
          '<path d="M4 11a9 9 0 0 1 9 9"/>' +
          '<path d="M4 4a16 16 0 0 1 16 16"/>' +
          '<circle cx="5" cy="19" r="1.5" fill="currentColor" stroke="none"/></svg>',
    schema: [
      { key: "feedUrl",      label: "Feed URL",
        type: "text",
        placeholder: "https://example.com/feed.xml" },
      { key: "feedTitle",    label: "Title override (optional)",
        type: "text" },
      { key: "itemCount",    label: "Items shown",
        type: "select",
        options: [{value:3,label:"3"},{value:5,label:"5"},{value:8,label:"8"},
                  {value:12,label:"12"},{value:20,label:"20"}] },
      { key: "refreshMin",   label: "Refresh interval (min)",
        type: "select",
        options: [{value:5,label:"5"},{value:15,label:"15"},{value:30,label:"30"},
                  {value:60,label:"60"},{value:180,label:"180"}] },
      { key: "showDate",     label: "Show item date",        type: "boolean" },
      { key: "tintFromGlow", label: "Tint with glow colour", type: "boolean" },
    ],
    describe: (o) => {
      const u = (o.feedUrl || "").trim();
      if (!u) return "(no feed configured)";
      try { return new URL(u).hostname; } catch (_) { return u.slice(0, 40); }
    },
  },
};
