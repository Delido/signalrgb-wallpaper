// Shared state, DOM references, screen tabs, setup status.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Connection state — one WS per active screen tab. Switching tabs closes
// the old socket and opens a new one with ?screen=N.
// ─────────────────────────────────────────────────────────────────────────────

const N_SCREENS  = 4;
let activeScreen = 0;
let ws = null;
let settings = {};       // last received per-active-screen settings

const $  = (id) => document.getElementById(id);
const els = {
  conn:           $("conn"),
  tabs:           $("tabs"),
  bgImage:        $("bg-image"),
  bgFile:         $("bg-file"),
  bgOpenLibrary:  $("bg-open-library"),
  bgUploadStat:   $("bg-upload-stat"),
  bgFit:          $("bg-fit"),
  bgTileScale:    $("bg-tile-scale"),
  bgTileScaleRow: $("bg-tile-scale-row"),
  bgTileScaleVal: $("bg-tile-scale-val"),
  bgDim:          $("bg-dim"),
  bgDimVal:       $("bg-dim-val"),
  bgDebug:        $("bg-debug"),
  ambientMode:    $("ambient-mode"),
  looksUndo:      $("looks-undo"),
  cycleEnabled:   $("cycle-enabled"),
  cycleConfig:    $("cycle-config"),
  cycleInterval:  $("cycle-interval"),
  cyclePool:      $("cycle-pool"),
  cycleOrder:     $("cycle-order"),
  cycleHint:      $("cycle-hint"),
  glowBars:       $("glow-bars"),
  glowLayout:     $("glow-layout"),
  glowStrength:   $("glow-strength"),
  glowStrengthVal:$("glow-strength-val"),
  glowBrightness:    $("glow-brightness"),
  glowBrightnessVal: $("glow-brightness-val"),
  gridBlur:       $("grid-blur"),
  gridBlurVal:    $("grid-blur-val"),
  gridRenderer:   $("grid-renderer"),
  glassQuality:   $("glass-quality"),
  frameRate:      $("frame-rate"),
  pluginFpsVal:   $("plugin-fps-val"),
  stripesBlur:    $("stripes-blur"),
  stripesBlurVal: $("stripes-blur-val"),
  barHeight:      $("bar-height"),
  barHeightVal:   $("bar-height-val"),
  barWidth:       $("bar-width"),
  barWidthVal:    $("bar-width-val"),
  ambientTiles:   $("ambient-tiles"),
  ambientTint:    $("ambient-tint"),
  ambientWeatherReactive: $("ambient-weather-reactive"),
  ambientDensity: $("ambient-density"),
  ambientDensityVal: $("ambient-density-val"),
  effectQuality:  $("effect-quality"),
  pixelfxTiles:   $("pixelfx-tiles"),
  parallax3d:     $("parallax3d"),
  parallax3dVal:  $("parallax3d-val"),
  audioGlowMode:      $("audioglow-mode"),
  audioGlowIntensity: $("audioglow-intensity"),
  audioGlowIntensityVal: $("audioglow-intensity-val"),
  audioGlowTint:      $("audioglow-tint"),
  presetSlots:        $("preset-slots"),
  libraryStrip:       $("library-strip"),
  lockBar:        $("lock-bar"),
  widgetTileStyle: $("widget-tile-style"),
  widgetTheme:     $("widget-theme"),
  lockLabel:      $("lock-label"),
  lockHint:       $("lock-hint"),
  lockToggle:     $("lock-toggle"),
  layoutPreview:  $("layout-preview"),
  previewStat:    $("preview-stat"),
  livePreviewWrap:    $("live-preview-wrap"),
  livePreviewFrame:   $("live-preview-frame"),
  livePreviewIframe:  $("live-preview-iframe"),
  livePreviewToggle:  $("live-preview-toggle"),
  livePreviewRefresh: $("live-preview-refresh"),
  snapToggle:     $("snap-toggle"),
  snapStep:       $("snap-step"),
  widgetList:     $("widget-list"),
  addGrid:        $("add-grid"),
  modal:          $("modal"),
  modalTitle:     $("modal-title"),
  modalBody:      $("modal-body"),
  modalCancel:    $("modal-cancel"),
  modalSave:      $("modal-save"),
  // v2.3.1: What's-new modal + header lookup button.
  whatsNewModal:    $("whats-new-modal"),
  whatsNewTitle:    $("whats-new-title"),
  whatsNewBody:     $("whats-new-body"),
  whatsNewDismiss:  $("whats-new-dismiss"),
  whatsNewChangelog: $("whats-new-changelog"),
  headerWhatsNew:   $("header-whats-new"),
  mirrorBar:      $("mirror-bar"),
  mirrorSelect:   $("mirror-select"),
  mirrorHint:     $("mirror-hint"),
  resetScreenBtn: $("reset-screen-btn"),
  restoreUpload:  $("restore-upload"),
  backupStat:     $("backup-stat"),
  profileList:    $("profile-list"),
  profileAddBtn:  $("profile-add-btn"),
  toast:          $("toast"),
};

