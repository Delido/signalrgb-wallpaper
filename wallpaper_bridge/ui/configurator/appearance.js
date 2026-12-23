// Background, glow and effects cards.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Background section
// ─────────────────────────────────────────────────────────────────────────────
els.bgImage.addEventListener("change", () => setSetting("bgImage", els.bgImage.value));
els.bgFit  .addEventListener("change", () => {
  setSetting("bgFit", els.bgFit.value);
  updateBgTileScaleVisibility();
});
function updateBgTileScaleVisibility() {
  if (!els.bgTileScaleRow) return;
  const isTile = String(els.bgFit.value || "").startsWith("tile");
  els.bgTileScaleRow.style.display = isTile ? "" : "none";
}
if (els.bgTileScale) {
  els.bgTileScale.addEventListener("input", () => {
    els.bgTileScaleVal.textContent = els.bgTileScale.value + " %";
  });
  els.bgTileScale.addEventListener("change",
    () => setSetting("bgTileScale", parseInt(els.bgTileScale.value, 10)));
}
if (els.widgetTileStyle) {
  els.widgetTileStyle.addEventListener("change",
    () => setSetting("widgetTileStyle", els.widgetTileStyle.value));
}
if (els.widgetTheme) {
  els.widgetTheme.addEventListener("change",
    () => setSetting("widgetTheme", els.widgetTheme.value));
}
// v1.6.1-beta: build the visual swatch grid that mirrors the hidden
// <select>. Each tile previews the theme via inline CSS that mimics
// the wallpaper-side body.theme-<name> .widget rule. Click → set
// the hidden select's value + dispatch its change event so the
// existing setSetting path handles persistence.
(function buildThemeGrid() {
  const grid = document.getElementById("widget-theme-grid");
  const sel  = els.widgetTheme;
  if (!grid || !sel) return;
  // Inline preview swatches — minimal CSS so we don't need a
  // theme-CSS round-trip. Matches the wallpaper-side palette
  // chosen in wallpaper/index.html's body.theme-* rules.
  const PREVIEWS = {
    "default":     { bg: "rgba(15,22,36,0.7)",   border: "rgba(255,255,255,0.18)", accent: "#6ab0ff", fg: "#f5f7fb",
                     label: "Default" },
    "dracula":     { bg: "rgba(40,42,54,0.85)",  border: "rgba(189,147,249,0.4)",  accent: "#ff79c6", fg: "#f8f8f2",
                     label: "Dracula" },
    "nord":        { bg: "rgba(46,52,64,0.85)",  border: "rgba(136,192,208,0.4)",  accent: "#88c0d0", fg: "#eceff4",
                     label: "Nord" },
    "tokyo-night": { bg: "rgba(26,27,38,0.9)",   border: "rgba(125,207,255,0.4)",  accent: "#7dcfff", fg: "#c0caf5",
                     label: "Tokyo Night" },
    "catppuccin":  { bg: "rgba(30,30,46,0.85)",  border: "rgba(245,194,231,0.4)",  accent: "#f5c2e7", fg: "#cdd6f4",
                     label: "Catppuccin" },
    "solarized":   { bg: "rgba(0,43,54,0.9)",    border: "rgba(147,161,161,0.4)",  accent: "#b58900", fg: "#93a1a1",
                     label: "Solarized" },
    "vintage-crt": { bg: "rgba(8,18,8,0.95)",    border: "rgba(0,255,70,0.55)",    accent: "#00ff46", fg: "#00ff46",
                     label: "Vintage CRT" },
    "light":       { bg: "rgba(250,250,252,0.95)", border: "rgba(0,0,0,0.18)",     accent: "#0066cc", fg: "#1c1f24",
                     label: "Light" },
    "gruvbox":     { bg: "rgba(40,40,40,0.9)",   border: "rgba(254,128,25,0.45)",  accent: "#fabd2f", fg: "#ebdbb2",
                     label: "Gruvbox" },
    "rose-pine":   { bg: "rgba(25,23,36,0.85)",  border: "rgba(235,188,186,0.45)", accent: "#ebbcba", fg: "#e0def4",
                     label: "Rose Pine" },
    "cyberpunk":   { bg: "linear-gradient(135deg,rgba(20,4,40,0.95),rgba(4,8,30,0.95))",
                     border: "rgba(255,30,200,0.6)", accent: "#ff1ec8", fg: "#f0f0ff",
                     label: "Cyberpunk ⚡" },
  };
  grid.innerHTML = "";
  for (const opt of sel.options) {
    const name = opt.value;
    const p = PREVIEWS[name] || PREVIEWS["default"];
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = "theme-swatch";
    tile.dataset.value = name;
    tile.title = opt.textContent.trim();
    tile.style.cssText =
      "background: " + p.bg + "; border: 1.5px solid " + p.border + ";" +
      " border-radius: var(--r-md); padding: 12px 8px 8px; cursor: pointer;" +
      " color: " + p.fg + "; font: 11px/1.2 system-ui, sans-serif;" +
      " text-align: center; transition: transform 0.12s, box-shadow 0.2s;" +
      " position: relative; min-height: 56px;";
    tile.innerHTML =
      '<div style="display:flex; gap:4px; justify-content:center; margin-bottom:6px;">' +
        '<span style="width:10px; height:10px; border-radius:50%; background:' + p.accent + '; box-shadow: 0 0 6px ' + p.accent + ';"></span>' +
        '<span style="width:10px; height:10px; border-radius:2px; background:' + p.fg + ';"></span>' +
      '</div>' +
      '<div>' + (p.label) + '</div>';
    tile.addEventListener("click", () => {
      sel.value = name;
      sel.dispatchEvent(new Event("change"));
      _refreshThemeSwatchActive();
    });
    grid.appendChild(tile);
  }
  function _refreshThemeSwatchActive() {
    const cur = sel.value || "default";
    for (const tile of grid.querySelectorAll(".theme-swatch")) {
      const active = tile.dataset.value === cur;
      tile.style.boxShadow = active
        ? "0 0 0 2px var(--accent, #ff5a6e), 0 4px 16px rgba(0,0,0,0.3)"
        : "0 1px 0 rgba(0,0,0,0.15)";
      tile.style.transform = active ? "translateY(-2px)" : "";
    }
  }
  // Expose so the settings-push handler can re-sync the highlight
  // when widgetTheme changes from another tab.
  window._refreshThemeSwatchActive = _refreshThemeSwatchActive;
  _refreshThemeSwatchActive();
})();
// v2.3.5-beta: tile-style cursor-effect toggles (replaces the v1.6.0-beta
// checkbox row). Each tile click flips that effect's membership in
// the mouseEffects array; renderAll reapplies the .active class set
// from the persisted state.
// v2.3.9-beta: scoped to `#mousefx-tiles` — the pixelfx grid now also
// uses `.fx-tile`, and an unscoped query would (a) wire pixelfx tiles
// into the mouseEffects toggle here and (b) sweep them up in the
// `.active` collector below, which would push `undefined` into the
// mouseEffects array.
for (const tile of document.querySelectorAll("#mousefx-tiles .fx-tile")) {
  tile.addEventListener("click", () => {
    const fx = tile.dataset.fx;
    if (!fx) return;
    const current = new Set(Array.from(
      document.querySelectorAll("#mousefx-tiles .fx-tile.active")
    ).map((t) => t.dataset.fx));
    if (current.has(fx)) {
      current.delete(fx);
      tile.classList.remove("active");
    } else {
      current.add(fx);
      tile.classList.add("active");
    }
    setSetting("mouseEffects", Array.from(current));
  });
}
els.bgDim  .addEventListener("input",  () => {
  els.bgDimVal.textContent = els.bgDim.value + " %";
});
els.bgDim  .addEventListener("change", () => setSetting("bgDim", parseInt(els.bgDim.value, 10)));
els.bgDebug.addEventListener("change", () => setSetting("showStatus", els.bgDebug.checked));
// v2.5.2-beta.1: ambilight mode. Also greys out the background controls
// it overrides, so the card does not offer settings that now do nothing.
// Dims every background control EXCEPT the ambilight row itself, which
// has to stay clickable to turn the mode back off. Deliberately styles
// the container rather than listing control ids: a row added to this
// card later is covered automatically, where a hard-coded list would
// silently leave it live and confusing.
function _syncAmbientModeChrome() {
  const card = document.getElementById("card-bg");
  if (!card || !els.ambientMode) return;
  card.classList.toggle("ambient-on", !!els.ambientMode.checked);
}

