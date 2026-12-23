// Monitor wall.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Monitor Wall
//
// One slot per active monitor, arranged in a user-chosen layout
// (horizontal row / 2×2 / vertical column). Each slot accepts a file
// drop / file pick / library pick; the slot remembers the loaded
// image as a {blob, name, width, height} record. *Apply Wall* iterates
// the slots and POSTs each blob to `/screen/<idx>/background` so
// every screen gets its own image in one batch — generalises the
// existing per-screen Apply / Split buttons.
//
// Frame aspect ratios come from `/config`'s viewportW/H per screen
// when available so an ultrawide tile actually looks ultrawide. Falls
// back to a 16:9 default when no page has connected to that screen
// yet.
// ─────────────────────────────────────────────────────────────────────────────

// v1.2.5: two-layer model.
//   bridgeScreens[]  — what the bridge actually reports (one entry per
//                      screenCount), each with reportedW/reportedH/bgImage.
//   monitorSetup[]   — user's declaration of how each bridge screen
//                      really splits into physical monitors. Modes:
//                        "single"   → 1 tile, full bridge resolution.
//                        "span-h"   → 2 tiles side-by-side, each w/2.
//                        "span-v"   → 2 tiles stacked, each h/2.
//                      Persisted in localStorage so the user only
//                      declares their span layout once.
//   wallScreens[]    — flat list of tile descriptors built from
//                      bridgeScreens + monitorSetup. Each tile knows
//                      which bridge screen + sub-index it covers and
//                      what its visual W/H + offset within the bridge
//                      screen are. This is what renderWall iterates.
//   wallSlots[]      — one entry per wallScreens entry (stays in
//                      lockstep on every loadWallViewports).
let bridgeScreens     = [];
let monitorSetup      = [];
let wallScreens       = [];   // flat tile descriptors
let wallSlots         = [];
let wallScreenCount   = 0;    // = wallScreens.length (kept for legacy refs)
let bridgeScreenCount = 1;    // = bridgeScreens.length

// v1.2.7: bridge-screen-count override removed. Builder now uses
// /config's `screenCount` directly. Anyone needing to test other
// counts can change `screenCount` in the Configurator's System
// section. The localStorage key is also wiped on startup so the
// migration is automatic and we don't carry forward stale state.
try { localStorage.removeItem("signalrgb.builder.wall_screen_count"); }
catch (_) {}

// v1.2.8: monitorSetup is bridge-owned now (per-screen field in
// bridge config, edited from the Configurator's screen popover). We
// no longer write it from here — loadWallViewports pulls the live
// value from /config. The old localStorage key is wiped on startup
// so stale state from v1.2.5-1.2.7 doesn't shadow the bridge value.
const MONITOR_SETUP_KEY = "signalrgb.builder.monitor_setup";
try { localStorage.removeItem(MONITOR_SETUP_KEY); } catch (_) {}
function saveMonitorSetup() { /* no-op since v1.2.8 */ }

// Build the flat wallScreens (= tile descriptors) from bridgeScreens
// + monitorSetup. One bridge screen produces one or two tiles
// depending on its declared mode.
//
// v1.2.6: per-tile orientation. When a tile is declared "portrait"
// the user's edit canvas is swapped (long-axis becomes vertical) and
// the composite step rotates the image 90° CW so it lands correctly
// inside its landscape-shaped bridge slot. The physical monitor is
// assumed to be rotated by Windows already — same image content,
// rendered in the right orientation by the OS.
function _tileOrientation(setup, subIdx) {
  if (!setup || !Array.isArray(setup.orientations)) return "landscape";
  return setup.orientations[subIdx] === "portrait" ? "portrait" : "landscape";
}

function rebuildWallScreens() {
  wallScreens = [];
  for (let i = 0; i < bridgeScreens.length; i++) {
    const bs    = bridgeScreens[i];
    const setup = monitorSetup[i] || { mode: "single" };
    const mode  = setup.mode || "single";

    const make = (subIdx, slotW, slotH, xOff, yOff) => {
      // Single mode forces landscape — its tile IS the bridge's
      // reported viewport, so no rotation makes sense. Span modes
      // read the per-sub-tile orientation flag set by the toggle UI.
      const orient = (mode === "single")
        ? "landscape"
        : _tileOrientation(setup, subIdx);
      // User-facing edit canvas: swapped on portrait so the user works
      // on a portrait surface; bridge slot dimensions (slotW/slotH) +
      // offset stay as-is — they describe where the (rotated) image
      // lands inside the bridge-resolution composite.
      const eW = (orient === "portrait") ? slotH : slotW;
      const eH = (orient === "portrait") ? slotW : slotH;
      wallScreens.push({
        bridgeIdx: i, subIdx,
        w: eW, h: eH,                     // user-facing edit canvas
        slotW: slotW, slotH: slotH,       // bridge composite slot
        bridgeW: bs.reportedW, bridgeH: bs.reportedH,
        xOffset: xOff, yOffset: yOff,
        orientation: orient,
        bgImage: bs.bgImage,
      });
    };

    if (mode === "span-h") {
      const halfW = Math.floor(bs.reportedW / 2);
      const restW = bs.reportedW - halfW;
      make(0, halfW, bs.reportedH, 0,     0);
      make(1, restW, bs.reportedH, halfW, 0);
    } else if (mode === "span-v") {
      const halfH = Math.floor(bs.reportedH / 2);
      const restH = bs.reportedH - halfH;
      make(0, bs.reportedW, halfH, 0, 0);
      make(1, bs.reportedW, restH, 0, halfH);
    } else {
      make(0, bs.reportedW, bs.reportedH, 0, 0);
    }
  }
  wallScreenCount = wallScreens.length;
  // Slots array is keyed by wallScreens index — keep aligned.
  while (wallSlots.length < wallScreenCount) wallSlots.push(null);
  wallSlots.length = wallScreenCount;
}

// v1.2.13: abort the previous in-flight /config fetch when a fresh
// loadWallViewports fires. Visibilitychange + 3s interval can stack
// up; without abort the last (not the most recent) wins on slow
// connections and the Wall paint flickers between states.
let _wallViewportsAbort = null;
async function loadWallViewports() {
  try {
    if (_wallViewportsAbort) {
      try { _wallViewportsAbort.abort(); } catch (_) {}
    }
    const ctrl = new AbortController();
    _wallViewportsAbort = ctrl;
    const r = await fetch("/config", { cache: "no-store", signal: ctrl.signal });
    if (_wallViewportsAbort === ctrl) _wallViewportsAbort = null;
    if (!r.ok) return;
    const cfg = await r.json();
    const detectedCount = Math.max(1, Math.min(4, parseInt(cfg.screenCount, 10) || 1));
    bridgeScreenCount = detectedCount;
    bridgeScreens = [];
    const arr = Array.isArray(cfg.screens) ? cfg.screens : [];
    for (let i = 0; i < bridgeScreenCount; i++) {
      const s = arr[i] || {};
      const w = parseInt(s.viewportW, 10) || 0;
      const h = parseInt(s.viewportH, 10) || 0;
      bridgeScreens.push({
        reportedW: w > 0 ? w : 1920,
        reportedH: h > 0 ? h : 1080,
        bgImage:   String(s.bgImage || ""),
      });
    }
    // v1.2.8: pull monitorSetup directly from /config — single source
    // of truth lives in bridge.config["screens"][i]["monitorSetup"],
    // edited via the Configurator's screen-popover. The Builder is
    // read-only for this field now (it'd otherwise race with the
    // Configurator over who owns the value).
    monitorSetup = [];
    for (let i = 0; i < bridgeScreenCount; i++) {
      const s = arr[i] || {};
      const ms = (s && typeof s.monitorSetup === "object" && s.monitorSetup)
        ? s.monitorSetup
        : { mode: "single", orientations: ["landscape"] };
      monitorSetup.push({
        mode: ms.mode || "single",
        orientations: Array.isArray(ms.orientations) ? ms.orientations.slice() : ["landscape"],
      });
    }

    rebuildWallScreens();
  } catch (_) { /* keep current state */ }
  renderMonitorSetup();
  renderWall();
}