let _toastTimer = null;
function toast(msg, kind, undoAction) {
  // Plain text path (no Undo): use textContent for safety.
  // Undo path: build the message + button as nodes.
  els.toast.innerHTML = "";
  const span = document.createElement("span");
  span.textContent = msg;
  els.toast.appendChild(span);
  let dwell = 3500;
  if (typeof undoAction === "function") {
    const btn = document.createElement("button");
    btn.className = "toast-undo-btn";
    btn.type = "button";
    btn.textContent = t("bg.library.undo");
    btn.addEventListener("click", () => {
      els.toast.style.display = "none";
      if (_toastTimer) { clearTimeout(_toastTimer); _toastTimer = null; }
      undoAction();
    });
    els.toast.appendChild(btn);
    dwell = 5000;
  }
  els.toast.className = kind || "";
  els.toast.style.display = "block";
  if (_toastTimer) clearTimeout(_toastTimer);
  _toastTimer = setTimeout(() => { els.toast.style.display = "none"; }, dwell);
}

// ─────────────────────────────────────────────────────────────────────────────
// Tabs + screen-count picker
// ─────────────────────────────────────────────────────────────────────────────
let screenCount = N_SCREENS;   // overridden by every settings push

// v1.2.10: per-tab settings gear instead of one shared trigger at the
// end of the row. Each tab gets its own gear button rendered as a
// sibling (can't nest buttons inside the tab itself). Click switches
// to that tab + opens the popover anchored under it, so settings for
// the right screen are always one click away from the tab itself.
for (let i = 0; i < N_SCREENS; i++) {
  const tab = document.createElement("button");
  tab.className = "tab" + (i === 0 ? " active" : "");
  tab.dataset.screen = i;
  // Inner <span> holds the label so refreshTabLabels() can replace
  // text without nuking the per-tab badge children.
  const textSpan = document.createElement("span");
  textSpan.className = "tab-text";
  textSpan.textContent = t("screens.label_simple", { n: i + 1 });
  tab.appendChild(textSpan);
  // v2.2.0-beta: discoverable per-screen popover via right-click.
  // Replaces the dedicated gear icon next to the tab.
  tab.title = t("screens.tab_tooltip");
  tab.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    if (i !== activeScreen) switchScreen(i);
    showScreenPopover(tab);
  });
  tab.addEventListener("click", () => {
    switchScreen(i);
    // From the Übersicht a screen tab means "edit this screen".
    if (document.body.classList.contains("on-home")) activateSectionTab("appearance");
  });
  // v2.2.0-beta: tabs accept a library-tile drag. Dropping a tile
  // on tab N applies that image to screen N without switching
  // active-screen focus first.
  tab.addEventListener("dragover", (e) => {
    if (!_libDragFile) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
    tab.classList.add("drop-target");
  });
  tab.addEventListener("dragleave", () => {
    tab.classList.remove("drop-target");
  });
  tab.addEventListener("drop", (e) => {
    tab.classList.remove("drop-target");
    if (!_libDragFile) return;
    e.preventDefault();
    e.stopPropagation();
    const file = _libDragFile;
    const item = (libraryCatalogue || []).find((it) => it.file === file);
    if (!item) return;
    applyLibraryItem(item, i);
  });
  els.tabs.appendChild(tab);

  // Per-tab settings gear. Rendered inline next to the tab so each
  // monitor has its own clearly-belonging-to-it settings entry.
  const gear = document.createElement("button");
  gear.type = "button";
  gear.className = "tab-gear";
  gear.dataset.screen = i;
  gear.title = t("screen_popover.trigger_title");
  gear.innerHTML =
    '<svg viewBox="0 0 24 24">' +
      '<circle cx="12" cy="12" r="3"/>' +
      '<path d="M12 4v2"/><path d="M12 18v2"/>' +
      '<path d="M4 12h2"/><path d="M18 12h2"/>' +
      '<path d="M6 6l1.5 1.5"/><path d="M16.5 16.5L18 18"/>' +
      '<path d="M6 18l1.5-1.5"/><path d="M16.5 7.5L18 6"/>' +
    '</svg>';
  gear.addEventListener("click", (e) => {
    e.stopPropagation();
    // Switching to the tab first ensures the popover edits land on
    // the right screen (settings + WS connection follow activeScreen).
    if (i !== activeScreen) switchScreen(i);
    // showScreenPopover() reads the gear via its data-screen so the
    // anchor is the just-clicked gear, not the legacy trigger.
    showScreenPopover(gear);
  });
  els.tabs.appendChild(gear);
}