els.ambientMode.addEventListener("change", () => {
  setSetting("ambientMode", els.ambientMode.checked);
  _syncAmbientModeChrome();
});

// Auto-cycle controls. Each change sends a partial cycle dict to the
// bridge; bridge merges it into the existing cycle config so scheduler
// bookkeeping (lastApplyMs, nextIdx) survives.
function _sendCycle(partial) {
  setSetting("cycle", partial);
}
if (els.cycleEnabled) {
  els.cycleEnabled.addEventListener("change",
    () => _sendCycle({ enabled: els.cycleEnabled.checked }));
}
if (els.cycleInterval) {
  els.cycleInterval.addEventListener("change", () => {
    const n = Math.max(1, Math.min(720, parseInt(els.cycleInterval.value, 10) || 10));
    els.cycleInterval.value = String(n);
    _sendCycle({ intervalMin: n });
  });
}
if (els.cyclePool) {
  els.cyclePool.addEventListener("change",
    () => _sendCycle({ pool: els.cyclePool.value }));
}
if (els.cycleOrder) {
  els.cycleOrder.addEventListener("change",
    () => _sendCycle({ order: els.cycleOrder.value }));
}

// Reflect the current `cycle` config in the UI; called from renderAll
// on every settings push so the controls stay in sync across tabs.
// Also paints a short hint with the time until the next change so the
// user can see the scheduler is actually doing something.
function renderCycleBar() {
  const cy = (settings && settings.cycle) || {};
  const enabled = !!cy.enabled;
  if (els.cycleEnabled)  els.cycleEnabled.checked = enabled;
  if (els.cycleInterval) els.cycleInterval.value  = String(cy.intervalMin || 10);
  if (els.cyclePool)     els.cyclePool.value      = cy.pool  || "all";
  if (els.cycleOrder)    els.cycleOrder.value     = cy.order || "sequential";
  if (els.cycleConfig)   els.cycleConfig.classList.toggle("disabled", !enabled);
  if (els.cycleHint) {
    if (!enabled) {
      els.cycleHint.dataset.i18n = "cycle.off";
      els.cycleHint.textContent = t("cycle.off");
    } else {
      const intervalMs = Math.max(60_000, (cy.intervalMin || 10) * 60_000);
      const last = parseInt(cy.lastApplyMs, 10) || 0;
      const remain = last > 0
        ? Math.max(0, intervalMs - (Date.now() - last))
        : intervalMs;
      const remainMin = Math.round(remain / 60_000);
      if (remainMin <= 0) {
        els.cycleHint.dataset.i18n = "cycle.due_soon";
        els.cycleHint.textContent = t("cycle.due_soon");
      } else {
        els.cycleHint.dataset.i18n = "cycle.next_in";
        els.cycleHint.textContent = t("cycle.next_in", { min: remainMin });
      }
    }
  }
}
// Live-tick the "next change in N min" countdown without a full
// renderAll roundtrip — every 30 s we just re-run the bar painter so
// the hint stays accurate between settings pushes.
setInterval(() => {
  if (settings && settings.cycle && settings.cycle.enabled) renderCycleBar();
}, 30000);

// File picker: convert any image to PNG via canvas, POST to the bridge's
// existing /screen/N/background endpoint (same one the builder uses for
// "Apply to screen"). Bridge writes it to disk, updates bgImage, and pushes
// the new settings — the bgImage field re-fills automatically on the echo.
// v1.2.13: extract a still-frame poster from a video file for the
// Library tile. CSS `background-image: url(*.mp4)` doesn't render
// in any browser, so without a poster a video library entry shows
// up as a blank tile. Runs entirely client-side via <video> + canvas:
//   1. mute + preload-metadata so the video doesn't try to play audio
//   2. wait for loadedmetadata so videoWidth/Height are known
//   3. seek to ~0.5 s (or 10 % of duration, whichever is smaller — for
//      very short clips frame 0 + a tiny offset gives the visually
//      best result; some encoders show a black opening frame)
//   4. on `seeked` draw to a canvas downsampled to 480 px wide max
//   5. canvas.toBlob -> PNG
// Resolves to the PNG blob or rejects on any failure / 8 s timeout.
async function extractVideoPoster(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const video = document.createElement("video");
    video.muted = true;
    video.playsInline = true;
    video.preload = "metadata";
    let done = false;
    const finish = (resultOrErr) => {
      if (done) return;
      done = true;
      try { URL.revokeObjectURL(url); } catch (_) {}
      if (resultOrErr instanceof Error) reject(resultOrErr);
      else resolve(resultOrErr);
    };
    const timer = setTimeout(
      () => finish(new Error("poster extraction timed out")),
      8000
    );
    video.addEventListener("error", () => {
      clearTimeout(timer);
      finish(new Error("video load error"));
    });
    video.addEventListener("loadedmetadata", () => {
      const target = Math.min(0.5, (video.duration || 1) * 0.1);
      try { video.currentTime = target; }
      catch (_) {
        clearTimeout(timer);
        finish(new Error("seek failed"));
      }
    });
    video.addEventListener("seeked", () => {
      try {
        const w = video.videoWidth, h = video.videoHeight;
        if (!w || !h) throw new Error("no video dimensions");
        const maxW = 480;
        const scale = Math.min(1, maxW / w);
        const canvas = document.createElement("canvas");
        canvas.width  = Math.max(1, Math.round(w * scale));
        canvas.height = Math.max(1, Math.round(h * scale));
        const ctx = canvas.getContext("2d");
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        canvas.toBlob((blob) => {
          clearTimeout(timer);
          if (blob) finish(blob);
          else finish(new Error("canvas.toBlob returned null"));
        }, "image/png");
      } catch (err) {
        clearTimeout(timer);
        finish(err);
      }
    }, { once: true });
    video.src = url;
  });
}