// Render the per-bridge-screen mode-picker row list. Tile preview
// next to each picker visually confirms what mode will produce.
// v1.2.8: read-only summary. Edit happens in the Configurator's
// screen-popover; the Builder just shows the current setup + a link.
function renderMonitorSetup() {
  const host = document.getElementById("monitor-setup-list");
  if (!host) return;
  host.innerHTML = "";
  for (let i = 0; i < bridgeScreens.length; i++) {
    const bs   = bridgeScreens[i];
    const setup = monitorSetup[i] || { mode: "single", orientations: ["landscape"] };
    const mode  = setup.mode || "single";
    const row = document.createElement("div");
    row.className = "monitor-setup-row";

    const bridgeLbl = document.createElement("span");
    bridgeLbl.className = "ms-bridge";
    bridgeLbl.textContent = t("setup.bridge_screen", { n: i + 1 });
    row.appendChild(bridgeLbl);

    const resLbl = document.createElement("span");
    resLbl.className = "ms-res";
    resLbl.textContent = bs.reportedW + " × " + bs.reportedH;
    row.appendChild(resLbl);

    // Mode summary (read-only chip). Adds the orientation chips for
    // span modes so the user can verify the layout at a glance.
    const summary = document.createElement("span");
    summary.className = "ms-summary";
    let summaryText = t("setup.mode." + mode.replace("-", "_"));
    if (mode !== "single" && Array.isArray(setup.orientations)) {
      const tags = setup.orientations.map((o) =>
        (o === "portrait") ? t("setup.orient.portrait_short") : t("setup.orient.landscape_short"));
      summaryText += " " + tags.join(" ");
    }
    summary.textContent = summaryText;
    row.appendChild(summary);

    // Tile preview — visual confirmation of the split.
    const preview = document.createElement("div");
    preview.className = "ms-preview";
    if (mode === "span-h") {
      preview.innerHTML =
        '<div class="ms-tile" style="width: 16px; height: 18px;"></div>' +
        '<div class="ms-tile" style="width: 16px; height: 18px;"></div>';
    } else if (mode === "span-v") {
      const col = document.createElement("div");
      col.style.display = "flex"; col.style.flexDirection = "column"; col.style.gap = "2px";
      col.innerHTML =
        '<div class="ms-tile" style="width: 34px; height: 8px;"></div>' +
        '<div class="ms-tile" style="width: 34px; height: 8px;"></div>';
      preview.appendChild(col);
    } else {
      preview.innerHTML = '<div class="ms-tile" style="width: 34px; height: 18px;"></div>';
    }
    row.appendChild(preview);

    host.appendChild(row);
  }

  // Edit-in-Configurator link below the rows — opens the Configurator
  // in a new tab where the user can change the mode + orientation via
  // the screen-popover.
  if (bridgeScreens.length > 0) {
    const editLink = document.createElement("a");
    editLink.className = "ms-edit-link";
    editLink.href = "/configurator";
    editLink.target = "_blank";
    editLink.rel = "noopener";
    editLink.textContent = t("setup.edit_in_configurator");
    host.appendChild(editLink);
  }
}

// v1.2.7: bindWallScreenCountPicker removed — the dropdown is gone.

// Mirror the wallpaper page's path normaliser: http(s)/data URLs pass
// through; file:// + absolute paths route through the /image proxy.
// Used to paint each frame with the screen's current bgImage.
function currentBgUrl(bgPath) {
  if (!bgPath) return "";
  const p = String(bgPath).trim();
  if (!p) return "";
  if (/^(https?:|data:)/i.test(p)) return p;
  const cleaned = p.replace(/^file:\/{2,3}/i, "");
  return "/image?path=" + encodeURIComponent(cleaned);
}

function frameSizeFor(viewport, layout) {
  // v1.2.6: bumped sizes for the 340 px right panel + the v1.2.5
  // flat-tile model (a 2-monitor span produces 2 tiles, so a
  // horizontal layout might have 2-8 tiles to fit). Horizontal
  // layout still falls back to overflow-x:auto on really wide
  // setups via the .wall-canvas style.
  let base;
  if (layout === "horizontal") {
    base = 150;
  } else if (layout === "2x2") {
    base = 145;
  } else if (layout === "vertical") {
    base = 260;
  } else {   // free
    base = 160;
  }
  const ar = (viewport.w || 1920) / (viewport.h || 1080);
  return { w: Math.round(base), h: Math.round(base / ar) };
}

function renderWall() {
  const layout = (els.wallLayout && els.wallLayout.value) || "horizontal";
  const canvas = els.wallCanvas;
  if (!canvas) return;
  // v1.2.13: skip re-renders while the user is mid-drag in free-form
  // mode — the /config poll's 3 s tick would otherwise clear
  // wall-canvas.innerHTML and yank the dragged frame out from under
  // them. The drag's mouseup re-fires renderWall via saveWallPositions
  // → render path, so we won't miss a paint.
  if (_wallFrameDragActive) return;
  canvas.classList.toggle("layout-vertical", layout === "vertical");
  canvas.classList.toggle("layout-2x2",      layout === "2x2");
  canvas.classList.toggle("layout-free",     layout === "free");
  if (els.wallResetPos) {
    els.wallResetPos.style.display = (layout === "free") ? "" : "none";
  }
  canvas.innerHTML = "";
  // Free-form positions persist per screen-count so a 2-monitor user
  // doesn't lose their layout when temporarily testing with 3.
  const positions = (layout === "free") ? loadWallPositions(wallScreenCount) : null;
  for (let i = 0; i < wallScreenCount; i++) {
    const slot = wallSlots[i];
    const scr  = wallScreens[i] || { w: 1920, h: 1080, bgImage: "" };
    const sz   = frameSizeFor(scr, layout);
    const curUrl = currentBgUrl(scr.bgImage);

    // v1.2.14: wall frames are interactive — make them keyboard-focusable
    // so screen-reader users can navigate. role="button" + tabindex=0
    // gives Tab + Enter/Space the same effect as a click.
    const frame = document.createElement("div");
    frame.setAttribute("role", "button");
    frame.setAttribute("tabindex", "0");
    frame.setAttribute("aria-label",
      t("wall.tile_aria", { n: i + 1, w: scr.w, h: scr.h,
                            state: slot ? t("wall.tile_filled") : t("wall.tile_empty") }));
    frame.className = "wall-frame" +
      (slot ? " loaded" :
        (curUrl ? " has-current" : " empty"));
    frame.style.width  = sz.w + "px";
    frame.style.height = sz.h + "px";
    // Background priority: staged slot's preview > screen's current
    // bgImage (via /image proxy) > empty placeholder.
    if (slot && slot.dataUrl) {
      frame.style.backgroundImage = "url(" + slot.dataUrl + ")";
    } else if (curUrl) {
      frame.style.backgroundImage = "url(" + curUrl + ")";
      // v2.2.0-beta wave 2: for span screens (where one bridge bg
      // covers 2 sub-tiles), crop the visible part to this tile's
      // slot rect using background-size + background-position. Each
      // tile then shows the actual half / quarter the user's monitor
      // would render, not the full image redundantly twice.
      const bw = scr.bridgeW || scr.w;
      const bh = scr.bridgeH || scr.h;
      const sw = scr.slotW || bw;
      const sh = scr.slotH || bh;
      if (sw !== bw || sh !== bh) {
        const scaleX = sz.w / sw;
        const scaleY = sz.h / sh;
        frame.style.backgroundSize =
          (bw * scaleX) + "px " + (bh * scaleY) + "px";
        frame.style.backgroundPosition =
          (-(scr.xOffset || 0) * scaleX) + "px " +
          (-(scr.yOffset || 0) * scaleY) + "px";
        frame.style.backgroundRepeat = "no-repeat";
      }
    }

    const label = document.createElement("span");
    label.className = "label";
    let suffix = "";
    if (slot && slot.applied) suffix = " · ✓ " + t("wall.tile_applied");
    else if (slot)            suffix = " · " + t("wall.staged");
    label.textContent = `${i + 1} · ${scr.w}×${scr.h}` + suffix;
    frame.appendChild(label);

    const hint = document.createElement("div");
    hint.className = "hint";
    hint.textContent = curUrl
      ? t("wall.click_to_change")
      : t("wall.drop_here");
    frame.appendChild(hint);

    // v1.2.10 click behavior: every tile click opens the context menu
    // with all options (File / Library / Canvas / Current bg / Edit /
    // Clear). The pre-v1.2.10 shortcuts (empty→file picker, filled→edit)
    // hid the menu's other entries — users couldn't discover "Load
    // current background" without right-clicking, and right-click isn't
    // an obvious affordance on a desktop card. Right-click still works
    // as a synonym so existing muscle memory is preserved.
    const openMenu = (e) => {
      if (frame.__suppressClick) return;
      e.preventDefault();
      e.stopPropagation();
      showWallFrameMenu(i, frame);
    };
    frame.addEventListener("click", openMenu);
    frame.addEventListener("contextmenu", openMenu);
    // v1.2.14: keyboard activation. Enter / Space mirror the click;
    // Delete / Backspace clears the slot for quick muscle-memory
    // wipes without round-tripping through the menu.
    frame.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openMenu(e);
      } else if ((e.key === "Delete" || e.key === "Backspace") && wallSlots[i]) {
        e.preventDefault();
        clearWallSlot(i);
      }
    });
    // Drag-drop a file directly onto the frame still works.
    ["dragenter", "dragover"].forEach((ev) => {
      frame.addEventListener(ev, (e) => {
        e.preventDefault();
        e.stopPropagation();
        frame.classList.add("dragover");
      });
    });
    frame.addEventListener("dragleave", (e) => {
      e.preventDefault();
      e.stopPropagation();
      frame.classList.remove("dragover");
    });
    frame.addEventListener("drop", (e) => {
      e.preventDefault();
      e.stopPropagation();
      frame.classList.remove("dragover");
      const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (file && /^image\//.test(file.type)) loadWallSlotFromFile(i, file);
    });

    canvas.appendChild(frame);

    // Free-form mode: position absolutely + wire mousedown→drag.
    if (layout === "free") {
      const pos = positions[i] || defaultFreePosition(i, sz);
      frame.style.left = pos.x + "px";
      frame.style.top  = pos.y + "px";
      attachFreeDrag(frame, i);
    }
  }
  updateWallApplyState();
}