// Each tab shows "Screen N — WxH" when a wallpaper page has connected
// for that screen and reported its viewport. Falls back to the bare
// "Screen N" label otherwise (no connected page yet). Polls /config
// every few seconds so resolution changes on any monitor surface
// without a hard refresh. The same poll feeds the overview-card
// mini-thumbnails — keeps both views consistent without a second fetch.
async function refreshTabLabels() {
  try {
    const r = await fetch("/config", { cache: "no-store" });
    if (!r.ok) return;
    const cfg = await r.json();
    const screens = Array.isArray(cfg.screens) ? cfg.screens : [];
    // Cache the snapshot so renderTabMirrorBadges can read the
    // per-screen mirrorOf for tabs that aren't the active one
    // (in-memory `settings` only holds the active screen's view).
    _lastConfigSnapshot = { screens };
    document.querySelectorAll(".tab").forEach((tab) => {
      const i = parseInt(tab.dataset.screen, 10);
      if (!isFinite(i)) return;
      const s = screens[i];
      // v1.2.10: label lives in an inner .tab-text span so we don't
      // blow away the mirror badge child node on every poll. Falls
      // back to tab.textContent for any orphan tab without the span.
      const target = tab.querySelector(".tab-text") || tab;
      if (s && s.viewportW > 0 && s.viewportH > 0) {
        target.textContent = t("screens.label_with_res",
                            { n: i + 1, w: s.viewportW, h: s.viewportH });
      } else {
        target.textContent = t("screens.label_simple", { n: i + 1 });
      }
    });
    renderOverviewCard(screens);
    renderHomeDashboard();
    if (typeof renderTabMirrorBadges === "function") renderTabMirrorBadges();
    // v1.2.12: surface the active screen's measured plugin send rate
    // next to the frame-rate dropdown. Lets a user pick a cap that
    // matches the workload without guessing — e.g. plugin shows
    // ~160 fps -> Performance/Balanced cap saves a lot.
    if (els.pluginFpsVal) {
      const s = screens[activeScreen];
      const fps = s && typeof s.measuredPluginFps === "number"
        ? s.measuredPluginFps : 0;
      els.pluginFpsVal.textContent = fps > 0
        ? "plugin: " + fps.toFixed(0) + " fps"
        : "plugin: — fps";
    }
  } catch (_) { /* leave existing labels */ }
}
onReady(refreshTabLabels);
setInterval(refreshTabLabels, 5000);

