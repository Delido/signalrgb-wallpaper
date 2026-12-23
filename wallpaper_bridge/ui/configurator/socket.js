// WebSocket to the bridge.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// WebSocket
// ─────────────────────────────────────────────────────────────────────────────
function connect() {
  // role=configurator tells the bridge this WS isn't a wallpaper page —
  // the System-status dialog uses the flag so an open Configurator tab
  // doesn't pad the "connected pages" count.
  const url = "ws://" + location.hostname + ":" + (location.port || 17320) +
              "/?screen=" + activeScreen + "&role=configurator";
  // v1.2.13: keep `data-i18n` in sync with the dynamic textContent the
  // onopen / onclose handlers write. Before this fix the element kept
  // its initial `data-i18n="conn.connecting"` baked into the HTML;
  // when the bridge's settings push arrived and triggered
  // setLanguage() → applyI18n(), the text snapped back to "verbinde…"
  // even though the WS had already opened. Symptom: single-monitor
  // users (no tab-click → no switchScreen → no reconnect) saw
  // "verbinde…" forever; multi-monitor users got refreshed because
  // each tab-click reconnect re-ran onopen *after* the language was
  // already in place.
  els.conn.textContent = t("conn.connecting");
  els.conn.setAttribute("data-i18n", "conn.connecting");
  els.conn.className = "conn bad";
  try { ws = new WebSocket(url); }
  catch (e) { els.conn.textContent = "ws error"; els.conn.removeAttribute("data-i18n"); setTimeout(connect, 1500); return; }
  ws.binaryType = "arraybuffer";
  ws.onopen = () => {
    // conn.connected has a {n} placeholder — applyI18n() would
    // re-render the placeholder as a literal. Drop data-i18n so the
    // dynamic textContent we set here survives the next language
    // switch; the next disconnect / reconnect re-arms the static
    // "conn.connecting" key.
    els.conn.removeAttribute("data-i18n");
    els.conn.textContent = t("conn.connected", { n: activeScreen + 1 });
    els.conn.className = "conn ok";
  };
  ws.onerror = () => {};
  ws.onclose = () => {
    els.conn.setAttribute("data-i18n", "conn.disconnected");
    els.conn.textContent = t("conn.disconnected");
    els.conn.className = "conn bad";
    setTimeout(() => { if (ws === null || ws.readyState === 3) connect(); }, 1500);
  };
  ws.onmessage = (ev) => {
    // The bridge also pushes binary glow frames + sysstats here. We only care
    // about the settings push.
    if (typeof ev.data !== "string") return;
    try {
      const msg = JSON.parse(ev.data);
      if (msg && msg.type === "settings" && msg.data) {
        settings = msg.data;
        if (msg.language) setLanguage(msg.language);
        if (typeof msg.screenCount === "number") applyScreenCount(msg.screenCount);
        if (Array.isArray(msg.profiles)) profilesList = msg.profiles;
        // v1.2.1: bridge-scoped toggles for the System section. Echoed
        // back on every settings push so the toggle UI stays in sync
        // with the persisted config across tabs.
        // v1.5.0-beta plugin API: stash the catalogue before
        // calling renderSystemSection so the plugins-list renderer
        // (hooked inside that fn) reads the freshest value.
        if (Array.isArray(msg.plugins)) {
          window._lastPluginsCatalogue = msg.plugins;
        }
        if (msg.bridge && typeof msg.bridge === "object") {
          bridgeState = msg.bridge;
          renderSystemSection();
          // v2.3.1: post-update "What's new" modal. Auto-fires once
          // when bridge's appVersion differs from the user's
          // lastSeenAppVersion — then writes the current version back
          // so the modal stays put until the next bridge upgrade.
          // _maybeShowWhatsNew is debounced via _whatsNewShown so a
          // settings re-push from the bridge (frequent during the
          // session) doesn't re-fire it.
          try { _maybeShowWhatsNew(bridgeState); } catch (e) {
            console.warn("[whats-new]", e);
          }
        }
        renderAll();
        // v2.2.0-beta: re-light the per-tab mini layout toolbar after
        // every settings push so multi-tab edits + initial sync both
        // land on the right active button.
        if (typeof renderMonitorSetupPopover === "function") {
          renderMonitorSetupPopover();
        }
        if (typeof refreshLookBgThumb === "function") refreshLookBgThumb();
        if (typeof refreshScreenSetupSummary === "function") refreshScreenSetupSummary();
        // Deep-link from a wallpaper-page gear icon: open the matching
        // widget's options modal once its settings are in. Handled here
        // (after the renderAll) so the modal can pick the widget out
        // of the freshly-rendered list.
        handleEditWidgetDeepLink();
        // First-run tour: fires once on first settings push so the
        // screen count + overview thumbnails are in place.
        _tryFirstRunTour();
      }
    } catch (_) {}
  };
}

