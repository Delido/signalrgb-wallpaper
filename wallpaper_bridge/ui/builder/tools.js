// Tools, brush cursor, history.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Tool switching
// ─────────────────────────────────────────────────────────────────────────────

els.toolBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    selectTool(btn.dataset.tool);
  });
});

function selectTool(tool) {
  if (!TOOL_KEYS[tool]) return;
  currentTool = tool;
  els.toolBtns.forEach((b) => b.classList.toggle("active", b.dataset.tool === tool));
  els.activeToolLabel.textContent = t(TOOL_KEYS[tool]);
  // Keep the data-i18n attr in sync so applyI18n() after a language
  // switch re-renders the label without needing to call selectTool again.
  els.activeToolLabel.dataset.i18n = TOOL_KEYS[tool];
  els.toolOptionGroups.forEach((g) => {
    const tools = (g.dataset.tools || "").split(/\s+/);
    g.classList.toggle("hidden", !tools.includes(tool));
  });
  els.canvas.classList.toggle("tool-region", tool === "region" || tool === "crop");
  // Switching away from the crop tool while a crop rect is pending
  // would leave the selection-rect overlay stuck on screen — drop it.
  if (tool !== "crop" && pendingCrop) cancelCrop();
  // Switching tools mid-edit discards the in-progress shape so the user
  // doesn't have to manually Cancel before drawing differently.
  if (editingShape) cancelShapeEdit();
  // The yellow region overlay is the "Click in region" tool's state.
  // It would be confusing for it to linger after switching to e.g.
  // polygon — clear it out.
  if (tool !== "bounded") {
    boundedRegion = null;
    updateActiveRegionOverlay();
  }
  // Abandon any half-drawn brush stroke; hide the live brush cursor
  // unless we're back on the restore tool with the mouse over canvas.
  brushStroke = null;
  const isBrush = (tool === "restore" || tool === "erase" || tool === "pattern");
  if (!isBrush) els.brushCursor.classList.remove("on");
}

// ─────────────────────────────────────────────────────────────────────────────
// Live brush cursor — circle/square outline that follows the mouse over
// the canvas while the restore-brush tool is active. Sized in CSS pixels
// = 2 * brushSize * zoom, so it always matches the area a click would
// actually affect. An inner dashed ring shows the hard-core radius at
// the current Hardness slider value.
// ─────────────────────────────────────────────────────────────────────────────

function syncBrushCursorSize() {
  if (!els.brushCursor) return;
  const r = clampInt(parseInt(els.brushSize.value, 10), 1, 200);
  const hardness = clampInt(parseInt(els.brushHardness.value, 10), 0, 100);
  const diameter = 2 * r * zoom;
  els.brushCursor.style.width  = diameter + "px";
  els.brushCursor.style.height = diameter + "px";
  els.brushCursor.style.setProperty("--hard-ratio", (hardness / 100).toString());
}

function showBrushCursorAt(clientX, clientY) {
  if (!originalData) return;
  if (currentTool !== "restore" && currentTool !== "erase") return;
  const rect = els.canvasHost.getBoundingClientRect();
  els.brushCursor.style.left = (clientX - rect.left) + "px";
  els.brushCursor.style.top  = (clientY - rect.top)  + "px";
  els.brushCursor.classList.add("on");
}

function hideBrushCursor() {
  els.brushCursor.classList.remove("on");
}

els.canvas.addEventListener("mouseenter", (e) => showBrushCursorAt(e.clientX, e.clientY));
els.canvas.addEventListener("mousemove",  (e) => showBrushCursorAt(e.clientX, e.clientY));
els.canvas.addEventListener("mouseleave", () => hideBrushCursor());

// Brush-shape segmented buttons (Round / Square)
els.brushShapeRow.querySelectorAll(".seg").forEach((btn) => {
  btn.addEventListener("click", () => {
    brushShape = btn.dataset.shape;
    els.brushShapeRow.querySelectorAll(".seg").forEach(
      (b) => b.classList.toggle("active", b === btn));
    els.brushCursor.classList.toggle("shape-square", brushShape === "square");
    els.brushCursor.classList.toggle("shape-round",  brushShape === "round");
  });
});

// ─────────────────────────────────────────────────────────────────────────────
// Threshold + feather + history controls
// ─────────────────────────────────────────────────────────────────────────────

