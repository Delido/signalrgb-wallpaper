// Save and apply, zoom, sidebar.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Save / Apply actions
// ─────────────────────────────────────────────────────────────────────────────

// v2.2.0-beta wave 3: in-editor "Apply ▾" button. Opens a modal that
// lists each bridge screen (with its actual resolution + span info)
// and uploads the current canvas to the chosen one. For span screens
// the canvas is uploaded as-is — the wallpaper handles the per-monitor
// crop at render time, so the user just needs the source aspect to
// match the span dimensions.
function _showCanvasApplyDialog() {
  if (!bridgeScreens || bridgeScreens.length === 0) {
    toast(t("canvas.apply.no_screens"), "bad");
    return;
  }
  const overlay = document.createElement("div");
  overlay.className = "modal-backdrop on";
  overlay.style.zIndex = "200";
  let buttonsHtml = "";
  for (let i = 0; i < bridgeScreens.length; i++) {
    const bs = bridgeScreens[i];
    const setup = (typeof monitorSetup === "object" && monitorSetup)
      ? monitorSetup[i] : null;
    const mode = (setup && setup.mode) || "single";
    const isSpan = (mode === "span-h" || mode === "span-v");
    const w = bs.reportedW || 1920, h = bs.reportedH || 1080;
    if (isSpan) {
      buttonsHtml +=
        '<button class="btn btn-primary" data-idx="' + i + '" ' +
        'style="text-align:left; margin: 4px 0; width: 100%;">' +
        escapeHtml(t("canvas.apply.span", { n: 2, b: (i + 1) })) +
        ' &nbsp;<small style="opacity:0.7;">(' + w + '×' + h + ')</small></button>';
    } else {
      buttonsHtml +=
        '<button class="btn" data-idx="' + i + '" ' +
        'style="text-align:left; margin: 4px 0; width: 100%;">' +
        escapeHtml(t("canvas.apply.single", { b: (i + 1), w, h })) +
        '</button>';
    }
  }
  overlay.innerHTML =
    '<div class="modal" style="max-width: 480px;">' +
      '<header><h2>' + t("canvas.apply.title") + '</h2></header>' +
      '<div class="body" style="font-size: var(--fs-md); line-height:1.5;">' +
        '<p style="margin: 0 0 12px 0;">' + t("canvas.apply.body") + '</p>' +
        buttonsHtml +
      '</div>' +
      '<div class="actions">' +
        '<button class="btn" data-choice="cancel">' +
          t("canvas.apply.cancel") + '</button>' +
      '</div>' +
    '</div>';
  function close() { overlay.remove(); }
  overlay.addEventListener("click", (ev) => {
    if (ev.target === overlay) close();
  });
  overlay.querySelector('[data-choice="cancel"]').addEventListener("click", close);
  overlay.querySelectorAll("button[data-idx]").forEach((b) => {
    b.addEventListener("click", async () => {
      const idx = parseInt(b.dataset.idx, 10);
      close();
      try {
        const blob = await canvasToBlob();
        await uploadToScreen(idx, blob);
        toast(t("toast.applied", { n: idx + 1, size: formatBytes(blob.size) }), "good");
      } catch (e) {
        toast(t("toast.apply_failed", { n: idx + 1, msg: e.message }), "bad");
      }
    });
  });
  document.body.appendChild(overlay);
}

if (els.canvasApplyBtn) {
  els.canvasApplyBtn.addEventListener("click", _showCanvasApplyDialog);
}

els.saveBtn.addEventListener("click", async () => {
  try {
    const blob = await canvasToBlob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = sourceName + "-glow.png";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast(t("toast.saved", { name: a.download, size: formatBytes(blob.size) }), "good");
  } catch (e) {
    toast(t("toast.save_failed", { msg: e.message }), "bad");
  }
});

els.applyBtns.forEach((btn) => {
  btn.addEventListener("click", async () => {
    const screen = parseInt(btn.dataset.screen, 10);
    btn.disabled = true;
    try {
      const blob = await canvasToBlob();
      await uploadToScreen(screen, blob);
      toast(t("toast.applied", { n: screen + 1, size: formatBytes(blob.size) }), "good");
    } catch (e) {
      toast(t("toast.apply_failed", { n: screen + 1, msg: e.message }), "bad");
    } finally {
      btn.disabled = false;
    }
  });
});

