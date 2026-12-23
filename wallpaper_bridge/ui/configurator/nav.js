// Sections, sub-pages, browser history.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Collapsible sections
// ─────────────────────────────────────────────────────────────────────────────
// Advanced blocks inside cards. Each <button class="adv-toggle"> is
// followed by its .adv-body; state is remembered per card so someone
// who opens "more settings" once does not have to keep reopening it.
document.querySelectorAll("button.adv-toggle").forEach((btn) => {
  const body = btn.nextElementSibling;
  if (!body || !body.classList.contains("adv-body")) return;
  const card = btn.closest("section.card");
  const key = "cfg.adv." + (card ? card.id : "x");
  let open = false;
  try { open = localStorage.getItem(key) === "1"; } catch (_) {}
  const paint = () => {
    btn.setAttribute("aria-expanded", open ? "true" : "false");
    body.classList.toggle("show", open);
    const label = btn.querySelector(".adv-label");
    if (label) {
      // data-i18n too: this runs before the bridge reports the language,
      // and applyI18n() only re-translates elements that carry the key.
      label.setAttribute("data-i18n", open ? "adv.hide" : "adv.show");
      label.textContent = t(open ? "adv.hide" : "adv.show");
    }
  };
  paint();
  btn.addEventListener("click", () => {
    open = !open;
    try { localStorage.setItem(key, open ? "1" : "0"); } catch (_) {}
    paint();
  });
});

document.querySelectorAll("section.card > header.section-head[data-toggle]").forEach((h) => {
  h.addEventListener("click", () => h.parentElement.classList.toggle("collapsed"));
});

