// Clicks, regions, shapes on the canvas.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Canvas interaction — color click + region drag
// ─────────────────────────────────────────────────────────────────────────────

// Convert mouse event coords to canvas-pixel coords. Works regardless of
// CSS scaling from zoom because we use getBoundingClientRect ratios.
function canvasPx(e) {
  const rect = els.canvas.getBoundingClientRect();
  const x = Math.floor((e.clientX - rect.left) * (els.canvas.width  / rect.width));
  const y = Math.floor((e.clientY - rect.top)  * (els.canvas.height / rect.height));
  return { x, y };
}

let dragStart = null;     // region-rectangle anchor
let dragCurrent = null;
let pendingCrop = null;   // {x0, y0, x1, y1} crop rect awaiting Confirm

function clampX(x) { return Math.max(0, Math.min(els.canvas.width  - 1, x)); }
function clampY(y) { return Math.max(0, Math.min(els.canvas.height - 1, y)); }

// Crop tool plumbing. The selection-rect overlay used for live drag is
// the same DIV the region tool uses; we re-purpose it as a persistent
// preview until Confirm/Cancel resolves the pending crop.
function showCropRectOverlay() {
  if (!pendingCrop) { els.selectionRect.style.display = "none"; return; }
  const w = els.canvas.width, h = els.canvas.height;
  const cw = els.canvas.offsetWidth, ch = els.canvas.offsetHeight;
  const r = els.selectionRect;
  r.style.display = "block";
  r.style.left   = (pendingCrop.x0 / w * cw) + "px";
  r.style.top    = (pendingCrop.y0 / h * ch) + "px";
  r.style.width  = ((pendingCrop.x1 - pendingCrop.x0 + 1) / w * cw) + "px";
  r.style.height = ((pendingCrop.y1 - pendingCrop.y0 + 1) / h * ch) + "px";
}

function cancelCrop() {
  pendingCrop = null;
  els.selectionRect.style.display = "none";
  els.cropConfirm.disabled = true;
  els.cropCancel.disabled  = true;
}

function commitCrop() {
  if (!pendingCrop || !originalData) return;
  const { x0, y0, x1, y1 } = pendingCrop;
  const w = x1 - x0 + 1;
  const h = y1 - y0 + 1;
  // Use a scratch canvas so we can pull pixels from the current canvas
  // state (with all clicks/edits applied) before resizing. The new
  // canvas inherits exactly the visible region, mask edits included.
  const scratch = document.createElement("canvas");
  scratch.width = w; scratch.height = h;
  scratch.getContext("2d").drawImage(els.canvas, x0, y0, w, h, 0, 0, w, h);
  // Resize the editing canvas and prime its pipeline with the cropped
  // bitmap as the new source. clicks/history reset because the click
  // coords no longer match.
  els.canvas.width  = w;
  els.canvas.height = h;
  ctx.clearRect(0, 0, w, h);
  ctx.drawImage(scratch, 0, 0);
  originalData = ctx.getImageData(0, 0, w, h);
  clicks = [];
  redoStack = [];
  boundedRegion = null;
  updateActiveRegionOverlay();
  syncShapeOverlay();
  fitZoom();
  updateHistory();
  updateCanvasStat();
  toast(t("crop.applied", { w, h }), "good");
  cancelCrop();
}

if (els.cropConfirm) els.cropConfirm.addEventListener("click", commitCrop);
if (els.cropCancel)  els.cropCancel.addEventListener("click", cancelCrop);

els.canvas.addEventListener("mousedown", (e) => {
  if (!originalData) return;
  if (currentTool === "restore" || currentTool === "erase" || currentTool === "pattern") {
    const { x, y } = canvasPx(e);
    brushStroke = [];
    stampBrushAt(x, y);
    e.preventDefault();
    return;
  }
  if (currentTool === "region" || currentTool === "crop") {
    const { x, y } = canvasPx(e);
    dragStart = { x, y };
    dragCurrent = { x, y };
    updateSelectionOverlay();
    return;
  }
  if (currentTool === "ellipse") {
    const { x, y } = canvasPx(e);
    editingShape = { kind: "ellipse", cx: x, cy: y, rx: 0, ry: 0 };
    shapeDrag = { type: "ellipse-draw", anchor: { x, y } };
    showShapeToolbar();
    renderShapeOverlay();
    e.preventDefault();
    return;
  }
  if (currentTool === "bounded") {
    // In bounded mode mousedown could be either the start of a region-
    // drag or a "click" to pick a colour. Decide on mouseup based on how
    // far the mouse moved.
    const { x, y } = canvasPx(e);
    boundedAnchor = { x, y };
    boundedDragging = false;
    dragCurrent = { x, y };
    return;
  }
});

