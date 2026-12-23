// Widgets card and layout canvas.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Widgets section
// ─────────────────────────────────────────────────────────────────────────────

// Lock toggle: single source of truth is settings.widgetsLocked, which gets
// pushed back from the bridge so the preview + on-wallpaper edit mode stay
// in lockstep. Clicking the button optimistically flips the local state
// while the WS push round-trips.
els.lockToggle.addEventListener("click", () => {
  const nextLocked = settings.widgetsLocked === false ? true : false;
  sendCmd({ type: "widgets-lock", locked: nextLocked });
  settings.widgetsLocked = nextLocked;
  renderLockBar();
  renderLayoutPreview();
});

function renderLockBar() {
  const unlocked = settings.widgetsLocked === false;
  els.lockBar.classList.toggle("unlocked", unlocked);
  els.lockLabel.textContent  = t(unlocked ? "widgets.lock.unlocked"      : "widgets.lock.locked");
  els.lockHint .textContent  = t(unlocked ? "widgets.lock.hint.unlocked" : "widgets.lock.hint.locked");
  els.lockToggle.textContent = t(unlocked ? "widgets.btn.lock"           : "widgets.btn.unlock");
}

// ─────────────────────────────────────────────────────────────────────────────
// Layout preview — scaled rectangle representing the screen, with each widget
// drawn as a draggable + resizable box. Position / size flow through the
// same widget-update WS command the wallpaper page uses.
//
// Screen-resolution heuristic: the configurator never sees the actual
// monitor size, so we fit to (max(1920, maxWidgetRight), max(1080,
// maxWidgetBottom)) — that way ultrawide / 4K placements don't get clipped.
// ─────────────────────────────────────────────────────────────────────────────

let _previewScale = 1;
let _previewW = 1920;
let _previewH = 1080;
// Snap-to-grid lives in localStorage so it survives reloads / tab swaps.
// Step is in screen-CSS pixels — visualised in the preview at step * scale.
let _snapEnabled = (localStorage.getItem("cfg.snapEnabled") === "1");
let _snapStep    = parseInt(localStorage.getItem("cfg.snapStep") || "20", 10) || 20;

function snapValue(v) {
  if (!_snapEnabled || _snapStep <= 1) return v;
  return Math.round(v / _snapStep) * _snapStep;
}

function refreshSnapVisual() {
  els.layoutPreview.classList.toggle("snap-on", _snapEnabled);
  if (_snapEnabled) {
    const visualPx = Math.max(4, _snapStep * _previewScale);
    els.layoutPreview.style.setProperty("--snap-px", visualPx + "px");
  }
}

// Initial control state from persisted value
onReady(() => {
  if (els.snapToggle) {
    els.snapToggle.checked = _snapEnabled;
    els.snapStep.value     = String(_snapStep);
    els.snapToggle.addEventListener("change", () => {
      _snapEnabled = els.snapToggle.checked;
      localStorage.setItem("cfg.snapEnabled", _snapEnabled ? "1" : "0");
      refreshSnapVisual();
    });
    els.snapStep.addEventListener("change", () => {
      const v = parseInt(els.snapStep.value, 10);
      if (isFinite(v) && v > 0) {
        _snapStep = v;
        localStorage.setItem("cfg.snapStep", String(_snapStep));
        refreshSnapVisual();
      }
    });
  }
  if (els.livePreviewToggle) {
    // v1.5.0-beta hotfix: default OFF instead of ON. Real-hardware
    // perf trace showed the live-preview iframe is the single
    // largest CPU contributor on the Configurator tab — it renders
    // the entire wallpaper page again (ambient effects, glow zones,
    // audio glow, widgets) in parallel to the real wallpaper inside
    // Lively / WE. At higher SignalRGB grid resolutions the DOM
    // grid renderer alone produces tens of thousands of paint
    // events per second. Existing users who liked it ON have their
    // localStorage value preserved; only new installs / new
    // browsers see the safer default.
    const stored = localStorage.getItem("cfg.livePreview");
    const startOn = stored === "1";
    els.livePreviewToggle.checked = startOn;
    setLivePreviewVisible(startOn);
    els.livePreviewToggle.addEventListener("change",
      () => setLivePreviewVisible(els.livePreviewToggle.checked));
  }
  if (els.livePreviewRefresh) {
    els.livePreviewRefresh.addEventListener("click", refreshLivePreview);
  }
});