// ── Setup status (v2.4.11) ───────────────────────────────────────────
//
// Six steps stand between installing this and seeing a glow. Two are
// neither automated nor were they detected: dragging the device onto
// the SignalRGB canvas, and assigning the wallpaper to a monitor. Miss
// the first and everything LOOKS fine — the bridge is up, this page
// says "connected", the wallpaper page holds a live socket — and the
// screen is simply black.
//
// The bridge has known all of this since v0.8.9; it was just locked
// inside a tray dialog. /health exposes the same snapshot.
//
// Deliberately silent while healthy. A banner that is green 99 % of the
// time teaches people to skip past the one place the red one appears.
// Colours come from SignalRGB. If Glimmer is found running, it counts
// too and needs no plugin file; it is never suggested to anyone. "blocked": it has stepped back for another RGB app, which then
// has to be set up itself.
const SETUP_STEPS = [
  {
    id: "plugin",
    ok: (h) => h.plugin_present || (h.glimmer_running && h.glimmer_status !== "blocked"),
    fix: (h) => h.plugin_dir
      ? { label: t("setup.fix.plugin_folder"), href: null, dir: h.plugin_dir }
      : null,
  },
  { id: "signalrgb", ok: (h) => h.signalrgb_running || h.glimmer_running },
  // The silent black screen. SignalRGB is running and the plugin is
  // installed, but the device was never placed on the canvas, so no
  // frames are sent and nothing anywhere says so.
  //
  // v2.4.4-beta.24: both this and "assigned" are suspended while the
  // fullscreen watcher has the wallpaper paused. Lively drops the
  // wallpaper page for a fullscreen app, which zeroes pages_per_screen
  // and stops the frame flow — a correctly configured install then
  // showed "Setup isn't finished yet" for the entire time a game was
  // open. Pausing is the feature working, not a broken setup, and the
  // two steps below are the only ones whose signal a pause destroys:
  // the plugin file and the SignalRGB process are unaffected.
  {
    id: "frames",
    ok: (h) => h.paused || h.fullscreen_anywhere || h.frames_arriving,
    textKey: (h) => (h.glimmer_running && !h.signalrgb_running
      ? "setup.step.frames_glimmer" : ""),
  },
  // Per screen, because a total cannot say WHICH monitor is missing
  // its wallpaper.
  {
    id: "assigned",
    // v2.4.4-beta.27: fullscreen_anywhere as well as paused. Lively
    // closes the wallpaper page on whichever monitor a fullscreen app
    // occupies even when that app is not focused, so the bridge is not
    // paused and a screen still legitimately has no page.
    ok: (h) => h.paused || h.fullscreen_anywhere
      || (Array.isArray(h.pages_per_screen)
      ? h.pages_per_screen.every((n) => n > 0)
      : (h.pages_connected || 0) > 0),
  },
];

// v2.5.0: an out-of-date-but-working bundle gets a line in the System
// card, not a banner on the desktop. The bridge only pushes
// version-mismatch to the wallpaper below MIN_WALLPAPER_VERSION now.
function renderWallpaperVersionNote(h) {
  const el = document.getElementById("wallpaper-version-note");
  if (!el) return;
  const app = (h && h.app_version) || (bridgeState && bridgeState.appVersion);
  const shipped = h && h.wallpaper_version;

  // v2.5.0: reports what is RUNNING, never the constant this bridge
  // ships. On a machine where the bundle was never re-imported those
  // differ, and printing the shipped one states something nobody
  // checked — which is what the first version of this line did.
  const running = Array.isArray(h && h.pages_wallpaper_versions)
    ? h.pages_wallpaper_versions : [];
  const stale = shipped ? running.filter((v) => v !== shipped) : [];

  // Three states, each with a mark that carries the verdict. Two
  // numbers side by side in the same grey made the reader compare
  // strings to find out whether anything was wrong.
  let cls, mark;
  if (!running.length)      { cls = "is-idle"; mark = "–"; }
  else if (stale.length)    { cls = "is-warn"; mark = "●"; }
  else                      { cls = "is-ok";   mark = "✓"; }
  el.className = "ver-line " + cls;

  const num = (v) => '<span class="num">' + escapeHtml(String(v)) + "</span>";
  const parts = ['<span class="mark">' + mark + "</span>"];

  parts.push(escapeHtml(t("system.versions.bridge_prefix")) + " " + num(app || "?"));

  if (!running.length) {
    parts.push(" · " + escapeHtml(t("system.versions.none")));
  } else {
    parts.push(" · " + escapeHtml(t("system.versions.wallpaper_prefix"))
               + " " + num(running.join(", ")));
    if (!stale.length) {
      parts.push(' <span class="verdict">'
                 + escapeHtml(t("system.versions.uptodate")) + "</span>");
    } else {
      parts.push('<span class="sub">'
        + escapeHtml(t("system.bundle_outdated", {
            have: stale.join(", "), want: shipped,
          }))
        + "</span>");
    }
  }
  el.innerHTML = parts.join("");
}