window.addEventListener("mousemove", (e) => {
  // Restore brush drag — paint stamps along the path while the user
  // moves the mouse. Higher-priority than region-rect drag because
  // both can be active in different tool modes; brushStroke is non-
  // null only while the user is actively dragging in restore mode.
  if (brushStroke) {
    const { x, y } = canvasPx(e);
    stampBrushAt(x, y);
    return;
  }
  // Shape-handle / ellipse-draw drag takes priority over region-rect drag.
  if (shapeDrag) {
    const { x, y } = canvasPx(e);
    const cx = clampX(x), cy = clampY(y);
    if (shapeDrag.type === "corner" && editingShape && editingShape.kind === "polygon") {
      editingShape.points[shapeDrag.idx] = { x: cx, y: cy };
    } else if (shapeDrag.type === "ellipse-handle" && editingShape && editingShape.kind === "ellipse") {
      const s = editingShape;
      switch (shapeDrag.pos) {
        case "n": s.ry = Math.max(1, s.cy - cy); break;
        case "s": s.ry = Math.max(1, cy - s.cy); break;
        case "w": s.rx = Math.max(1, s.cx - cx); break;
        case "e": s.rx = Math.max(1, cx - s.cx); break;
      }
    } else if (shapeDrag.type === "ellipse-draw" && editingShape && editingShape.kind === "ellipse") {
      const a = shapeDrag.anchor;
      editingShape.cx = (a.x + cx) / 2;
      editingShape.cy = (a.y + cy) / 2;
      editingShape.rx = Math.abs(cx - a.x) / 2;
      editingShape.ry = Math.abs(cy - a.y) / 2;
    } else if (shapeDrag.type === "move" && editingShape) {
      // Translate the entire shape. Movements are computed against the
      // snapshot taken at mousedown so the shape doesn't accumulate
      // jitter when the user drags slowly.
      const dx = x - shapeDrag.initialMouse.x;
      const dy = y - shapeDrag.initialMouse.y;
      if (editingShape.kind === "polygon" && shapeDrag.initialPoints) {
        editingShape.points = shapeDrag.initialPoints.map((p) => ({
          x: clampX(p.x + dx),
          y: clampY(p.y + dy),
        }));
      } else if (editingShape.kind === "ellipse" && shapeDrag.initialCenter) {
        editingShape.cx = clampX(shapeDrag.initialCenter.cx + dx);
        editingShape.cy = clampY(shapeDrag.initialCenter.cy + dy);
      }
    }
    renderShapeOverlay();
    updateShapeToolbarLabel();
    return;
  }
  if (boundedAnchor) {
    // Track drag distance to decide click-vs-drag on mouseup. Show the
    // selection-rect preview while dragging (white-dashed); on commit
    // we promote it to the persistent yellow active-region overlay.
    dragCurrent = canvasPx(e);
    const dx = dragCurrent.x - boundedAnchor.x;
    const dy = dragCurrent.y - boundedAnchor.y;
    if (Math.abs(dx) > 3 || Math.abs(dy) > 3) {
      boundedDragging = true;
      dragStart = boundedAnchor;
      updateSelectionOverlay();
    }
    return;
  }
  if (!dragStart) return;
  dragCurrent = canvasPx(e);
  updateSelectionOverlay();
});