// ─────────────────────────────────────────────────────────────────────────────
// Section tabs (v1.6.1-beta R2) — horizontal tab row above <main>.
// Five tabs filter the <section.card> elements by their
// data-section-tab attribute. Replaces the v1.2.1 left-rail
// #section-nav (sidebar + IntersectionObserver were deleted).
// ─────────────────────────────────────────────────────────────────────────────
const SECTION_TABS = [
  // v2.4.4-beta.16: six technical tabs became four questions.
  //
  // The old set named the machinery — Look, Library, Effects, Widgets,
  // Integrations, System — which reads fine once you know what the
  // machinery is, and not at all before. Library and Effects in
  // particular are the same question as Look ("how should it look?"),
  // just answered with different controls, so a newcomer had to guess
  // which of three tabs held the thing they wanted.
  //
  // These four are phrased as the questions someone actually arrives
  // with. Order matters: Appearance is where everyone starts, Content
  // is the second thing they want, Connections is optional extras, and
  // System is maintenance almost nobody opens.
  //
  // v2.7.0-beta.1: "home" (Übersicht) leads, as the landing page of the
  // dashboard shell; `bottom: true` pins System to the foot of the
  // sidebar, where settings usually live.
  { key: "home", i18n: "tab.home",
    icon: '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>' },
  // v2.7.0-beta.4: Appearance is split into sub-pages — seven cards on
  // one page was "echt zu viel auf einer seite". Each card names its
  // page in data-sub; the CSS shows only that page's cards.
  { key: "appearance", i18n: "tab.appearance",
    subs: [
      { id: "background", i18n: "sub.background" },
      { id: "looks",      i18n: "sub.looks" },
      { id: "glow",       i18n: "sub.glow" },
      { id: "effects",    i18n: "sub.effects" },
    ],
    icon: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.7"/><path d="M5 17l4-4 3 3 4-5 3 4"/>' },
  { key: "content", i18n: "tab.content",
    icon: '<rect x="3" y="3" width="8" height="8" rx="1"/><rect x="13" y="3" width="8" height="5" rx="1"/><rect x="13" y="10" width="8" height="11" rx="1"/><rect x="3" y="13" width="8" height="8" rx="1"/>' },
  { key: "connect", i18n: "tab.connect",
    icon: '<path d="M9 12h6"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="12" r="3"/>' },
  { key: "system", i18n: "tab.system", bottom: true,
    icon: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/>' },
];

// Old tab keys, so a stored "cfg.activeSectionTab" or a #tab=… link
// from before the redesign still lands somewhere sensible instead of
// silently falling back to the first tab.
const LEGACY_TAB_ALIASES = {
  look: "appearance", library: "appearance", effects: "appearance",
  widgets: "content", integrations: "connect", system: "system",
};

// v2.7.0-beta.1: the sidebar's non-section links are static markup
// (#side-builder, #side-whats-new, #side-tour) so the Tour can target
// them. The last two carry data-forward: they click the header control
// that already owns the behaviour, keeping a single implementation.
document.querySelectorAll("#section-tabs [data-forward]").forEach((a) => {
  a.addEventListener("click", (e) => {
    e.preventDefault();
    const target = document.getElementById(a.dataset.forward);
    if (target) target.click();
  });
});

function buildSectionTabs() {
  const top = document.getElementById("side-group-main");
  const bottom = document.getElementById("side-group-bottom");
  const ver = document.getElementById("side-version");
  if (!top || !bottom) return;
  top.innerHTML = "";
  bottom.querySelectorAll(".stab").forEach((b) => b.remove());
  for (const entry of SECTION_TABS) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "stab";
    btn.dataset.tab = entry.key;
    // v2.4.4-beta.18: data-i18n on the label span and the title, so a
    // later setLanguage() re-translates the nav like everything else.
    // Without it the labels keep whatever language was active when the
    // tabs were built — and buildSectionTabs runs on a setTimeout(…, 0)
    // that usually fires before the bridge has reported the language.
    //
    // The bug predates the redesign; it was invisible because the old
    // tab names (Look, Widgets, System) are spelled the same in German.
    // Renaming them to Appearance / Content / Connections made an
    // otherwise-German UI show four English words.
    btn.innerHTML =
      '<svg viewBox="0 0 24 24">' + entry.icon + '</svg>' +
      '<span data-i18n="' + entry.i18n + '">' + escapeHtml(t(entry.i18n)) + '</span>';
    btn.title = t(entry.i18n);
    btn.setAttribute("data-i18n-title", entry.i18n);
    btn.addEventListener("click", () => activateSectionTab(entry.key));
    if (entry.bottom) bottom.insertBefore(btn, ver);
    else top.appendChild(btn);
    for (const sub of entry.subs || []) {
      const sb = document.createElement("button");
      sb.type = "button";
      sb.className = "stab stab-sub";
      sb.dataset.tab = entry.key;
      sb.dataset.sub = sub.id;
      sb.innerHTML = '<span data-i18n="' + sub.i18n + '">' + escapeHtml(t(sub.i18n)) + '</span>';
      sb.addEventListener("click", () => activateSectionTab(entry.key, sub.id));
      top.appendChild(sb);
    }
  }
  renderSideVersion();
  // Restore last-active tab. URL hash (#tab=…) overrides storage —
  // lets the Tour or external links jump straight to a tab.
  let initial = "home";
  try {
    const stored = localStorage.getItem("cfg.activeSectionTab");
    if (stored) initial = stored;
  } catch (_) {}
  const m = /^#tab=([a-z]+)(?:\/([a-z]+))?/i.exec(location.hash || "");
  let initialSub;
  if (m) { initial = m[1]; initialSub = m[2]; }
  // A tab key stored before the redesign, or a bookmarked #tab=look
  // link, maps onto its successor rather than silently resetting.
  if (LEGACY_TAB_ALIASES[initial]) initial = LEGACY_TAB_ALIASES[initial];
  if (!SECTION_TABS.some((e) => e.key === initial)) initial = "appearance";
  activateSectionTab(initial, initialSub);
  _navReady = true;
}

// v2.7.0-beta.5: browser history for section changes. The Configurator
// is one page, so the mouse's back button used to leave it — reported
// as "maus zurück verlässt die seite". Every section / sub-page change
// now pushes #tab=<key>[/<sub>]; back and forward step through them.
// The first activation and anything driven by popstate replace the
// entry instead, so history never grows on its own.
var _navReady = false;   // var: activateSectionTab may run before this line
var _navFromHistory = false;
function _syncNavHistory(key, sub) {
  const hash = "#tab=" + key + (sub ? "/" + sub : "");
  if (location.hash === hash) return;
  try {
    const state = { tab: key, sub: sub || null };
    if (_navReady && !_navFromHistory) history.pushState(state, "", hash);
    else history.replaceState(state, "", hash);
  } catch (_) {}
}
window.addEventListener("popstate", () => {
  const m = /^#tab=([a-z]+)(?:\/([a-z]+))?/i.exec(location.hash || "");
  _navFromHistory = true;
  try { activateSectionTab(m ? m[1] : "home", m ? m[2] : undefined); }
  finally { _navFromHistory = false; }
});

// activateSectionTab(key) — flip <main data-active-tab>, mark the
// matching tab button active, persist. Exposed globally so the Tour +
// the screen-tab gear popovers can deep-link into a specific tab.
// Tabs whose cards are bridge-global rather than per-screen. Everything
// in them applies to the whole app, so the screen picker above is not
// just useless there — it actively misleads, implying screen 2 has its
// own language or its own OpenRGB connection. Reported as "praktisch
// ist es falsch das das system Bereich in dem Monitor Tab vorhanden ist
// oder?", and the same is true of Connections.
const GLOBAL_TABS = new Set(["system", "connect"]);

function _applyScreenScopeChrome(key) {
  // The screen picker only means something where a screen is a real
  // dimension of the settings below it. On System and Connections it is
  // not: language, updates, the API token, OpenRGB, sACN and MQTT are
  // one setting each for the whole app.
  //
  // Since beta.23 the strip lives below the section nav, so hiding it
  // reads as "this section has no screens" rather than as chrome
  // flickering away above the page.
  const strip = document.getElementById("tabs");
  if (strip) strip.style.display = GLOBAL_TABS.has(key) ? "none" : "";
}

// Old tab keys that now name a sub-page of Appearance.
const LEGACY_SUB_ALIASES = { library: "background", look: "looks", effects: "effects" };

function activateSectionTab(key, sub) {
  if (!sub && LEGACY_SUB_ALIASES[key]) sub = LEGACY_SUB_ALIASES[key];
  // v2.5.2-beta.4: resolve legacy keys HERE, not only at startup.
  //
  // The redesign folded six tabs into four and mapped the old names in
  // LEGACY_TAB_ALIASES — but only where the startup code reads the
  // stored/hash key. Calls from inside the page passed the old name
  // straight through, and the card visibility CSS is a whitelist:
  // `main[data-active-tab] section.card` hides everything, and only
  // the four known values switch anything back on. An unknown key
  // therefore hid the ENTIRE page with no error anywhere.
  //
  // Reported as "wenn ich auf das hintergrundbild klicke, kommt ein
  // hauch von nix" — the background thumbnail still asked for
  // "library", a tab that stopped existing in v2.5.0.
  //
  // Doing it here covers every caller, including any added later.
  if (LEGACY_TAB_ALIASES[key]) key = LEGACY_TAB_ALIASES[key];
  // And a key that is neither current nor a known alias must not blank
  // the page either: fall back to the landing tab, the same rule
  // startup already applies.
  if (!SECTION_TABS.some((e) => e.key === key)) key = "appearance";
  const mainEl = document.querySelector("main");
  if (mainEl) mainEl.dataset.activeTab = key;
  _applyScreenScopeChrome(key);
  // Sub-page: the one asked for, else the last one used, else the first.
  const entry = SECTION_TABS.find((e) => e.key === key);
  const subs = (entry && entry.subs) || [];
  if (subs.length) {
    if (!subs.some((x) => x.id === sub)) {
      try { sub = localStorage.getItem("cfg.sub." + key); } catch (_) { sub = null; }
      if (!subs.some((x) => x.id === sub)) sub = subs[0].id;
    }
    if (mainEl) mainEl.dataset.sub = sub;
    try { localStorage.setItem("cfg.sub." + key, sub); } catch (_) {}
  } else if (mainEl) {
    delete mainEl.dataset.sub;
  }
  document.querySelectorAll("#section-tabs .stab").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === key && (!b.dataset.sub || b.dataset.sub === sub));
    b.classList.toggle("has-sub-active", b.dataset.tab === key && !b.dataset.sub && subs.length > 0);
  });
  // The house button and the screen tabs share the top bar: on the
  // Übersicht the house is the active view, elsewhere the screen is.
  document.body.classList.toggle("on-home", key === "home");
  const homeBtn = document.getElementById("home-tab");
  if (homeBtn) homeBtn.classList.toggle("active", key === "home");
  if (key === "home") renderHomeDashboard();
  _syncNavHistory(key, subs.length ? sub : null);
  try { localStorage.setItem("cfg.activeSectionTab", key); } catch (_) {}
  // Scroll to top so users see the freshly revealed cards from their
  // header — avoids landing mid-card if the previous tab was scrolled.
  window.scrollTo({ top: 0, behavior: "instant" in window.scrollTo ? "instant" : "auto" });
  // v1.6.1-beta R2.2: when a tab becomes visible, re-trigger renders
  // that were initialised while the card was display:none and ended
  // up with a 0×0 layout. The widget Layout-Vorschau reads its
  // container's clientWidth — if the Widgets card was hidden at the
  // first settings push, every preview-widget got width:0 and stayed
  // that way until the user nudged something. Forcing a re-render
  // (and a window-resize event for the ambient-tile canvases that
  // listen on it) fixes the XOR where one tab works only because the
  // other was hidden during init.
  requestAnimationFrame(() => {
    // v2.4.4-beta.22: "widgets" became "content" in the redesign. The
    // stale key meant the layout preview was never re-rendered on tab
    // switch, so it kept whatever 0x0 layout it was initialised with.
    if (key === "content" && typeof renderLayoutPreview === "function"
        && els.layoutPreview) {
      try { renderLayoutPreview(); } catch (_) {}
    }
    try { window.dispatchEvent(new Event("resize")); } catch (_) {}
  });
}
window.activateSectionTab = activateSectionTab;