// v1.2.13: route the Open library folder button through a system-
// action so the bridge pops Explorer at %LOCALAPPDATA%\SignalRGB
// Wallpaper\library. Lets the user drop multiple backgrounds at
// once instead of going through "Choose image…" one file at a time.
if (els.bgOpenLibrary) {
  els.bgOpenLibrary.addEventListener("click", () => {
    sendCmd({ type: "system-action", action: "open-library-folder" });
  });
}

els.bgFile.addEventListener("change", async (e) => {
  const f = e.target.files && e.target.files[0];
  if (!f) return;
  els.bgUploadStat.textContent = "uploading…";
  try {
    const isVideo = /^video\//.test(f.type || "") ||
                    /\.(mp4|webm|mov|m4v|mkv)$/i.test(f.name);
    let blob, contentType;
    if (isVideo) {
      blob = await f.arrayBuffer().then(b => new Blob([b], { type: f.type || "video/mp4" }));
      contentType = f.type || "video/mp4";
    } else {
      blob = await fileToPngBlob(f);
      contentType = "image/png";
    }
    const res = await fetch("/screen/" + activeScreen + "/background", {
      method: "POST",
      headers: { "Content-Type": contentType },
      body: blob,
    });
    if (!res.ok) throw new Error("HTTP " + res.status);
    els.bgUploadStat.textContent = "applied · " + (blob.size / 1024).toFixed(0) + " KB";
    toast("Background applied to screen " + (activeScreen + 1), "good");
    // v1.2.1: auto-add the picked background to the Library too, so the
    // user doesn't have to upload it twice if they later want to swap
    // back to it. Library upload gets the *raw* bytes (preserves video
    // format + JPEG quality), not the PNG-recompressed background blob.
    try {
      const label = f.name.replace(/\.(png|jpe?g|webp|gif|bmp|mp4|webm|mov|m4v|mkv)$/i, "");
      const rawBuf = await f.arrayBuffer();
      const libResp = await fetch(
        "/library/upload?name=" + encodeURIComponent(label)
        + "&category=background",
        {
          method: "POST",
          headers: { "Content-Type": f.type || "application/octet-stream" },
          body: rawBuf,
        }
      );
      if (libResp.ok) {
        // v1.2.13: for video uploads, follow up with a poster
        // thumbnail so the Library tile renders something instead of
        // a broken `background-image: url(*.mp4)`. The extraction +
        // upload run AFTER the main library entry exists so the
        // bridge's _library_rebuild_catalogue links them on the next
        // /library/list call. Best-effort — a failure here doesn't
        // affect the video being usable; the tile just stays blank.
        let postedThumb = false;
        if (isVideo) {
          try {
            const libJson = await libResp.json();
            const slug = libJson && libJson.id;
            if (slug) {
              const posterBlob = await extractVideoPoster(f);
              const thumbResp = await fetch(
                "/library/thumb?name=" + encodeURIComponent(slug),
                {
                  method: "POST",
                  headers: { "Content-Type": "image/png" },
                  body: posterBlob,
                }
              );
              postedThumb = thumbResp.ok;
            }
          } catch (thumbErr) {
            console.warn("[library video poster]", thumbErr);
          }
        }
        // Single refreshLibrary call regardless of the thumb path so
        // the new catalogue (with or without poster) lands once.
        await refreshLibrary();
        if (isVideo && !postedThumb) {
          // Surface the missing-poster case in the upload status line
          // so the user knows the tile will stay blank; doesn't fail
          // the whole upload.
          els.bgUploadStat.textContent += " · (poster skipped)";
        }
      }
    } catch (libErr) {
      // Library auto-add is best-effort; if it fails the user still
      // has the background applied to the screen.
      console.warn("[library auto-add]", libErr);
    }
  } catch (err) {
    console.error(err);
    els.bgUploadStat.textContent = "upload failed";
    toast("Upload failed: " + err.message, "bad");
  } finally {
    e.target.value = "";
  }
});

function fileToPngBlob(file) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const c = document.createElement("canvas");
      c.width = img.naturalWidth; c.height = img.naturalHeight;
      c.getContext("2d").drawImage(img, 0, 0);
      c.toBlob((b) => b ? resolve(b) : reject(new Error("toBlob failed")), "image/png");
    };
    img.onerror = () => reject(new Error("Failed to decode image"));
    img.src = URL.createObjectURL(file);
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// Glow section
// ─────────────────────────────────────────────────────────────────────────────
els.glowBars   .addEventListener("change", () => setSetting("showBars",     els.glowBars.checked));
els.glowLayout .addEventListener("change", () => setSetting("barLayout",    els.glowLayout.value));
els.gridRenderer.addEventListener("change", () => setSetting("gridRenderer", els.gridRenderer.value));
els.glassQuality.addEventListener("change", () => setSetting("glassQuality", els.glassQuality.value));
els.frameRate.addEventListener("change", () => setSetting("frameRate", parseInt(els.frameRate.value, 10)));
// `format` is optional and only affects the readout, never the stored
// value. Added for barWidth, which the wallpaper stores in tenths of a
// vw (14 -> 1.4vw): without it the slider reads "14 %" while the pill
// is 1.4 % wide.
function bindRangeChange(rangeEl, valEl, key, suffix, format) {
  const show = () => {
    const raw = parseInt(rangeEl.value, 10);
    valEl.textContent = (format ? format(raw) : rangeEl.value) + suffix;
  };
  rangeEl.addEventListener("input",  show);
  rangeEl.addEventListener("change", () => setSetting(key, parseInt(rangeEl.value, 10)));
}
bindRangeChange(els.glowStrength,   els.glowStrengthVal,   "glowStrength", " %");
bindRangeChange(els.glowBrightness, els.glowBrightnessVal, "glowBrightness", " %");

// v2.6.0-beta.2: undo goes to the bridge's per-screen `lookUndo` slot.
// Must stay below `const els`: a top-level use above it is a TDZ error
// that stops the whole Configurator from loading.
function _undoLastLook() {
  sendCmd({ type: "quick-look-undo" });
  if (els.looksUndo) els.looksUndo.disabled = true;
  toast(t("looks.undone"), "good");
}
if (els.looksUndo) els.looksUndo.addEventListener("click", _undoLastLook);

// A sensor dashboard with no sensor source shows dashes and no reason.
// Ask the bridge (this runs its one-shot probe) and say what is missing.
async function _warnIfNoSensors() {
  try {
    const r = await fetch("/hwmon/sensors", { cache: "no-store" });
    if (!r.ok) return;
    const d = await r.json();
    if (d && Array.isArray(d.items) && d.items.length) return;
    const sig = (d && d.status && d.status.sources && d.status.sources.signalrgb) || {};
    toast(t("looks.sensors_missing",
            { hint: sensorStateText(sig.state || "idle", 0, sig.version) }), "bad");
  } catch (_) {}
}

