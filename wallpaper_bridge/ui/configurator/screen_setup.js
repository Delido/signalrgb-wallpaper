// Screen popover, monitor setup, backup and restore.
"use strict";

function toggleScreenPopover() {
  if (popoverEl.classList.contains("show")) hideScreenPopover();
  else showScreenPopover();
}
function showScreenPopover(anchorEl) {
  if (!popoverEl || !anchorEl) return;
  // v1.2.10: anchor is the per-tab gear that was clicked.
  const anchor = anchorEl;
  const r = anchor.getBoundingClientRect();
  const popW = 320;   // matches min-width + a bit of buffer
  let left = r.right + window.scrollX - popW;
  if (left < 8) left = 8;
  popoverEl.style.left = left + "px";
  popoverEl.style.top  = (r.bottom + window.scrollY + 6) + "px";
  popoverEl.classList.add("show");
  // Re-render before showing so the dropdown matches current state.
  renderMirrorBar();
  renderMonitorSetupPopover();
}

// v1.2.9: Visual Monitor-Setup popover. Layout buttons show literal
// mini-mocks of the resulting tile layout (one rect for single, two
// side-by-side for span-h, two stacked for span-v). Per-monitor
// rotation buttons appear below for split layouts, each showing a
// landscape- or portrait-shaped pictogram of the monitor. Reads the
// current setup from settings.monitorSetup (per-screen, bridge-owned)
// and writes via setSetting("monitorSetup", ...) — bridge persists,
// sanitises, and echoes to every connected client.
function renderMonitorSetupPopover() {
  const picker    = document.getElementById("screen-popover-layout-picker");
  const rotateRow = document.getElementById("screen-popover-rotate-row");
  const rotateBox = document.getElementById("screen-popover-rotate");
  if (!picker || !rotateRow || !rotateBox) return;
  const setup = (settings && settings.monitorSetup) || { mode: "single", orientations: ["landscape"] };
  const mode  = setup.mode || "single";
  // Highlight the active layout button + update its mini-mock to
  // reflect any per-tile portrait flag (so the visual matches the
  // saved orientations even before the user opens the rotate row).
  picker.querySelectorAll(".layout-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.layout === mode);
  });
  // Per-monitor rotation row only meaningful when there's > 1 tile.
  if (mode === "single") {
    rotateRow.style.display = "none";
    return;
  }
  rotateRow.style.display = "";
  const orientations = Array.isArray(setup.orientations)
    ? setup.orientations.slice() : [];
  while (orientations.length < 2) orientations.push("landscape");
  rotateBox.innerHTML = "";
  for (let sub = 0; sub < 2; sub++) {
    const isPortrait = orientations[sub] === "portrait";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "rotate-btn " + (isPortrait ? "portrait" : "landscape");
    btn.title = t("setup.orient.title", { n: sub + 1 });
    const mock = document.createElement("span");
    mock.className = "rot-mock";
    btn.appendChild(mock);
    const lbl = document.createElement("span");
    lbl.className = "rot-label";
    lbl.textContent = t("setup.rotate.btn", {
      n: sub + 1,
      shape: isPortrait ? t("setup.orient.portrait") : t("setup.orient.landscape"),
    });
    btn.appendChild(lbl);
    btn.addEventListener("click", (ev) => {
      // v1.2.13: stop bubbling. The document-level click-outside-to-
      // close handler later down checks `popoverEl.contains(e.target)`,
      // but our renderMonitorSetupPopover() below rebuilds rotateBox's
      // innerHTML — which DETACHES the very <button> the click landed
      // on. By the time the document handler runs, the detached btn
      // is no longer inside popoverEl, so the popover closes
      // unintentionally. stopPropagation keeps the click contained.
      if (ev && ev.stopPropagation) ev.stopPropagation();
      const cur = (settings && settings.monitorSetup) || {};
      const ors = Array.isArray(cur.orientations) ? cur.orientations.slice() : [];
      while (ors.length < 2) ors.push("landscape");
      ors[sub] = (ors[sub] === "portrait") ? "landscape" : "portrait";
      setSetting("monitorSetup", { mode: cur.mode || mode, orientations: ors });
      // Optimistic re-render — the WS echo will refresh again on arrival.
      renderMonitorSetupPopover();
    });
    rotateBox.appendChild(btn);
  }
}