// Defer one tick so i18n strings + section cards are definitely
// in the DOM by the time we build the nav. translateUI() runs at
// page load to populate t() — buildSectionTabs reads that table.
onReady(buildSectionTabs);

// v1.7.5: wire up the new Library-tab controls. Search box,
// sort dropdown, and the Background-card "Browse library..." shortcut
// all live on the same Configurator page and are inert until the
// catalogue has loaded — renderLibraryStrip() picks up _librarySearch
// / _librarySort / _libraryTag on every render.
onReady(() => {
  const search = document.getElementById("library-search");
  if (search) {
    // Debounce so a fast typer doesn't trigger a re-render per
    // keystroke. 120 ms is short enough that the chip feels live.
    let _searchT = null;
    search.addEventListener("input", () => {
      if (_searchT) clearTimeout(_searchT);
      _searchT = setTimeout(() => setLibrarySearch(search.value),
                            120);
    });
  }
  const sort = document.getElementById("library-sort");
  if (sort) {
    sort.value = _librarySort;
    sort.addEventListener("change", () => setLibrarySort(sort.value));
  }
  const gotoBtn = document.getElementById("bg-goto-library");
  if (gotoBtn && typeof window.activateSectionTab === "function") {
    gotoBtn.addEventListener("click", () => {
      // The library lives in Appearance since the v2.5.0 redesign,
      // on its Background sub-page since v2.7.0-beta.4.
      goToCard("card-library");
    });
  }
  // v2.2.0-beta: the BG thumbnail in the Look tab also routes to the
  // Library tab so users have a second prominent entry point.
  const thumbBtn = document.getElementById("bg-current-thumb");
  if (thumbBtn && typeof window.activateSectionTab === "function") {
    thumbBtn.addEventListener("click", () => {
      // The library lives in Appearance since the v2.5.0 redesign,
      // on its Background sub-page since v2.7.0-beta.4.
      goToCard("card-library");
    });
  }
});