// ── Per-frame action menu (file / library / current canvas / clear) ──
// Single reusable popup built lazily on first open. Position anchors
// to the clicked frame's bottom-left and clamps inside the viewport.
let _wallMenuEl  = null;
let _wallMenuIdx = -1;

function _buildWallMenu() {
  if (_wallMenuEl) return _wallMenuEl;
  const el = document.createElement("div");
  el.id = "wall-frame-menu";
  el.className = "wall-frame-menu";
  el.innerHTML =
    '<button type="button" data-action="file">' +
      '<span class="icon">📁</span>' +
      '<span data-i18n="wall.menu.file"></span></button>' +
    '<button type="button" data-action="library">' +
      '<span class="icon">📚</span>' +
      '<span data-i18n="wall.menu.library"></span></button>' +
    '<button type="button" data-action="canvas">' +
      '<span class="icon">🖼️</span>' +
      '<span data-i18n="wall.menu.canvas"></span></button>' +
    // v1.2.8: load the bridge screen's currently-applied background
    // straight into the slot, ready for further edits. Useful for
    // "tweak what's already on-screen" — was previously a manual
    // chain of (open file picker → navigate to screens dir → pick
    // file) that most users wouldn't think to try.
    '<button type="button" data-action="currentbg">' +
      '<span class="icon">🪞</span>' +
      '<span data-i18n="wall.menu.currentbg"></span></button>' +
    // v1.2.4: per-tile in-place editing. "Edit" loads the slot's
    // current image into the main Builder canvas + arms the
    // "Save → Slot N" CTA. All existing tools (color, auto-cut,
    // brushes, polygon, etc.) work on that image. Saving writes
    // the edited bytes back to the slot via the existing
    // loadWallSlotFromCurrentCanvas pipeline.
    '<button type="button" data-action="edit">' +
      '<span class="icon">✎</span>' +
      '<span data-i18n="wall.menu.edit"></span></button>' +
    // v1.2.13.2: the explicit "Split across span…" menu entry was
    // replaced by an inline auto-detect — loadWallSlotFromFile /
    // loadWallSlotFromLibrary trigger the fit-mode dialog when the
    // user loads a visibly span-sized image onto a span tile. Kept
    // off the menu so the row isn't bloated with rare-use entries.
    '<button type="button" data-action="clear">' +
      '<span class="icon">✕</span>' +
      '<span data-i18n="wall.menu.clear"></span></button>';
  document.body.appendChild(el);
  el.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-action]");
    if (!btn) return;
    e.stopPropagation();
    const action = btn.dataset.action;
    const idx = _wallMenuIdx;
    _closeWallMenu();
    if (idx < 0) return;
    if      (action === "file")      triggerWallFilePick(idx);
    else if (action === "library")   openLibraryDialog((it) => loadWallSlotFromLibrary(idx, it.file));
    else if (action === "canvas")    loadWallSlotFromCurrentCanvas(idx);
    else if (action === "currentbg") loadWallSlotFromCurrentBackground(idx);
    else if (action === "edit")      editWallSlot(idx);
    else if (action === "clear")     clearWallSlot(idx);
  });
  _wallMenuEl = el;
  return el;
}

// v1.2.4 — per-slot edit state. When non-null, the main canvas is a
// working copy of the slot's image; saveEditingSlot() pushes the
// edited bytes back into the slot. Cancel resets via abandonEditingSlot().
let _editingWallSlot = null;

async function editWallSlot(idx) {
  const slot = wallSlots[idx];
  if (!slot || !slot.img) {
    // Empty slot — bounce to the file picker so the user can
    // start a fresh edit by loading an image into the slot first.
    toast(t("wall.edit_empty"), "bad");
    triggerWallFilePick(idx);
    return;
  }
  try {
    _editingWallSlot = idx;
    // v1.2.8: edit canvas matches the TARGET monitor's resolution so
    // pixel-accurate edits map 1:1 to the physical monitor. If the
    // loaded image's aspect ratio doesn't match, we contain-fit it
    // (centred, no upscale) leaving the unfilled area transparent —
    // user can then reposition / paint to taste. Saving back via
    // loadWallSlotFromCurrentCanvas captures the target-sized result.
    // v1.2.13: prefer the pristine origImg when present so re-opens
    // don't compound the letterbox transparency across edit cycles.
    const tile  = wallScreens[idx] || {};
    const src   = slot.origImg || slot.img;
    const tgtW  = Math.max(1, parseInt(tile.w, 10) || (src.naturalWidth  || src.width));
    const tgtH  = Math.max(1, parseInt(tile.h, 10) || (src.naturalHeight || src.height));
    const fitted = _imageOnTargetCanvas(src, tgtW, tgtH);
    applySourceImage(
      (slot.name || ("slot-" + (idx + 1))) + " (Slot " + (idx + 1) + " · " + tgtW + "×" + tgtH + ")",
      fitted
    );
    _renderEditingSlotBanner();
    toast(t("wall.editing", { n: idx + 1 }), "good");
  } catch (e) {
    _editingWallSlot = null;
    _renderEditingSlotBanner();
    toast(t("toast.decode_failed", { name: slot.name || "slot" }), "bad");
  }
}