bindRangeChange(els.gridBlur,       els.gridBlurVal,       "gridBlur",     " px");
bindRangeChange(els.stripesBlur,    els.stripesBlurVal,    "stripesBlur",  " px");
// barWidth is stored in tenths of a vw (14 -> 1.4vw), so its readout
// divides by 10 while barHeight maps straight to vh.
bindRangeChange(els.barHeight,      els.barHeightVal,      "barHeight",    " %");
bindRangeChange(els.barWidth,       els.barWidthVal,       "barWidth",     " %", (v) => (v / 10).toFixed(1));
bindRangeChange(els.ambientDensity, els.ambientDensityVal, "ambientDensity", "");
bindRangeChange(els.parallax3d,     els.parallax3dVal,     "parallax3d",     " px");
bindRangeChange(els.audioGlowIntensity, els.audioGlowIntensityVal, "audioGlowIntensity", "");
els.audioGlowMode.addEventListener("change", () => setSetting("audioGlow", els.audioGlowMode.value));
els.audioGlowTint.addEventListener("change", () => setSetting("audioGlowTint", els.audioGlowTint.checked));
// v1.6.3-beta: effect-canvas quality bucket. Per-screen setting; the
// wallpaper page's "effectQuality" case re-sizes the ambient /
// pixelfx / audio-glow canvases via a synthetic resize event.
if (els.effectQuality) {
  els.effectQuality.addEventListener("change", () =>
    setSetting("effectQuality", els.effectQuality.value));
}

// ─────────────────────────────────────────────────────────────────────────────
// Effects section
// ─────────────────────────────────────────────────────────────────────────────

const AMBIENT_PRESETS = ["off", "snow", "rain", "storm", "sparks", "aurora", "constellation", "fireflies", "plasma", "vortex", "bubbles", "matrix", "starfield", "lightning", "waves", "ripples", "flowfield", "wormhole"];
// v1.7.3-beta: presets whose particle dynamics use the live cursor
// position as an anchor — currently just Wormhole. The tile picker
// renders a mouse badge on these so users see at a glance that the
// effect responds to pointer movement.
const CURSOR_AWARE_AMBIENT = new Set(["wormhole"]);
// v2.3.9-beta: each entry now carries the emoji + i18n keys the
// fx-tile head + description use. nameKey / descKey resolve through
// the regular i18n dict at build/render time.
const PIXELFX_MODES   = [
  { value: "off",    emoji: "🚫", nameKey: "pixelfx.off_name",
    descKey: "pixelfx.off_desc" },
  { value: "trail",  emoji: "✨", nameKey: "pixelfx.trail_name",
    descKey: "pixelfx.trail_desc" },
  // v2.4.4: glow lost its livelyOnly badge. It did render as a flat
  // opaque disc, but the cause was a bug in the wallpaper's rgbToRgba()
  // helper — it passed the default hex tint through unconverted, so
  // every gradient stop came out the same opaque colour. Fixed in
  // index.html; the effect works on both hosts. Only the two
  // feImage-based effects (water below, and mousefx Liquid Distortion)
  // genuinely fail in WE.
  { value: "glow",   emoji: "💡", nameKey: "pixelfx.glow_name",
    descKey: "pixelfx.glow_desc" },
  { value: "ripple", emoji: "💫", nameKey: "pixelfx.ripple_name",
    descKey: "pixelfx.ripple_desc" },
  // v2.3.3-beta: water mode is a viewport-spanning click ripple
  // that looks like an actual water surface — three staggered
  // white-blueish rings per click, max radius ≈ 65 % of the viewport
  // diagonal. Excluded from "all" because it's too prominent to
  // layer on top of trail+glow+ripple at the same time.
  // v2.4.4: livelyOnly dropped. The effect now renders through a WebGL
  // shader instead of the SVG filter whose feImage step produces nothing
  // in Wallpaper Engine, and it was confirmed working there. Hosts
  // without WebGL fall back to the filter automatically.
  { value: "water",  emoji: "💧", nameKey: "pixelfx.water_name",
    descKey: "pixelfx.water_desc" },
  // v2.3.11-beta: "all" tile removed on user request — stacking
  // trail + glow + click ripple at once was visually messy and the
  // single-select intent of the mode picker was clearer without it.
  // Existing persisted `pixelfx="all"` falls back to "off" at the
  // wallpaper-side setMode allow-list.
];

// Build the preset tiles. Each gets a small canvas with a few seed particles
// running so the user sees a mini-preview.
function buildAmbientTiles() {
  els.ambientTiles.innerHTML = "";
  for (const preset of AMBIENT_PRESETS) {
    const tile = document.createElement("button");
    tile.className = "ambient-tile";
    tile.dataset.preset = preset;
    const isCursor = CURSOR_AWARE_AMBIENT.has(preset);
    // Native title-attr tooltip surfaces the cursor-aware nature on
    // hover; the badge is the at-a-glance signal.
    tile.title = isCursor
      ? (preset + " — " + (t("effects.cursor_aware") ||
                            "follows the mouse cursor"))
      : preset;
    const canvas = document.createElement("canvas");
    const label = document.createElement("span");
    label.className = "tile-label";
    label.textContent = preset === "off" ? "Off" : preset[0].toUpperCase() + preset.slice(1);
    tile.appendChild(canvas);
    tile.appendChild(label);
    if (isCursor) {
      const badge = document.createElement("span");
      badge.className = "tile-mouse-badge";
      badge.setAttribute("aria-label",
        t("effects.cursor_aware") || "Mouse-driven effect");
      // Minimal mouse-pointer glyph (body + scroll wheel). Matches
      // the configurator's other inline SVGs' stroke style so it
      // doesn't look out of place.
      badge.innerHTML =
        '<svg viewBox="0 0 24 24" aria-hidden="true">' +
          '<path d="M8 3.5h8a4 4 0 0 1 4 4v9a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4v-9a4 4 0 0 1 4-4z"/>' +
          '<line x1="12" y1="7" x2="12" y2="11"/>' +
        '</svg>';
      tile.appendChild(badge);
    }
    tile.addEventListener("click", () => setSetting("ambientEffect", preset));
    els.ambientTiles.appendChild(tile);
    if (preset !== "off") startTilePreview(canvas, preset);
  }
}

// Tiny standalone preset preview — same shapes as the wallpaper engine but
// with fewer particles + smaller canvas. Re-uses the same per-frame
// "spawn / step / render" loop pattern.
//
// v2.6.1: all tiles share ONE rAF driver, capped at TILE_PREVIEW_FPS,
// that only steps tiles currently on screen. Before, every tile ran
// its own uncapped loop forever — 17 canvases at monitor refresh rate
// and DPR 2, even with the Effects tab closed. That was ~all of the
// Configurator's idle CPU and enough GPU to stall YouTube in other
// browser windows. Off-screen / hidden-tab tiles now cost nothing,
// and the loop stops entirely when no tile is visible.
const TILE_PREVIEW_FPS = 30;
const _tilePreviews = new Set();
let _tileRaf = 0;
let _tileLastT = 0;
function _tilePreviewKick() {
  if (_tileRaf || document.hidden) return;
  for (const tp of _tilePreviews) {
    if (tp.visible) { _tileLastT = 0; _tileRaf = requestAnimationFrame(_tilePreviewTick); return; }
  }
}
function _tilePreviewTick(now) {
  _tileRaf = 0;
  if (document.hidden) return;
  let anyVisible = false;
  for (const tp of _tilePreviews) if (tp.visible) { anyVisible = true; break; }
  if (!anyVisible) return;
  _tileRaf = requestAnimationFrame(_tilePreviewTick);
  if (_tileLastT && now - _tileLastT < 1000 / TILE_PREVIEW_FPS - 2) return;
  const dt = _tileLastT ? Math.min(0.1, (now - _tileLastT) / 1000) : 1 / TILE_PREVIEW_FPS;
  _tileLastT = now;
  for (const tp of _tilePreviews) if (tp.visible) tp.frame(dt);
}
document.addEventListener("visibilitychange", _tilePreviewKick);

