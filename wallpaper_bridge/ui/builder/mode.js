// Simple / Advanced mode.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// v1.2.3 — Simple / Advanced mode toggle.
// Simple is the default for first-time users. It hides the brush tools,
// merge workflow, and history panel, leaving a clean "Choose image →
// Auto-cut → Apply" path. State persists in localStorage so returning
// users land in whichever mode they last picked.
// ─────────────────────────────────────────────────────────────────────────────
const BUILDER_MODE_KEY = "signalrgb.builder.mode";

function applyBuilderMode(mode) {
  const safe = (mode === "advanced") ? "advanced" : "simple";
  document.body.classList.toggle("simple-mode", safe === "simple");
  document.getElementById("mode-simple")?.classList.toggle("active",   safe === "simple");
  document.getElementById("mode-advanced")?.classList.toggle("active", safe === "advanced");
  try { localStorage.setItem(BUILDER_MODE_KEY, safe); } catch (_) {}
  // If the user switched to Simple while a hidden tool was active,
  // fall back to the colour-pick tool (the simple-mode default).
  if (safe === "simple") {
    const HIDDEN_TOOLS = new Set([
      "bounded","region","polygon","ellipse","crop",
      "restore","erase","pattern",
    ]);
    if (HIDDEN_TOOLS.has(currentTool)) selectTool("color");
  }
}

(function initBuilderMode() {
  let saved = "simple";
  try { saved = localStorage.getItem(BUILDER_MODE_KEY) || "simple"; }
  catch (_) {}
  applyBuilderMode(saved);
  document.getElementById("mode-simple")?.addEventListener("click",   () => applyBuilderMode("simple"));
  document.getElementById("mode-advanced")?.addEventListener("click", () => applyBuilderMode("advanced"));
})();

// v1.2.3 — gentle "Try Auto-Cut" nudge after the first image load
// in Simple mode. We don't auto-run Otsu (it'd mangle non-glow source
// images) but the AI tool button gets a one-shot pulse to draw the
// user's eye there. Suppressed in Advanced mode + after the first
// successful auto-cut run.
const AUTOCUT_PULSE_KEY = "signalrgb.builder.autocut_pulse_shown";
let _autocutPulseFired = false;
function suggestAutoCutOnce() {
  if (_autocutPulseFired) return;
  if (!document.body.classList.contains("simple-mode")) return;
  try { if (localStorage.getItem(AUTOCUT_PULSE_KEY) === "1") { _autocutPulseFired = true; return; } }
  catch (_) {}
  const aiBtn = document.querySelector('.tool-btn[data-tool="ai"]');
  if (!aiBtn) return;
  _autocutPulseFired = true;
  aiBtn.classList.add("pulse-once");
  setTimeout(() => aiBtn.classList.remove("pulse-once"), 5200);
  try { localStorage.setItem(AUTOCUT_PULSE_KEY, "1"); } catch (_) {}
}

// Hook into applySourceImage's tail so the nudge fires whenever a
// fresh image lands on the canvas. Patched here instead of inside the
// function body so the v1.2.3 hook stays isolated from the existing
// load pipeline.
(function wrapApplySourceImage() {
  const original = applySourceImage;
  applySourceImage = function patchedApplySourceImage(...args) {
    const r = original.apply(this, args);
    try { suggestAutoCutOnce(); } catch (_) {}
    return r;
  };
})();

// Fetch a library file and feed it into the same pipeline `loadFile()`
// uses for the file picker. Source name is the library filename so saves
// land back under that label.
async function loadLibraryItemIntoBuilder(libFile) {
  try {
    const resp = await fetch("/library/" + encodeURIComponent(libFile));
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    const blob = await resp.blob();
    const img = await fileToImage(blob);
    applySourceImage(libFile, img);
  } catch (e) {
    if (els.imgStat) els.imgStat.textContent = "Failed to load: " + e.message;
  }
}