// ── Live preview iframe (v1.2-dev) ──
// Points at the bridge's /wallpaper route with the same screen index
// the user is currently viewing in the Configurator. ?preview=1 tells
// the wallpaper page to disable parallax / pixelfx / audio-glow so the
// iframe doesn't fight with the on-desktop instance running in
// Lively / WE. Aspect ratio synced from viewportW/H when the wallpaper
// has connected, falls back to 16:9 before that.
function _liveIframeSrc() {
  // Cache-bust on each (re)load so HTML / JS changes in dev runs
  // surface immediately when the user hits Reload preview.
  return "/wallpaper?screen=" + activeScreen + "&preview=1&t=" + Date.now();
}
function refreshLivePreview() {
  if (!els.livePreviewIframe) return;
  els.livePreviewIframe.src = _liveIframeSrc();
  // Iframe contents repaint after the src change finishes loading;
  // re-sync the scale once that happens so the freshly-loaded
  // wallpaper page renders at the right downscale ratio. One-shot
  // listener replaces itself on every refresh so we don't stack.
  const onLoad = () => {
    syncLivePreviewScale();
    els.livePreviewIframe.removeEventListener("load", onLoad);
  };
  els.livePreviewIframe.addEventListener("load", onLoad);
}
// v2.2.0-beta: maximize toggle for the live preview iframe.
// Re-fires syncLivePreviewScale so the iframe re-down-scales to fit
// the new container size.
function _toggleLivePreviewMaximize() {
  const frame = els.livePreviewFrame;
  if (!frame) return;
  frame.classList.toggle("maximized");
  // Allow CSS to settle before re-measuring the container width.
  requestAnimationFrame(() => syncLivePreviewScale());
}
document.addEventListener("DOMContentLoaded", () => {
  const btn = document.getElementById("live-preview-maximize");
  if (btn) btn.addEventListener("click", _toggleLivePreviewMaximize);
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  const frame = els.livePreviewFrame;
  if (frame && frame.classList.contains("maximized")) {
    _toggleLivePreviewMaximize();
  }
});

function syncLivePreviewAspect() {
  if (!els.livePreviewFrame) return;
  const w = settings.viewportW || 1920;
  const h = settings.viewportH || 1080;
  els.livePreviewFrame.style.setProperty("--live-preview-ar", w + " / " + h);
  // Recompute the scale too — viewport dims drive both the aspect
  // ratio of the container AND the down-scale factor of the iframe
  // content (so widgets render at the right relative size).
  syncLivePreviewScale();
}

// Size the iframe to the screen's NATIVE canvas dimensions, then
// scale the whole thing down to fit the preview container's width.
// Has to run after the iframe is in the DOM, after we know the
// viewport size from settings, and on every container-width change
// (window resize).
function syncLivePreviewScale() {
  const iframe = els.livePreviewIframe;
  const frame  = els.livePreviewFrame;
  if (!iframe || !frame) return;
  const nativeW = settings.viewportW || 1920;
  const nativeH = settings.viewportH || 1080;
  // Wait for the next animation frame so the container has its
  // final width after the aspect-ratio recalc.
  requestAnimationFrame(() => {
    const containerW = frame.clientWidth || 1;
    const scale = containerW / nativeW;
    iframe.style.width  = nativeW + "px";
    iframe.style.height = nativeH + "px";
    iframe.style.transform = "scale(" + scale + ")";
  });
}