window.addEventListener("mouseup", () => {
  // Finish a brush stroke first — commit it as a single restore entry
  // so undo treats one drag as one operation.
  if (brushStroke) {
    if (brushStroke.length > 0) {
      let entry;
      if (currentTool === "pattern") {
        entry = {
          kind: "pattern",
          strokes: brushStroke,
          pattern: els.patternType.value || "halftone",
          scale:   clampInt(parseInt(els.patternScale.value, 10), 2, 64),
          density: clampInt(parseInt(els.patternDensity.value, 10), 1, 99),
          angle:   clampInt(parseInt(els.patternAngle.value, 10), 0, 180),
        };
      } else {
        const kind = (currentTool === "erase") ? "erase" : "restore";
        entry = { kind, strokes: brushStroke };
      }
      pushClick(entry);
      updateHistory();
      applyMask();   // re-apply with feather so the rim looks consistent
    }
    brushStroke = null;
    return;
  }
  // Finish any handle / move / ellipse-draw drag first.
  if (shapeDrag) {
    els.shapeOverlay.querySelectorAll(".dragging").forEach((el) => el.classList.remove("dragging"));
    els.shapeOverlay.querySelectorAll(".moving").forEach((el) => el.classList.remove("moving"));
    shapeDrag = null;
    renderShapeOverlay();
    return;
  }
  // Bounded mode: drag commits a fresh region overlay, click picks a
  // colour but ONLY inside the current region. No region yet → toast.
  if (currentTool === "bounded" && boundedAnchor) {
    const anchor = boundedAnchor;
    boundedAnchor = null;
    const wasDragging = boundedDragging;
    boundedDragging = false;
    if (wasDragging) {
      const a = anchor, b = dragCurrent || anchor;
      const x0 = Math.max(0, Math.min(a.x, b.x));
      const y0 = Math.max(0, Math.min(a.y, b.y));
      const x1 = Math.min(els.canvas.width  - 1, Math.max(a.x, b.x));
      const y1 = Math.min(els.canvas.height - 1, Math.max(a.y, b.y));
      els.selectionRect.style.display = "none";
      dragStart = null;
      dragCurrent = null;
      if (x1 - x0 >= 4 && y1 - y0 >= 4) {
        boundedRegion = { x0, y0, x1, y1 };
        updateActiveRegionOverlay();
      }
      return;
    }
    // Click (no significant drag) — pick colour at this pixel
    if (!boundedRegion) {
      toast(t("toast.bounded_no_area"), "bad");
      return;
    }
    if (anchor.x < boundedRegion.x0 || anchor.x > boundedRegion.x1 ||
        anchor.y < boundedRegion.y0 || anchor.y > boundedRegion.y1) {
      toast(t("toast.bounded_outside"), "bad");
      return;
    }
    const i = (anchor.y * els.canvas.width + anchor.x) * 4;
    const r = originalData.data[i];
    const g = originalData.data[i + 1];
    const b = originalData.data[i + 2];
    const a = originalData.data[i + 3];
    if (a === 0) return;
    pushClick({
      kind: "color", r, g, b,
      threshold: parseInt(els.threshold.value, 10),
      region: { ...boundedRegion },
    });
    updateHistory();
    applyMask();
    return;
  }
  if (!dragStart) return;
  const a = dragStart, b = dragCurrent || dragStart;
  dragStart = null;
  dragCurrent = null;
  els.selectionRect.style.display = "none";
  const x0 = Math.max(0, Math.min(a.x, b.x));
  const y0 = Math.max(0, Math.min(a.y, b.y));
  const x1 = Math.min(els.canvas.width  - 1, Math.max(a.x, b.x));
  const y1 = Math.min(els.canvas.height - 1, Math.max(a.y, b.y));
  if (x1 - x0 < 4 || y1 - y0 < 4) return;
  if (currentTool === "crop") {
    // Crop tool doesn't push into the click history — it's a one-shot
    // canvas resize gated by an explicit Confirm so an accidental drag
    // is recoverable.
    pendingCrop = { x0, y0, x1, y1 };
    showCropRectOverlay();
    els.cropConfirm.disabled = false;
    els.cropCancel.disabled  = false;
    return;
  }
  pushClick({ kind: "region", x0, y0, x1, y1 });
  updateHistory();
  applyMask();
});

els.canvas.addEventListener("click", (e) => {
  if (!originalData) return;
  if (currentTool === "polygon") {
    const { x, y } = canvasPx(e);
    if (!editingShape || editingShape.kind !== "polygon") {
      editingShape = { kind: "polygon", points: [] };
    }
    editingShape.points.push({ x: clampX(x), y: clampY(y) });
    showShapeToolbar();
    renderShapeOverlay();
    return;
  }
  if (currentTool !== "color") return;
  const { x, y } = canvasPx(e);
  if (x < 0 || y < 0 || x >= els.canvas.width || y >= els.canvas.height) return;
  const i = (y * els.canvas.width + x) * 4;
  const r = originalData.data[i];
  const g = originalData.data[i + 1];
  const b = originalData.data[i + 2];
  const a = originalData.data[i + 3];
  if (a === 0) return;
  pushClick({ kind: "color", r, g, b, threshold: parseInt(els.threshold.value, 10) });
  updateHistory();
  applyMask();
});