function startTilePreview(canvas, preset) {
  function resize() {
    const cw = canvas.clientWidth;
    const ch = canvas.clientHeight;
    if (cw === 0 || ch === 0) return;   // hidden tab — wait until visible
    // DPR 1: the tiles are ~160 px wide; a 2× backing store quadruples
    // raster cost for no visible gain.
    canvas.width  = cw;
    canvas.height = ch;
  }
  setTimeout(resize, 0);
  window.addEventListener("resize", resize);
  // v1.6.1-beta R2.2: ambient tiles live in the Effects tab; when
  // the Configurator initialises with another tab active, the tile
  // canvas measures 0×0 (display:none parent) and never recovers —
  // window-resize doesn't fire on tab activation. ResizeObserver
  // catches the box going from 0 → real and re-syncs the canvas.
  if (typeof ResizeObserver !== "undefined") {
    try { new ResizeObserver(resize).observe(canvas); } catch (_) {}
  }
  const ctx = canvas.getContext("2d");
  let particles = [];
  const tp = { visible: false, frame: tick };
  _tilePreviews.add(tp);
  if (typeof IntersectionObserver !== "undefined") {
    // display:none (other tab) and scrolled-out both report
    // isIntersecting=false, so this alone gates the work.
    new IntersectionObserver((entries) => {
      for (const e of entries) tp.visible = e.isIntersecting;
      _tilePreviewKick();
    }).observe(canvas);
  } else {
    tp.visible = true;
    _tilePreviewKick();
  }
  function tick(dt) {
    const w = canvas.clientWidth || 160;
    const h = canvas.clientHeight || 100;
    const def = TILE_PRESETS[preset];
    if (!def) return;
    const target = def.targetCount(w, h);
    while (particles.length < target) particles.push(def.spawn(w, h));
    for (let i = particles.length - 1; i >= 0; i--) {
      if (!def.step(particles[i], dt, w, h)) particles.splice(i, 1);
    }
    ctx.clearRect(0, 0, w, h);
    for (const p of particles) def.render(ctx, p, particles);
    if (typeof def.after === "function") def.after(ctx, particles);
  }
}