// v2.6.0: hardware sensor sources. SignalRGB's own sensors only exist in
// recent versions; the bridge PROBES for them and reports a state, and
// this line turns that state into the one thing to do about it.
const SENSOR_STATE_CLASS = {
  online: "is-ok", paused: "is-idle", monitoring_off: "is-warn", incompatible: "is-warn",
  unavailable: "is-warn", not_running: "is-idle", idle: "is-idle",
};
function sensorStateText(state, count, version) {
  const key = "sensors.sig." + (SENSOR_STATE_CLASS[state] ? state : "idle");
  // An unknown SignalRGB version still reads as a sentence.
  return t(key, { n: count || 0, v: version || "" }).replace(/\s{2,}/g, " ")
           .replace("SignalRGB :", "SignalRGB:");
}
function renderSensorSourceNote(h) {
  const el = document.getElementById("sensor-source-note");
  if (!el || !h) return;
  const state = h.signalrgb_sensors_state || "idle";
  let cls = SENSOR_STATE_CLASS[state] || "is-idle";
  // LibreHardwareMonitor or Glimmer alone is a working setup too.
  const nGlimmer = h.glimmer_sensors_count || 0;
  if (cls !== "is-ok" && (h.lhm_online || nGlimmer)) cls = "is-ok";
  const mark = cls === "is-ok" ? "✓" : cls === "is-warn" ? "●" : "–";
  el.className = "ver-line " + cls;
  const lhm = h.lhm_online
    ? t("sensors.lhm.online", { n: h.lhm_count || 0 })
    : t("sensors.lhm.offline");
  // v2.7.0-beta.7: say which reading mode runs, and why if it fell back.
  let modeTxt = "";
  if (state === "online" && h.signalrgb_sensors_mode) {
    modeTxt = " \u00b7 " + (h.signalrgb_sensors_fallback && h.signalrgb_sensors_mode === "full"
      && (bridgeState.signalrgbSensorMode || "single") === "single"
      ? t("sensors.mode_fallback")
      : t("sensors.mode_now." + h.signalrgb_sensors_mode));
  }
  el.innerHTML = '<span class="mark">' + mark + "</span>" +
    escapeHtml(sensorStateText(state, h.signalrgb_sensors_count, h.signalrgb_version) + modeTxt) +
    (nGlimmer ? '<span class="sub sub-dim">' + escapeHtml(t("sensors.glimmer.online", { n: nGlimmer })) + "</span>" : "") +
    '<span class="sub sub-dim">' + escapeHtml(lhm) + "</span>";
}
(function wireSensorCheck() {
  const btn = document.getElementById("sensor-source-check");
  if (!btn) return;
  btn.addEventListener("click", async () => {
    btn.disabled = true;
    try {
      // /hwmon/sensors runs the bridge's one-shot probe; health then
      // reports the state it found.
      await fetch("/hwmon/sensors", { cache: "no-store" });
      const r = await fetch("/health", { cache: "no-store" });
      if (r.ok) renderSensorSourceNote(await r.json());
    } catch (_) {
    } finally {
      btn.disabled = false;
    }
  });
})();

function renderSetupStatus(h) {
  renderWallpaperVersionNote(h);
  renderSensorSourceNote(h);
  const el = document.getElementById("setup-status");
  if (!el) return;
  if (!h || h.available === false) { el.classList.add("hidden"); return; }

  const failed = SETUP_STEPS.filter((s) => !s.ok(h));
  if (!failed.length) { el.classList.add("hidden"); el.innerHTML = ""; return; }

  // Only the FIRST broken step gets called out. The steps are ordered,
  // and a later one is usually broken *because* an earlier one is —
  // listing four red rows when the real problem is step one reads as
  // "everything is broken" and helps nobody.
  const first = failed[0];
  const parts = [];
  parts.push("<h3>" + escapeHtml(t("setup.title")) + "</h3>");
  const textKey = first.textKey && first.textKey(h);
  parts.push("<div>" + escapeHtml(textKey ? t(textKey) : t("setup.step." + first.id)) + "</div>");

  const fix = first.fix ? first.fix(h) : null;
  if (fix && fix.dir) {
    parts.push('<button type="button" class="fix" data-open-dir="'
               + escapeHtml(fix.dir) + '">' + escapeHtml(fix.label) + "</button>");
  }
  if (failed.length > 1) {
    parts.push('<div class="done" style="margin-top:6px">'
               + escapeHtml(t("setup.more", { n: failed.length - 1 })) + "</div>");
  }
  el.innerHTML = parts.join("");
  el.classList.remove("hidden");

  const btn = el.querySelector("[data-open-dir]");
  if (btn) {
    btn.addEventListener("click", () => {
      // Reuses the same system-action channel the tray's "Open plugins
      // folder" button goes through — no new bridge surface for this.
      sendCmd({ type: "system-action", action: "open-plugins-folder" });
    });
  }
}

// v2.4.4-beta.25: a problem has to persist before it is announced.
//
// The first /health lands within milliseconds of the page opening,
// before the wallpaper pages have finished their WebSocket handshake,
// so pages_per_screen is legitimately zero for a moment on every single
// Configurator start. The banner flashed red on a perfectly healthy
// install every time. Reported as "das kommt jetzt aber immer kurz wenn
// ich den configurator starte".
//
// Requiring two consecutive failing polls costs at most one extra
// interval before a real problem is shown, and removes the entire class
// of startup-race false positives. Recovery stays immediate: one clean
// poll clears the banner and resets the counter, so a fixed setup does
// not linger behind a confirmation delay.
const SETUP_CONFIRM_POLLS = 2;
let _setupFailStreak = 0;