els.threshold.addEventListener("input", () => {
  els.thresholdVal.textContent = els.threshold.value;
});
els.brushSize.addEventListener("input", () => {
  els.brushSizeVal.textContent = els.brushSize.value;
  syncBrushCursorSize();
});
els.brushHardness.addEventListener("input", () => {
  els.brushHardnessVal.textContent = els.brushHardness.value;
  syncBrushCursorSize();
});
els.patternScale.addEventListener("input", () => {
  els.patternScaleVal.textContent = els.patternScale.value + " px";
});
els.patternDensity.addEventListener("input", () => {
  els.patternDensityVal.textContent = els.patternDensity.value + " %";
});
els.patternAngle.addEventListener("input", () => {
  els.patternAngleVal.textContent = els.patternAngle.value + "°";
});
els.threshold.addEventListener("change", () => {
  // Live-update the most-recent colour click (with or without region)
  // so the user can dial it in.
  for (let i = clicks.length - 1; i >= 0; i--) {
    if (clicks[i].kind === "color") {
      clicks[i].threshold = parseInt(els.threshold.value, 10);
      applyMask();
      return;
    }
  }
});
els.feather.addEventListener("change", () => { if (originalData) applyMask(); });

// ── AI / Auto cut ────────────────────────────────────────────────────────────
// Two modes share the same operation kind ("aimask") + replay path so undo /
// redo / pattern-mixing all work like any other click.
//
//   Otsu  — instant brightness-histogram threshold. No internet, no model.
//   Model — onnxruntime-web + U²-Netp saliency net, lazy-loaded from a CDN
//           on first use. ~7 MB initial download, browser-cached after.
//
// Both produce a Uint8Array mask at a reference resolution (canvas-W × H or
// 320×320), stored inline on the operation entry. applyMask() bilinearly
// samples the mask per canvas pixel.

els.aiThreshold.addEventListener("input", () => {
  els.aiThresholdVal.textContent = els.aiThreshold.value;
});

// Power-user opt-in: the "Custom ONNX model" mode is only injected
// into the dropdown if either flag is explicitly set. Default users
// see just the two offline modes (Saliency / Otsu) and never get
// steered into a model download or a licence acceptance.
//   localStorage["builder.aiEnabled"]  = "1"   (any URL via the
//     second key OR the rembg default kicks in)
//   localStorage["builder.aiModelUrl"] = "https://…/model.onnx"
//     (also enables the option implicitly)
(function maybeShowOnnxOption() {
  if (!els.aiMode) return;
  const enabled = localStorage.getItem("builder.aiEnabled") === "1"
               || !!localStorage.getItem("builder.aiModelUrl");
  if (!enabled) return;
  const opt = document.createElement("option");
  opt.value = "model";
  opt.textContent = t("ai.mode.model");
  opt.setAttribute("data-i18n", "ai.mode.model");
  els.aiMode.appendChild(opt);
})();

let _ortLoading = null;
async function ensureOnnxRuntime() {
  if (window.ort) return window.ort;
  if (!_ortLoading) {
    _ortLoading = new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.17.1/dist/ort.min.js";
      s.onload = () => {
        if (window.ort) {
          window.ort.env.wasm.wasmPaths =
            "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.17.1/dist/";
          resolve(window.ort);
        } else {
          reject(new Error("ort global missing after load"));
        }
      };
      s.onerror = () => reject(new Error("ort script load failed"));
      document.head.appendChild(s);
    });
  }
  return _ortLoading;
}

// Default model: U²-Netp (Apache 2.0) — permissive licence, free
// for personal AND commercial use. Picked over the earlier RMBG-1.4
// default (BRIA non-commercial licence) so commercial users aren't
// silently steered into a paid-licence requirement.
//
// URL is the long-standing rembg release asset; it's a single-file
// .onnx (no external-data references), which onnxruntime-web can
// load with one fetch. The earlier huggingface.co/Xenova/u2netp
// host split the weights into a separate file ORT couldn't
// auto-resolve, hence the "failed to load external data file" error
// in v0.9.18.
//
// Users can override both URL and input size via localStorage:
//   localStorage["builder.aiModelUrl"]   — model URL
//   localStorage["builder.aiInputSize"]  — input H = W (default 320)
const DEFAULT_AI_MODEL_URL =
  "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx";
const DEFAULT_AI_INPUT_SIZE = 320;

function getAiModelConfig() {
  const url = localStorage.getItem("builder.aiModelUrl") || DEFAULT_AI_MODEL_URL;
  const sz  = parseInt(localStorage.getItem("builder.aiInputSize"), 10);
  return { url, size: (sz > 0 && sz <= 2048) ? sz : DEFAULT_AI_INPUT_SIZE };
}