// ─────────────────────────────────────────────────────────────────────────────
// v1.2.14 — Pick colour from reference image
//
// User picks a reference (typically a screenshot or palette), the
// modal renders it on a canvas, mouseover updates a swatch preview,
// click sends the picked RGB back through the same pushClick path
// the regular click-pixel tool uses. Tolerance comes from the
// existing slider — reference-pick is just an alternate INPUT for
// the same "remove similar colours" operation.
// ─────────────────────────────────────────────────────────────────────────────
(function refPickInit() {
  const input    = document.getElementById("ref-pick-input");
  const clearBtn = document.getElementById("ref-pick-clear");
  const stat     = document.getElementById("ref-pick-stat");
  const dlg      = document.getElementById("ref-pick-dialog");
  const closeBtn = document.getElementById("ref-pick-close");
  const refCanv  = document.getElementById("ref-pick-canvas");
  const swatch   = document.getElementById("ref-pick-swatch");
  const rgbLbl   = document.getElementById("ref-pick-rgb");
  if (!input || !dlg || !refCanv) return;

  let refImg = null;

  function openDialog() {
    if (!refImg) return;
    // Render the reference at native resolution (capped at 1600px on
    // the long axis so mega-PNGs don't blow up the page). The
    // canvas-wrap is scroll-enabled for the rare case it does.
    const MAX = 1600;
    const iw = refImg.naturalWidth, ih = refImg.naturalHeight;
    const scale = Math.min(1, MAX / Math.max(iw, ih));
    refCanv.width  = Math.round(iw * scale);
    refCanv.height = Math.round(ih * scale);
    refCanv.getContext("2d").drawImage(refImg, 0, 0, refCanv.width, refCanv.height);
    dlg.classList.add("show");
    if (rgbLbl) rgbLbl.textContent = "—";
    if (swatch) swatch.style.background = "#000";
  }
  function closeDialog() { dlg.classList.remove("show"); }
  closeBtn?.addEventListener("click", closeDialog);
  dlg.addEventListener("click", (e) => { if (e.target === dlg) closeDialog(); });

  input.addEventListener("change", async (e) => {
    const f = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!f) return;
    try {
      refImg = await fileToImage(f);
      clearBtn.disabled = false;
      if (stat) {
        stat.textContent = t("ref_pick.loaded", {
          w: refImg.naturalWidth, h: refImg.naturalHeight,
        });
      }
      openDialog();
    } catch (_) {
      if (stat) stat.textContent = t("toast.decode_failed", { name: f.name });
    }
  });

  clearBtn?.addEventListener("click", () => {
    refImg = null;
    clearBtn.disabled = true;
    if (stat) stat.textContent = "";
  });

  function pixelAt(e) {
    const r = refCanv.getBoundingClientRect();
    const x = Math.floor((e.clientX - r.left) * refCanv.width  / r.width);
    const y = Math.floor((e.clientY - r.top)  * refCanv.height / r.height);
    if (x < 0 || y < 0 || x >= refCanv.width || y >= refCanv.height) return null;
    const d = refCanv.getContext("2d").getImageData(x, y, 1, 1).data;
    return { r: d[0], g: d[1], b: d[2], a: d[3] };
  }
  function _hex(r, g, b) {
    const h = (n) => n.toString(16).padStart(2, "0");
    return "#" + h(r) + h(g) + h(b);
  }

  refCanv.addEventListener("mousemove", (e) => {
    const p = pixelAt(e);
    if (!p) return;
    if (swatch) swatch.style.background = `rgb(${p.r},${p.g},${p.b})`;
    if (rgbLbl) rgbLbl.textContent =
      _hex(p.r, p.g, p.b) + "  rgb(" + p.r + "," + p.g + "," + p.b + ")";
  });

  refCanv.addEventListener("click", (e) => {
    if (!originalData) return;     // No source loaded — nothing to act on.
    const p = pixelAt(e);
    if (!p) return;
    pushClick({
      kind: "color", r: p.r, g: p.g, b: p.b,
      threshold: parseInt(els.threshold.value, 10),
    });
    updateHistory();
    applyMask();
    toast(t("ref_pick.applied", { hex: _hex(p.r, p.g, p.b) }), "good");
    closeDialog();
  });
})();

// ─────────────────────────────────────────────────────────────────────────────
// SVG overlay — render the in-progress polygon/ellipse with draggable
// handles. Event delegation: a single mousedown on the overlay catches
// handle drags; clicks on empty SVG area pass through to the canvas
// because the overlay has pointer-events:none and only .handle elements
// re-enable it.
// ─────────────────────────────────────────────────────────────────────────────

function svgEl(name, attrs) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  return e;
}

