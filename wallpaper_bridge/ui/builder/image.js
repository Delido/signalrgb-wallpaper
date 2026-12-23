// Loading, merging, rotating and flipping images.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Toast helper
// ─────────────────────────────────────────────────────────────────────────────

let toastTimer = null;
function toast(msg, kind) {
  els.toast.textContent = msg;
  els.toast.className = kind || "";
  els.toast.style.display = "block";
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { els.toast.style.display = "none"; }, 3500);
}

// ─────────────────────────────────────────────────────────────────────────────
// File loading (button + drag-and-drop)
// ─────────────────────────────────────────────────────────────────────────────

els.fileInput.addEventListener("change", (e) => {
  const file = e.target.files && e.target.files[0];
  if (file) loadFile(file);
});

["dragenter", "dragover"].forEach((evt) => {
  els.canvasArea.addEventListener(evt, (e) => {
    e.preventDefault();
    els.canvasArea.classList.add("dragover");
  });
});
["dragleave", "drop"].forEach((evt) => {
  els.canvasArea.addEventListener(evt, (e) => {
    e.preventDefault();
    els.canvasArea.classList.remove("dragover");
  });
});
els.canvasArea.addEventListener("drop", (e) => {
  const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
  if (file && /^image\//.test(file.type)) loadFile(file);
});

async function loadFile(file) {
  // v2.2.0-beta wave 3: drag-into-canvas always lands in the editor.
  // The earlier "Open in editor / split across span" prompt got in the
  // way — users wanted to edit first, then decide how to apply via
  // the new "Anwenden" button in the editor.
  try {
    const img = await fileToImage(file);
    applySourceImage(file.name, img);
  } catch (_) {
    els.imgStat.textContent = "Failed to decode image.";
  }
}

// v1.2.13: editor-drop counterpart to _maybeOfferSpanSplit. The wall
// is where bridge screens live, not the editor, so the dialog has to
// pick an anchor tile on its own. We look for the first bridge screen
// configured as a span (any wallScreens entry with >1 siblings) and
// offer the split for that one. Returns:
//   "cancel" → user dismissed; loadFile should abort
//   number   → the anchor wallScreens index of the chosen span
//   "editor" → user picked the open-in-editor branch (default)
async function _maybeOfferSpanSplitForEditor(img, name) {
  // Collect distinct bridge screens that have >1 wall-tile sibling.
  const bridgeCounts = {};
  for (const s of wallScreens) {
    if (!s || typeof s.bridgeIdx !== "number") continue;
    bridgeCounts[s.bridgeIdx] = (bridgeCounts[s.bridgeIdx] || 0) + 1;
  }
  const spanBridge = Object.entries(bridgeCounts)
    .filter(([, n]) => n >= 2)
    .map(([k]) => parseInt(k, 10));
  if (spanBridge.length === 0) return "editor";
  // For now pick the first span screen. Multi-span setups still get
  // the dialog but always targeting the first span — power users
  // wanting a specific other span can drop on that span's tile
  // directly, which routes through the tile-level _maybeOfferSpanSplit.
  const anchorBridge = spanBridge[0];
  const anchorIdx = wallScreens.findIndex(
    (s) => s && s.bridgeIdx === anchorBridge
  );
  if (anchorIdx < 0) return "editor";
  const anchor = wallScreens[anchorIdx];
  const sibCount = bridgeCounts[anchorBridge];
  const srcW = img.naturalWidth  || img.width  || 0;
  const srcH = img.naturalHeight || img.height || 0;
  const tileW = anchor.w || 1, tileH = anchor.h || 1;
  // Same oversize threshold the tile-level helper uses.
  const oversize = (srcW >= tileW * 1.5) || (srcH >= tileH * 1.5);
  if (!oversize) return "editor";
  const choice = await askWallTileFitMode({
    srcW, srcH, tileW, tileH, siblingCount: sibCount, name,
    editorOption: true,
  });
  if (choice === "cancel") return "cancel";
  if (choice === "split")  return anchorIdx;
  return "editor";
}

// Adopts an HTMLImageElement or HTMLCanvasElement as the new source for
// the editing pipeline. Single point of entry for both "Choose image…"
// and "Merge & load →".
function applySourceImage(displayName, source) {
  const w = source.naturalWidth || source.width;
  const h = source.naturalHeight || source.height;
  sourceName = displayName.replace(/\.[^.]+$/, "") || "wallpaper";
  els.canvas.width = w;
  els.canvas.height = h;
  ctx.clearRect(0, 0, w, h);
  ctx.drawImage(source, 0, 0);
  originalData = ctx.getImageData(0, 0, w, h);
  clicks = [];
  redoStack = [];
  cancelShapeEdit();
  boundedRegion = null;
  updateActiveRegionOverlay();
  brushStroke = null;
  els.canvasHost.style.display = "block";
  els.placeholder.style.display = "none";
  els.imgStat.innerHTML =
    "<strong>" + escapeHtml(displayName) + "</strong>  " + w + " × " + h + " px";
  setControlsEnabled(true);
  syncShapeOverlay();
  fitZoom();
  updateHistory();
  updateCanvasStat();
  // Refresh Span button + suggestion hint now that canvas has new
  // dimensions (its aspect ratio drives the hint).
  // v1.2.13: updateWallSpanState call site retired with the function.
}

function fileToImage(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = (e) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = reject;
      img.src = e.target.result;
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// Merge two images side-by-side
//
// Two file slots, one toggle:
//   default  → match heights, keep both aspect ratios (output width = sum of
//              scaled widths). Imagine two photos taped together at the
//              same height.
//   force5050 → both panels share exactly half the output width, full
//              height. Stretches each half horizontally if its aspect ratio
//              doesn't match. Symmetric output, ideal for "Left → Screen 1,
//              Right → Screen 2".
//
// Result becomes the new source image and runs through the same
// originalData/clicks pipeline as a freshly-opened single image.
// ─────────────────────────────────────────────────────────────────────────────

let mergeSlotA = null;  // { img, name }
let mergeSlotB = null;
let mergeSlotC = null;
let mergeSlotD = null;

function updateMergeStat(slotEl, slot) {
  if (!slot) { slotEl.textContent = "— or drop a file here"; return; }
  slotEl.textContent = `${slot.name} — ${slot.img.naturalWidth}×${slot.img.naturalHeight}`;
}

function mergeMode() {
  return (els.mergeMode && els.mergeMode.value) || "2";
}

function updateMergeUI() {
  updateMergeStat(els.mergeAStat, mergeSlotA);
  updateMergeStat(els.mergeBStat, mergeSlotB);
  updateMergeStat(els.mergeCStat, mergeSlotC);
  updateMergeStat(els.mergeDStat, mergeSlotD);
  if (mergeMode() === "2x2") {
    els.mergeGo.disabled = !(mergeSlotA && mergeSlotB && mergeSlotC && mergeSlotD);
  } else {
    els.mergeGo.disabled = !(mergeSlotA && mergeSlotB);
  }
}

// Show/hide slots C+D and the 50/50 row based on the current mode. Hint
// text swaps between the 2-image / 2×2 versions. Slot state isn't
// cleared on switch — a user toggling between modes mid-setup keeps
// whatever they already picked.
function applyMergeMode() {
  const m = mergeMode();
  const gridOnly = m === "2x2";
  document.querySelectorAll(".merge-slot.grid-only").forEach((el) => {
    el.style.display = gridOnly ? "" : "none";
  });
  document.querySelectorAll(".pair-only").forEach((el) => {
    el.style.display = gridOnly ? "none" : "";
  });
  if (els.mergeHint) {
    els.mergeHint.dataset.i18n = gridOnly ? "merge.hint.2x2" : "merge.hint";
    els.mergeHint.textContent = t(els.mergeHint.dataset.i18n);
  }
  updateMergeUI();
}
if (els.mergeMode) els.mergeMode.addEventListener("change", applyMergeMode);
applyMergeMode();

function loadSlotFromFile(file, setSlot) {
  if (!file) return;
  fileToImage(file).then(
    (img) => { setSlot({ img, name: file.name }); updateMergeUI(); },
    () => toast(t("toast.decode_failed", { name: file.name }), "bad"),
  );
}

function bindMergeSlot(slotEl, inputEl, setSlot) {
  inputEl.addEventListener("change", (e) => {
    loadSlotFromFile(e.target.files && e.target.files[0], setSlot);
  });
  ["dragenter", "dragover"].forEach((ev) => {
    slotEl.addEventListener(ev, (e) => {
      e.preventDefault();
      e.stopPropagation();
      slotEl.classList.add("dragover");
    });
  });
  slotEl.addEventListener("dragleave", (e) => {
    e.preventDefault();
    e.stopPropagation();
    slotEl.classList.remove("dragover");
  });
  slotEl.addEventListener("drop", (e) => {
    e.preventDefault();
    e.stopPropagation();
    slotEl.classList.remove("dragover");
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file && /^image\//.test(file.type)) loadSlotFromFile(file, setSlot);
  });
}
bindMergeSlot(els.mergeSlotA, els.mergeInputA, (s) => { mergeSlotA = s; });
bindMergeSlot(els.mergeSlotB, els.mergeInputB, (s) => { mergeSlotB = s; });
bindMergeSlot(els.mergeSlotC, els.mergeInputC, (s) => { mergeSlotC = s; });
bindMergeSlot(els.mergeSlotD, els.mergeInputD, (s) => { mergeSlotD = s; });

function mergeSideBySide(imgA, imgB, force5050) {
  const H = Math.max(imgA.naturalHeight, imgB.naturalHeight);
  let aw, bw;
  if (force5050) {
    // Pick the larger of the two scaled-to-H widths so neither half loses
    // resolution relative to its source. Both halves get that width.
    const aScaled = imgA.naturalWidth * (H / imgA.naturalHeight);
    const bScaled = imgB.naturalWidth * (H / imgB.naturalHeight);
    aw = bw = Math.round(Math.max(aScaled, bScaled));
  } else {
    aw = Math.round(imgA.naturalWidth * (H / imgA.naturalHeight));
    bw = Math.round(imgB.naturalWidth * (H / imgB.naturalHeight));
  }
  const off = document.createElement("canvas");
  off.width = aw + bw;
  off.height = H;
  const octx = off.getContext("2d");
  octx.imageSmoothingQuality = "high";
  octx.drawImage(imgA, 0, 0, aw, H);
  octx.drawImage(imgB, aw, 0, bw, H);
  return off;
}

// Compose four images into a 2×2 grid (TL = A, TR = B, BL = C, BR = D).
// Each cell is forced to (cellW × cellH); aspect ratios that don't match
// get stretched to fill the quadrant. Symmetric layout matches the
// 2×2-monitor wall use case the request was about.
function merge2x2(imgA, imgB, imgC, imgD) {
  const cellW = Math.max(
    imgA.naturalWidth, imgB.naturalWidth,
    imgC.naturalWidth, imgD.naturalWidth);
  const cellH = Math.max(
    imgA.naturalHeight, imgB.naturalHeight,
    imgC.naturalHeight, imgD.naturalHeight);
  const off = document.createElement("canvas");
  off.width  = cellW * 2;
  off.height = cellH * 2;
  const octx = off.getContext("2d");
  octx.imageSmoothingQuality = "high";
  octx.drawImage(imgA, 0,     0,     cellW, cellH); // top-left
  octx.drawImage(imgB, cellW, 0,     cellW, cellH); // top-right
  octx.drawImage(imgC, 0,     cellH, cellW, cellH); // bottom-left
  octx.drawImage(imgD, cellW, cellH, cellW, cellH); // bottom-right
  return off;
}

els.mergeGo.addEventListener("click", () => {
  const stripExt = (n) => n.replace(/\.[^.]+$/, "");
  if (mergeMode() === "2x2") {
    if (!(mergeSlotA && mergeSlotB && mergeSlotC && mergeSlotD)) return;
    const merged = merge2x2(mergeSlotA.img, mergeSlotB.img,
                            mergeSlotC.img, mergeSlotD.img);
    const name = `${stripExt(mergeSlotA.name)}+${stripExt(mergeSlotB.name)}` +
                 `+${stripExt(mergeSlotC.name)}+${stripExt(mergeSlotD.name)}.png`;
    applySourceImage(name, merged);
    toast(t("toast.merged", { w: merged.width, h: merged.height }), "good");
    return;
  }
  if (!mergeSlotA || !mergeSlotB) return;
  const merged = mergeSideBySide(mergeSlotA.img, mergeSlotB.img, els.merge5050.checked);
  const name = `${stripExt(mergeSlotA.name)}+${stripExt(mergeSlotB.name)}.png`;
  applySourceImage(name, merged);
  toast(t("toast.merged", { w: merged.width, h: merged.height }), "good");
});

function setControlsEnabled(on) {
  els.rotateBtn.disabled    = !on;
  if (els.flipHBtn) els.flipHBtn.disabled = !on;
  if (els.flipVBtn) els.flipVBtn.disabled = !on;
  els.saveBtn.disabled      = !on;
  els.saveLibBtn.disabled   = !on;
  els.zoomOut.disabled      = !on;
  els.zoomIn.disabled       = !on;
  els.zoomFit.disabled      = !on;
  els.zoom100.disabled      = !on;
  if (els.aiRunBtn) els.aiRunBtn.disabled = !on;
  els.applyBtns.forEach((b) => { b.disabled = !on; });
  els.splitBtns.forEach((b) => { b.disabled = !on; });
  if (els.canvasApplyBtn) els.canvasApplyBtn.disabled = !on;
}

// ─────────────────────────────────────────────────────────────────────────────
// Rotation
//
// 90° clockwise: new_dims = (h, w); pixel (x, y) -> (h-1-y, x).
// Implemented by allocating a new ImageData and copying RGBA bytes.
// O(w*h) per rotation — fine up to 4K.
// ─────────────────────────────────────────────────────────────────────────────

els.rotateBtn.addEventListener("click", () => {
  if (!originalData) return;
  const w = originalData.width, h = originalData.height;
  const newData = new ImageData(h, w);
  const src = originalData.data, dst = newData.data;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const si = (y * w + x) * 4;
      const dstX = h - 1 - y;
      const dstY = x;
      const di = (dstY * h + dstX) * 4;
      dst[di]     = src[si];
      dst[di + 1] = src[si + 1];
      dst[di + 2] = src[si + 2];
      dst[di + 3] = src[si + 3];
    }
  }
  originalData = newData;
  els.canvas.width = h;
  els.canvas.height = w;
  // Color clicks survive rotation by colour value alone. If a colour
  // click has an attached region (from the "Click in region" tool), the
  // region's coords get rotated 90° CW too. Same formula as the region
  // kind below.
  const rotRect = (r) => ({ x0: h - 1 - r.y1, y0: r.x0, x1: h - 1 - r.y0, y1: r.x1 });
  clicks = clicks.map((c) => {
    if (c.kind === "color" && c.region) {
      return { ...c, region: rotRect(c.region) };
    }
    if (c.kind === "region") {
      return { kind: "region", ...rotRect(c) };
    }
    if (c.kind === "polygon") {
      return { kind: "polygon", points: c.points.map((p) => ({ x: h - 1 - p.y, y: p.x })) };
    }
    if (c.kind === "ellipse") {
      return { kind: "ellipse", cx: h - 1 - c.cy, cy: c.cx, rx: c.ry, ry: c.rx };
    }
    if (c.kind === "restore" || c.kind === "erase" || c.kind === "pattern") {
      // Each stamp's (x, y) rotates the same way as any other point; r
      // stays put because the brush is a circle (rotation-invariant).
      // Square stamps stay axis-aligned squares after a 90° rotation.
      // Pattern entries carry an extra angle field — bump by 90° so the
      // hatching direction stays visually consistent with the rotated
      // image. Mod 360 to keep it in range.
      const rotated = {
        kind: c.kind,
        strokes: c.strokes.map((st) => ({
          x: h - 1 - st.y, y: st.x, r: st.r,
          shape: st.shape || "round",
          hardness: (st.hardness == null) ? 100 : st.hardness,
        })),
      };
      if (c.kind === "pattern") {
        rotated.pattern = c.pattern;
        rotated.scale   = c.scale;
        rotated.density = c.density;
        rotated.angle   = ((c.angle || 0) + 90) % 360;
      }
      return rotated;
    }
    if (c.kind === "aimask") {
      // Rotate the mask 90° CW to match the canvas rotation. Mask is a
      // Uint8Array stored row-major at (maskW × maskH); after rotation
      // the new dimensions are swapped.
      const mw = c.maskW, mh = c.maskH;
      const rotMask = new Uint8Array(mw * mh);
      for (let y = 0; y < mh; y++) {
        for (let x = 0; x < mw; x++) {
          rotMask[x * mh + (mh - 1 - y)] = c.mask[y * mw + x];
        }
      }
      return { kind: "aimask", mask: rotMask,
               maskW: mh, maskH: mw, invert: c.invert };
    }
    return c;
  });
  // Cancel any in-progress shape — coords would be in stale orientation.
  cancelShapeEdit();
  syncShapeOverlay();
  // Clear the active region overlay — its coords are also stale now.
  boundedRegion = null;
  updateActiveRegionOverlay();
  // Drop the redo stack — preserving it would require rotating its
  // entries too. Cheaper to forfeit redo across a rotate.
  redoStack = [];
  applyMask();
  fitZoom();
  updateCanvasStat();
});