function sendCmd(obj) {
  if (!ws || ws.readyState !== 1) { toast("Not connected", "bad"); return; }
  try { ws.send(JSON.stringify(obj)); }
  catch (e) { console.warn("[ws] send failed:", e); }
}
function setSetting(key, value) {
  // Optimistic local update so the UI stays responsive even before the
  // bridge echoes the settings push back.
  pushUndo(activeScreen, key, settings[key]);
  settings[key] = value;
  sendCmd({ type: "setting-update", key, value });
}

// ── Ctrl+Z undo / Ctrl+Y redo ────────────────────────────────────────────
// Per-screen ring buffer of {key, prev} entries. setSetting captures
// the prior value before applying; Ctrl+Z pops the last entry and
// reverts. Each undo also pushes onto a redo stack so the user can
// step forward again. A fresh manual edit clears the redo stack
// (linear-history model, like every editor's undo).
const UNDO_LIMIT  = 20;
const _undoRings  = {};   // { screen: [{key, prev}, ...] }
const _redoRings  = {};
let   _undoingNow = false;

function pushUndo(screen, key, prev) {
  if (_undoingNow) return;
  // Skip no-op edits (range slider firing change without value change).
  const cur = settings ? settings[key] : undefined;
  if (JSON.stringify(prev) === JSON.stringify(cur)) {
    // First-time set: only push if there's actually a prior value to revert to.
    if (prev === undefined) return;
  }
  const ring = (_undoRings[screen] = _undoRings[screen] || []);
  ring.push({ key, prev });
  if (ring.length > UNDO_LIMIT) ring.shift();
  // Any manual edit invalidates the redo stack — once you branch off,
  // the "forward" history can't reasonably be reached anymore.
  _redoRings[screen] = [];
}

function undoOnce() {
  const ring = _undoRings[activeScreen];
  if (!ring || !ring.length) return;
  const last = ring.pop();
  const cur  = settings[last.key];
  // Capture the value we're about to overwrite on the redo stack so
  // Ctrl+Y / Ctrl+Shift+Z can step forward again.
  const redo = (_redoRings[activeScreen] = _redoRings[activeScreen] || []);
  redo.push({ key: last.key, prev: cur });
  if (redo.length > UNDO_LIMIT) redo.shift();
  _undoingNow = true;
  try {
    settings[last.key] = last.prev;
    sendCmd({ type: "setting-update", key: last.key, value: last.prev });
  } finally {
    _undoingNow = false;
  }
  toast(t("undo.applied"), "good");
  renderAll();
}

function redoOnce() {
  const ring = _redoRings[activeScreen];
  if (!ring || !ring.length) return;
  const last = ring.pop();
  const cur  = settings[last.key];
  const undo = (_undoRings[activeScreen] = _undoRings[activeScreen] || []);
  undo.push({ key: last.key, prev: cur });
  if (undo.length > UNDO_LIMIT) undo.shift();
  _undoingNow = true;
  try {
    settings[last.key] = last.prev;
    sendCmd({ type: "setting-update", key: last.key, value: last.prev });
  } finally {
    _undoingNow = false;
  }
  toast(t("redo.applied"), "good");
  renderAll();
}

document.addEventListener("keydown", (e) => {
  if (!(e.ctrlKey || e.metaKey)) return;
  // Don't hijack text editing in modals / library upload prompts.
  const tag = ((e.target && e.target.tagName) || "").toUpperCase();
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  const k = (e.key || "").toLowerCase();
  if (k === "z" && !e.shiftKey) {
    e.preventDefault();
    undoOnce();
  } else if ((k === "z" && e.shiftKey) || k === "y") {
    e.preventDefault();
    redoOnce();
  }
});