// Build a target-W×H canvas, draw `img` inside it with `contain` fit
// (centred, no upscale). Returns the canvas so callers can hand it to
// applySourceImage like any other source image. Letterbox stays
// transparent — the wallpaper page's alpha pipeline handles that as
// the background showing through.
function _imageOnTargetCanvas(img, tgtW, tgtH) {
  const c = document.createElement("canvas");
  c.width = tgtW; c.height = tgtH;
  const ctx2 = c.getContext("2d");
  const iw = img.naturalWidth  || img.width;
  const ih = img.naturalHeight || img.height;
  if (!iw || !ih) return c;
  // contain fit: scale by min(targetW/imgW, targetH/imgH); never
  // upscale past 1:1 because upscaling an under-res source just
  // bakes blur into the wallpaper.
  const scale = Math.min(tgtW / iw, tgtH / ih, 1);
  const drawW = Math.round(iw * scale);
  const drawH = Math.round(ih * scale);
  const dx    = Math.round((tgtW - drawW) / 2);
  const dy    = Math.round((tgtH - drawH) / 2);
  ctx2.drawImage(img, dx, dy, drawW, drawH);
  return c;
}

async function saveEditingSlot() {
  if (_editingWallSlot == null) return;
  const idx = _editingWallSlot;
  try {
    await loadWallSlotFromCurrentCanvas(idx);
    _editingWallSlot = null;
    _renderEditingSlotBanner();
    toast(t("wall.edit_saved", { n: idx + 1 }), "good");
  } catch (e) {
    toast(t("wall.edit_save_failed", { msg: e.message || String(e) }), "bad");
  }
}

function abandonEditingSlot() {
  if (_editingWallSlot == null) return;
  _editingWallSlot = null;
  _renderEditingSlotBanner();
}

// Banner above the canvas explaining the active edit + offering
// Save / Cancel. Created lazily so the page-load JS doesn't waste
// DOM on users who never use the Wall Edit flow.
function _renderEditingSlotBanner() {
  let banner = document.getElementById("editing-slot-banner");
  if (_editingWallSlot == null) {
    if (banner) banner.remove();
    return;
  }
  if (!banner) {
    banner = document.createElement("div");
    banner.id = "editing-slot-banner";
    banner.className = "editing-slot-banner";
    banner.innerHTML =
      '<span class="banner-label"></span>' +
      '<button class="btn primary" type="button" data-act="save"></button>' +
      '<button class="btn"         type="button" data-act="cancel"></button>';
    // Insert above the canvas-toolbar so it doesn't fight zoom controls.
    const canvasArea = document.querySelector(".canvas-area");
    if (canvasArea) canvasArea.insertBefore(banner, canvasArea.firstChild);
    banner.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-act]");
      if (!btn) return;
      if (btn.dataset.act === "save")   saveEditingSlot();
      if (btn.dataset.act === "cancel") abandonEditingSlot();
    });
  }
  banner.querySelector(".banner-label").textContent =
    t("wall.editing_banner", { n: _editingWallSlot + 1 });
  banner.querySelector('[data-act="save"]').textContent   = t("wall.editing_save");
  banner.querySelector('[data-act="cancel"]').textContent = t("wall.editing_cancel");
}

function showWallFrameMenu(idx, frame) {
  _wallMenuIdx = idx;
  const el = _buildWallMenu();
  // Refresh per-open labels (i18n may have changed).
  el.querySelector('[data-action="file"]    span:last-child').textContent = t("wall.menu.file");
  el.querySelector('[data-action="library"] span:last-child').textContent = t("wall.menu.library");
  el.querySelector('[data-action="canvas"]    span:last-child').textContent = t("wall.menu.canvas");
  el.querySelector('[data-action="currentbg"] span:last-child').textContent = t("wall.menu.currentbg");
  el.querySelector('[data-action="edit"]      span:last-child').textContent = t("wall.menu.edit");
  el.querySelector('[data-action="clear"]     span:last-child').textContent = t("wall.menu.clear");
  // Edit is only meaningful when the slot has an image to operate on;
  // disable it otherwise so the user isn't tempted into the "slot is
  // empty" toast path.
  el.querySelector('[data-action="edit"]').disabled  = !wallSlots[_wallMenuIdx];
  // Disable Canvas when no image is loaded in the Builder, Clear when
  // nothing is staged.
  el.querySelector('[data-action="canvas"]').disabled = !originalData;
  el.querySelector('[data-action="clear"]').disabled  = !wallSlots[idx];
  // currentbg: enabled only when the bridge screen owning this tile
  // actually has a current background to load.
  const ownerBridgeIdx = wallScreens[_wallMenuIdx] && wallScreens[_wallMenuIdx].bridgeIdx;
  const hasCurrent = (typeof ownerBridgeIdx === "number")
    && bridgeScreens[ownerBridgeIdx]
    && bridgeScreens[ownerBridgeIdx].bgImage;
  el.querySelector('[data-action="currentbg"]').disabled = !hasCurrent;

  el.classList.add("show");
  // Position: prefer below + left-aligned with the frame. Clamp to
  // viewport.
  const r = frame.getBoundingClientRect();
  const elR = el.getBoundingClientRect();   // post-show measurement
  let left = r.left;
  let top  = r.bottom + 6;
  if (left + elR.width > window.innerWidth - 8) left = window.innerWidth - elR.width - 8;
  if (top + elR.height > window.innerHeight - 8) top = Math.max(8, r.top - elR.height - 6);
  el.style.left = Math.max(8, left) + "px";
  el.style.top  = top + "px";
}

function _closeWallMenu() {
  if (_wallMenuEl) _wallMenuEl.classList.remove("show");
  _wallMenuIdx = -1;
}

// Click anywhere outside the menu or press Esc → close.
document.addEventListener("mousedown", (e) => {
  if (!_wallMenuEl || !_wallMenuEl.classList.contains("show")) return;
  if (_wallMenuEl.contains(e.target)) return;
  if (e.target.closest && e.target.closest(".wall-frame")) return;
  _closeWallMenu();
}, true);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && _wallMenuEl && _wallMenuEl.classList.contains("show")) {
    _closeWallMenu();
  }
});

async function loadWallSlotFromCurrentCanvas(idx) {
  if (!originalData) return;
  try {
    // Snapshot the canvas (with all current edits applied) into a PNG
    // blob, exactly like the existing "Apply to Screen N" path did.
    const blob = await canvasToBlob();
    const img  = await fileToImage(blob);
    // v1.2.13: same oversize span-split offer the File / Library
    // paths use. The canvas snapshot can easily be span-sized (user
    // dragged a 5120×1440 panorama into the editor, did Auto-Cut,
    // and now wants to apply to a span) — without this prompt they'd
    // have to do the split manually in an external image editor.
    const fit = await _maybeOfferSpanSplit(idx, img,
      (sourceName || "canvas") + ".png");
    if (fit === "cancel") return;
    if (fit === "split") {
      // Reuse loadWallSlotsSpanSplit with the canvas blob as the
      // source. Give the blob a `name` so downstream paths that
      // reference file.name don't trip.
      try {
        Object.defineProperty(blob, "name",
          { value: (sourceName || "canvas") + ".png" });
      } catch (_) {}
      await loadWallSlotsSpanSplit(idx, blob);
      return;
    }
    const dataUrl = await blobToDataUrl(blob);
    // v1.2.13: preserve the prior origImg/origBlob if the slot was
    // an Edit-flow save (so a follow-up edit re-contains from the
    // pristine source). New "Use current canvas" actions without a
    // prior origImg fall back to the canvas snapshot as origin.
    const prev = wallSlots[idx] || {};
    wallSlots[idx] = {
      img, name: (sourceName || "canvas") + ".png",
      blob, dataUrl, source: "canvas",
      origImg:  prev.origImg  || img,
      origBlob: prev.origBlob || blob,
    };
    renderWall();
  } catch (e) {
    toast(t("toast.decode_failed", { name: "current canvas" }), "bad");
  }
}