// Window-resize keeps the scale in sync as the user drags the
// browser window or expands / collapses the configurator sidebar.
window.addEventListener("resize", () => {
  if (typeof syncLivePreviewScale === "function") syncLivePreviewScale();
});
function setLivePreviewVisible(on) {
  if (!els.livePreviewWrap) return;
  els.livePreviewWrap.classList.toggle("collapsed", !on);
  if (on) {
    if (!els.livePreviewIframe.src
        || els.livePreviewIframe.src === "about:blank") {
      refreshLivePreview();
    }
  } else if (els.livePreviewIframe) {
    // v1.5.0-beta-hotfix: a `display:none` iframe still runs every
    // rAF loop + holds its WS connection. The live wallpaper page
    // inside is full-rate (ambient effects + glow zones + audio
    // glow + sysstats) → user's Performance profile showed
    // "Animation" eating 28% of total + 7× JS-heap growth in 7 s
    // from the iframe alone. Actively navigate to about:blank to
    // kill every rAF, WS, and event listener inside.
    try { els.livePreviewIframe.src = "about:blank"; } catch (_) {}
  }
  try { localStorage.setItem("cfg.livePreview", on ? "1" : "0"); } catch (_) {}
}

function computePreviewCanvasSize() {
  const list = settings.widgets || [];
  // Prefer the actual viewport reported by the wallpaper page (so 4K
  // monitors show the real canvas instead of a guess). Fall back to
  // FullHD when the wallpaper hasn't connected yet, and extend the
  // canvas if any widget is placed beyond either bound.
  let maxX = settings.viewportW || 1920;
  let maxY = settings.viewportH || 1080;
  for (const w of list) {
    if (w.x + w.w > maxX) maxX = w.x + w.w;
    if (w.y + w.h > maxY) maxY = w.y + w.h;
  }
  _previewW = maxX;
  _previewH = maxY;
}

function applyPreviewSize() {
  // Container has flexible width; height derived from aspect ratio.
  const containerW = els.layoutPreview.parentElement.clientWidth - 22;  // padding
  _previewScale = containerW / _previewW;
  els.layoutPreview.style.width  = "100%";
  els.layoutPreview.style.height = Math.round(_previewH * _previewScale) + "px";
  const known = settings.viewportW && settings.viewportH;
  els.previewStat.textContent = t(
    known ? "widgets.canvas_size" : "widgets.canvas_unknown", { w: _previewW, h: _previewH });
  // The real picture behind the boxes, dimmed, so placement can be
  // judged without the live preview.
  const url = _hdThumbUrl(settings.bgImageUrl || settings.bgImage);
  els.layoutPreview.style.setProperty("--stage-bg", url ? `url("${url}")` : "none");
}

function renderLayoutPreview() {
  const unlocked = settings.widgetsLocked === false;
  els.layoutPreview.classList.toggle("unlocked", unlocked);
  els.layoutPreview.classList.toggle("locked", !unlocked);
  computePreviewCanvasSize();
  applyPreviewSize();
  syncLivePreviewAspect();
  refreshSnapVisual();

  const list = settings.widgets || [];
  els.layoutPreview.innerHTML = "";
  for (const w of list) {
    const box = document.createElement("div");
    box.className = "preview-widget";
    box.dataset.id = w.id;
    box.dataset.x = String(w.x);
    box.dataset.y = String(w.y);
    box.dataset.w = String(w.w);
    box.dataset.h = String(w.h);
    box.style.left   = (w.x * _previewScale) + "px";
    box.style.top    = (w.y * _previewScale) + "px";
    box.style.width  = (w.w * _previewScale) + "px";
    box.style.height = (w.h * _previewScale) + "px";
    const def = WIDGET_CATALOG[w.type];
    // Label: widget name + a small indicator showing how the widget
    // is being styled on the actual wallpaper. Helps the user spot
    // a misconfigured override without flipping over to the wallpaper.
    const opts = w.options || {};
    const globalTile = settings.widgetTileStyle || "off";
    const tileOverride = opts.tileStyle && opts.tileStyle !== "inherit"
                       ? opts.tileStyle : null;
    const effectiveTile = tileOverride || globalTile;
    const tileBadge = (effectiveTile && effectiveTile !== "off")
                    ? " · " + effectiveTile : "";
    const alignBadge = (opts.textAlign && opts.textAlign !== "left")
                     ? " · " + opts.textAlign : "";
    const scaleBadge = (opts.textScale && opts.textScale !== 1)
                     ? " · " + Math.round(opts.textScale * 100) + "%" : "";
    box.textContent = (def ? _widgetLabel(def) : w.type) + tileBadge + alignBadge + scaleBadge;
    // Subtle visual cue for overrides — gives the preview-widget a
    // slightly different tint when the user has customised it, so it
    // stands out from inherited-default siblings.
    if (tileOverride) box.classList.add("preview-tile-override");
    box.style.textAlign = opts.textAlign || "center";
    const handle = document.createElement("div");
    handle.className = "resize-handle";
    box.appendChild(handle);
    els.layoutPreview.appendChild(box);
    bindPreviewDrag(box, w.id);
    bindPreviewResize(box, handle, w.id);
  }
}