// ── First-run onboarding tour ────────────────────────────────────────────
// Steps point at live DOM elements; the spotlight ring and tooltip
// follow each step's `selector`. Set `selector: null` for a centred
// dialog with no highlight (welcome + closing screens). The
// `signalrgb.tour_seen` localStorage key keeps the tour to a one-shot.
const TOUR_KEY = "signalrgb.tour_seen";
let _tourStep = 0;
// v1.6.1-beta R2: tour walks through the post-redesign UX — screen
// tabs, the new horizontal section-tab row (replaces the v1.2.1
// left-rail), then the most-loaded sections inside their tabs.
// Steps that highlight a card carry `tab` so the runner can switch
// to it before measuring; otherwise display:none would skip them.
const TOUR_STEPS = [
  { selector: null,                  i18n: "welcome" },
  { selector: "#tabs",               i18n: "tabs", tab: "appearance" },
  // v2.2.0-beta: gear button hidden; tour now points at the
  // Bildschirm-Layout card (lives in the Look tab) directly.
  { selector: "#card-screen-setup",  i18n: "tab_gear", optional: true, tab: "appearance" },
  { selector: "#header-toggle-preview", i18n: "preview_toggle", optional: true },
  { selector: "#section-tabs",       i18n: "section_tabs", optional: true },
  { selector: "#card-looks",         i18n: "looks",   tab: "appearance" },
  { selector: "#card-bg",            i18n: "bg",      tab: "appearance" },
  { selector: "#card-widgets",       i18n: "widgets", optional: true, tab: "content" },
  // The card lives in the Look tab, not System. Sending the tour to
  // "system" left the step pointing at a card that tab never shows.
  { selector: "#card-presets",       i18n: "presets", tab: "appearance" },
  { selector: "#card-system",        i18n: "system",  optional: true, tab: "system" },
  // v2.7.0-beta.1: the Builder link lives in the sidebar now.
  { selector: "#side-builder",       i18n: "builder", optional: true },
  { selector: null,                  i18n: "done" },
];

function _buildTourDom() {
  if (document.getElementById("tour-overlay")) return;
  const overlay = document.createElement("div");
  overlay.id = "tour-overlay";
  overlay.className = "tour-overlay show";
  document.body.appendChild(overlay);

  const spot = document.createElement("div");
  spot.id = "tour-spotlight";
  spot.className = "tour-spotlight";
  spot.style.display = "none";
  document.body.appendChild(spot);

  const tip = document.createElement("div");
  tip.id = "tour-tooltip";
  tip.className = "tour-tooltip";
  tip.innerHTML =
    '<div class="tour-title"></div>' +
    '<div class="tour-body"></div>' +
    '<div class="tour-actions">' +
    '<button class="tour-btn" id="tour-skip"></button>' +
    '<span class="tour-progress"></span>' +
    '<button class="tour-btn primary" id="tour-next"></button>' +
    '</div>';
  document.body.appendChild(tip);
  tip.querySelector("#tour-skip").onclick = () => dismissTour();
  tip.querySelector("#tour-next").onclick = () => advanceTour();
  // Esc dismisses; click-outside on overlay also dismisses.
  overlay.addEventListener("click", () => dismissTour());
  document.addEventListener("keydown", _tourEscHandler);
}

function _tourEscHandler(e) {
  if (e.key === "Escape" && document.getElementById("tour-overlay")) {
    dismissTour();
  }
}

