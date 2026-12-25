// Overview page, status chips, segmented controls.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// v2.7.0-beta.1: Übersicht (home dashboard) + status chips
//
// The landing page of the dashboard shell. It owns no settings: every
// tile and row is a shortcut into the card that does, so there is still
// exactly one control per setting. Data comes from what the page already
// has — the settings push (`settings`, `bridgeState`), the 5 s /health
// poll (`_lastHealth`) and the /config poll (`_lastConfigSnapshot`).
//
// The skeleton is built once; later renders only patch text, so the
// search field keeps its focus and caret across the 5 s polls.
// ─────────────────────────────────────────────────────────────────────────────
let _lastHealth = null;

const HD_ICONS = {
  overview: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M9 21V9"/>',
  search:   '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',
  widgets:  '<rect x="3" y="3" width="8" height="8" rx="1"/><rect x="13" y="3" width="8" height="5" rx="1"/><rect x="13" y="10" width="8" height="11" rx="1"/><rect x="3" y="13" width="8" height="8" rx="1"/>',
  effect:   '<path d="M12 2v20M4.9 6l14.2 12M19.1 6L4.9 18"/>',
  glow:     '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5"/>',
  pause:    '<rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/>',
  flow:     '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  monitor:  '<rect x="3" y="4" width="18" height="12" rx="1"/><path d="M8 20h8M12 16v4"/>',
  portrait: '<rect x="7" y="2" width="10" height="16" rx="1"/><path d="M9 22h6M12 18v4"/>',
  image:    '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 15l5-4 4 3 4-5 5 4"/>',
  preset:   '<path d="M5 4h14v17l-7-4-7 4z"/>',
  connect:  '<path d="M9 12h6"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="12" r="3"/>',
  play:     '<rect x="3" y="5" width="18" height="12" rx="1"/><path d="M10 9l4 2-4 2z"/>',
  chevron:  '<path d="M9 6l6 6-6 6"/>',
  check:    '<path d="M5 12l4 4 10-10"/>',
};
function _hdSvg(name, cls) {
  return '<svg class="' + (cls || "hd-ico") + '" viewBox="0 0 24 24" aria-hidden="true">' +
         HD_ICONS[name] + '</svg>';
}

// Jump to a card: switch to its tab, open it if collapsed, scroll it into
// view and flash it so the eye lands on the right place. `focusEl` is an
// element inside the card (a search hit) to scroll to instead.
function goToCard(cardId, focusEl) {
  const card = document.getElementById(cardId);
  if (!card) return;
  activateSectionTab(card.dataset.sectionTab || "appearance", card.dataset.sub);
  card.classList.remove("collapsed");
  requestAnimationFrame(() => {
    const target = focusEl && focusEl.offsetParent ? focusEl : card;
    target.scrollIntoView({ block: "start", behavior: "smooth" });
    const flash = focusEl && focusEl.offsetParent
      ? (focusEl.closest(".row, .check-row, details, label") || focusEl) : card;
    flash.classList.remove("hd-flash");
    void flash.offsetWidth;
    flash.classList.add("hd-flash");
  });
}