let _aiSession = null;
async function ensureAiSession() {
  if (_aiSession) return _aiSession;
  const ort = await ensureOnnxRuntime();
  const { url } = getAiModelConfig();
  _aiSession = await ort.InferenceSession.create(url, {
    executionProviders: ["wasm"],
  });
  return _aiSession;
}

// Build a [1,3,SIDE,SIDE] Float32 tensor from the current canvas. SIDE
// comes from the configured model (1024 for RMBG-1.4). Normalisation is
// plain /255 — RMBG-1.4 and the usual U²-Net exports both accept raw
// [0,1] floats; the threshold slider absorbs any small per-channel
// offset the model wants.
async function canvasToModelInput(canvas, SIDE) {
  const ort = window.ort;
  const scratch = document.createElement("canvas");
  scratch.width = SIDE; scratch.height = SIDE;
  scratch.getContext("2d").drawImage(canvas, 0, 0, SIDE, SIDE);
  const px = scratch.getContext("2d").getImageData(0, 0, SIDE, SIDE).data;
  const data = new Float32Array(1 * 3 * SIDE * SIDE);
  const plane = SIDE * SIDE;
  for (let y = 0; y < SIDE; y++) {
    for (let x = 0; x < SIDE; x++) {
      const sp = (y * SIDE + x) * 4;
      const dp = y * SIDE + x;
      data[0 * plane + dp] = px[sp]     / 255;
      data[1 * plane + dp] = px[sp + 1] / 255;
      data[2 * plane + dp] = px[sp + 2] / 255;
    }
  }
  return new ort.Tensor("float32", data, [1, 3, SIDE, SIDE]);
}

// Frequency-tuned saliency (Achanta et al. 2009, public-domain
// algorithm). For each pixel, compute its Euclidean colour distance
// from the image's mean RGB plus a brightness premium; threshold
// adaptively. Strong on the "neon panels / UI overlays / glowing
// edges" wallpaper case because those regions are precisely where
// the colour deviates most from the image's overall palette.
//
// Why this instead of an ONNX model:
//   • No network — works offline.
//   • No licence — public-domain mathematics.
//   • No model file — zero install / download size.
//   • Fast — one O(N) histogram pass + one O(N) mask pass.
// v2.2.0-beta: luminance-alpha auto-cut. Continuous mapping from
// BT.601 luminance to "cut-me" intensity — every pixel gets some
// transparency, scaled by its brightness. Pure black stays fully
// opaque, pure white becomes fully transparent, anything in between
// gets a linearly proportional alpha cut. That matches the ComfyUI
// default luminance → alpha node: the whole image fades through
// instead of a hard threshold around a midpoint.
//
// Threshold slider becomes a gamma-style strength curve:
//   slider 50  → linear (alpha cut = lum)            — default
//   slider <50 → softer (alpha cut = lum^gamma>1)    — only the
//                very brightest pixels show transparency
//   slider >50 → stronger (alpha cut = lum^gamma<1)  — even mid-
//                grey gets visibly transparent
//
// Synchronous, no model, no network.
function computeLuminanceAlpha(canvas) {
  const w = canvas.width, h = canvas.height;
  const px = canvas.getContext("2d").getImageData(0, 0, w, h).data;
  const N = px.length >> 2;
  const slider = parseInt(els.aiThreshold.value, 10);
  // Map slider 0..100 to gamma 2.2..0.45 with 50 → 1.0 (linear).
  // Higher slider value = lower gamma = brighter alpha curve.
  const gamma = slider <= 50
    ? 1 + (50 - slider) / 50 * 1.2     // 1..2.2
    : 1 - (slider - 50) / 50 * 0.55;   // 1..0.45
  const mask = new Uint8Array(N);
  for (let i = 0, m = 0; i < px.length; i += 4, m++) {
    const lum = px[i] * 0.299 + px[i + 1] * 0.587 + px[i + 2] * 0.114;
    const t = Math.pow(lum / 255, gamma);
    mask[m] = (t * 255) | 0;
  }
  return { mask, w, h };
}