// ── Library picker dialog ────────────────────────────────────────────────
// The same modal grid serves Open-from-library (main canvas), Merge
// Pick A (slot A), and Merge Pick B (slot B). Caller passes a click
// handler that receives the picked item; default loads into the main
// canvas.
async function openLibraryDialog(onPick) {
  const handler = onPick || ((item) => loadLibraryItemIntoBuilder(item.file));
  els.libDialogGrid.innerHTML = "";
  els.libDialog.classList.add("show");
  let items = [];
  try {
    const r = await fetch("/library/list", { cache: "no-store" });
    const cat = await r.json();
    items = Array.isArray(cat.items) ? cat.items : [];
  } catch (_) { /* show empty state */ }

  if (items.length === 0) {
    const empty = document.createElement("div");
    empty.className = "lib-dialog-empty";
    empty.textContent = t("lib.dialog.empty");
    els.libDialogGrid.appendChild(empty);
    return;
  }
  for (const item of items) {
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = "lib-dialog-tile";
    tile.title = item.label || item.id;
    tile.style.backgroundImage =
      "url(/library/" + encodeURIComponent(item.thumb || item.file) + ")";
    const lbl = document.createElement("span");
    lbl.className = "label";
    lbl.textContent = item.label || item.id;
    tile.appendChild(lbl);
    tile.addEventListener("click", () => {
      closeLibraryDialog();
      handler(item);
    });
    els.libDialogGrid.appendChild(tile);
  }
}

function closeLibraryDialog() {
  els.libDialog.classList.remove("show");
}

// Fetch a library file and feed it into a merge slot. Mirrors the
// drop-file path — same loadSlotFromFile pipeline so format support
// and dragover preview are identical to a user-picked file.
async function loadLibraryItemIntoMergeSlot(libFile, setSlot) {
  try {
    const resp = await fetch("/library/" + encodeURIComponent(libFile));
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    const blob = await resp.blob();
    const img = await fileToImage(blob);
    setSlot({ img, name: libFile });
    updateMergeUI();
  } catch (e) {
    toast(t("toast.decode_failed", { name: libFile }), "bad");
  }
}

els.openLibBtn.addEventListener("click", () => openLibraryDialog());
els.mergeLibA.addEventListener("click", () =>
  openLibraryDialog((item) =>
    loadLibraryItemIntoMergeSlot(item.file, (s) => { mergeSlotA = s; })));
els.mergeLibB.addEventListener("click", () =>
  openLibraryDialog((item) =>
    loadLibraryItemIntoMergeSlot(item.file, (s) => { mergeSlotB = s; })));
els.mergeLibC.addEventListener("click", () =>
  openLibraryDialog((item) =>
    loadLibraryItemIntoMergeSlot(item.file, (s) => { mergeSlotC = s; })));
els.mergeLibD.addEventListener("click", () =>
  openLibraryDialog((item) =>
    loadLibraryItemIntoMergeSlot(item.file, (s) => { mergeSlotD = s; })));
els.libDialogClose.addEventListener("click", closeLibraryDialog);
els.libDialog.addEventListener("click", (e) => {
  if (e.target === els.libDialog) closeLibraryDialog();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && els.libDialog.classList.contains("show")) {
    closeLibraryDialog();
  }
});

// ── Save to library ──────────────────────────────────────────────────────
// Reuse the same canvasToBlob → POST /library/upload?name=… flow the
// Configurator's upload button uses. Default name is the current
// sourceName, so re-opening a library item, editing, and saving lands
// the result back into the library under "<old> Edit" by default.
els.saveLibBtn.addEventListener("click", async () => {
  if (!originalData) return;
  const proposed = (sourceName || "wallpaper").replace(/\.[^.]+$/, "");
  const name = prompt(t("lib.save.prompt"), proposed);
  if (name == null) return;
  const trimmed = name.trim();
  if (!trimmed) return;
  try {
    const blob = await canvasToBlob();
    // v1.6.1-beta: Builder save → "template" so the produced source
    // image is excluded from the auto-cycle "Backgrounds only" pool by
    // default. Right-click → Background promotes it later.
    const up = await fetch("/library/upload?name=" + encodeURIComponent(trimmed)
                           + "&category=template", {
      method: "POST",
      headers: { "Content-Type": "image/png" },
      body: blob,
    });
    if (!up.ok) throw new Error("HTTP " + up.status);
    toast(t("lib.save.done", { label: trimmed }), "good");
  } catch (e) {
    toast("Save failed: " + e.message, "bad");
  }
});

// Configurator's right-click "Edit in Builder" opens us with ?library=<file>.
(function bootstrapFromUrl() {
  const params = new URLSearchParams(window.location.search);
  const lib = params.get("library");
  if (lib) loadLibraryItemIntoBuilder(lib);
})();