els.splitBtns.forEach((btn) => {
  btn.addEventListener("click", async () => {
    const leftScreen  = parseInt(btn.dataset.left,  10);
    const rightScreen = parseInt(btn.dataset.right, 10);
    btn.disabled = true;
    try {
      const w = els.canvas.width, h = els.canvas.height;
      const halfW = Math.floor(w / 2);
      const leftBlob  = await canvasToBlob({ sx: 0,      sy: 0, sw: halfW,         sh: h });
      const rightBlob = await canvasToBlob({ sx: halfW,  sy: 0, sw: w - halfW,     sh: h });
      await uploadToScreen(leftScreen,  leftBlob);
      await uploadToScreen(rightScreen, rightBlob);
      toast(t("toast.split_applied", { l: leftScreen + 1, r: rightScreen + 1 }), "good");
    } catch (e) {
      toast(t("toast.split_failed", { msg: e.message }), "bad");
    } finally {
      btn.disabled = false;
    }
  });
});

async function uploadToScreen(screen, blob) {
  const resp = await fetch(`/screen/${screen}/background`, {
    method: "POST",
    headers: { "Content-Type": "image/png" },
    body: blob,
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const json = await resp.json();
  if (!json.ok) throw new Error("bridge reported failure");
  // v2.2.0-beta: after a successful Apply, also drop the edited
  // PNG into the user's library so they can re-apply it later
  // without having to re-edit. Label = source stem + " (edited)"
  // when known, otherwise a date stamp. Best-effort — if the
  // library save fails we still consider the apply successful.
  try {
    let label = "";
    try {
      const src = (typeof currentSourceLabel === "string"
                    && currentSourceLabel) ? currentSourceLabel : "";
      label = src ? (src + " (edited)") : "";
    } catch (_) {}
    if (!label) {
      const d = new Date();
      const pad = (n) => String(n).padStart(2, "0");
      label = "Builder " + d.getFullYear() + "-" + pad(d.getMonth() + 1)
            + "-" + pad(d.getDate()) + " "
            + pad(d.getHours()) + pad(d.getMinutes());
    }
    const libUrl = "/library/upload?name=" + encodeURIComponent(label)
                 + "&category=background";
    await fetch(libUrl, {
      method: "POST",
      headers: { "Content-Type": "image/png" },
      body: blob,
    });
  } catch (e) {
    console.warn("[builder] library save failed:", e);
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Zoom
// ─────────────────────────────────────────────────────────────────────────────

function setZoom(z) {
  zoom = Math.max(0.05, Math.min(8, z));
  els.canvas.style.width  = (els.canvas.width  * zoom) + "px";
  els.canvas.style.height = (els.canvas.height * zoom) + "px";
  els.zoomDisplay.textContent = Math.round(zoom * 100) + "%";
  positionSplitLine();
  // Re-render so handle radii stay near constant on-screen size.
  if (editingShape) renderShapeOverlay();
  updateActiveRegionOverlay();
  syncBrushCursorSize();
}

function fitZoom() {
  const areaRect = els.canvasArea.getBoundingClientRect();
  const padding = 48; // canvasArea has 24px padding on each side
  const fitW = (areaRect.width  - padding) / els.canvas.width;
  const fitH = (areaRect.height - padding) / els.canvas.height;
  setZoom(Math.min(fitW, fitH, 1));
}

els.zoomIn.addEventListener("click",  () => setZoom(zoom * 1.25));
els.zoomOut.addEventListener("click", () => setZoom(zoom / 1.25));
els.zoom100.addEventListener("click", () => setZoom(1));
els.zoomFit.addEventListener("click", () => fitZoom());

// Ctrl+wheel = zoom in/out
els.canvasArea.addEventListener("wheel", (e) => {
  if (!e.ctrlKey || !originalData) return;
  e.preventDefault();
  setZoom(zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1));
}, { passive: false });

// ─────────────────────────────────────────────────────────────────────────────
// Split-line preview overlay
//
// Legacy: the Multi-monitor split section in the right panel used to
// drive this; v0.9.11-beta folded that workflow into the Monitor
// Wall's per-frame "Use canvas" action. The split-line DOM element
// + CSS are kept as a no-op so anyone holding a stale reference
// doesn't crash; `els.splitPreview` is null now, so the legacy
// listener wiring is gone.
// ─────────────────────────────────────────────────────────────────────────────

els.glowPreview.addEventListener("change", () => {
  els.canvasHost.classList.toggle("glow-preview", els.glowPreview.checked);
});

function positionSplitLine() { /* legacy no-op */ }

// ─────────────────────────────────────────────────────────────────────────────
// Sidebar helpers
// ─────────────────────────────────────────────────────────────────────────────

function updateHistory() {
  els.history.innerHTML = "";
  clicks.forEach((c, i) => {
    const row = document.createElement("div");
    row.className = "history-item";
    if (c.kind === "color") {
      const swatch = "rgb(" + c.r + "," + c.g + "," + c.b + ")";
      const bounded = c.region
        ? " · in " + (c.region.x1 - c.region.x0 + 1) + "×" + (c.region.y1 - c.region.y0 + 1) + " region"
        : "";
      row.innerHTML =
        '<span class="swatch" style="background:' + swatch + '"></span>' +
        '<span class="label">#' + (i + 1) + ' colour rgb(' + c.r + ',' + c.g + ',' + c.b + ') ±' + c.threshold + bounded + '</span>';
    } else if (c.kind === "region") {
      row.innerHTML =
        '<span class="swatch" style="background:#888"></span>' +
        '<span class="label">#' + (i + 1) + ' region ' + (c.x1 - c.x0 + 1) + '×' + (c.y1 - c.y0 + 1) + '</span>';
    } else if (c.kind === "polygon") {
      row.innerHTML =
        '<span class="swatch" style="background:#7ab"></span>' +
        '<span class="label">#' + (i + 1) + ' polygon · ' + c.points.length + ' corners</span>';
    } else if (c.kind === "ellipse") {
      row.innerHTML =
        '<span class="swatch" style="background:#9bf"></span>' +
        '<span class="label">#' + (i + 1) + ' ellipse · ' + Math.round(2 * c.rx) + '×' + Math.round(2 * c.ry) + '</span>';
    } else if (c.kind === "restore") {
      row.innerHTML =
        '<span class="swatch" style="background:#9d9"></span>' +
        '<span class="label">#' + (i + 1) + ' restore · ' + c.strokes.length + ' stamps</span>';
    } else if (c.kind === "erase") {
      row.innerHTML =
        '<span class="swatch" style="background:#c66"></span>' +
        '<span class="label">#' + (i + 1) + ' erase · ' + c.strokes.length + ' stamps</span>';
    } else if (c.kind === "pattern") {
      row.innerHTML =
        '<span class="swatch" style="background:#d8a"></span>' +
        '<span class="label">#' + (i + 1) + ' ' + (c.pattern || "halftone") + ' · ' + c.strokes.length + ' stamps</span>';
    } else if (c.kind === "aimask") {
      row.innerHTML =
        '<span class="swatch" style="background:#a8e"></span>' +
        '<span class="label">#' + (i + 1) + ' auto cut · ' + c.maskW + '×' + c.maskH +
        (c.invert ? ' (inverted)' : '') + '</span>';
    }
    els.history.appendChild(row);
  });
  const has = clicks.length > 0;
  els.undoBtn.disabled    = !has;
  els.redoBtn.disabled    = redoStack.length === 0;
  els.resetEdits.disabled = !has;
}

function updateCanvasStat() {
  if (!originalData) {
    els.canvasStat.textContent = "";
    return;
  }
  els.canvasStat.textContent = els.canvas.width + " × " + els.canvas.height + " px";
}

function formatBytes(n) {
  if (n < 1024) return n + " B";
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB";
  return (n / (1024 * 1024)).toFixed(2) + " MB";
}







// ─────────────────────────────────────────────────────────────────────────────
// Initial UI state — apply the default tool's option visibility, prime the
// brush cursor size, and render the (empty) merge slot placeholders so the
// drop-target hint shows from the start.
// ─────────────────────────────────────────────────────────────────────────────
selectTool(currentTool);
syncBrushCursorSize();
updateMergeUI();