function _hdBuildSkeleton(dash) {
  dash.innerHTML =
    '<section class="hd-col">' +
      '<h2 class="hd-h">' + _hdSvg("overview") + '<span data-i18n="tab.home"></span></h2>' +
      '<div class="hd-card hd-look">' +
        '<div class="hd-look-head"><span data-i18n="home.backgrounds"></span></div>' +
        '<div class="hd-thumbs" id="hd-thumbs"></div>' +
        '<label class="hd-search">' + _hdSvg("search") +
          '<input type="search" id="hd-search" autocomplete="off" data-i18n-placeholder="home.search"></label>' +
        '<div class="hd-search-results" id="hd-search-results"></div>' +
      '</div>' +
      '<h2 class="hd-h"><span data-i18n="home.summaries"></span><span class="hd-sub" id="hd-sum-screen"></span></h2>' +
      '<div class="hd-tiles" id="hd-tiles"></div>' +
      '<h2 class="hd-h">' + _hdSvg("flow") + '<span data-i18n="home.flow"></span></h2>' +
      '<div class="hd-card hd-flow" id="hd-flow"></div>' +
    '</section>' +
    '<section class="hd-col">' +
      '<h2 class="hd-h" data-i18n="home.screens"></h2>' +
      '<div class="hd-list" id="hd-screens"></div>' +
      '<h2 class="hd-h" data-i18n="home.areas"></h2>' +
      '<div class="hd-list" id="hd-areas"></div>' +
    '</section>' +
    '<section class="hd-col">' +
      '<h2 class="hd-h">' + _hdSvg("play") + '<span data-i18n="home.preview"></span></h2>' +
      '<div class="hd-card hd-preview">' +
        '<p class="hd-sub" data-i18n="home.preview_hint"></p>' +
        '<button type="button" class="btn primary" id="hd-preview-open" data-i18n="home.preview_open"></button>' +
        '<div class="hd-sub hd-ql-head" data-i18n="home.quick_looks"></div>' +
        '<div class="hd-looks" id="hd-looks"></div>' +
      '</div>' +
    '</section>';
  dash.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  const search = dash.querySelector("#hd-search");
  search.placeholder = t("home.search");
  let timer = null;
  search.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => _hdSearch(search.value), 100);
  });
  search.addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    const first = dash.querySelector("#hd-search-results button");
    if (first) first.click();
  });
  dash.querySelector("#hd-preview-open").addEventListener("click", () => {
    const b = document.getElementById("header-toggle-preview");
    if (b) b.click();
  });
  const looks = dash.querySelector("#hd-looks");
  for (const bundle of LOOK_BUNDLES) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "hd-look-btn";
    const sw = document.createElement("span");
    sw.className = "hd-look-swatch";
    sw.style.background = bundle.tint || "var(--panel-2)";
    const name = document.createElement("span");
    if (bundle.nameKey) name.setAttribute("data-i18n", bundle.nameKey);
    name.textContent = bundle.nameKey ? t(bundle.nameKey) : bundle.name;
    b.append(sw, name);
    b.addEventListener("click", () => applyLookBundle(bundle));
    looks.appendChild(b);
  }
}

// Settings search over the cards' own labels. Built on demand from the
// DOM, so a card added later is searchable without a list to maintain.
function _hdSearchIndex() {
  const out = [];
  document.querySelectorAll("main section.card[id]").forEach((card) => {
    const h2 = card.querySelector("header.section-head h2");
    const cardTitle = h2 ? h2.textContent.trim() : card.id;
    out.push({ text: cardTitle, card: card.id, el: null, cardTitle });
    card.querySelectorAll(".row > label, .check-row > label, h3, summary, .row .lbl, label[for]").forEach((el) => {
      const text = (el.textContent || "").replace(/\s+/g, " ").trim();
      if (text && text.length < 80) out.push({ text, card: card.id, el, cardTitle });
    });
  });
  return out;
}
function _hdSearch(q) {
  const box = document.getElementById("hd-search-results");
  if (!box) return;
  box.innerHTML = "";
  q = (q || "").trim().toLowerCase();
  if (q.length < 2) return;
  const seen = new Set();
  const hits = _hdSearchIndex().filter((it) => {
    if (!it.text.toLowerCase().includes(q)) return false;
    const k = it.card + "|" + it.text;
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  }).slice(0, 6);
  if (!hits.length) {
    const p = document.createElement("div");
    p.className = "hd-sub";
    p.textContent = t("home.search_none", { q });
    box.appendChild(p);
    return;
  }
  for (const h of hits) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "hd-hit";
    const main = document.createElement("span");
    main.textContent = h.text;
    const where = document.createElement("span");
    where.className = "hd-sub";
    where.textContent = h.el ? h.cardTitle : t("tab." + (document.getElementById(h.card).dataset.sectionTab || "appearance"));
    b.append(main, where);
    b.addEventListener("click", () => goToCard(h.card, h.el));
    box.appendChild(b);
  }
}