const TILE_PRESETS = {
  snow: {
    targetCount: (w, h) => Math.round(w * h / 1500),
    spawn: (w, h) => ({ x: Math.random()*w, y: -3, vy: 0.5 + Math.random()*1.0,
                        r: 0.8 + Math.random()*1.5, a: 0.5 + Math.random()*0.3,
                        wobble: Math.random() * Math.PI * 2 }),
    step: (p, dt, w, h) => {
      p.wobble += dt * 2;
      p.y += p.vy * dt * 40;
      p.x += Math.sin(p.wobble) * 0.4;
      return p.y < h + 5;
    },
    render: (ctx, p) => {
      ctx.fillStyle = "rgba(255,255,255," + p.a + ")";
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI*2); ctx.fill();
    },
  },
  rain: {
    targetCount: (w, h) => Math.round(w * h / 400),
    spawn: (w, h) => ({ x: Math.random()*w*1.2, y: -5, vy: 12 + Math.random()*4,
                        length: 6 + Math.random()*4, a: 0.3 + Math.random()*0.3 }),
    step: (p, dt, w, h) => {
      p.y += p.vy * dt * 40;
      p.x -= 1.5;
      return p.y < h + 10 && p.x > -10;
    },
    render: (ctx, p) => {
      ctx.strokeStyle = "rgba(180,200,255," + p.a + ")";
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x + 1, p.y - p.length); ctx.stroke();
    },
  },
  // v2.3.3-beta: storm tile preview = rain + periodic flash. The tile
  // tick driver only calls `after`, not `before`, so the flash lives
  // in an after-hook with closure-scoped state. Tick-rate-based
  // (each call ≈ 16 ms) instead of dt-based — Configurator preview
  // canvases run at fixed cadence, no need for dt accuracy here.
  storm: (function () {
    let flashA = 0;
    let timer  = 0;
    let next   = 50;  // ticks until first flash
    return {
      targetCount: (w, h) => Math.round(w * h / 400),
      spawn:  (w, h) => TILE_PRESETS.rain.spawn(w, h),
      step:   (p, dt, w, h) => TILE_PRESETS.rain.step(p, dt, w, h),
      render: (ctx, p) => TILE_PRESETS.rain.render(ctx, p),
      after: (ctx) => {
        const w = ctx.canvas.clientWidth || 160;
        const h = ctx.canvas.clientHeight || 100;
        timer++;
        if (timer >= next) {
          timer = 0;
          next  = 60 + Math.floor(Math.random() * 80);  // 1-2 s
          flashA = 0.55 + Math.random() * 0.3;
        }
        if (flashA > 0) {
          ctx.fillStyle = "rgba(220,235,255," + flashA + ")";
          ctx.fillRect(0, 0, w, h);
          flashA = Math.max(0, flashA - 0.07);
        }
      },
    };
  })(),
  sparks: {
    targetCount: (w, h) => Math.round(w * h / 2000),
    spawn: (w, h) => ({ x: Math.random()*w, y: h + 5,
                        vx: (Math.random()-0.5)*0.4, vy: -(0.5 + Math.random()*1.0),
                        r: 0.8 + Math.random()*1.0, hue: 30 + Math.random()*30,
                        life: 0, maxLife: 3 + Math.random()*3 }),
    step: (p, dt, w, h) => {
      p.life += dt;
      p.x += p.vx * dt * 40; p.y += p.vy * dt * 40;
      return p.life < p.maxLife && p.y > -5;
    },
    render: (ctx, p) => {
      const fadeIn  = Math.min(1, p.life / 0.4);
      const fadeOut = Math.min(1, (p.maxLife - p.life) / 0.8);
      const a = Math.min(fadeIn, fadeOut);
      const grad = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r*4);
      grad.addColorStop(0, "rgba(255,255,255," + a + ")");
      grad.addColorStop(0.4, "hsla(" + p.hue + ", 95%, 60%, " + (a*0.6) + ")");
      grad.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = grad;
      ctx.fillRect(p.x - p.r*4, p.y - p.r*4, p.r*8, p.r*8);
    },
  },
  aurora: {
    targetCount: () => 4,
    spawn: (w, h) => ({ x: Math.random()*w, y: h*(0.2 + Math.random()*0.5),
                        vx: (Math.random()-0.5)*0.4,
                        r: 30 + Math.random()*30, hue: 130 + Math.random()*140,
                        life: 0, maxLife: 12 + Math.random()*10 }),
    step: (p, dt, w) => {
      p.life += dt;
      p.x += p.vx * dt * 25;
      if (p.x < -p.r) p.x = w + p.r;
      if (p.x > w + p.r) p.x = -p.r;
      return p.life < p.maxLife;
    },
    render: (ctx, p) => {
      const fadeIn  = Math.min(1, p.life / 2);
      const fadeOut = Math.min(1, (p.maxLife - p.life) / 2);
      const a = 0.4 * Math.min(fadeIn, fadeOut);
      const grad = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r);
      grad.addColorStop(0,   "hsla(" + p.hue + ", 80%, 60%, " + a + ")");
      grad.addColorStop(1,   "hsla(" + p.hue + ", 80%, 60%, 0)");
      ctx.fillStyle = grad;
      ctx.fillRect(p.x - p.r, p.y - p.r, p.r*2, p.r*2);
    },
  },
  // ── Constellation tile preview ──
  // Drifts ~8-15 dots with line connections so the tile reads as
  // "particles + lines" at a glance. Renderer adds line pass after
  // the per-particle draw, matching the wallpaper-side `after()`.
  constellation: {
    targetCount: (w, h) => Math.max(8, Math.round(w * h / 1800)),
    spawn: (w, h) => ({ x: Math.random()*w, y: Math.random()*h,
                        vx: (Math.random()-0.5)*0.3, vy: (Math.random()-0.5)*0.3,
                        r: 1 + Math.random()*1.2, a: 0.6 + Math.random()*0.3 }),
    step: (p, dt, w, h) => {
      p.x += p.vx * dt * 40; p.y += p.vy * dt * 40;
      if (p.x < 0)  p.x = w; if (p.x > w) p.x = 0;
      if (p.y < 0)  p.y = h; if (p.y > h) p.y = 0;
      return true;
    },
    render: (ctx, p, _all) => {
      ctx.fillStyle = "rgba(180,210,255," + p.a + ")";
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI*2); ctx.fill();
    },
    after: (ctx, all) => {
      ctx.lineWidth = 0.5;
      const MAX = 40;
      for (let i = 0; i < all.length; i++) {
        for (let j = i + 1; j < all.length; j++) {
          const dx = all[i].x - all[j].x, dy = all[i].y - all[j].y;
          const d = Math.sqrt(dx*dx + dy*dy);
          if (d > MAX) continue;
          ctx.strokeStyle = "rgba(180,210,255," + ((1 - d / MAX) * 0.3).toFixed(3) + ")";
          ctx.beginPath();
          ctx.moveTo(all[i].x, all[i].y);
          ctx.lineTo(all[j].x, all[j].y);
          ctx.stroke();
        }
      }
    },
  },
  // ── Fireflies tile preview ──
  // Glowing yellow-green dots that pulse on independent phases.
  fireflies: {
    targetCount: (w, h) => Math.max(6, Math.round(w * h / 2400)),
    spawn: (w, h) => ({ x: Math.random()*w, y: Math.random()*h,
                        vx: (Math.random()-0.5)*0.2, vy: (Math.random()-0.5)*0.15,
                        r: 1 + Math.random()*1.2,
                        hue: 50 + Math.random()*30,
                        phase: Math.random() * Math.PI*2,
                        phaseSpeed: 0.8 + Math.random()*1.4 }),
    step: (p, dt, w, h) => {
      p.phase += dt * p.phaseSpeed;
      p.x += p.vx * dt * 40; p.y += p.vy * dt * 40;
      if (p.x < 0)  p.x = w; if (p.x > w) p.x = 0;
      if (p.y < 0)  p.y = h; if (p.y > h) p.y = 0;
      return true;
    },
    render: (ctx, p) => {
      const pulse = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(p.phase));
      const halo = p.r * 5;
      const grad = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, halo);
      grad.addColorStop(0,    "rgba(255,255,220," + (pulse*0.9) + ")");
      grad.addColorStop(0.45, "hsla(" + p.hue + ", 95%, 55%, " + (pulse*0.55) + ")");
      grad.addColorStop(1,    "rgba(0,0,0,0)");
      ctx.fillStyle = grad;
      ctx.fillRect(p.x - halo, p.y - halo, halo*2, halo*2);
    },
  },
  // ── Plasma tile preview ──
  // Three small hue-cycling blobs so the tile reads as "soft colour
  // wash" at a glance.
  plasma: {
    targetCount: () => 3,
    spawn: (w, h) => ({ x: Math.random()*w, y: Math.random()*h,
                        vx: (Math.random()-0.5)*0.2, vy: (Math.random()-0.5)*0.15,
                        r: 35 + Math.random()*25,
                        hue: Math.random()*360,
                        hueSpeed: 6 + Math.random()*8 }),
    step: (p, dt, w, h) => {
      p.hue = (p.hue + p.hueSpeed * dt) % 360;
      p.x += p.vx * dt * 40; p.y += p.vy * dt * 40;
      if (p.x < -p.r) p.x = w + p.r;
      if (p.x > w + p.r) p.x = -p.r;
      if (p.y < -p.r) p.y = h + p.r;
      if (p.y > h + p.r) p.y = -p.r;
      return true;
    },
    render: (ctx, p) => {
      const a = 0.35;
      const grad = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r);
      grad.addColorStop(0,   "hsla(" + p.hue + ", 80%, 60%, " + a + ")");
      grad.addColorStop(0.5, "hsla(" + p.hue + ", 80%, 60%, " + (a*0.4) + ")");
      grad.addColorStop(1,   "hsla(" + p.hue + ", 80%, 60%, 0)");
      ctx.fillStyle = grad;
      ctx.fillRect(p.x - p.r, p.y - p.r, p.r*2, p.r*2);
    },
  },
  // ── Vortex tile preview ──
  // Dots spiralling toward centre. Same polar-coords approach as the
  // wallpaper version, scaled down for the small tile.
  vortex: {
    targetCount: (w, h) => Math.max(14, Math.round(w * h / 700)),
    spawn: (w, h) => {
      const maxR = Math.hypot(w, h) * 0.55;
      return {
        cx: w / 2, cy: h / 2,
        angle:  Math.random() * Math.PI * 2,
        radius: maxR * (0.7 + Math.random() * 0.3),
        inSpeed:   10 + Math.random() * 8,
        spinSpeed: 0.6 + Math.random() * 0.5,
        r: 0.8 + Math.random() * 1.0,
        a: 0.55 + Math.random() * 0.35,
      };
    },
    step: (p, dt, w, h) => {
      const maxR = Math.hypot(w, h) * 0.55;
      const r = Math.max(4, p.radius);
      p.angle  += p.spinSpeed * (maxR / r) * dt;
      p.radius -= p.inSpeed * dt;
      return p.radius > 3;
    },
    render: (ctx, p) => {
      const x = p.cx + Math.cos(p.angle) * p.radius;
      const y = p.cy + Math.sin(p.angle) * p.radius;
      ctx.fillStyle = "rgba(200,220,255," + p.a + ")";
      ctx.beginPath(); ctx.arc(x, y, p.r, 0, Math.PI*2); ctx.fill();
    },
  },
  // ── Bubbles tile preview ──
  // Hollow rings rising from the bottom — same character as the
  // wallpaper preset, smaller radii.
  bubbles: {
    targetCount: (w, h) => Math.max(4, Math.round(w * h / 1600)),
    spawn: (w, h) => ({ x: Math.random()*w, y: h + 5,
                        vx: (Math.random()-0.5)*0.4,
                        vy: -(0.4 + Math.random()*0.9),
                        r: 2 + Math.random()*3,
                        growth: 0.3 + Math.random()*0.4,
                        wobble: Math.random() * Math.PI*2,
                        wobbleSpeed: 1.4 + Math.random()*1.3,
                        a: 0.4 + Math.random()*0.3 }),
    step: (p, dt, w, h) => {
      p.wobble += p.wobbleSpeed * dt;
      p.x += (p.vx + Math.sin(p.wobble) * 0.3) * dt * 40;
      p.y += p.vy * dt * 40;
      p.r += p.growth * dt;
      return p.y > -p.r * 2;
    },
    render: (ctx, p) => {
      const topFade = Math.min(1, p.y / 20);
      const a = p.a * topFade;
      ctx.strokeStyle = "rgba(200,225,255," + a + ")";
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI*2); ctx.stroke();
    },
  },
  // ── Matrix tile preview ──
  // Couple of short falling columns of digits so the tile reads as
  // "digital rain" at a glance. Simplified charset (just digits) so
  // the tiny preview doesn't get visually cluttered.
  matrix: {
    targetCount: (w) => Math.max(2, Math.round(w / 22)),
    spawn: (w, h) => ({
      x: ((Math.random() * w / 8) | 0) * 8,
      y: -10 - Math.random() * 30,
      speed: 20 + Math.random() * 35,
      len: 5 + Math.floor(Math.random() * 6),
      chars: "0123456789",
    }),
    step: (p, dt, w, h) => {
      p.y += p.speed * dt;
      return p.y - p.len * 8 < h + 5;
    },
    render: (ctx, p) => {
      ctx.font = "7px Consolas, monospace";
      ctx.textBaseline = "top";
      for (let i = 0; i < p.len; i++) {
        const y = p.y - i * 8;
        if (y < -7) continue;
        const a = (1 - i / p.len) * 0.9;
        ctx.fillStyle = i === 0
          ? "rgba(220,255,220," + a + ")"
          : "hsla(120, 80%, 55%, " + (a * 0.85) + ")";
        ctx.fillText(p.chars[(Math.random() * 10) | 0], p.x, y);
      }
    },
  },
  // ── Starfield tile preview ──
  // Few stars zooming from centre. Same polar projection as the
  // wallpaper version, smaller focal length to fit the tile.
  starfield: {
    targetCount: (w, h) => Math.max(8, Math.round(w * h / 700)),
    spawn: (w, h) => ({
      cx: w / 2, cy: h / 2,
      nx: (Math.random() - 0.5) * 2 + (Math.random() < 0.5 ? -0.2 : 0.2),
      ny: (Math.random() - 0.5) * 2 + (Math.random() < 0.5 ? -0.2 : 0.2),
      z: 1.5 + Math.random() * 3,
      speed: 0.6 + Math.random() * 0.5,
      focal: Math.min(w, h) * 0.5,
    }),
    step: (p, dt) => {
      p.z -= p.speed * dt;
      return p.z > 0.15;
    },
    render: (ctx, p) => {
      const px = p.cx + p.nx / p.z * p.focal;
      const py = p.cy + p.ny / p.z * p.focal;
      const r = Math.max(0.4, 1.5 / p.z);
      const a = Math.min(1, (4 - p.z) / 4);
      ctx.fillStyle = "rgba(220,235,255," + a + ")";
      ctx.beginPath(); ctx.arc(px, py, r, 0, Math.PI*2); ctx.fill();
    },
  },
  // ── Lightning tile preview ──
  // One short jagged line that flashes + fades. Single "particle"
  // logic, scaled down — gives the tile the right "electric arc"
  // read at small size.
  lightning: {
    targetCount: () => 1,
    spawn: (w, h) => {
      const sx = w * (0.2 + Math.random() * 0.6);
      const ex = sx + (Math.random() - 0.5) * w * 0.6;
      let pts = [{ x: sx, y: 0 }, { x: ex, y: h * 0.85 }];
      for (let d = 0; d < 3; d++) {
        const next = [pts[0]];
        const j = 8 / (d + 1);
        for (let i = 0; i < pts.length - 1; i++) {
          const a = pts[i], b = pts[i + 1];
          next.push({
            x: (a.x + b.x) / 2 + (Math.random() - 0.5) * j,
            y: (a.y + b.y) / 2 + (Math.random() - 0.5) * j,
          });
          next.push(b);
        }
        pts = next;
      }
      return { path: pts, life: 0, flashDur: 0.1, maxLife: 0.7 + Math.random() * 0.4 };
    },
    step: (p, dt) => {
      p.life += dt;
      return p.life < p.maxLife;
    },
    render: (ctx, p) => {
      let intensity;
      if (p.life < p.flashDur) intensity = 1;
      else {
        const t = (p.life - p.flashDur) / (p.maxLife - p.flashDur);
        intensity = Math.max(0, 1 - t); intensity *= intensity;
      }
      if (intensity <= 0.01) return;
      ctx.save();
      ctx.shadowColor = "rgb(180,220,255)";
      ctx.shadowBlur = 6 * intensity;
      ctx.strokeStyle = "rgba(255,255,255," + intensity + ")";
      ctx.lineWidth = 1.2; ctx.lineCap = "round"; ctx.lineJoin = "round";
      ctx.beginPath();
      for (let i = 0; i < p.path.length; i++) {
        const pt = p.path[i];
        if (i === 0) ctx.moveTo(pt.x, pt.y); else ctx.lineTo(pt.x, pt.y);
      }
      ctx.stroke();
      ctx.restore();
    },
  },
  // ── Waves tile preview ──
  // Two sine lines scrolling — same character as the wallpaper version,
  // scaled down to fit the tile.
  waves: {
    targetCount: () => 3,
    spawn: (w, h) => ({
      yBase: h * (0.25 + Math.random() * 0.5),
      amp:   3 + Math.random() * 5,
      freq:  0.05 + Math.random() * 0.06,
      speed: 1.2 + Math.random() * 1.4,
      phase: Math.random() * Math.PI * 2,
      alpha: 0.45 + Math.random() * 0.3,
    }),
    step: (p, dt) => { p.phase += p.speed * dt; return true; },
    render: (ctx, p) => {
      const w = ctx.canvas.width / (window.devicePixelRatio || 1);
      ctx.strokeStyle = "rgba(120,180,255," + p.alpha + ")";
      ctx.lineWidth = 1.2; ctx.lineCap = "round";
      ctx.beginPath();
      for (let x = 0; x <= w; x += 2) {
        const y = p.yBase + Math.sin(x * p.freq + p.phase) * p.amp;
        if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.stroke();
    },
  },
  // ── Ripples tile preview ──
  // Concentric expanding rings. Smaller maxR to fit the tile;
  // same fade-with-radius envelope as the wallpaper version.
  ripples: {
    targetCount: () => 2,
    spawn: (w, h) => ({
      x: Math.random() * w, y: Math.random() * h,
      r: 0, vr: 15 + Math.random() * 12,
      maxR: 30 + Math.random() * 20,
    }),
    step: (p, dt) => { p.r += p.vr * dt; return p.r < p.maxR; },
    render: (ctx, p) => {
      // v2.3.0-beta.2 fix: clamp radius to 0 — `p.r` can flip
      // briefly negative on the first frame after spawn when the
      // step callback runs with a small backward dt (clock skew /
      // re-entry on tab visibility change). ctx.arc throws an
      // IndexSizeError on negative radius and the whole render loop
      // unwinds.
      const r = Math.max(0, p.r);
      const t = 1 - r / p.maxR;
      const a = t * t * 0.7;
      ctx.strokeStyle = "rgba(180,220,255," + a + ")";
      ctx.lineWidth = 1; ctx.beginPath();
      ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.stroke();
    },
  },
  // ── Flowfield tile preview ──
  // Particles drifting through the same pseudo-noise vector field.
  flowfield: {
    targetCount: (w, h) => Math.max(8, Math.round(w * h / 800)),
    spawn: (w, h) => ({
      x: Math.random() * w, y: Math.random() * h,
      vx: 0, vy: 0,
      r: 0.6 + Math.random() * 0.7,
      a: 0.5 + Math.random() * 0.3,
      life: 0, maxLife: 3 + Math.random() * 3,
    }),
    step: (p, dt, w, h) => {
      p.life += dt;
      const FREQ = 0.04;
      const T = performance.now() * 0.00012;
      const angle = Math.sin(p.x * FREQ + T) * Math.PI
                  + Math.cos(p.y * FREQ - T * 1.3) * Math.PI;
      const tvx = Math.cos(angle) * 18;
      const tvy = Math.sin(angle) * 18;
      p.vx += (tvx - p.vx) * 0.06;
      p.vy += (tvy - p.vy) * 0.06;
      p.x += p.vx * dt; p.y += p.vy * dt;
      if (p.x < -5 || p.x > w + 5 || p.y < -5 || p.y > h + 5) return false;
      return p.life < p.maxLife;
    },
    render: (ctx, p) => {
      const fadeIn  = Math.min(1, p.life / 0.4);
      const fadeOut = Math.min(1, (p.maxLife - p.life) / 0.8);
      const a = p.a * Math.min(fadeIn, fadeOut);
      ctx.fillStyle = "rgba(200,220,255," + a + ")";
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill();
    },
  },
  // v1.6.1-beta hotfix6: wormhole preview tile. The full wallpaper
  // wormhole uses _cursorX/_cursorY; the preview tile has no
  // cursor so we anchor the singularity at the tile centre. Same
  // spawn-on-ring + inward+swirl velocity + gravity-on-step shape
  // as the wallpaper version, just sized for a ~160×100 tile.
  wormhole: {
    targetCount: (w, h) => Math.round(w * h / 350),
    spawn: (w, h) => {
      const angle = Math.random() * Math.PI * 2;
      const dist  = Math.min(w, h) * (0.25 + Math.random() * 0.25);
      const cx = w / 2, cy = h / 2;
      const ca = Math.cos(angle), sa = Math.sin(angle);
      const inSpeed    = 12 + Math.random() * 10;
      const swirlSpeed = 32 + Math.random() * 20;
      return {
        x: cx + ca * dist, y: cy + sa * dist,
        px: 0, py: 0,
        vx: -ca * inSpeed - sa * swirlSpeed,
        vy: -sa * inSpeed + ca * swirlSpeed,
        r: 0.7 + Math.random() * 1.0,
        hue: Math.random() < 0.5 ? 215 + Math.random() * 45
                                  : 290 + Math.random() * 40,
        a: 0.7 + Math.random() * 0.3,
      };
    },
    step: (p, dt, w, h) => {
      p.px = p.x; p.py = p.y;
      const dx = w / 2 - p.x, dy = h / 2 - p.y;
      const dsq = dx * dx + dy * dy;
      const d = Math.sqrt(dsq) + 1;
      if (d < 4) return false;
      if (d > Math.max(w, h)) return false;
      const accel = 2200 / dsq;
      p.vx += (dx / d) * accel * dt * 40;
      p.vy += (dy / d) * accel * dt * 40;
      p.vx *= 0.97; p.vy *= 0.97;
      p.x += p.vx * dt; p.y += p.vy * dt;
      return true;
    },
    render: (ctx, p) => {
      const dx = (160 / 2) - p.x, dy = (100 / 2) - p.y;
      const intensity = Math.min(1, 1.6 - Math.hypot(dx, dy) / 60);
      const a = p.a * Math.max(0.4, intensity);
      const color = "hsla(" + p.hue + ", 95%, " +
        (55 + intensity * 35) + "%, " + a + ")";
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r * (1 + intensity * 0.5), 0, Math.PI * 2);
      ctx.fill();
      const tlen = Math.abs(p.x - p.px) + Math.abs(p.y - p.py);
      if (p.px && tlen > 0.5) {
        ctx.strokeStyle = color;
        ctx.lineWidth = p.r * 0.8;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(p.px, p.py); ctx.lineTo(p.x, p.y);
        ctx.stroke();
      }
    },
  },
};