function _renderTourStep() {
  const step = TOUR_STEPS[_tourStep];
  if (!step) { dismissTour(); return; }
  const spot = document.getElementById("tour-spotlight");
  const tip  = document.getElementById("tour-tooltip");
  if (!spot || !tip) return;
  const title = "tour." + step.i18n + ".title";
  const body  = "tour." + step.i18n + ".body";
  tip.querySelector(".tour-title").textContent = t(title);
  tip.querySelector(".tour-body").textContent  = t(body);
  tip.querySelector(".tour-progress").textContent = t("tour.progress",
    { n: _tourStep + 1, total: TOUR_STEPS.length });
  tip.querySelector("#tour-skip").textContent = t("tour.skip");
  tip.querySelector("#tour-next").textContent =
    (_tourStep === TOUR_STEPS.length - 1) ? t("tour.done") : t("tour.next");

  if (!step.selector) {
    spot.style.display = "none";
    tip.style.left = "50%";
    tip.style.top  = "50%";
    tip.style.right = "";
    tip.style.bottom = "";
    tip.style.transform = "translate(-50%, -50%)";
    return;
  }
  // v1.6.1-beta R2: switch to the step's tab so its card is visible
  // before measurement. Without this, getBoundingClientRect() returns
  // 0 height on display:none cards and the step gets skipped.
  if (step.tab && typeof window.activateSectionTab === "function") {
    // v2.7.0-beta.4: open the sub-page that holds the step's card.
    const target = document.querySelector(step.selector);
    const card = target && target.closest("section.card[data-sub]");
    window.activateSectionTab(step.tab, card ? card.dataset.sub : undefined);
  }
  const el = document.querySelector(step.selector);
  if (!el || el.getBoundingClientRect().height === 0) {
    // Element missing or hidden — skip optional steps; fail-soft on others.
    if (step.optional) { advanceTour(); return; }
    spot.style.display = "none";
    return;
  }
  // v1.2.4: expand a collapsed target card before measuring so the
  // spotlight lands on real content, not a 1-line header.
  const card = el.closest ? el.closest("section.card") : null;
  if (card && card.classList.contains("collapsed")) {
    card.classList.remove("collapsed");
  }
  // INSTANT scroll — not smooth. The pre-v1.2.4 tour scrolled with
  // behavior:"smooth" then measured after a fixed 320 ms timeout, but
  // smooth scroll routinely takes longer than that, so the rect we
  // measured was still at the pre-scroll position → spotlight +
  // tooltip both landed wrong. An instant scroll lets us measure on
  // the very next frame with a position that's already final.
  const STICKY_OFFSET = 110;   // sticky header (~53px) + tab row (~40px) + margin
  try {
    const y = el.getBoundingClientRect().top + window.scrollY - STICKY_OFFSET;
    window.scrollTo({ top: Math.max(0, y) });   // instant
  } catch (_) {}
  // Two rAFs: one for the scroll + expand reflow to apply, one to
  // measure the settled layout.
  requestAnimationFrame(() => requestAnimationFrame(() => {
    const r = el.getBoundingClientRect();
    const vw = window.innerWidth, vh = window.innerHeight;
    // Spotlight on the element, clamped to the viewport so a tall card
    // can't bleed the ring (and its bottom-edge math) off-screen.
    const sLeft = Math.max(4, r.left - 6);
    const sTop  = Math.max(4, r.top  - 6);
    const sW    = Math.min(r.width + 12, vw - sLeft - 4);
    const sH    = Math.min(r.height + 12, vh - sTop - 4);
    spot.style.display = "block";
    spot.style.left   = sLeft + "px";
    spot.style.top    = sTop  + "px";
    spot.style.width  = Math.max(40, sW) + "px";
    spot.style.height = Math.max(40, sH) + "px";

    // Tooltip placement: try each candidate slot in priority order,
    // pick the first that fits fully on-screen without covering the
    // spotlight's centre. Always clamped so it can never go off-screen
    // (the bug the user kept hitting on tall cards / late steps).
    const tipW = tip.offsetWidth  || 320;
    const tipH = tip.offsetHeight || 180;
    const gap  = 14;
    const spotRight = sLeft + parseFloat(spot.style.width);
    const spotBottom = sTop + parseFloat(spot.style.height);
    const clampLeft = (x) => Math.max(10, Math.min(vw - tipW - 10, x));
    const clampTop  = (y) => Math.max(10, Math.min(vh - tipH - 10, y));
    const candidates = [
      { x: spotRight + gap,        y: sTop },                 // right of spotlight
      { x: sLeft - tipW - gap,     y: sTop },                 // left of spotlight
      { x: sLeft,                  y: spotBottom + gap },     // below
      { x: sLeft,                  y: sTop - tipH - gap },    // above
    ];
    let placed = null;
    for (const c of candidates) {
      const fits = c.x >= 10 && c.x + tipW <= vw - 10
                && c.y >= 10 && c.y + tipH <= vh - 10;
      if (fits) { placed = c; break; }
    }
    // Fallback: pin to the bottom-right corner, fully clamped. This is
    // what catches the "spotlight fills the whole viewport" case (a
    // tall Background / Widgets card) where no side has room.
    if (!placed) placed = { x: vw - tipW - 16, y: vh - tipH - 16 };
    tip.style.transform = "";
    tip.style.right = ""; tip.style.bottom = "";
    tip.style.left = clampLeft(placed.x) + "px";
    tip.style.top  = clampTop(placed.y) + "px";
  }));
}