function computeAutoSaliency(canvas) {
  const w = canvas.width, h = canvas.height;
  const px = canvas.getContext("2d").getImageData(0, 0, w, h).data;
  const N = px.length >> 2;
  // Pass 1: mean R/G/B + mean luminance.
  let sumR = 0, sumG = 0, sumB = 0, sumLum = 0;
  for (let i = 0; i < px.length; i += 4) {
    sumR += px[i]; sumG += px[i + 1]; sumB += px[i + 2];
    sumLum += px[i] * 0.299 + px[i + 1] * 0.587 + px[i + 2] * 0.114;
  }
  const meanR = sumR / N, meanG = sumG / N, meanB = sumB / N;
  const meanLum = sumLum / N;
  // Pass 2: per-pixel saliency score = colour-distance-from-mean
  // + brightness-above-mean premium. Then sweep to find the max
  // so we can normalise to [0,1] before thresholding.
  const score = new Float32Array(N);
  let smax = 0;
  for (let i = 0, m = 0; i < px.length; i += 4, m++) {
    const dr = px[i]     - meanR;
    const dg = px[i + 1] - meanG;
    const db = px[i + 2] - meanB;
    const colorDist = Math.sqrt(dr * dr + dg * dg + db * db);
    const lum = px[i] * 0.299 + px[i + 1] * 0.587 + px[i + 2] * 0.114;
    const lumBoost = Math.max(0, lum - meanLum) * 0.6;
    const s = colorDist + lumBoost;
    score[m] = s;
    if (s > smax) smax = s;
  }
  // Slider biases the cutoff: 50 → keep top ~50% of salient mass,
  // 0 → cut almost everything, 100 → cut almost nothing.
  // The default 0.45·smax catches neon / outline pixels on most
  // wallpapers while leaving the dark backdrop intact.
  const slider = parseInt(els.aiThreshold.value, 10);
  const cutoff = smax * (0.85 - slider / 100 * 0.7);
  const mask = new Uint8Array(N);
  for (let m = 0; m < N; m++) {
    mask[m] = score[m] >= cutoff ? 255 : 0;
  }
  return { mask, w, h };
}

// Compute Otsu's optimal brightness threshold on a luma histogram of the
// canvas. Returns a Uint8Array mask sized to canvas (1 = above-threshold,
// 0 = below). Synchronous, no network, no WASM.
function computeOtsuMask(canvas) {
  const w = canvas.width, h = canvas.height;
  const px = canvas.getContext("2d").getImageData(0, 0, w, h).data;
  const hist = new Uint32Array(256);
  for (let i = 0; i < px.length; i += 4) {
    const lum = (px[i] * 0.299 + px[i + 1] * 0.587 + px[i + 2] * 0.114) | 0;
    hist[lum]++;
  }
  const total = (px.length / 4);
  let sum = 0;
  for (let i = 0; i < 256; i++) sum += i * hist[i];
  let sumB = 0, wB = 0, varMax = 0, best = 127;
  for (let t = 0; t < 256; t++) {
    wB += hist[t];
    if (wB === 0) continue;
    const wF = total - wB;
    if (wF === 0) break;
    sumB += t * hist[t];
    const mB = sumB / wB;
    const mF = (sum - sumB) / wF;
    const v = wB * wF * (mB - mF) * (mB - mF);
    if (v > varMax) { varMax = v; best = t; }
  }
  // Build mask at canvas resolution. Bright pixels (above Otsu's
  // threshold) get 255 — the "cut me" signal. Threshold slider biases
  // up/down ±64 levels so the user can soften / aggress the cut.
  const bias = (parseInt(els.aiThreshold.value, 10) - 50) * 1.28;  // -64..+64
  const cutoff = Math.max(0, Math.min(255, best + bias));
  const mask = new Uint8Array(w * h);
  for (let i = 0, m = 0; i < px.length; i += 4, m++) {
    const lum = px[i] * 0.299 + px[i + 1] * 0.587 + px[i + 2] * 0.114;
    mask[m] = lum >= cutoff ? 255 : 0;
  }
  return { mask, w, h };
}