els.ambientTint.addEventListener("change", () => setSetting("ambientTint", els.ambientTint.checked));
if (els.ambientWeatherReactive) {
  els.ambientWeatherReactive.addEventListener("change",
    () => setSetting("weatherReactiveAmbient",
                     els.ambientWeatherReactive.checked));
}

// v2.3.9-beta: build pixelfx tiles (replaces the old .seg row).
// Same .fx-tile styling as the mousefx grid below; renderAll scopes
// its querySelectorAll by container so the two grids don't clobber
// each other's `.active` state.
function buildPixelfxTiles() {
  els.pixelfxTiles.innerHTML = "";
  for (const opt of PIXELFX_MODES) {
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = "fx-tile";
    tile.dataset.value = opt.value;
    const head = document.createElement("span");
    head.className = "fx-tile-head";
    const headName = document.createElement("span");
    headName.dataset.i18n = opt.nameKey;
    headName.textContent = t(opt.nameKey);
    head.append(opt.emoji + " ", headName);
    // v2.3.1: "Lively only" badge for effects that don't render
    // correctly under Wallpaper Engine's bundled CEF.
    if (opt.livelyOnly) {
      const badge = document.createElement("span");
      badge.className = "fx-tile-badge";
      badge.dataset.i18n = "fx.lively_only";
      badge.textContent = t("fx.lively_only");
      head.appendChild(badge);
    }
    const desc = document.createElement("span");
    desc.className = "fx-tile-desc";
    desc.dataset.i18n = opt.descKey;
    desc.textContent = t(opt.descKey);
    tile.append(head, desc);
    tile.addEventListener("click", () => setSetting("pixelfx", opt.value));
    els.pixelfxTiles.appendChild(tile);
  }
}