// Visual-picker bindings — fire once at module load. Each button writes
// its data-layout value back as monitorSetup.mode, preserving the
// existing orientations[] across mode toggles where possible (single
// mode always resets to ["landscape"]).
(function bindMonitorSetupPicker() {
  const picker = document.getElementById("screen-popover-layout-picker");
  if (!picker) return;
  picker.addEventListener("click", (e) => {
    const btn = e.target.closest(".layout-btn");
    if (!btn) return;
    const newMode = btn.dataset.layout;
    if (!newMode) return;
    let ors;
    if (newMode === "single") {
      ors = ["landscape"];
    } else {
      const cur = (settings && settings.monitorSetup) || {};
      ors = Array.isArray(cur.orientations) ? cur.orientations.slice() : [];
      while (ors.length < 2) ors.push("landscape");
      ors.length = 2;
    }
    setSetting("monitorSetup", { mode: newMode, orientations: ors });
    renderMonitorSetupPopover();
  });
})();
function hideScreenPopover() {
  if (popoverEl) popoverEl.classList.remove("show");
}

document.addEventListener("click", (e) => {
  if (!popoverEl || !popoverEl.classList.contains("show")) return;
  if (popoverEl.contains(e.target)) return;
  // v1.2.10: per-tab gears each open the popover anchored to themselves
  // — clicks on any of them shouldn't close-and-reopen.
  if (e.target.closest && e.target.closest(".tab-gear")) return;
  hideScreenPopover();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") hideScreenPopover();
});

if (els.resetScreenBtn) {
  els.resetScreenBtn.addEventListener("click", () => {
    const ok = confirm(t("reset_screen.confirm", { n: activeScreen + 1 }));
    if (!ok) return;
    sendCmd({ type: "screen-reset" });
    // A full reset wipes the per-screen state; the prior undo entries
    // would revert to settings that no longer exist on this screen.
    _undoRings[activeScreen] = [];
    _redoRings[activeScreen] = [];
    toast(t("reset_screen.done", { n: activeScreen + 1 }), "good");
  });
}

// ── Backup / Restore ──────────────────────────────────────────────────
// Export goes via the <a href="/backup" download> link — no JS needed.
// Restore uploads the ZIP body to POST /restore; bridge swaps in the
// new config + files and pushes settings to every connected screen.
if (els.restoreUpload) {
  els.restoreUpload.addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!file) return;
    if (!confirm(t("backup.confirm"))) return;
    if (els.backupStat) els.backupStat.textContent = "uploading…";
    try {
      const buf = await file.arrayBuffer();
      const resp = await fetch("/restore", {
        method: "POST",
        headers: { "Content-Type": "application/zip" },
        body: buf,
      });
      if (!resp.ok) {
        const msg = await resp.text().catch(() => "HTTP " + resp.status);
        throw new Error(msg || "HTTP " + resp.status);
      }
      const j = await resp.json();
      const done = t("backup.done", {
        library: j.library || 0,
        screens: j.screens || 0,
      });
      if (els.backupStat) els.backupStat.textContent = done;
      toast(done, "good");
      // Settings just got pushed by the bridge; refresh library so the
      // restored entries show up immediately.
      refreshLibrary();
    } catch (err) {
      const msg = t("backup.failed", { msg: err.message });
      if (els.backupStat) els.backupStat.textContent = msg;
      toast(msg, "bad");
    }
  });
}

async function applySectionToAll(cardId, spec) {
  const keys = (bridgeState.sectionKeys || {})[spec.section] || [];
  if (!keys.length) return;
  if (!settings || (screenCount || 1) <= 1) return;
  const sectionName = t(spec.i18n);
  const ok = confirm(t("apply_all.confirm",
                       { section: sectionName, n: activeScreen + 1 }));
  if (!ok) return;
  const body = {};
  for (const k of keys) {
    if (k in settings) body[k] = settings[k];
  }
  if (Object.keys(body).length === 0) {
    toast(t("apply_all.done", { section: sectionName, count: 0 }), "good");
    return;
  }
  let count = 0;
  let firstError = null;
  for (let i = 0; i < (screenCount || 1); i++) {
    if (i === activeScreen) continue;
    try {
      const r = await fetch("/screen/" + i + "/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!r.ok) throw new Error("HTTP " + r.status);
      count++;
    } catch (e) {
      if (!firstError) firstError = e;
    }
  }
  if (firstError) {
    toast(t("apply_all.failed", { msg: firstError.message }), "bad");
  } else {
    toast(t("apply_all.done", { section: sectionName, count }), "good");
  }
}