async function runAiCutout() {
  if (!originalData) {
    toast(t("ai.no_canvas"), "bad");
    return;
  }
  els.aiRunBtn.disabled = true;
  const mode = els.aiMode.value;
  const invert = !!els.aiInvert.checked;
  els.aiStat.textContent = t("ai.running." + mode);
  try {
    let payload;
    if (mode === "luminance") {
      payload = computeLuminanceAlpha(els.canvas);
    } else if (mode === "saliency") {
      payload = computeAutoSaliency(els.canvas);
    } else if (mode === "otsu") {
      payload = computeOtsuMask(els.canvas);
    } else {
      const session = await ensureAiSession();
      const { size: SIDE } = getAiModelConfig();
      const tensor = await canvasToModelInput(els.canvas, SIDE);
      // U²-Net family models use 'input.1' as the input name in most
      // exports; we fall through to the session's first input as a
      // safety net for re-exports that renamed it.
      const inputName = session.inputNames[0] || "input.1";
      const feeds = {}; feeds[inputName] = tensor;
      const out = await session.run(feeds);
      // First output is the fused saliency map ([1,1,SIDE,SIDE] float32).
      const outName = session.outputNames[0];
      const raw = out[outName].data;          // Float32Array(SIDE*SIDE)
      const mask = new Uint8Array(raw.length);
      // Normalise to 0-255 (the network outputs sigmoid-like values
      // already in [0,1] for the fused output).
      let lo = Infinity, hi = -Infinity;
      for (let i = 0; i < raw.length; i++) {
        if (raw[i] < lo) lo = raw[i];
        if (raw[i] > hi) hi = raw[i];
      }
      const range = hi - lo || 1;
      const bias = (parseInt(els.aiThreshold.value, 10) - 50) / 100;  // -0.5..+0.5
      for (let i = 0; i < raw.length; i++) {
        let v = (raw[i] - lo) / range;       // 0..1
        v = Math.max(0, Math.min(1, v + bias));
        mask[i] = Math.round(v * 255);
      }
      payload = { mask, w: SIDE, h: SIDE };
    }
    pushClick({ kind: "aimask", mask: payload.mask,
                maskW: payload.w, maskH: payload.h, invert });
    applyMask();
    updateHistory();
    els.aiStat.textContent = t("ai.done");
    toast(t("ai.done"), "good");
  } catch (e) {
    console.error("[ai] cut-out failed:", e);
    const msg = (e && e.message) || String(e);
    els.aiStat.textContent = t("ai.model_failed", { msg });
    toast(t("ai.model_failed", { msg }), "bad");
  } finally {
    els.aiRunBtn.disabled = !originalData;
  }
}

els.aiRunBtn.addEventListener("click", runAiCutout);

// Every new edit goes through this helper so the redo stack stays
// coherent — once the user makes a fresh edit, the previous redo branch
// is no longer reachable and would resurrect stale operations.
function pushClick(c) {
  clicks.push(c);
  redoStack = [];
}

els.undoBtn.addEventListener("click", () => {
  if (clicks.length === 0) return;
  redoStack.push(clicks.pop());
  updateHistory();
  applyMask();
});
els.redoBtn.addEventListener("click", () => {
  if (redoStack.length === 0) return;
  // Direct push — going through pushClick would wipe the redo stack
  // and break the user's ability to redo multiple steps.
  clicks.push(redoStack.pop());
  updateHistory();
  applyMask();
});
els.resetEdits.addEventListener("click", () => {
  if (clicks.length === 0) return;
  if (!confirm("Discard all edits and start from the loaded image?")) return;
  // Pushing everything to redoStack reversed so a single Redo brings back
  // the most recent edit; full reverting is one click per entry.
  while (clicks.length) redoStack.push(clicks.pop());
  updateHistory();
  applyMask();
});

// Keyboard shortcuts: Ctrl+Z = undo, Ctrl+Y / Ctrl+Shift+Z = redo. Ignored
// while focus is on a text input so users can still type into hypothetical
// future text fields.
document.addEventListener("keydown", (e) => {
  if (!originalData) return;
  const tag = (e.target && e.target.tagName) || "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  const ctrl = e.ctrlKey || e.metaKey;
  if (!ctrl) return;
  const k = e.key.toLowerCase();
  if (k === "z" && !e.shiftKey) {
    e.preventDefault();
    els.undoBtn.click();
  } else if ((k === "z" && e.shiftKey) || k === "y") {
    e.preventDefault();
    els.redoBtn.click();
  } else if (k === "a" && e.shiftKey) {
    // v1.2.14: Ctrl+Shift+A = run Auto-Cut on the current canvas
    // with the AI panel's currently-selected mode + threshold. The
    // pre-v1.2.14 path required selecting the AI tool from the
    // toolbox + clicking "Run auto cut" — three actions for what's
    // the single most useful Builder operation.
    e.preventDefault();
    if (els.aiRunBtn && !els.aiRunBtn.disabled) els.aiRunBtn.click();
  }
});