function clearWallSlot(idx) {
  wallSlots[idx] = null;
  renderWall();
}

// v1.2.8: load the bridge screen's currently-applied background image
// into the slot, ready for further edits. Useful for "I want to tweak
// what's already on-screen" without round-tripping through the file
// system. The bridge stores the bgImage as a relative or absolute path
// — we route it through the same /image proxy the wall-frame preview
// uses so paths outside the wallpaper-page origin work too.
async function loadWallSlotFromCurrentBackground(idx) {
  const tile = wallScreens[idx];
  if (!tile) return;
  const owner = bridgeScreens[tile.bridgeIdx];
  if (!owner || !owner.bgImage) {
    toast(t("wall.currentbg.none"), "bad");
    return;
  }
  try {
    const url  = currentBgUrl(owner.bgImage);
    const resp = await fetch(url, { cache: "no-store" });
    if (resp.status === 404) {
      // v1.2.16: the bridge dropped the file on disk (or the screens
      // dir was manually cleared) but config still points at it. Tell
      // the user explicitly + queue a setting-update via /screen/N
      // to null the dead path so subsequent operations don't keep
      // hitting 404s.
      toast(t("wall.currentbg.stale"), "bad");
      try {
        await fetch("/screen/" + tile.bridgeIdx + "/settings", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ bgImage: "" }),
        });
      } catch (_) {}
      return;
    }
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    const blob    = await resp.blob();
    const fullImg = await fileToImage(blob);
    const name = (String(owner.bgImage).split(/[\\/]/).pop() || "current");

    // v1.2.2: when the bridge screen is declared as a span (span-h /
    // span-v / custom), the current bg image covers the FULL bridge
    // resolution. Loading it as-is into a single sub-tile would
    // duplicate the same image into both halves, which is what the
    // user reported — clicking "Load current bg" on the left tile of
    // a span produced the same full panorama in left + right edits.
    // Crop the image to just the sub-tile's bridge-space rectangle
    // (cover-fitting the source bg onto bridgeW×bridgeH first, the
    // same fit the wallpaper page applies at render time).
    let img = fullImg, slotImg = fullImg, slotBlob = blob;
    const isSubTile = tile.bridgeW !== tile.w || tile.bridgeH !== tile.h
                   || tile.xOffset !== 0 || tile.yOffset !== 0;
    if (isSubTile) {
      // Cover-fit the source image onto the bridge rectangle: the bg
      // image's native dims rarely match the bridge resolution exactly,
      // so we replicate the wallpaper page's default "cover" fit (one
      // axis fills, other centre-crops) before slicing out our region.
      const bw = tile.bridgeW, bh = tile.bridgeH;
      const iw = fullImg.naturalWidth  || fullImg.width;
      const ih = fullImg.naturalHeight || fullImg.height;
      const scale = Math.max(bw / iw, bh / ih);
      const dw = iw * scale, dh = ih * scale;
      const dx = (bw - dw) / 2, dy = (bh - dh) / 2;
      // Render the bridge-sized canvas, then slice the sub-tile out.
      const slotCanvas = document.createElement("canvas");
      slotCanvas.width  = tile.slotW || tile.w;
      slotCanvas.height = tile.slotH || tile.h;
      const sctx = slotCanvas.getContext("2d");
      // Draw the source positioned such that (xOffset, yOffset) of
      // the bridge canvas maps to (0, 0) of the slot canvas.
      sctx.drawImage(fullImg, dx - tile.xOffset, dy - tile.yOffset, dw, dh);
      slotImg  = slotCanvas;
      slotBlob = await new Promise((res) => slotCanvas.toBlob(res, "image/png"));
    }
    const dataUrl = await blobToDataUrl(slotBlob);
    wallSlots[idx] = {
      img: slotImg, name, blob: slotBlob, dataUrl, source: "currentbg",
      // origImg keeps the just-cropped sub-region so re-edits start
      // from THIS tile's slice, not the whole bridge bg.
      origImg: slotImg, origBlob: slotBlob,
    };
    renderWall();
    // Drop the user straight into the edit flow, matching the
    // empty-tile + file-pick UX.
    editWallSlot(idx);
  } catch (e) {
    console.warn("[wall] currentbg load failed:", e);
    toast(t("wall.currentbg.failed", { msg: e.message || String(e) }), "bad");
  }
}

// Slice the current canvas into one chunk per screen, sized
// proportionally to each screen's physical width. Stages every Wall
// slot at once so a wide spanning image (merge of two photos, an
// ultrawide downloaded panorama, etc.) goes onto all monitors with
// one click instead of forcing the user to crop + assign each frame
// manually.
//
// Math: each chunk's width = canvas.width × (screen.w / Σ screen.w).
// Height = canvas.height (the canvas is assumed pre-cropped to the
// wall's combined aspect ratio; if it isn't, each screen's bgFit
// setting handles the residual squash).
// v1.2.13: spanCanvasAcrossWall removed — the button was deleted in
// v1.2.7 and the function had nothing reaching it anymore. The
// per-tile direct-edit flow (v1.2.5) plus composite-on-apply
// (v1.2.5) cover the same "one source image stretched across all
// monitors" goal by other means.

// localStorage-backed positions keyed by screen count so a layout for
// 2 monitors survives switching temporarily to 3 and back.
function _wallPositionsKey(n) { return "signalrgb.wall.positions." + n; }