function advanceTour() {
  _tourStep++;
  if (_tourStep >= TOUR_STEPS.length) { dismissTour(); return; }
  _renderTourStep();
}

function dismissTour() {
  try { localStorage.setItem(TOUR_KEY, "1"); } catch (_) {}
  document.removeEventListener("keydown", _tourEscHandler);
  const ids = ["tour-overlay", "tour-spotlight", "tour-tooltip"];
  for (const id of ids) {
    const el = document.getElementById(id);
    if (el) el.remove();
  }
}

function maybeShowTour() {
  try {
    if (localStorage.getItem(TOUR_KEY)) return;
  } catch (_) { return; }   // privacy-mode browsers without localStorage
  if (document.getElementById("tour-overlay")) return;
  _tourStep = 0;
  // Wait one frame so first paint of the Configurator finishes
  // before the overlay darkens the screen.
  setTimeout(() => {
    _buildTourDom();
    _renderTourStep();
  }, 600);
}

function replayTour() {
  try { localStorage.removeItem(TOUR_KEY); } catch (_) {}
  if (document.getElementById("tour-overlay")) return;
  _tourStep = 0;
  _buildTourDom();
  _renderTourStep();
}

const _replayBtn = document.getElementById("header-replay-tour");
if (_replayBtn) _replayBtn.addEventListener("click", replayTour);

// ── First-run wizard ──────────────────────────────────────────────────
// Runs before the tour, and answers a different question. The tour says
// where things are; the wizard produces a finished wallpaper. Someone
// who closed the Configurator after the old tour had an explained blank
// screen, which is why "the wallpaper is black and I do not know why"
// kept coming back as a report.
//
// Three steps, each with an immediate visible effect and each skippable:
//   1. a Look   — applies a real bundle, so the screen stops being empty
//   2. a background — the single most visible setting there is
//   3. an offer to open the tour for the rest
//
// It writes the same TOUR_KEY the tour uses, so finishing or skipping
// the wizard means neither reappears on the next open.
const WIZ_KEY = "signalrgb.wizard_seen";

// The four Looks offered on step 1. Deliberately not all ten: a
// first-run choice with ten options is the same paralysis the tab
// layout had. These four span the obvious intents; the Looks card has
// the rest.
const WIZ_LOOK_IDS = ["minimal", "gaming", "cyberpunk", "music"];

let _wizStep = 0;
let _wizPick = { look: null, bg: null };

function _wizEl(id) { return document.getElementById(id); }

function wizardSteps() {
  const looks = WIZ_LOOK_IDS
    .map((id) => LOOK_BUNDLES.find((b) => b.id === id))
    .filter(Boolean);
  return [
    {
      key: "look",
      choices: looks.map((b) => ({
        id: b.id,
        name: b.nameKey ? t(b.nameKey) : b.name,
        desc: b.descKey ? t(b.descKey) : b.desc,
      })),
      onPick: (id) => { _wizPick.look = id; },
    },
    {
      key: "bg",
      // Populated from the library at render time — the bundle ships
      // images, but how many depends on what the user has added.
      choices: [],
      onPick: (id) => { _wizPick.bg = id; },
    },
    { key: "done", choices: [], onPick: () => {} },
  ];
}