function bindPreviewDrag(box, id) {
  let startClientX, startClientY, originX, originY, captured = false;
  box.addEventListener("pointerdown", (e) => {
    if (settings.widgetsLocked !== false) return;
    if (e.target.classList.contains("resize-handle")) return;
    e.preventDefault();
    box.setPointerCapture(e.pointerId);
    captured = true;
    startClientX = e.clientX; startClientY = e.clientY;
    originX = parseFloat(box.dataset.x);
    originY = parseFloat(box.dataset.y);
    box.classList.add("dragging");
  });
  box.addEventListener("pointermove", (e) => {
    if (!captured) return;
    const dx = (e.clientX - startClientX) / _previewScale;
    const dy = (e.clientY - startClientY) / _previewScale;
    let nx = Math.max(0, Math.min(_previewW - parseFloat(box.dataset.w), originX + dx));
    let ny = Math.max(0, Math.min(_previewH - parseFloat(box.dataset.h), originY + dy));
    // Snap to grid (screen-pixel step). Visual & persisted values both
    // snap so the drag feels "clicky" against the grid.
    nx = snapValue(nx);
    ny = snapValue(ny);
    box.dataset.x = String(nx);
    box.dataset.y = String(ny);
    box.style.left = (nx * _previewScale) + "px";
    box.style.top  = (ny * _previewScale) + "px";
  });
  const finish = (e) => {
    if (!captured) return;
    captured = false;
    try { box.releasePointerCapture(e.pointerId); } catch (_) {}
    box.classList.remove("dragging");
    const x = Math.round(parseFloat(box.dataset.x));
    const y = Math.round(parseFloat(box.dataset.y));
    sendCmd({ type: "widget-update", id, x, y });
  };
  box.addEventListener("pointerup",     finish);
  box.addEventListener("pointercancel", finish);
}

function bindPreviewResize(box, handle, id) {
  let startClientX, startClientY, startW, startH, captured = false;
  handle.addEventListener("pointerdown", (e) => {
    if (settings.widgetsLocked !== false) return;
    e.preventDefault(); e.stopPropagation();
    handle.setPointerCapture(e.pointerId);
    captured = true;
    startClientX = e.clientX; startClientY = e.clientY;
    startW = parseFloat(box.dataset.w);
    startH = parseFloat(box.dataset.h);
  });
  handle.addEventListener("pointermove", (e) => {
    if (!captured) return;
    const dw = (e.clientX - startClientX) / _previewScale;
    const dh = (e.clientY - startClientY) / _previewScale;
    let nw = Math.max(60, startW + dw);
    let nh = Math.max(60, startH + dh);
    nw = Math.max(60, snapValue(nw));
    nh = Math.max(60, snapValue(nh));
    box.dataset.w = String(nw);
    box.dataset.h = String(nh);
    box.style.width  = (nw * _previewScale) + "px";
    box.style.height = (nh * _previewScale) + "px";
  });
  const finish = (e) => {
    if (!captured) return;
    captured = false;
    try { handle.releasePointerCapture(e.pointerId); } catch (_) {}
    const w = Math.round(parseFloat(box.dataset.w));
    const h = Math.round(parseFloat(box.dataset.h));
    sendCmd({ type: "widget-update", id, w, h });
  };
  handle.addEventListener("pointerup",     finish);
  handle.addEventListener("pointercancel", finish);
}

// Keep the preview proportional when the configurator window resizes.
window.addEventListener("resize", () => {
  if (els.layoutPreview.children.length > 0) renderLayoutPreview();
});