function loadWallPositions(n) {
  try {
    const raw = localStorage.getItem(_wallPositionsKey(n));
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch (_) { return []; }
}
function saveWallPositions(n, arr) {
  try { localStorage.setItem(_wallPositionsKey(n), JSON.stringify(arr)); } catch (_) {}
}
function clearWallPositions(n) {
  try { localStorage.removeItem(_wallPositionsKey(n)); } catch (_) {}
}

// Default fan-out position when no saved layout exists — start with a
// horizontal row inside the free-form workspace.
function defaultFreePosition(idx, sz) {
  const gap = 12;
  const x = 12 + idx * (sz.w + gap);
  const y = 12;
  return { x, y };
}

// v1.2.13: shared "free-form drag in progress" flag. renderWall reads
// this to skip its `canvas.innerHTML = ""` re-render so the 3 s poll
// can't yank the dragged frame mid-drag.
let _wallFrameDragActive = false;

function attachFreeDrag(frame, idx) {
  // Pointer-events drag. We listen on the frame itself so dragging
  // inside the workspace doesn't fight with the file-drop overlay;
  // mousedown sets a "dragging" flag that the click handler honours
  // to suppress the file picker for genuine drags.
  let startX = 0, startY = 0, baseX = 0, baseY = 0, moved = false;
  let active = false;
  const onDown = (e) => {
    // Skip the Library hover-button (own click handler).
    if (e.target.closest && e.target.closest(".actions")) return;
    if (e.button !== 0) return;
    active = true; moved = false;
    _wallFrameDragActive = true;
    startX = e.clientX; startY = e.clientY;
    baseX = parseFloat(frame.style.left) || 0;
    baseY = parseFloat(frame.style.top)  || 0;
    frame.classList.add("dragging");
    e.preventDefault();
  };
  const onMove = (e) => {
    if (!active) return;
    const dx = e.clientX - startX;
    const dy = e.clientY - startY;
    if (Math.abs(dx) > 3 || Math.abs(dy) > 3) moved = true;
    const parent = frame.parentElement;
    const max_x = parent.clientWidth  - frame.offsetWidth;
    const max_y = parent.clientHeight - frame.offsetHeight;
    const nx = Math.max(0, Math.min(max_x, baseX + dx));
    const ny = Math.max(0, Math.min(max_y, baseY + dy));
    frame.style.left = nx + "px";
    frame.style.top  = ny + "px";
  };
  const onUp = () => {
    if (!active) return;
    active = false;
    _wallFrameDragActive = false;
    frame.classList.remove("dragging");
    if (moved) {
      // Persist the latest positions across all frames.
      const positions = loadWallPositions(wallScreenCount);
      positions[idx] = {
        x: parseFloat(frame.style.left) || 0,
        y: parseFloat(frame.style.top)  || 0,
      };
      saveWallPositions(wallScreenCount, positions);
      // Suppress the imminent click → file picker for a brief window.
      frame.__suppressClick = true;
      setTimeout(() => { frame.__suppressClick = false; }, 100);
    }
  };
  frame.addEventListener("mousedown", onDown);
  window.addEventListener("mousemove", onMove);
  window.addEventListener("mouseup", onUp);
  // Suppress the click handler that opens the file picker right after
  // a drag — moved=true means the user was repositioning, not picking.
  frame.addEventListener("click", (e) => {
    if (frame.__suppressClick) {
      e.stopPropagation();
      e.preventDefault();
    }
  }, true);
}

// v1.2.13: span split. User picks one source image; we crop it
// proportionally to each tile's region within the bridge-screen
// composite and load each crop into its own wallSlot. Lets the user
// drop e.g. a 5120×1440 panorama onto a 2×2560×1440 span and have
// each monitor receive its correct half — instead of the previous
// flow which either letterboxed the image inside one tile or
// required manually cropping each half before loading.
//
// v1.2.13.2: the explicit "Split across span…" wall-tile menu entry
// was replaced by an inline auto-detect: when a user loads any
// significantly-oversize image onto a span tile via the existing
// File / Library / drop flow, _maybeOfferSpanSplit() pops a small
// modal asking whether to split across the span or keep it inside
// the single tile (current default). triggerWallSplitSpanPick is
// kept as a no-arg programmatic entrypoint future callers might
// want.
function triggerWallSplitSpanPick(idx) {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = "image/png,image/jpeg,image/webp,image/bmp,image/gif";
  input.addEventListener("change", () => {
    const f = input.files && input.files[0];
    if (f) loadWallSlotsSpanSplit(idx, f);
  });
  input.click();
}

// v1.2.13: fit-mode dialog. Resolves to "split" | "single" | "cancel".
// Used by loadWallSlotFromFile / loadWallSlotFromLibrary when the
// active tile is part of a multi-tile span AND the source image is
// significantly larger than the tile (i.e. visibly designed to span
// across more than one monitor).
function askWallTileFitMode({ srcW, srcH, tileW, tileH, siblingCount, name,
                              editorOption }) {
  return new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "modal-backdrop on";
    overlay.style.zIndex = "200";
    const safeName = escapeHtml(name || "image");
    // v1.2.13: dynamic action row. Editor-drop path includes an
    // "Open in editor" button instead of "Just this tile" because
    // the drop didn't pick a tile; tile-level path keeps the single-
    // tile option for cropping / letterboxing into the chosen tile.
    const altBtn = editorOption
      ? '<button class="btn" data-choice="editor">' +
          t("wall.fit.editor") + '</button>'
      : '<button class="btn" data-choice="single">' +
          t("wall.fit.single") + '</button>';
    overlay.innerHTML =
      '<div class="modal">' +
        '<header><h2>' + t("wall.fit.title") + '</h2></header>' +
        '<div class="body" style="font-size: var(--fs-md); line-height:1.5;">' +
          t("wall.fit.body", {
            name:  safeName,
            srcW:  srcW,  srcH:  srcH,
            tileW: tileW, tileH: tileH,
            n:     siblingCount,
          }) +
        '</div>' +
        '<div class="actions">' +
          '<button class="btn" data-choice="cancel">' +
            t("wall.fit.cancel") + '</button>' +
          altBtn +
          '<button class="btn btn-primary" data-choice="split">' +
            t("wall.fit.split", { n: siblingCount }) + '</button>' +
        '</div>' +
      '</div>';
    function finish(c) { overlay.remove(); resolve(c); }
    overlay.addEventListener("click", (ev) => {
      if (ev.target === overlay) finish("cancel");
    });
    overlay.querySelectorAll("button[data-choice]").forEach((b) => {
      b.addEventListener("click", () => finish(b.dataset.choice));
    });
    document.body.appendChild(overlay);
    const primary = overlay.querySelector(".btn-primary");
    if (primary) try { primary.focus(); } catch (_) {}
  });
}

// v1.2.13: pre-load check shared by File + Library load paths.
// Returns:
//   "single"  → caller continues the normal single-tile load
//   "split"   → caller should call loadWallSlotsSpanSplit and bail
//   "cancel"  → caller should abort (user dismissed)
// Triggered only when active tile is part of a span (siblings > 1)
// AND the source image is significantly larger than the tile.
async function _maybeOfferSpanSplit(idx, img, name) {
  const here = wallScreens[idx];
  if (!here || typeof here.bridgeIdx !== "number") return "single";
  const siblingCount = wallScreens.filter(
    (s) => s && s.bridgeIdx === here.bridgeIdx
  ).length;
  if (siblingCount < 2) return "single";
  const srcW = img.naturalWidth  || img.width  || 0;
  const srcH = img.naturalHeight || img.height || 0;
  const tileW = here.w || 1, tileH = here.h || 1;
  // "Oversize" = at least 1.5× the tile in either dimension. Anything
  // smaller fits one tile fine (or smaller, in which case the user
  // probably WANTS it on one tile only).
  const oversize = (srcW >= tileW * 1.5) || (srcH >= tileH * 1.5);
  if (!oversize) return "single";
  return await askWallTileFitMode({
    srcW, srcH, tileW, tileH, siblingCount, name,
  });
}

async function loadWallSlotsSpanSplit(idx, file) {
  const here = wallScreens[idx];
  if (!here || typeof here.bridgeIdx !== "number") {
    toast(t("toast.decode_failed", { name: file.name }), "bad");
    return;
  }
  // Collect every sibling that belongs to the same bridge screen.
  // For span-h there are 2 horizontally; for span-v 2 vertically.
  const siblings = wallScreens
    .map((s, i) => ({ s, i }))
    .filter((p) => p.s && p.s.bridgeIdx === here.bridgeIdx);
  if (siblings.length < 2) {
    toast(t("toast.decode_failed", { name: file.name }), "bad");
    return;
  }
  let srcImg;
  try {
    srcImg = await fileToImage(file);
  } catch (_) {
    toast(t("toast.decode_failed", { name: file.name }), "bad");
    return;
  }
  const W = srcImg.naturalWidth || srcImg.width || 1;
  const H = srcImg.naturalHeight || srcImg.height || 1;
  for (const { s: tile, i: sibIdx } of siblings) {
    // Source-side region scales by xOffset / yOffset / slotW / slotH
    // — the tile's place inside the bridge-resolution composite.
    const bW = Math.max(1, tile.bridgeW || 1);
    const bH = Math.max(1, tile.bridgeH || 1);
    const sx = Math.round((tile.xOffset / bW) * W);
    const sy = Math.round((tile.yOffset / bH) * H);
    const sw = Math.max(1, Math.round((tile.slotW / bW) * W));
    const sh = Math.max(1, Math.round((tile.slotH / bH) * H));
    // Edit canvas keeps the tile's user-facing w/h (already accounts
    // for portrait swap upstream in renderWall's wallScreens build).
    const canvas = document.createElement("canvas");
    canvas.width  = Math.max(1, tile.w);
    canvas.height = Math.max(1, tile.h);
    const ctx = canvas.getContext("2d");
    if (tile.orientation === "portrait") {
      // Rotate 90° CW so a landscape sub-region lands portrait-up
      // on the edit canvas. ctx.rotate origin needs the canvas centre.
      ctx.save();
      ctx.translate(canvas.width / 2, canvas.height / 2);
      ctx.rotate(Math.PI / 2);
      ctx.drawImage(srcImg, sx, sy, sw, sh,
                    -canvas.height / 2, -canvas.width / 2,
                    canvas.height, canvas.width);
      ctx.restore();
    } else {
      ctx.drawImage(srcImg, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);
    }
    const blob = await new Promise((res) => canvas.toBlob(res, "image/png"));
    const dataUrl = await blobToDataUrl(blob);
    const img = await fileToImage(blob);
    wallSlots[sibIdx] = {
      img,
      name: (file.name || "split") + " · tile " + (sibIdx + 1),
      blob, dataUrl, source: "splitspan",
      origImg: img, origBlob: blob,
    };
  }
  renderWall();
  toast(t("wall.split_done", { n: siblings.length }), "good");
}