function renderWizardStep() {
  const steps = wizardSteps();
  const step = steps[_wizStep];
  if (!step) return closeWizard(true);

  _wizEl("wiz-step-label").textContent =
    t("wizard.step", { n: _wizStep + 1, total: steps.length });
  _wizEl("wiz-title").textContent = t("wizard." + step.key + ".title");
  _wizEl("wiz-sub").textContent   = t("wizard." + step.key + ".body");
  _wizEl("wiz-progress").textContent =
    t("tour.progress", { n: _wizStep + 1, total: steps.length });
  _wizEl("wiz-skip").textContent  = t("wizard.skip");
  _wizEl("wiz-next").textContent  =
    (_wizStep === steps.length - 1) ? t("wizard.finish") : t("wizard.next");

  const grid = _wizEl("wiz-grid");
  grid.innerHTML = "";

  let choices = step.choices;
  if (step.key === "bg") {
    // Offer what the library actually holds, newest first, capped so
    // the panel stays one screenful.
    const items = (Array.isArray(libraryCatalogue) ? libraryCatalogue : []).slice(0, 6);
    choices = items.map((it) => ({
      id: it.id || it.path || it.name,
      name: it.name || it.title || "",
      desc: "",
      item: it,
    }));
  }

  if (!choices.length) {
    grid.style.display = "none";
  } else {
    grid.style.display = "";
    for (const c of choices) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "wiz-choice";
      if (_wizPick[step.key] === c.id) btn.classList.add("sel");
      const name = document.createElement("span");
      name.className = "wiz-choice-name";
      name.textContent = c.name;
      btn.appendChild(name);
      if (c.desc) {
        const d = document.createElement("span");
        d.className = "wiz-choice-desc";
        d.textContent = c.desc;
        btn.appendChild(d);
      }
      btn.addEventListener("click", () => {
        step.onPick(c.id);
        // Apply immediately. The point of the wizard is that each
        // answer changes the wallpaper while the user is looking at
        // it, rather than everything landing at the end.
        if (step.key === "look") {
          const bundle = LOOK_BUNDLES.find((b) => b.id === c.id);
          if (bundle) applyLookBundle(bundle, true);
        } else if (step.key === "bg" && c.item) {
          try { applyLibraryItem(c.item); } catch (_) {}
        }
        renderWizardStep();
      });
      grid.appendChild(btn);
    }
  }
}

function openWizard() {
  const ov = _wizEl("wiz-overlay");
  if (!ov) return;
  _wizStep = 0;
  _wizPick = { look: null, bg: null };
  ov.classList.add("show");
  renderWizardStep();
}

function closeWizard(alsoSuppressTour) {
  const ov = _wizEl("wiz-overlay");
  if (ov) ov.classList.remove("show");
  try {
    localStorage.setItem(WIZ_KEY, "1");
    // Finishing the wizard counts as onboarding done; the tour is
    // offered from its last step and by the header button.
    if (alsoSuppressTour) localStorage.setItem(TOUR_KEY, "1");
  } catch (_) {}
}

function maybeShowWizard() {
  try {
    if (localStorage.getItem(WIZ_KEY)) return false;
    // Someone who already used an older build has seen the tour; do
    // not greet them with a wizard on upgrade.
    if (localStorage.getItem(TOUR_KEY)) return false;
  } catch (_) { return false; }
  setTimeout(openWizard, 600);
  return true;
}

// Wire the wizard's two buttons once. "Skip" leaves immediately and
// suppresses the tour too — someone who dismissed one intro does not
// want the other one next.
{
  const _wizNext = document.getElementById("wiz-next");
  const _wizSkip = document.getElementById("wiz-skip");
  if (_wizNext) _wizNext.addEventListener("click", () => {
    const total = wizardSteps().length;
    if (_wizStep >= total - 1) {
      closeWizard(false);
      // The last step offers the tour; run it now that the overlay is
      // gone, otherwise the spotlight would measure a covered layout.
      try { localStorage.removeItem(TOUR_KEY); } catch (_) {}
      setTimeout(() => { try { replayTour(); } catch (_) {} }, 250);
      return;
    }
    _wizStep += 1;
    renderWizardStep();
  });
  if (_wizSkip) _wizSkip.addEventListener("click", () => closeWizard(true));
}

// Fire once when the first settings push arrives (so the screenCount
// and any overview thumbnails are in place when the tour highlights them).
let _tourTriedOnce = false;
function _tryFirstRunTour() {
  if (_tourTriedOnce) return;
  _tourTriedOnce = true;
  // The wizard takes precedence on a genuinely fresh install; the tour
  // is reachable from its final step and from the header button.
  if (maybeShowWizard()) return;
  maybeShowTour();
}