function buildAddGrid() {
  els.addGrid.innerHTML = "";
  for (const [type, def] of Object.entries(WIDGET_CATALOG)) {
    const b = document.createElement("button");
    b.className = "add-btn";
    const localLabel = _widgetLabel(def);
    b.title = t("widget.add_tooltip", { label: localLabel })
              || ("Add " + localLabel);
    b.innerHTML = def.icon + '<span class="add-btn-label">' + escapeHtml(localLabel) + '</span>';
    b.addEventListener("click", () => {
      sendCmd({ type: "widget-add", widgetType: type });
      toast(t("widget.added_toast", { label: localLabel })
            || ("Added " + localLabel), "good");
    });
    els.addGrid.appendChild(b);
  }
}

function renderWidgetList() {
  els.widgetList.innerHTML = "";
  const list = settings.widgets || [];
  if (list.length === 0) {
    const e = document.createElement("div");
    e.className = "empty-widgets";
    e.textContent = t("widgets.empty");
    els.widgetList.appendChild(e);
    return;
  }
  for (const w of list) {
    const def = WIDGET_CATALOG[w.type];
    const row = document.createElement("div");
    row.className = "widget-item";
    const icon = document.createElement("div");
    icon.className = "w-icon";
    icon.innerHTML = def ? def.icon : "?";
    const meta = document.createElement("div");
    meta.className = "w-meta";
    const title = document.createElement("div");
    title.className = "w-title";
    title.textContent = def ? _widgetLabel(def) : w.type;
    const sub = document.createElement("div");
    sub.className = "w-sub";
    sub.textContent = (def && def.describe) ? def.describe(w.options || {}) : "";
    meta.appendChild(title); meta.appendChild(sub);
    const acts = document.createElement("div");
    acts.className = "w-actions";
    const configure = document.createElement("button");
    configure.className = "btn";
    configure.textContent = t("widget.btn.configure");
    // Every widget exposes the universal options (text align / scale /
     // tile style) so the Configure button is always live, even on
     // CPU/RAM meters whose own schema is empty.
    configure.disabled = !def;
    configure.addEventListener("click", () => openOptionsModal(w));
    const remove = document.createElement("button");
    remove.className = "btn danger";
    remove.textContent = t("widget.btn.remove");
    remove.addEventListener("click", () => {
      sendCmd({ type: "widget-remove", id: w.id });
      const removedLabel = def ? _widgetLabel(def) : w.type;
      toast(t("widget.removed_toast", { label: removedLabel })
            || ("Removed " + removedLabel), "good");
    });
    acts.appendChild(configure); acts.appendChild(remove);
    row.appendChild(icon); row.appendChild(meta); row.appendChild(acts);
    els.widgetList.appendChild(row);
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Options modal — builds a form from the widget type's schema.
// ─────────────────────────────────────────────────────────────────────────────

let modalState = null;   // { id, options: {…edited fields} }

// Build the sensor-dropdown's options list from a /hwmon/sensors
// payload (or from an empty stub if the fetch hasn't returned yet
// or LHM is offline). Pure-function — no side effects — so the
// caller decides whether this overwrites `def.schema` (initial
// build) or just repaints the <select> element (async refresh).
function _buildSensorOptions(payload, currentValue) {
  const items     = (payload && Array.isArray(payload.items))    ? payload.items    : [];
  const status    = (payload && payload.status)                  ? payload.status   : {};
  const online    = !!status.online;
  const lastError = status.lastError || "";
  const bytes     = status.lastPayloadBytes || 0;
  const options = [];
  if (items.length === 0) {
    let placeholder;
    // v2.6.0: SignalRGB's own sensors come first -- they need no extra
    // app -- so when there are none, say why before mentioning LHM.
    const sig = (status.sources && status.sources.signalrgb) || null;
    if (sig && sig.state && sig.state !== "online") {
      placeholder = t("sensors.picker_none",
        { hint: sensorStateText(sig.state, 0, sig.version) });
    } else if (!online && (lastError === "offline" || lastError === "")) {
      placeholder = "(LibreHardwareMonitor not detected — see Help → Tips)";
    } else if (online && bytes > 0) {
      placeholder = "(LHM reachable, " + bytes + " B response, but 0 sensors parsed — check bridge log)";
    } else if (lastError) {
      placeholder = "(LHM error: " + lastError + ")";
    } else {
      placeholder = "(loading…)";
    }
    options.push({ value: "", label: placeholder });
  } else {
    options.push({ value: "", label: "(no sensor — leave widget blank)" });
    // v1.2.13: group sensors by their LHM tree position so the
    // dropdown isn't an unfilterable flat list. LHM's path shape is
    // "<host> / <device> / <category> / <leaf>" — we strip the host
    // (just noise on a single-machine setup), join device + category
    // as the <optgroup> label, and use the leaf as the option label.
    // Items get sorted by group label first, leaf second, so related
    // sensors land next to each other regardless of the order LHM
    // happens to enumerate them.
    const sorted = items.slice().sort((a, b) => {
      const pa = String(a.path || ""), pb = String(b.path || "");
      return pa.localeCompare(pb);
    });
    for (const it of sorted) {
      const segments = String(it.path || "").split(" / ");
      const leaf = segments.pop() || it.path;
      // Drop the leading "host" segment when there's at least 3
      // segments left over — single-host setups want shorter labels.
      const groupSegs = segments.length > 2
        ? segments.slice(1)
        : segments;
      const group = groupSegs.length ? groupSegs.join(" / ") : "Other";
      const unit = it.unit ? " " + it.unit : "";
      const sample = (typeof it.value === "number")
        ? " · " + it.value.toFixed(1) + unit
        : "";
      options.push({ value: it.path, label: leaf + sample, group });
    }
  }
  if (currentValue &&
      !options.some((o) => o.value === currentValue)) {
    options.unshift({ value: currentValue,
                      label: currentValue.split(" / ").pop() + " (saved, currently offline)" });
  }
  return options;
}

// Async fetch + late-bind variant. Newer CEF / Chromium builds
// block synchronous XHR on the main thread (the previous version
// silently fell into its catch handler and showed "LHM not
// detected" even when the bridge was returning 322 sensors fine).
// Now we open the modal immediately with a "(loading…)" placeholder
// and patch the <select>'s options when the async fetch comes back.
function refreshHardwareSensorSchema(def, currentValue) {
  const field = def.schema.find((f) => f.key === "sensorPath");
  if (!field) return;
  // Seed with a loading placeholder (or the user's saved-but-offline
  // value if one exists). Renderer reads field.options synchronously
  // immediately after this call returns.
  field.options = _buildSensorOptions(null, currentValue);
  // Kick off the real fetch. When it lands we mutate field.options
  // again AND patch the live <select> element if the modal is still
  // open with this widget's schema.
  fetch("/hwmon/sensors", { cache: "no-store" })
    .then((r) => r.ok ? r.json() : null)
    .then((cfg) => {
      const opts = _buildSensorOptions(cfg, currentValue);
      field.options = opts;
      // Repaint the live <select> if the modal is still open and
      // we're still editing this widget's options. The renderer's
      // dom id is "f-<key>" — see openOptionsModal.
      const sel = document.getElementById("f-sensorPath");
      if (!sel) return;
      const prevValue = sel.value;
      sel.innerHTML = "";
      // v1.2.13: same optgroup logic the modal renderer uses (see
      // openOptionsModal "select" branch). Keeps the categorised
      // tree on the late-bound refresh.
      let curGroup = null, curGroupEl = null;
      for (const o of opts) {
        const opt = document.createElement("option");
        opt.value = String(o.value);
        opt.textContent = o.label;
        const g = o.group || null;
        if (g) {
          if (g !== curGroup) {
            curGroupEl = document.createElement("optgroup");
            curGroupEl.label = g;
            sel.appendChild(curGroupEl);
            curGroup = g;
          }
          curGroupEl.appendChild(opt);
        } else {
          sel.appendChild(opt);
          curGroup = null;
          curGroupEl = null;
        }
      }
      // Preserve the dropdown's currently-shown selection across the
      // refresh. If the saved value re-appears in the new options
      // (LHM came back online), select that; otherwise leave the
      // dropdown on whatever the user had focus on.
      if (opts.some((o) => o.value === prevValue)) {
        sel.value = prevValue;
      } else if (currentValue &&
                 opts.some((o) => o.value === currentValue)) {
        sel.value = currentValue;
      }
    })
    .catch(() => {
      // Network / parse failure — leave the placeholder in place.
    });
}

// Wallpaper-page gear icon → opens Configurator with
// ?editWidget=<id>&editScreen=<n>. We can't open the modal until both
// (a) the right screen tab is active so settings.widgets has the
// matching id, AND (b) the WS push has arrived. handleEditWidgetDeepLink
// runs after every settings push; once it finds the widget it clears
// the flag so further pushes don't keep re-opening the modal.
let _pendingEditWidgetId = null;

(function _parseEditWidgetFromUrl() {
  try {
    const params = new URLSearchParams(window.location.search);
    const wid = params.get("editWidget");
    const scr = params.get("editScreen");
    if (!wid) return;
    _pendingEditWidgetId = wid;
    // Switch to the requested screen immediately so the next settings
    // push lands on the right tab. Defer until the WS is set up.
    if (scr != null) {
      const n = parseInt(scr, 10);
      if (Number.isFinite(n) && n >= 0 && n < N_SCREENS) {
        // switchScreen() runs *after* tabs are built (above) but we
        // might still be before connect(). Setting activeScreen here
        // is enough — connect() reads it.
        if (n !== activeScreen) {
          activeScreen = n;
          document.querySelectorAll(".tab").forEach((t) => {
            t.classList.toggle("active", parseInt(t.dataset.screen, 10) === n);
          });
        }
      }
    }
    // Clean the URL so a hard reload doesn't re-fire the deep-link.
    try {
      const u = new URL(window.location.href);
      u.searchParams.delete("editWidget");
      u.searchParams.delete("editScreen");
      window.history.replaceState({}, "", u.toString());
    } catch (_) {}
  } catch (_) {}
})();

function handleEditWidgetDeepLink() {
  if (!_pendingEditWidgetId) return;
  const widgets = (settings && Array.isArray(settings.widgets)) ? settings.widgets : [];
  const w = widgets.find((it) => it && it.id === _pendingEditWidgetId);
  if (!w) {
    // Widget not on this screen yet — could be a mismatched
    // editScreen, or settings still inbound. Clear so we don't
    // pin forever; the user can retry from the wallpaper.
    _pendingEditWidgetId = null;
    return;
  }
  _pendingEditWidgetId = null;
  openOptionsModal(w);
  // Scroll the Widgets card into view so the modal feels anchored
  // to the surrounding context.
  try {
    const card = document.getElementById("card-widgets");
    if (card) card.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (_) {}
}

// Universal options every widget honours (text alignment, text-size
// scale, per-widget tile-style override). Rendered after the
// widget-specific schema fields, separated by a small heading row so
// the user can tell type-specific knobs from project-wide ones.
const UNIVERSAL_WIDGET_FIELDS = [
  { key: "showHeader", label: "Show header bar (icon + title + actions)", type: "boolean" },
  { key: "textAlign", label: "Text alignment", type: "select",
    options: [
      { value: "left",   label: "Left" },
      { value: "center", label: "Centered" },
      { value: "right",  label: "Right" },
    ] },
  { key: "textScale", label: "Text size", type: "select",
    options: [
      { value: 0.5,  label: "50 %" },
      { value: 0.75, label: "75 %" },
      { value: 1,    label: "100 % (default)" },
      { value: 1.25, label: "125 %" },
      { value: 1.5,  label: "150 %" },
      { value: 2,    label: "200 %" },
    ] },
  { key: "tileStyle", label: "Tile style", type: "select",
    options: [
      { value: "inherit", label: "Inherit (use global tile style)" },
      { value: "off",     label: "Off — transparent overlay" },
      { value: "glass",   label: "Glass — frosted acrylic" },
      { value: "solid",   label: "Solid — opaque dark fill" },
      { value: "clear",   label: "Clear — minimal outline" },
    ] },
];