// v2.2.0-beta: keep the BG preview thumbnail in the Look tab in sync
// with whatever's on settings.bgImage. Called from the WS-settings
// handler.
// v2.2.0-beta: Screen-setup button in the Look tab opens the same
// popover the (now hidden) gear icon used to. Plus a small summary
// next to the button so the user sees "Single" / "Span" / "Stacked"
// at a glance without opening the popover.
document.addEventListener("DOMContentLoaded", () => {
  const setupBtn = document.getElementById("screen-setup-open");
  if (setupBtn) setupBtn.addEventListener("click", (e) => {
    // Stop the global click handler at line ~8212 from immediately
    // closing the popover we're about to open.
    e.stopPropagation();
    if (typeof showScreenPopover === "function") showScreenPopover(setupBtn);
  });
});
function refreshScreenSetupSummary() {
  const el = document.getElementById("screen-setup-summary");
  if (!el) return;
  const setup = (settings && settings.monitorSetup) || { mode: "single" };
  const mode = setup.mode || "single";
  const labelKey = mode === "span-h" ? "setup.layout.side_by_side"
                 : mode === "span-v" ? "setup.layout.stacked"
                 : "setup.layout.single";
  el.textContent = t(labelKey);
}

// v2.2.0-beta wave 2: hover a library tile → temporarily preview
// its image in the live-preview iframe + the floating preview iframe.
// Uses postMessage so the wallpaper page can swap the bg image
// client-side without writing to settings; mouseleave clears it.
// If the wallpaper page doesn't handle the message, the hover just
// has no visible effect — safe fallback.
function _previewLibraryItemInLive(item) {
  const file = item && item.file;
  if (!file) return;
  const url = "/library/" + encodeURIComponent(file);
  const msg = { type: "previewBg", url };
  try {
    const ifr1 = document.getElementById("live-preview-iframe");
    if (ifr1 && ifr1.contentWindow) {
      ifr1.contentWindow.postMessage(msg, "*");
    }
    const ifr2 = document.getElementById("floating-preview-iframe");
    if (ifr2 && ifr2.contentWindow) {
      ifr2.contentWindow.postMessage(msg, "*");
    }
  } catch (_) {}
}
function _restoreLivePreviewBg() {
  const msg = { type: "previewBgClear" };
  try {
    const ifr1 = document.getElementById("live-preview-iframe");
    if (ifr1 && ifr1.contentWindow) {
      ifr1.contentWindow.postMessage(msg, "*");
    }
    const ifr2 = document.getElementById("floating-preview-iframe");
    if (ifr2 && ifr2.contentWindow) {
      ifr2.contentWindow.postMessage(msg, "*");
    }
  } catch (_) {}
}

function refreshLookBgThumb() {
  const thumb = document.getElementById("bg-current-thumb");
  if (!thumb) return;
  const lbl = thumb.querySelector(".bg-current-thumb-label");
  const path = (settings && settings.bgImage) || "";
  if (path) {
    const url = "/image?path=" + encodeURIComponent(path)
              + "&v=" + ((settings && settings.bgMtime) || Date.now());
    thumb.style.backgroundImage = "url(\"" + url + "\")";
    if (lbl) lbl.textContent =
      (path.split(/[/\\]/).pop() || "").replace(/\.[^.]+$/, "");
  } else {
    thumb.style.backgroundImage = "";
    if (lbl) lbl.textContent = t("bg.current_thumb");
  }
}