function handleRadius() {
  // Keep handles roughly the same on-screen size at any zoom level. SVG
  // coords are canvas pixels; CSS scale = zoom; so divide by zoom to
  // stay near 6 CSS px.
  return Math.max(4, 6 / zoom);
}

function syncShapeOverlay() {
  if (!originalData) return;
  els.shapeOverlay.setAttribute("viewBox", "0 0 " + els.canvas.width + " " + els.canvas.height);
}

function renderShapeOverlay() {
  const svg = els.shapeOverlay;
  while (svg.firstChild) svg.removeChild(svg.firstChild);
  if (!editingShape) {
    svg.classList.remove("active");
    return;
  }
  svg.classList.add("active");

  if (editingShape.kind === "polygon") {
    const pts = editingShape.points;
    if (pts.length >= 3) {
      svg.appendChild(svgEl("polygon", {
        points: pts.map((p) => p.x + "," + p.y).join(" "),
        class: "shape-fill",
      }));
    } else if (pts.length === 2) {
      svg.appendChild(svgEl("line", {
        x1: pts[0].x, y1: pts[0].y,
        x2: pts[1].x, y2: pts[1].y,
        class: "shape-fill",
      }));
    }
    pts.forEach((p, idx) => {
      svg.appendChild(svgEl("circle", {
        cx: p.x, cy: p.y, r: handleRadius(),
        class: "handle", "data-idx": String(idx),
      }));
    });
  } else if (editingShape.kind === "ellipse") {
    const s = editingShape;
    if (s.rx > 0 && s.ry > 0) {
      svg.appendChild(svgEl("ellipse", {
        cx: s.cx, cy: s.cy, rx: s.rx, ry: s.ry,
        class: "shape-fill",
      }));
      const handles = [
        { pos: "n", x: s.cx, y: s.cy - s.ry },
        { pos: "e", x: s.cx + s.rx, y: s.cy },
        { pos: "s", x: s.cx, y: s.cy + s.ry },
        { pos: "w", x: s.cx - s.rx, y: s.cy },
      ];
      handles.forEach((h) => {
        svg.appendChild(svgEl("circle", {
          cx: h.x, cy: h.y, r: handleRadius(),
          class: "handle", "data-pos": h.pos,
        }));
      });
    }
  }
}

els.shapeOverlay.addEventListener("mousedown", (e) => {
  if (!editingShape) return;
  const t = e.target;
  if (!t.classList) return;

  // Handle drag (corner of polygon, midpoint of ellipse bbox)
  if (t.classList.contains("handle")) {
    if (editingShape.kind === "polygon") {
      const idx = parseInt(t.dataset.idx, 10);
      if (!isFinite(idx)) return;
      shapeDrag = { type: "corner", idx };
    } else if (editingShape.kind === "ellipse") {
      const pos = t.dataset.pos;
      if (!pos) return;
      shapeDrag = { type: "ellipse-handle", pos };
    } else {
      return;
    }
    t.classList.add("dragging");
    e.preventDefault();
    e.stopPropagation();
    return;
  }

  // Body drag — translate the whole shape. The shape-fill element catches
  // events because it has pointer-events:auto in CSS; clicks on empty SVG
  // areas pass through to the canvas (which then handles polygon "add
  // corner" / ellipse "start new" depending on tool).
  if (t.classList.contains("shape-fill")) {
    const { x, y } = canvasPx(e);
    if (editingShape.kind === "polygon" && editingShape.points.length >= 3) {
      shapeDrag = {
        type: "move",
        initialMouse: { x, y },
        initialPoints: editingShape.points.map((p) => ({ x: p.x, y: p.y })),
      };
    } else if (editingShape.kind === "ellipse" && editingShape.rx > 0 && editingShape.ry > 0) {
      shapeDrag = {
        type: "move",
        initialMouse: { x, y },
        initialCenter: { cx: editingShape.cx, cy: editingShape.cy },
      };
    } else {
      return;
    }
    t.classList.add("moving");
    e.preventDefault();
    e.stopPropagation();
  }
});

// Right-click on a polygon handle deletes the corner (if 3+ remain).
els.shapeOverlay.addEventListener("contextmenu", (e) => {
  const t = e.target;
  if (!t.classList || !t.classList.contains("handle")) return;
  if (!editingShape || editingShape.kind !== "polygon") return;
  const idx = parseInt(t.dataset.idx, 10);
  if (!isFinite(idx)) return;
  if (editingShape.points.length <= 3) {
    toast(t("toast.polygon_3_corners_cancel"), "bad");
    e.preventDefault();
    return;
  }
  editingShape.points.splice(idx, 1);
  renderShapeOverlay();
  updateShapeToolbarLabel();
  e.preventDefault();
});

