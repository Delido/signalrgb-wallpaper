// Apply to all screens, mirror mode.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Apply to all screens — per-section button in each card header. Each
// card declares which settings keys belong to it; the button copies the
// active screen's values for those keys to every other screen via
// POST /screen/<N>/settings.
// ─────────────────────────────────────────────────────────────────────────────
// Which keys belong to a card comes from the bridge (sectionKeys, built
// from SCREEN_SETTINGS in app/schema.py), so a new setting cannot be
// forgotten here.
const APPLY_ALL_SECTIONS = {
  "card-bg":      { i18n: "section.bg",      section: "bg" },
  "card-glow":    { i18n: "section.glow",    section: "glow" },
  "card-effects": { i18n: "section.effects", section: "effects" },
  "card-widgets": { i18n: "section.widgets", section: "widgets" },
};

(function injectApplyAllButtons() {
  for (const [cardId, spec] of Object.entries(APPLY_ALL_SECTIONS)) {
    const card = document.getElementById(cardId);
    if (!card) continue;
    const head = card.querySelector("header.section-head");
    if (!head) continue;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "apply-all hidden";
    btn.dataset.i18n = "apply_all.label";
    btn.textContent = t("apply_all.label");
    btn.title = t("apply_all.label");
    btn.addEventListener("click", (e) => {
      e.stopPropagation();   // don't collapse the section
      applySectionToAll(cardId, spec);
    });
    head.appendChild(btn);
  }
  // Visibility is driven by screen count (handled in updateApplyAllVisibility).
  updateApplyAllVisibility();
})();

function updateApplyAllVisibility() {
  const visible = (screenCount || 1) > 1;
  document.querySelectorAll(".apply-all").forEach((b) => {
    b.classList.toggle("hidden", !visible);
  });
}

// ── Mirror mode ──────────────────────────────────────────────────────────
// Per-screen `mirrorOf` field; when set, the bridge keeps this screen's
// settings in lockstep with the chosen source. v1.2.1 moves the picker
// from the full-width mirror-bar into a popover anchored to a new
// "Screen settings" gear in the tab row. The legacy #mirror-bar is
// hidden via CSS but the old elements still drive their writers as a
// no-op shim to avoid ripping out every reference at once.
const popoverMirrorSel  = document.getElementById("screen-popover-mirror");
const popoverHintEl     = document.getElementById("screen-popover-hint");
const popoverResetBtn   = document.getElementById("screen-popover-reset");
const popoverEl         = document.getElementById("screen-popover");

function rebuildMirrorOptions() {
  // Build options for both the legacy select (hidden but still wired
  // in case external code reads it) and the popover select. Same
  // logic — skip the active screen in the list so the user can't try
  // to mirror a screen onto itself.
  for (const sel of [els.mirrorSelect, popoverMirrorSel]) {
    if (!sel) continue;
    const current = sel.value;
    sel.innerHTML = "";
    const none = document.createElement("option");
    none.value = "";
    none.textContent = t("mirror.option.none");
    sel.appendChild(none);
    for (let i = 0; i < (screenCount || 1); i++) {
      if (i === activeScreen) continue;
      const opt = document.createElement("option");
      opt.value = String(i);
      opt.textContent = t("mirror.option.screen", { n: i + 1 });
      sel.appendChild(opt);
    }
    sel.value = current;
  }
}

function renderMirrorBar() {
  // Even though the bar is hidden via CSS we still drive the legacy
  // input shapes so any code reading els.mirrorSelect.value gets the
  // same value the popover shows.
  const multi = (screenCount || 1) >= 2;
  if (multi) rebuildMirrorOptions();
  const m = (multi && settings && Number.isInteger(settings.mirrorOf))
    ? settings.mirrorOf : null;
  if (els.mirrorSelect) els.mirrorSelect.value = (m == null) ? "" : String(m);
  if (popoverMirrorSel)  popoverMirrorSel.value = (m == null) ? "" : String(m);
  const active = m != null;
  if (els.mirrorBar) els.mirrorBar.classList.toggle("active", active);
  document.querySelector("main").classList.toggle("cards-disabled", active);
  if (els.resetScreenBtn) els.resetScreenBtn.classList.toggle("hidden", active);
  if (popoverResetBtn) popoverResetBtn.classList.toggle("hidden", active);
  // Popover hint mirrors the legacy bar's hint.
  if (popoverHintEl) {
    if (active) {
      popoverHintEl.dataset.i18n = "mirror.hint_on";
      popoverHintEl.textContent = t("mirror.hint_on", { n: m + 1 });
      popoverHintEl.classList.add("mirror-active");
    } else {
      popoverHintEl.dataset.i18n = "mirror.hint_off";
      popoverHintEl.textContent = t("mirror.hint_off");
      popoverHintEl.classList.remove("mirror-active");
    }
  }
  // Legacy hint kept in sync too.
  if (els.mirrorHint) {
    if (active) {
      els.mirrorHint.dataset.i18n = "mirror.hint_on";
      els.mirrorHint.textContent = t("mirror.hint_on", { n: m + 1 });
    } else {
      els.mirrorHint.dataset.i18n = "mirror.hint_off";
      els.mirrorHint.textContent = t("mirror.hint_off");
    }
  }
  // Per-tab mirror badges + trigger active state.
  renderTabMirrorBadges();
}

// Tab-row mirror badges + active state on the gear trigger. Reads
// the per-screen mirrorOf from /config (already polled every 5 s by
// refreshTabLabels) and lights up the badge on each mirroring tab.
function renderTabMirrorBadges() {
  const tabs = document.querySelectorAll(".tab");
  // mirrorOf for the *active* tab comes from in-memory settings; for
  // the rest we need the most-recent /config snapshot. Cache the
  // last fetched snapshot on the module level so we don't double-poll.
  tabs.forEach((tab) => {
    const i = parseInt(tab.dataset.screen, 10);
    if (!isFinite(i)) return;
    let badge = tab.querySelector(".tab-mirror-badge");
    let m = null;
    if (i === activeScreen && settings && Number.isInteger(settings.mirrorOf)) {
      m = settings.mirrorOf;
    } else if (_lastConfigSnapshot && Array.isArray(_lastConfigSnapshot.screens)) {
      const s = _lastConfigSnapshot.screens[i];
      if (s && Number.isInteger(s.mirrorOf)) m = s.mirrorOf;
    }
    if (m == null) {
      if (badge) badge.classList.add("hidden");
      return;
    }
    if (!badge) {
      badge = document.createElement("span");
      badge.className = "tab-mirror-badge";
      tab.appendChild(badge);
    }
    badge.classList.remove("hidden");
    badge.textContent = "↳ " + (m + 1);
  });
  // v1.2.10: light up each tab's gear when its screen is mirroring,
  // not the (now-gone) single shared trigger.
  document.querySelectorAll(".tab-gear").forEach((g) => {
    const i = parseInt(g.dataset.screen, 10);
    if (!isFinite(i)) return;
    let isMirroring = false;
    if (i === activeScreen && settings && Number.isInteger(settings.mirrorOf)) {
      isMirroring = true;
    } else if (_lastConfigSnapshot && Array.isArray(_lastConfigSnapshot.screens)) {
      const s = _lastConfigSnapshot.screens[i];
      if (s && Number.isInteger(s.mirrorOf)) isMirroring = true;
    }
    g.classList.toggle("active", isMirroring);
  });
}

let _lastConfigSnapshot = null;