function triggerWallFilePick(idx) {
  // Throw-away <input type=file> so we don't have to keep one in the
  // DOM per slot. Accepts any image format the browser decodes.
  const input = document.createElement("input");
  input.type = "file";
  input.accept = "image/png,image/jpeg,image/webp,image/bmp,image/gif";
  input.addEventListener("change", () => {
    const f = input.files && input.files[0];
    if (f) loadWallSlotFromFile(idx, f);
  });
  input.click();
}

async function loadWallSlotFromFile(idx, file) {
  try {
    const img = await fileToImage(file);
    // v1.2.13: inline oversize-image detection. When this tile is part
    // of a multi-tile span and the image is visibly span-sized, ask
    // the user whether to spread it across all sibling tiles instead
    // of cropping/letterboxing inside this one.
    const fit = await _maybeOfferSpanSplit(idx, img, file.name);
    if (fit === "cancel") return;
    if (fit === "split") {
      await loadWallSlotsSpanSplit(idx, file);
      return;
    }
    // fit === "single" → fall through to the normal single-tile load.
    // Read once into a data URL so the frame preview can render from
    // the same bytes Apply Wall will eventually upload.
    const dataUrl = await blobToDataUrl(file);
    wallSlots[idx] = {
      img, name: file.name, blob: file, dataUrl,
      // v1.2.13: keep the unmodified source so a follow-up Edit
      // re-fits from the original instead of from the previously
      // target-sized + letterboxed canvas.
      origImg: img, origBlob: file,
    };
    renderWall();
    // v1.2.5: drop the user straight into the edit flow for the
    // tile they just filled — that's the whole point of the new
    // click-tile-to-edit UX. Skipped if the file came from a drop
    // event on an already-filled slot (caller can opt out by
    // passing skipAutoEdit, but that path isn't used yet).
    editWallSlot(idx);
  } catch (_) {
    toast(t("toast.decode_failed", { name: file.name }), "bad");
  }
}

async function loadWallSlotFromLibrary(idx, libFile) {
  try {
    const r = await fetch("/library/" + encodeURIComponent(libFile));
    if (!r.ok) throw new Error("HTTP " + r.status);
    const blob = await r.blob();
    const img = await fileToImage(blob);
    // v1.2.13: same span-split offer as the file picker path.
    const fit = await _maybeOfferSpanSplit(idx, img, libFile);
    if (fit === "cancel") return;
    if (fit === "split") {
      // loadWallSlotsSpanSplit expects a File/Blob with a `name`.
      // libFile is just a string here; pass the blob with the library
      // file name surfaced through a wrapper.
      try { Object.defineProperty(blob, "name", { value: libFile }); }
      catch (_) {}
      await loadWallSlotsSpanSplit(idx, blob);
      return;
    }
    const dataUrl = await blobToDataUrl(blob);
    wallSlots[idx] = {
      img, name: libFile, blob, dataUrl,
      origImg: img, origBlob: blob,
    };
    renderWall();
  } catch (_) {
    toast(t("toast.decode_failed", { name: libFile }), "bad");
  }
}

function blobToDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(r.result);
    r.onerror = reject;
    r.readAsDataURL(blob);
  });
}

function updateWallApplyState() {
  const any = wallSlots.some((s) => s);
  if (els.wallApply) els.wallApply.disabled = !any;
  if (els.wallClear) els.wallClear.disabled = !any;
  if (els.wallStagedHint) {
    if (any) {
      const n = wallSlots.filter((s) => s).length;
      els.wallStagedHint.textContent = t("wall.staged_ready", { n, total: wallScreenCount });
      els.wallStagedHint.style.display = "";
    } else {
      els.wallStagedHint.style.display = "none";
    }
  }
  // v1.2.13: updateWallSpanState call site retired with the function.
}