// ─────────────────────────────────────────────────────────────────────────────
// Shape toolbar (Confirm / Cancel)
// ─────────────────────────────────────────────────────────────────────────────

function showShapeToolbar() {
  els.shapeToolbar.classList.add("on");
  updateShapeToolbarLabel();
}
function hideShapeToolbar() {
  els.shapeToolbar.classList.remove("on");
}
function updateShapeToolbarLabel() {
  if (!editingShape) return;
  if (editingShape.kind === "polygon") {
    const n = editingShape.points.length;
    const moveHint = n >= 3 ? "drag the body to move, " : "";
    els.shapeLabel.innerHTML = "Polygon — <strong>" + n + " corner" + (n === 1 ? "" : "s") +
      "</strong>. Click empty canvas to add corners, drag handles to reshape, " +
      moveHint + "right-click handle to delete.";
  } else if (editingShape.kind === "ellipse") {
    const s = editingShape;
    els.shapeLabel.innerHTML = "Ellipse — <strong>" +
      Math.round(2 * s.rx) + "×" + Math.round(2 * s.ry) +
      " px</strong>. Drag handles to resize, drag the body to move.";
  }
}

function cancelShapeEdit() {
  editingShape = null;
  shapeDrag = null;
  hideShapeToolbar();
  renderShapeOverlay();
}

els.shapeConfirm.addEventListener("click", () => {
  if (!editingShape) return;
  if (editingShape.kind === "polygon" && editingShape.points.length < 3) {
    toast(t("toast.polygon_3_corners"), "bad");
    return;
  }
  if (editingShape.kind === "ellipse" && (editingShape.rx < 1 || editingShape.ry < 1)) {
    toast(t("toast.ellipse_too_small"), "bad");
    return;
  }
  pushClick(editingShape);
  cancelShapeEdit();
  updateHistory();
  applyMask();
});

els.shapeCancel.addEventListener("click", () => {
  cancelShapeEdit();
});

// Esc cancels in-progress shape; Enter confirms it.
window.addEventListener("keydown", (e) => {
  if (!editingShape) return;
  if (e.key === "Escape") { cancelShapeEdit(); e.preventDefault(); }
  else if (e.key === "Enter") { els.shapeConfirm.click(); e.preventDefault(); }
});

function updateSelectionOverlay() {
  if (!dragStart || !dragCurrent) {
    els.selectionRect.style.display = "none";
    return;
  }
  // Convert canvas-px back to CSS px relative to the canvas-host.
  const rect = els.canvas.getBoundingClientRect();
  const hostRect = els.canvasHost.getBoundingClientRect();
  const sx = rect.width  / els.canvas.width;
  const sy = rect.height / els.canvas.height;
  const x0 = Math.min(dragStart.x, dragCurrent.x) * sx + (rect.left - hostRect.left);
  const y0 = Math.min(dragStart.y, dragCurrent.y) * sy + (rect.top  - hostRect.top);
  const w  = Math.abs(dragCurrent.x - dragStart.x) * sx;
  const h  = Math.abs(dragCurrent.y - dragStart.y) * sy;
  els.selectionRect.style.left   = x0 + "px";
  els.selectionRect.style.top    = y0 + "px";
  els.selectionRect.style.width  = w  + "px";
  els.selectionRect.style.height = h  + "px";
  els.selectionRect.style.display = "block";
}

// Persistent yellow region overlay for the "Click in region" tool.
// Re-runs whenever the region changes OR the canvas re-scales (zoom).
function updateActiveRegionOverlay() {
  if (!boundedRegion || !originalData) {
    els.activeRegion.classList.remove("on");
    return;
  }
  const rect = els.canvas.getBoundingClientRect();
  const hostRect = els.canvasHost.getBoundingClientRect();
  const sx = rect.width  / els.canvas.width;
  const sy = rect.height / els.canvas.height;
  els.activeRegion.style.left   = (boundedRegion.x0 * sx + (rect.left - hostRect.left)) + "px";
  els.activeRegion.style.top    = (boundedRegion.y0 * sy + (rect.top  - hostRect.top))  + "px";
  els.activeRegion.style.width  = ((boundedRegion.x1 - boundedRegion.x0) * sx) + "px";
  els.activeRegion.style.height = ((boundedRegion.y1 - boundedRegion.y0) * sy) + "px";
  els.activeRegion.classList.add("on");
}