// ─────────────────────────────────────────────────────────────────────────────
// v1.2.3 — Mirror / flip
//
// Unlike Rotate (which transforms every edit operation's coords to
// stay non-destructive), Flip BAKES the current rendered canvas —
// including any transparency cuts — into a fresh source image, then
// resets the edit stack. Flip is normally an early "I want this image
// mirrored across both monitors" operation, so trading the undo
// history is acceptable + keeps the code robust (no per-kind coord
// math to get subtly wrong). Both axes supported.
// ─────────────────────────────────────────────────────────────────────────────
function _flipCanvas(horizontal) {
  if (!originalData) return;
  const w = els.canvas.width, h = els.canvas.height;
  // Snapshot the current visible canvas (edits already applied via
  // applyMask) into a scratch, draw it back mirrored.
  const tmp = document.createElement("canvas");
  tmp.width = w; tmp.height = h;
  tmp.getContext("2d").drawImage(els.canvas, 0, 0);
  ctx.save();
  ctx.clearRect(0, 0, w, h);
  ctx.translate(horizontal ? w : 0, horizontal ? 0 : h);
  ctx.scale(horizontal ? -1 : 1, horizontal ? 1 : -1);
  ctx.drawImage(tmp, 0, 0);
  ctx.restore();
  // The flipped pixels (with their baked alpha) become the new source.
  originalData = ctx.getImageData(0, 0, w, h);
  clicks = [];
  redoStack = [];
  cancelShapeEdit();
  boundedRegion = null;
  updateActiveRegionOverlay();
  applyMask();
  updateHistory();
  updateCanvasStat();
}
els.flipHBtn?.addEventListener("click", () => _flipCanvas(true));
els.flipVBtn?.addEventListener("click", () => _flipCanvas(false));