// v1.2.5 — composite-aware apply.
// Walk wallScreens (the flat tile list), group tiles by their
// bridgeIdx, and for each bridge screen build a composite PNG sized
// to the bridge's reported resolution. Each tile's image lands at
// (xOffset, yOffset) within that composite. Sub-tile areas without a
// staged slot stay transparent (the wallpaper page already handles
// transparent areas via its existing alpha pipeline).
//
// Single-tile bridge screens still go through the same composite
// path — the math degenerates to "draw at 0,0 covering full bridge
// resolution" so the code path doesn't fork.
async function applyWall() {
  if (!wallSlots.some((s) => s)) return;
  els.wallApply.disabled = true;
  if (els.wallStat) els.wallStat.textContent = "uploading…";

  // Group flat-tile indices by their owning bridge screen.
  const byBridge = new Map();
  for (let i = 0; i < wallScreens.length; i++) {
    const t = wallScreens[i];
    if (!t) continue;
    if (!byBridge.has(t.bridgeIdx)) byBridge.set(t.bridgeIdx, []);
    byBridge.get(t.bridgeIdx).push(i);
  }

  let ok = 0, fail = null, total = 0;
  const perBridgeStatus = [];   // [{n, status: "ok"|"fail", err?}]
  for (const [bridgeIdx, tileIndices] of byBridge.entries()) {
    // Skip bridge screens whose every tile is empty — nothing to push.
    if (!tileIndices.some((i) => wallSlots[i])) continue;
    total++;
    console.log("[wall.apply] bridge=" + bridgeIdx,
      "tiles=" + tileIndices.filter((i) => wallSlots[i]).length + "/" + tileIndices.length);
    try {
      const first = wallScreens[tileIndices[0]];
      const composite = document.createElement("canvas");
      composite.width  = first.bridgeW;
      composite.height = first.bridgeH;
      const cctx = composite.getContext("2d");
      // v1.7.5: if some tiles in this bridge are empty, draw the
      // bridge's current background as a base layer so those tiles
      // keep their existing content instead of going transparent.
      // The user's "Apply Wall" with only one half filled used to
      // wipe the other half — now the untouched half survives.
      const filledIdx = new Set(tileIndices.filter((i) => wallSlots[i] && wallSlots[i].img));
      const anyEmpty = tileIndices.some((i) => !filledIdx.has(i));
      if (anyEmpty) {
        try {
          const bgPath = (typeof bridgeScreens !== "undefined"
            && bridgeScreens[bridgeIdx] && bridgeScreens[bridgeIdx].bgImage) || "";
          if (bgPath) {
            const resp = await fetch("/image?path=" + encodeURIComponent(bgPath),
                                     { cache: "no-store" });
            if (resp.ok) {
              const blob = await resp.blob();
              const prevBg = (typeof createImageBitmap === "function")
                ? await createImageBitmap(blob).catch(() => null)
                : null;
              if (prevBg) {
                cctx.drawImage(prevBg, 0, 0, composite.width, composite.height);
              } else {
                // Fallback for environments without createImageBitmap.
                const url = URL.createObjectURL(blob);
                await new Promise((res) => {
                  const img = new Image();
                  img.onload = () => {
                    cctx.drawImage(img, 0, 0, composite.width, composite.height);
                    URL.revokeObjectURL(url);
                    res();
                  };
                  img.onerror = () => { URL.revokeObjectURL(url); res(); };
                  img.src = url;
                });
              }
            }
          }
        } catch (_) { /* no prev bg available — empty tiles stay clear */ }
        // Clear the tile rects we're about to redraw so the new tile
        // image lands on the canvas-default transparent state, not on
        // top of the prev bg (which would otherwise show through any
        // saliency-cut alpha in the new tile).
        for (const i of filledIdx) {
          const tile = wallScreens[i];
          if (!tile) continue;
          const sw = tile.slotW || tile.w;
          const sh = tile.slotH || tile.h;
          cctx.clearRect(tile.xOffset, tile.yOffset, sw, sh);
        }
      }
      // v1.2.13: cover-fit each tile into its bridge slot — the
      // wallpaper page treats backgrounds as "cover" by default, so
      // doing the equivalent at composite time avoids the
      // double-fit / squashed look that pre-v1.2.13's raw stretch
      // produced when source aspect ratio diverged from slot aspect.
      // The source is cropped (centred) to fill slotW × slotH.
      //
      // v1.2.6: portrait tiles are rotated 90° CW when stamped so the
      // user's portrait-shaped edit lands correctly in its
      // landscape-shaped bridge slot (Windows rotates the physical
      // monitor; we hand WE/Lively a landscape PNG whose pixels read
      // upright when the OS rotates them back).
      for (const i of tileIndices) {
        const slot = wallSlots[i];
        const tile = wallScreens[i];
        if (!slot || !slot.img) continue;
        const sw = tile.slotW || tile.w;
        const sh = tile.slotH || tile.h;
        const iw = slot.img.naturalWidth  || slot.img.width  || sw;
        const ih = slot.img.naturalHeight || slot.img.height || sh;
        // For portrait tiles the rotation effectively swaps the
        // landing rectangle's W/H from the source's perspective.
        const targetW = (tile.orientation === "portrait") ? sh : sw;
        const targetH = (tile.orientation === "portrait") ? sw : sh;
        // Cover-fit math: pick the larger scale so one axis fills,
        // then centre-crop the other.
        const scale = Math.max(targetW / iw, targetH / ih);
        const dw = iw * scale, dh = ih * scale;
        const dx = (targetW - dw) / 2, dy = (targetH - dh) / 2;
        if (tile.orientation === "portrait") {
          cctx.save();
          cctx.translate(tile.xOffset + sw, tile.yOffset);
          cctx.rotate(Math.PI / 2);
          cctx.drawImage(slot.img, dx, dy, dw, dh);
          cctx.restore();
        } else {
          cctx.drawImage(slot.img, tile.xOffset + dx, tile.yOffset + dy, dw, dh);
        }
      }
      const pngBlob = await new Promise((res) => composite.toBlob(res, "image/png"));
      console.log("[wall.apply] POST /screen/" + bridgeIdx + "/background",
        "bytes=" + pngBlob.size, "dim=" + composite.width + "x" + composite.height);
      const r = await fetch("/screen/" + bridgeIdx + "/background", {
        method: "POST",
        headers: { "Content-Type": "image/png" },
        body: pngBlob,
      });
      if (!r.ok) throw new Error("HTTP " + r.status);
      // v1.2.8: actually inspect the bridge's {"ok":bool} body so a
      // backend-side failure (mirror block, file write error) doesn't
      // silently look like success. The bridge always responds 200 OK
      // for malformed-but-handleable inputs, so HTTP status alone
      // isn't enough.
      let body = null;
      try { body = await r.json(); }
      catch (_) { /* tolerate empty / non-JSON */ }
      if (body && body.ok === false) {
        throw new Error("bridge declined background update");
      }
      ok++;
      perBridgeStatus.push({ n: bridgeIdx + 1, status: "ok" });
      console.log("[wall.apply] bridge=" + bridgeIdx + " ok");
      // Tiny pause between consecutive POSTs so the bridge can finish
      // its file-write + push-settings cycle before the next composite
      // arrives. Pure paranoia — the bridge serializes on its own
      // event loop — but cheap insurance against perceived "didn't
      // apply" on the second screen.
      await new Promise((res) => setTimeout(res, 60));
    } catch (e) {
      console.warn("[wall.apply] bridge=" + bridgeIdx + " failed:", e);
      perBridgeStatus.push({ n: bridgeIdx + 1, status: "fail", err: e.message || String(e) });
      if (!fail) fail = e;
    }
  }
  // v1.2.6: build a richer toast so the user sees *what* went where
  // ("Bridge 1 (5120×1440) ← 2 tiles") instead of the old generic
  // "Applied to 1/1 screens" which read like nothing happened.
  let appliedSummary = "";
  if (!fail) {
    const parts = [];
    for (const [bridgeIdx, tileIndices] of byBridge.entries()) {
      if (!tileIndices.some((i) => wallSlots[i])) continue;
      const first    = wallScreens[tileIndices[0]];
      const filledN  = tileIndices.filter((i) => wallSlots[i]).length;
      parts.push(t("wall.applied_summary_line", {
        n: bridgeIdx + 1, w: first.bridgeW, h: first.bridgeH,
        tiles: filledN, total: tileIndices.length,
      }));
    }
    appliedSummary = parts.join("\n");
  }
  const msg = fail
    ? t("wall.failed", { msg: fail.message })
    : appliedSummary || t("wall.applied", { ok, total });
  if (els.wallStat) els.wallStat.textContent = msg;
  toast(msg, fail ? "bad" : "good");
  // v1.2.6: do NOT wipe wallSlots after apply. Pre-v1.2.5 the wipe was
  // fine because each slot was a one-shot upload to a single screen;
  // with the v1.2.5 per-tile edit flow, wiping makes the user think
  // their staged images are gone (clicking a tile then opens the file
  // picker because the slot looks empty). Instead mark them applied
  // so the frame can render a discreet "✓" badge — slot bytes stay
  // editable for further refinement.
  for (let i = 0; i < wallSlots.length; i++) {
    if (wallSlots[i] && wallSlots[i].source !== "error") {
      wallSlots[i].applied = true;
    }
  }
  // Re-fetch /config so each frame paints the just-applied background
  // (the bridge generated a new timestamped path; the proxy needs the
  // fresh path to bypass any CEF cache).
  await loadWallViewports();
  updateWallApplyState();
}

if (els.wallLayout)  els.wallLayout.addEventListener("change", renderWall);
if (els.wallApply)   els.wallApply.addEventListener("click", applyWall);
if (els.wallClear)   els.wallClear.addEventListener("click", () => {
  wallSlots = wallSlots.map(() => null);
  renderWall();
  if (els.wallStat) els.wallStat.textContent = "";
});
if (els.wallResetPos) els.wallResetPos.addEventListener("click", () => {
  clearWallPositions(wallScreenCount);
  renderWall();
});

// v1.2.13: updateWallSpanState removed — pointed at the dead Span
// button + its hint banner; both gone since v1.2.7.

loadWallViewports();
// v1.2.9: tighter poll cadence + tab-focus refresh so a Configurator-side
// monitorSetup change shows up here without a manual reload. The Builder
// is HTTP-only (no persistent WS) so this is the lightweight equivalent
// of subscribing — 3 s steady-state poll, instant refresh whenever the
// browser tab becomes visible again (covers the common "edit setup in
// Configurator → switch back to Builder tab" flow).
setInterval(loadWallViewports, 3000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) loadWallViewports();
});