function _hdRow(icon, title, sub, onClick, trailing) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "hd-row";
  b.innerHTML = _hdSvg(icon) +
    '<span class="hd-row-text"><span class="hd-row-title"></span><span class="hd-sub"></span></span>' +
    (trailing || _hdSvg("chevron", "hd-chev"));
  b.querySelector(".hd-row-title").textContent = title;
  b.querySelector(".hd-sub").textContent = sub || "";
  b.addEventListener("click", onClick);
  return b;
}
function _hdTile(icon, tone, label, onClick) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "hd-tile hd-tone-" + tone;
  b.innerHTML = _hdSvg(icon, "hd-tile-ico") + '<span></span>';
  b.querySelector("span").textContent = label;
  b.addEventListener("click", onClick);
  return b;
}
function _hdBaseName(p) {
  const s = String(p || "").replace(/[?#].*$/, "");
  const name = s.split(/[\\/]/).pop() || "";
  const base = decodeURIComponent(name).replace(/\.(webp|png|jpe?g|gif|mp4|webm)$/i, "")
    .replace(/\.4k$/i, "");
  // Uploads are stored as screen-<n>-<timestamp>; that name means
  // nothing to the user.
  return /^screen-\d+-\d+$/.test(base) ? t("home.own_image") : base;
}
function _hdThumbUrl(p) {
  if (!p) return "";
  p = String(p).trim();
  if (/^(https?:|data:|\/)/i.test(p)) return p;
  return "/image?path=" + encodeURIComponent(p.replace(/^file:\/{2,3}/i, ""));
}
function _hdEffectName(key) {
  return key[0].toUpperCase() + key.slice(1);
}

function renderHomeDashboard() {
  const dash = document.getElementById("home-dash");
  if (!dash || !document.body.classList.contains("on-home")) return;
  if (!dash.firstChild) _hdBuildSkeleton(dash);
  const s = settings || {};

  // v2.7.0-beta.3: one thumbnail per screen. beta.1 showed only the
  // active screen, so the overview looked like a single-monitor setup —
  // reported as "im overview nur ein bildschirm zu sehen, immer das
  // screen was zuletzt angeklickt wurde". The active screen reads the
  // live push (`settings`), the others the 5 s /config poll; patched in
  // place so the images do not flicker on every poll.
  const thumbs = dash.querySelector("#hd-thumbs");
  const snapScreens = (_lastConfigSnapshot && _lastConfigSnapshot.screens) || [];
  const nThumbs = Math.max(1, screenCount || 1);
  thumbs.classList.toggle("multi", nThumbs > 1);
  for (let i = 0; i < nThumbs; i++) {
    let b = thumbs.children[i];
    if (!b) {
      b = document.createElement("button");
      b.type = "button";
      b.className = "hd-look-thumb";
      b.innerHTML = '<span class="hd-look-screen"></span><span class="hd-look-name"></span>';
      b.addEventListener("click", () => {
        switchScreen(i);
        goToCard("card-bg");
      });
      thumbs.appendChild(b);
    }
    const cs = i === activeScreen ? s : (snapScreens[i] || {});
    const src = Number.isInteger(cs.mirrorOf)
      ? (cs.mirrorOf === activeScreen ? s : (snapScreens[cs.mirrorOf] || {}))
      : cs;
    const url = _hdThumbUrl(src.bgImage);
    const bg = url ? "url(\"" + url + "\")" : "";
    if (b.style.backgroundImage !== bg) b.style.backgroundImage = bg;
    b.classList.toggle("active", nThumbs > 1 && i === activeScreen);
    b.querySelector(".hd-look-screen").textContent = t("home.screen_n", { n: i + 1 });
    b.querySelector(".hd-look-name").textContent = Number.isInteger(cs.mirrorOf)
      ? t("home.screen_mirror", { n: cs.mirrorOf + 1 })
      : (src.bgImage ? _hdBaseName(src.bgImage) : t("home.no_bg"));
  }
  while (thumbs.children.length > nThumbs) thumbs.lastChild.remove();
  // Summaries below are per screen; say which one.
  dash.querySelector("#hd-sum-screen").textContent = nThumbs > 1
    ? t("home.screen_n", { n: activeScreen + 1 }) : "";
  dash.querySelector("#hd-search").placeholder = t("home.search");

  // Summaries: each tile opens the card that owns the value.
  const tiles = dash.querySelector("#hd-tiles");
  tiles.innerHTML = "";
  const nWidgets = Array.isArray(s.widgets) ? s.widgets.length : 0;
  const eff = s.ambientEffect && s.ambientEffect !== "off" ? s.ambientEffect : "";
  const glowOn = s.showBars !== false;
  const fsPause = !!(bridgeState && bridgeState.fullscreenPause);
  tiles.append(
    _hdTile("widgets", nWidgets ? "accent" : "dim", t("home.widgets_n", { n: nWidgets }), () => goToCard("card-widgets")),
    _hdTile("effect", eff ? "blue" : "dim", eff ? t("home.effect", { name: _hdEffectName(eff) }) : t("home.effect_off"), () => goToCard("card-effects")),
    _hdTile("glow", glowOn ? "yellow" : "dim", glowOn ? t("home.glow", { n: s.glowStrength ?? 100 }) : t("home.glow_off"), () => goToCard("card-glow")),
    _hdTile("pause", fsPause ? "accent" : "dim", t(fsPause ? "home.fs_on" : "home.fs_off"), () => goToCard("card-system", document.getElementById("sys-fullscreen-pause"))),
  );

  // Data flow: SignalRGB -> bridge -> wallpaper pages, from /health.
  const h = _lastHealth || {};
  const fpsList = (h.fps_per_screen || []).filter((v) => v > 0);
  const fps = fpsList.length ? Math.round(Math.max(...fpsList)) : 0;
  const srgbOk = !!(h.signalrgb_running || h.glimmer_running) && !!h.frames_arriving;
  const pagesOk = (h.pages_connected || 0) > 0;
  const flow = dash.querySelector("#hd-flow");
  flow.innerHTML =
    '<div class="hd-node ' + (srgbOk ? "ok" : "off") + '"><span class="hd-ring"></span><span class="hd-sub"></span></div>' +
    '<span class="hd-link ' + (srgbOk ? "ok" : "off") + '"></span>' +
    '<div class="hd-node accent"><span class="hd-ring"></span><span class="hd-sub"></span></div>' +
    '<span class="hd-link ' + (pagesOk ? "ok" : "off") + '"></span>' +
    '<div class="hd-node ' + (pagesOk ? "ok" : "off") + '"><span class="hd-ring"></span><span class="hd-sub"></span></div>';
  const rings = flow.querySelectorAll(".hd-ring");
  const subs = flow.querySelectorAll(".hd-sub");
  rings[0].textContent = fps ? fps + " fps" : "—";
  subs[0].textContent = t("chip." + colourSender(h));
  rings[1].textContent = "v" + String((bridgeState && bridgeState.appVersion) || "").split("-")[0];
  subs[1].textContent = t("home.flow_bridge");
  rings[2].textContent = (h.pages_connected || 0) + " / " + (h.screen_count || screenCount || 1);
  subs[2].textContent = t("home.flow_pages");

  // Screens.
  const list = dash.querySelector("#hd-screens");
  list.innerHTML = "";
  const cfgScreens = (_lastConfigSnapshot && _lastConfigSnapshot.screens) || [];
  for (let i = 0; i < (screenCount || 1); i++) {
    const cs = cfgScreens[i] || {};
    const bits = [];
    if (cs.viewportW > 0 && cs.viewportH > 0) bits.push(cs.viewportW + " × " + cs.viewportH);
    if (Number.isInteger(cs.mirrorOf)) bits.push(t("home.screen_mirror", { n: cs.mirrorOf + 1 }));
    const pages = (h.pages_per_screen || [])[i] || 0;
    const sFps = Math.round((h.fps_per_screen || [])[i] || 0);
    if (!pages && _lastHealth) bits.push(t("home.screen_no_page"));
    else if (sFps) bits.push(sFps + " fps");
    const portrait = cs.viewportH > cs.viewportW;
    const dot = '<span class="hd-dot ' + (pages ? "ok" : "off") + '"></span>';
    list.appendChild(_hdRow(portrait ? "portrait" : "monitor", t("home.screen_n", { n: i + 1 }), bits.join(" · "), () => {
      switchScreen(i);
      activateSectionTab("appearance");
    }, dot));
  }

  // Areas: the cards, with their current value as the subtitle.
  const areas = dash.querySelector("#hd-areas");
  areas.innerHTML = "";
  const layout = String(s.barLayout || "").replace(/^lay-/, "");
  const glowSub = glowOn
    ? [t("home.glow", { n: s.glowStrength ?? 100 }), layout ? _hdEffectName(layout) : ""].filter(Boolean).join(" · ")
    : t("home.glow_off");
  const widgetNames = (s.widgets || []).map((w) => {
    const def = WIDGET_CATALOG[w.type];
    return def ? _widgetLabel(def) : w.type;
  });
  const bs = bridgeState || {};
  const onOff = (o) => t(o && o.enabled ? "chip.on" : "chip.off");
  areas.append(
    _hdRow("image", t("home.area.bg"), s.bgImage ? _hdBaseName(s.bgImage) : t("home.no_bg"), () => goToCard("card-bg")),
    _hdRow("glow", t("home.area.glow"), glowSub, () => goToCard("card-glow")),
    _hdRow("effect", t("home.area.effects"), eff ? _hdEffectName(eff) : t("home.effect_off"), () => goToCard("card-effects")),
    _hdRow("widgets", t("home.area.widgets"), widgetNames.join(" · "), () => goToCard("card-widgets")),
    _hdRow("preset", t("home.area.presets"), "", () => goToCard("card-presets")),
    _hdRow("connect", t("home.area.connect"),
      "OpenRGB " + onOff(bs.openrgbOutput) + " · sACN " + onOff(bs.sacnOutput) + " · MQTT " + onOff(bs.mqttBridge),
      () => goToCard("card-integrations")),
  );
}

// Which app the colours come from. While nothing arrives, the one that
// is running; SignalRGB if neither is.
function colourSender(h) {
  if (h.colour_sender) return h.colour_sender;
  return h.glimmer_running && !h.signalrgb_running ? "glimmer" : "signalrgb";
}

// Status chips under the top bar, for the
// things that decide whether anything shows on the desktop at all.
function renderStatusChips() {
  const box = document.getElementById("status-chips");
  if (!box) return;
  const h = _lastHealth;
  const bs = bridgeState || {};
  const chips = [];
  if (h && h.available !== false) {
    const fpsList = (h.fps_per_screen || []).filter((v) => v > 0);
    const fps = fpsList.length ? Math.round(Math.max(...fpsList)) : 0;
    let state = "off", val = t("chip.not_running");
    if (h.paused) { state = "warn"; val = t("chip.paused"); }
    else if (h.fullscreen_anywhere && !h.frames_arriving) { state = "warn"; val = t("chip.fullscreen"); }
    else if ((h.signalrgb_running || h.glimmer_running) && h.frames_arriving) { state = "ok"; val = t("chip.sending", { fps }); }
    else if (h.signalrgb_running || h.glimmer_running) { state = "warn"; val = t("chip.idle"); }
    chips.push({ state, label: t("chip." + colourSender(h)), val });
    chips.push({ state: h.pages_connected > 0 ? "ok" : "off", label: t("chip.pages"),
                 val: t("chip.pages_n", { n: h.pages_connected || 0 }) });
    if (h.signalrgb_sensors_state === "online") {
      chips.push({ state: "ok", label: t("chip.sensors"),
                   val: t("chip.sensors_n", { n: h.signalrgb_sensors_count || 0, app: "SignalRGB" }) });
    } else if (h.glimmer_sensors_count > 0) {
      chips.push({ state: "ok", label: t("chip.sensors"),
                   val: t("chip.sensors_n", { n: h.glimmer_sensors_count, app: "Glimmer" }) });
    }
  }
  if (bs.autostartSupported) {
    chips.push({ state: bs.autostart ? "ok" : "off", label: t("chip.autostart"),
                 val: t(bs.autostart ? "chip.on" : "chip.off"),
                 go: () => goToCard("card-system", document.getElementById("sys-autostart")) });
  }
  const sig = JSON.stringify(chips.map((c) => [c.state, c.label, c.val]));
  if (box.dataset.sig === sig) return;
  box.dataset.sig = sig;
  box.innerHTML = "";
  for (const c of chips) {
    const el = document.createElement(c.go ? "button" : "span");
    if (c.go) { el.type = "button"; el.addEventListener("click", c.go); }
    el.className = "chip chip-" + c.state;
    el.innerHTML = '<span class="chip-dot"></span><span class="chip-text"><span class="chip-label"></span><span class="chip-val"></span></span>';
    el.querySelector(".chip-label").textContent = c.label;
    el.querySelector(".chip-val").textContent = c.val;
    box.appendChild(el);
  }
}

function renderSideVersion() {
  const el = document.getElementById("side-version");
  if (!el) return;
  const v = (bridgeState && bridgeState.appVersion) || "";
  el.innerHTML = '<span class="side-ver-badge"></span><span class="side-ver-text"><span></span><span class="hd-sub"></span></span>';
  el.querySelector(".side-ver-badge").textContent = v ? v.split(".").slice(0, 2).join(".") : "–";
  el.querySelector(".side-ver-text > span").textContent = v ? t("side.version", { v }) : "";
  el.querySelector(".side-ver-text .hd-sub").textContent = t("side.port", { p: location.port || 17320 });
}

document.addEventListener("DOMContentLoaded", () => {
  const homeBtn = document.getElementById("home-tab");
  if (homeBtn) homeBtn.addEventListener("click", () => activateSectionTab("home"));
});

// ─────────────────────────────────────────────────────────────────────────────
// v2.7.0-beta.2: segmented controls for short selects
//
// The <select> stays the source of truth — its existing change listener
// still sends the setting, and renderAll() still writes select.value.
// The segment row only mirrors it: a click sets the value and fires
// `change`, and syncSegments() re-reads value, labels (they follow the
// language) and disabled state after every render.
// ─────────────────────────────────────────────────────────────────────────────
const SEGMENTED_SELECTS = [
  "grid-renderer", "glass-quality", "frame-rate", "effect-quality",
  "audioglow-mode", "sys-language", "sacn-destination", "sys-sensor-mode",
];
function _segLabel(text) {
  // "Balanced (30 Hz)" -> "Balanced"; the full text stays as the title.
  return (text || "").replace(/\s+[(—–].*$/, "").trim() || text;
}
function buildSegments() {
  for (const id of SEGMENTED_SELECTS) {
    const sel = document.getElementById(id);
    if (!sel || sel._seg) continue;
    const seg = document.createElement("div");
    seg.className = "seg";
    seg.setAttribute("role", "radiogroup");
    const lbl = sel.id ? document.querySelector('label[for="' + sel.id + '"]') : null;
    if (lbl) seg.setAttribute("aria-label", lbl.textContent.trim());
    sel.after(seg);
    sel.classList.add("seg-source");
    sel._seg = seg;
    sel.addEventListener("change", syncSegments);
  }
  syncSegments();
}
function syncSegments() {
  for (const id of SEGMENTED_SELECTS) {
    const sel = document.getElementById(id);
    if (!sel || !sel._seg) continue;
    const seg = sel._seg;
    const opts = [...sel.options];
    if (seg.children.length !== opts.length) {
      seg.innerHTML = "";
      for (const o of opts) {
        const b = document.createElement("button");
        b.type = "button";
        b.setAttribute("role", "radio");
        b.addEventListener("click", () => {
          if (sel.value === o.value) return;
          sel.value = o.value;
          sel.dispatchEvent(new Event("change", { bubbles: true }));
        });
        seg.appendChild(b);
      }
    }
    opts.forEach((o, i) => {
      const b = seg.children[i];
      const on = o.value === sel.value;
      b.textContent = _segLabel(o.textContent);
      b.title = o.textContent;
      b.classList.toggle("on", on);
      b.setAttribute("aria-checked", on ? "true" : "false");
      b.disabled = sel.disabled || o.disabled;
    });
  }
}
buildSegments();

// v1.2.1: Per-screen settings trigger button. Sits between the tab
// row and the screen-count picker. Clicking opens #screen-popover
// anchored under the trigger; popover contains the mirror picker
// and the Reset-this-screen button. Replaces the full-width
// mirror-bar that the older betas put under the tab row.
// v1.2.13: shared trigger fully retired in v1.2.10; the dangling
// comment + els.screenPopoverTrigger reference were removed in the
// cleanup pass.

// Right-aligned screen-count picker. Replaces the legacy Tk dialog's
// "Number of screens" knob — sends `bridge-setting-update screenCount`
// over the active WS, which the bridge persists + broadcasts so every
// open Configurator tab stays in sync.
(function buildScreenCountPicker() {
  const wrap = document.createElement("div");
  wrap.className = "screencount-pick screencount-pick-in-header";
  wrap.id = "screencount-pick";
  const lbl = document.createElement("span");
  lbl.className = "lbl";
  lbl.dataset.i18n = "bridge.screens";
  lbl.textContent = "Screens:";
  wrap.appendChild(lbl);
  for (let n = 1; n <= N_SCREENS; n++) {
    const b = document.createElement("button");
    b.className = "sc-btn";
    b.dataset.n = String(n);
    b.textContent = String(n);
    b.addEventListener("click", () => setScreenCount(n));
    wrap.appendChild(b);
  }
  // v2.3.0-beta.1: docked in the header next to the preview / tour
  // / builder actions instead of into the tab strip. The
  // <span id="header-screencount-anchor"> placeholder up in the
  // header DOM is where we insert; we replace it with our picker so
  // the order in the header bar matches the markup.
  const anchor = document.getElementById("header-screencount-anchor");
  if (anchor && anchor.parentNode) {
    anchor.parentNode.insertBefore(wrap, anchor);
    anchor.remove();
  } else {
    // Defensive: if the anchor isn't there (older configurator.html
    // shipped without it) fall back to the legacy tab-strip slot so
    // the picker is still visible.
    els.tabs.appendChild(wrap);
  }
  els.scPick = wrap;
  // v2.2.0-beta: also mirror the picker into the System tab card so
  // the user can change screen count from there now that the top
  // toolbar version is hidden.
  document.addEventListener("DOMContentLoaded", () => {
    const host = document.getElementById("screencount-host");
    if (!host) return;
    const sysWrap = document.createElement("div");
    sysWrap.className = "screencount-pick screencount-pick-in-card";
    for (let n = 1; n <= N_SCREENS; n++) {
      const b = document.createElement("button");
      b.className = "sc-btn";
      b.dataset.n = String(n);
      b.textContent = String(n);
      b.addEventListener("click", () => setScreenCount(n));
      sysWrap.appendChild(b);
    }
    host.appendChild(sysWrap);
    els.scPickInCard = sysWrap;
  });
})();

function setScreenCount(n) {
  if (!isFinite(n) || n < 1 || n > N_SCREENS) return;
  // Optimistic local apply so the picker doesn't lag behind the click.
  applyScreenCount(n);
  sendCmd({ type: "bridge-setting-update", key: "screenCount", value: n });
}

function applyScreenCount(n) {
  n = parseInt(n, 10);
  if (!isFinite(n) || n < 1 || n > N_SCREENS) return;
  screenCount = n;
  document.querySelectorAll(".sc-btn").forEach((b) => {
    b.classList.toggle("active", parseInt(b.dataset.n, 10) === n);
  });
  // Hide tabs for screens beyond the active count entirely (CSS
  // display:none). Matches the SignalRGB plugin's actual device
  // list — no visual clutter for screens that don't exist.
  document.querySelectorAll(".tab").forEach((t) => {
    const idx = parseInt(t.dataset.screen, 10);
    t.classList.toggle("inactive", idx >= n);
  });
  // v1.2.10: per-tab settings gears hide alongside their tabs so the
  // row stays in sync with the active screenCount.
  document.querySelectorAll(".tab-gear").forEach((g) => {
    const idx = parseInt(g.dataset.screen, 10);
    g.classList.toggle("inactive", idx >= n);
  });
  // If the currently active tab just got hidden (user lowered the
  // screen count), fall back to Screen 1 so the UI doesn't show stale
  // settings for an inactive screen.
  if (activeScreen >= n) switchScreen(0);
  // Apply-to-all only makes sense with 2+ screens — re-evaluate.
  if (typeof updateApplyAllVisibility === "function") updateApplyAllVisibility();
  if (typeof renderMirrorBar === "function") renderMirrorBar();
}

function switchScreen(n) {
  if (n === activeScreen) return;
  activeScreen = n;
  document.querySelectorAll(".tab").forEach((t) => {
    t.classList.toggle("active", parseInt(t.dataset.screen, 10) === n);
  });
  document.querySelectorAll(".overview-thumb").forEach((el) => {
    el.classList.toggle("active", parseInt(el.dataset.screen, 10) === n);
  });
  if (ws) { try { ws.close(); } catch (_) {} ws = null; }
  connect();
  // Re-source the live-preview iframe so it points at the newly
  // active screen's wallpaper page.
  if (typeof refreshLivePreview === "function") refreshLivePreview();
  // v2.2.0-beta: keep the per-tab mini layout toolbar highlight in
  // sync with the freshly-selected screen.
  if (typeof renderMonitorSetupPopover === "function") {
    renderMonitorSetupPopover();
  }
}
