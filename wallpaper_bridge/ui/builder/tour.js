// First-run tour.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// v1.2.2 — Builder first-run tour
//
// Same overlay + spotlight + tooltip mechanics as the Configurator tour.
// Steps walk the user through the Builder's monitor-wall-first flow:
// mode toggle → monitor setup summary → wall tiles → edit canvas →
// tools → save → apply.
//
// Triggered once per browser via `signalrgb.builder.tour_seen` flag.
// User can replay by clearing localStorage or via Help.
// ─────────────────────────────────────────────────────────────────────────────
const BUILDER_TOUR_KEY = "signalrgb.builder.tour_seen";
let _bTourStep = 0;
const BUILDER_TOUR_STEPS = [
  { selector: null,                   i18n: "welcome" },
  { selector: ".mode-pick",           i18n: "mode" },
  { selector: "#monitor-setup-list",  i18n: "setup",   optional: true },
  { selector: "#wall-canvas",         i18n: "wall" },
  { selector: ".canvas-area",         i18n: "canvas" },
  { selector: "#toolbox",             i18n: "tools" },
  // v2.2.0-beta wave 3: in-editor Apply button (split / stretch /
  // per-screen). Sits in the canvas toolbar — own tour stop so
  // users find it before scrolling to the right Apply Wall panel.
  { selector: "#canvas-apply-btn",    i18n: "canvas_apply", optional: true },
  { selector: "#files-panel",         i18n: "apply" },
  { selector: null,                   i18n: "done" },
];

function _bBuildTourDom() {
  if (document.getElementById("b-tour-overlay")) return;
  const overlay = document.createElement("div");
  overlay.id = "b-tour-overlay";
  overlay.className = "tour-overlay show";
  document.body.appendChild(overlay);
  const spot = document.createElement("div");
  spot.id = "b-tour-spotlight";
  spot.className = "tour-spotlight";
  spot.style.display = "none";
  document.body.appendChild(spot);
  const tip = document.createElement("div");
  tip.id = "b-tour-tooltip";
  tip.className = "tour-tooltip";
  tip.innerHTML =
    '<div class="tour-title"></div>' +
    '<div class="tour-body"></div>' +
    '<div class="tour-actions">' +
    '<button class="tour-btn" id="b-tour-skip"></button>' +
    '<span class="tour-progress"></span>' +
    '<button class="tour-btn primary" id="b-tour-next"></button>' +
    '</div>';
  document.body.appendChild(tip);
  tip.querySelector("#b-tour-skip").onclick = () => _bDismissTour();
  tip.querySelector("#b-tour-next").onclick = () => _bAdvanceTour();
  overlay.addEventListener("click", () => _bDismissTour());
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.getElementById("b-tour-overlay")) {
      _bDismissTour();
    }
  });
}

function _bRenderTourStep() {
  const step = BUILDER_TOUR_STEPS[_bTourStep];
  if (!step) { _bDismissTour(); return; }
  const spot = document.getElementById("b-tour-spotlight");
  const tip  = document.getElementById("b-tour-tooltip");
  if (!spot || !tip) return;
  tip.querySelector(".tour-title").textContent = t("tour." + step.i18n + ".title");
  tip.querySelector(".tour-body").textContent  = t("tour." + step.i18n + ".body");
  tip.querySelector(".tour-progress").textContent = t("tour.progress",
    { n: _bTourStep + 1, total: BUILDER_TOUR_STEPS.length });
  tip.querySelector("#b-tour-skip").textContent = t("tour.skip");
  tip.querySelector("#b-tour-next").textContent =
    (_bTourStep === BUILDER_TOUR_STEPS.length - 1) ? t("tour.done") : t("tour.next");

  if (!step.selector) {
    spot.style.display = "none";
    tip.style.left = "50%";
    tip.style.top  = "50%";
    tip.style.right = ""; tip.style.bottom = "";
    tip.style.transform = "translate(-50%, -50%)";
    return;
  }
  const el = document.querySelector(step.selector);
  if (!el || el.getBoundingClientRect().height === 0) {
    if (step.optional) { _bAdvanceTour(); return; }
  }
  if (el) {
    const r = el.getBoundingClientRect();
    spot.style.display = "block";
    spot.style.left   = (r.left   - 6) + "px";
    spot.style.top    = (r.top    - 6) + "px";
    spot.style.width  = (r.width  + 12) + "px";
    spot.style.height = (r.height + 12) + "px";
    // Position tooltip beside the spotlight, picking the side with
    // the most room so the tip doesn't escape the viewport.
    const tipW = 360, tipH = 180;
    let left = r.right + 12;
    if (left + tipW > window.innerWidth - 12) left = Math.max(12, r.left - tipW - 12);
    let top = Math.max(12, Math.min(window.innerHeight - tipH - 12, r.top));
    tip.style.left = left + "px";
    tip.style.top  = top + "px";
    tip.style.right = ""; tip.style.bottom = "";
    tip.style.transform = "";
  }
}
function _bAdvanceTour() {
  _bTourStep++;
  if (_bTourStep >= BUILDER_TOUR_STEPS.length) { _bDismissTour(); return; }
  _bRenderTourStep();
}
function _bDismissTour() {
  document.getElementById("b-tour-overlay")?.remove();
  document.getElementById("b-tour-spotlight")?.remove();
  document.getElementById("b-tour-tooltip")?.remove();
  try { localStorage.setItem(BUILDER_TOUR_KEY, "1"); } catch (_) {}
}
function startBuilderTour() {
  _bTourStep = 0;
  _bBuildTourDom();
  _bRenderTourStep();
}
window.startBuilderTour = startBuilderTour;   // for manual re-run
document.getElementById("tour-btn")?.addEventListener("click", startBuilderTour);

// Fire on first visit. Skipped if the user already dismissed it.
(function _bMaybeFireTour() {
  try {
    if (localStorage.getItem(BUILDER_TOUR_KEY) === "1") return;
  } catch (_) {}
  setTimeout(startBuilderTour, 500);
})();