async function refreshSetupStatus() {
  try {
    const r = await fetch("/health", { cache: "no-store" });
    if (!r.ok) return;
    const h = await r.json();
    _lastHealth = h;
    // Isolated: a dashboard error must never hold back the setup banner.
    try { renderStatusChips(); renderHomeDashboard();
      document.dispatchEvent(new Event("bridge-health")); } catch (e) { console.warn("[home]", e); }
    const broken = h && h.available !== false
      && SETUP_STEPS.some((st) => !st.ok(h));
    if (broken) {
      _setupFailStreak += 1;
      // Hold the banner back until the same problem is still there on
      // the next poll. Passing a synthetic all-clear keeps the render
      // path single — renderSetupStatus decides visibility, not this.
      if (_setupFailStreak < SETUP_CONFIRM_POLLS) return;
    } else {
      _setupFailStreak = 0;
    }
    renderSetupStatus(h);
  } catch (_) { /* bridge down — the conn pill already says so */ }
}
onReady(refreshSetupStatus);
// The confirming poll comes quickly so a genuine problem is not held
// back for a full interval; steady-state polling stays at 5s.
onReady(() => setTimeout(refreshSetupStatus, 1200));
setInterval(refreshSetupStatus, 5000);

// Multi-monitor overview — one mini-thumb per screen, clicking jumps to
// that tab. Hidden when screenCount < 2 (the overview card adds clutter
// for single-monitor users). The thumb's background image comes from
// /config's bgImage field via the /image proxy, same path the wallpaper
// page itself uses.
function renderOverviewCard(screens) {
  const card  = document.getElementById("overview-card");
  const grid  = document.getElementById("overview-thumbs");
  if (!card || !grid) return;
  const n = Math.min(screens.length, screenCount || screens.length);
  if (n < 2) {
    card.classList.add("hidden");
    grid.innerHTML = "";
    return;
  }
  card.classList.remove("hidden");

  // Map existing thumbs by index so we patch in place instead of
  // re-creating every poll (avoids image flicker every 5 s).
  const existing = new Map();
  grid.querySelectorAll(".overview-thumb").forEach((el) => {
    const i = parseInt(el.dataset.screen, 10);
    if (isFinite(i)) existing.set(i, el);
  });
  for (let i = 0; i < n; i++) {
    let el = existing.get(i);
    if (!el) {
      el = document.createElement("button");
      el.type = "button";
      el.className = "overview-thumb";
      el.dataset.screen = String(i);
      const lbl = document.createElement("span");
      lbl.className = "label";
      el.appendChild(lbl);
      el.addEventListener("click", () => switchScreen(i));
      grid.appendChild(el);
    }
    const s   = screens[i] || {};
    const lbl = el.querySelector(".label");
    if (s.viewportW > 0 && s.viewportH > 0) {
      lbl.textContent = t("screens.label_with_res",
                          { n: i + 1, w: s.viewportW, h: s.viewportH });
    } else {
      lbl.textContent = t("screens.label_simple", { n: i + 1 });
    }
    // Mirror the wallpaper page's path-normaliser: HTTPS/data URLs pass
    // through, file:// + absolute paths route through the /image proxy.
    let thumbUrl = "";
    if (s.bgImage) {
      const p = String(s.bgImage).trim();
      if (/^(https?:|data:)/i.test(p)) {
        thumbUrl = p;
      } else {
        const cleaned = p.replace(/^file:\/{2,3}/i, "");
        thumbUrl = "/image?path=" + encodeURIComponent(cleaned);
      }
    }
    const desired = thumbUrl ? "url(" + thumbUrl + ")" : "";
    if (el.style.backgroundImage !== desired) {
      el.style.backgroundImage = desired;
    }
    el.classList.toggle("active", i === activeScreen);
    el.classList.toggle("mirror", Number.isInteger(s.mirrorOf));
  }
  // Trim excess thumbs if screenCount shrank.
  grid.querySelectorAll(".overview-thumb").forEach((el) => {
    const i = parseInt(el.dataset.screen, 10);
    if (!isFinite(i) || i >= n) el.remove();
  });
}
