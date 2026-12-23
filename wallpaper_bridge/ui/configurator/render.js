// Profiles, renderAll(), start-up. Loaded last.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Render — pull settings into the form controls.
// ─────────────────────────────────────────────────────────────────────────────
// Per-app profile rules. Synced from the bridge's settings push
// `msg.profiles` (top-level alongside `msg.data`), edited via the
// `profile-add/update/remove` WS commands. The list is global across
// screens — same rules drive all tabs.
let profilesList = [];

function renderProfilesCard() {
  const wrap = els.profileList;
  if (!wrap) return;
  wrap.innerHTML = "";
  if (!profilesList.length) {
    const empty = document.createElement("div");
    empty.className = "profile-empty";
    empty.dataset.i18n = "profiles.empty";
    empty.textContent = t("profiles.empty");
    wrap.appendChild(empty);
    return;
  }
  for (const rule of profilesList) {
    const row = document.createElement("div");
    row.className = "profile-row" + (rule.enabled ? "" : " disabled");

    const enable = document.createElement("input");
    enable.type = "checkbox";
    enable.checked = !!rule.enabled;
    enable.addEventListener("change", () =>
      sendCmd({ type: "profile-update", id: rule.id, enabled: enable.checked }));
    row.appendChild(enable);

    const exeIn = document.createElement("input");
    exeIn.type = "text";
    exeIn.value = rule.exe || "";
    exeIn.placeholder = t("profiles.exe");
    exeIn.addEventListener("change", () =>
      sendCmd({ type: "profile-update", id: rule.id, exe: exeIn.value }));
    row.appendChild(exeIn);

    const labelIn = document.createElement("input");
    labelIn.type = "text";
    labelIn.value = rule.label || "";
    labelIn.placeholder = t("profiles.label_ph");
    labelIn.style.maxWidth = "120px";
    labelIn.addEventListener("change", () =>
      sendCmd({ type: "profile-update", id: rule.id, label: labelIn.value }));
    row.appendChild(labelIn);

    const screenSel = document.createElement("select");
    {
      const optAll = document.createElement("option");
      optAll.value = "";
      optAll.textContent = t("profiles.screen_all");
      screenSel.appendChild(optAll);
      for (let i = 0; i < (screenCount || 1); i++) {
        const o = document.createElement("option");
        o.value = String(i);
        o.textContent = t("profiles.screen_n", { n: i + 1 });
        screenSel.appendChild(o);
      }
      screenSel.value = (rule.screen == null) ? "" : String(rule.screen);
    }
    screenSel.addEventListener("change", () =>
      sendCmd({ type: "profile-update", id: rule.id,
                screen: screenSel.value === "" ? null : parseInt(screenSel.value, 10) }));
    row.appendChild(screenSel);

    const slotSel = document.createElement("select");
    for (let i = 0; i < 4; i++) {
      const o = document.createElement("option");
      o.value = String(i);
      o.textContent = t("profiles.slot", { n: i + 1 });
      slotSel.appendChild(o);
    }
    slotSel.value = String(rule.presetSlot || 0);
    slotSel.addEventListener("change", () =>
      sendCmd({ type: "profile-update", id: rule.id,
                presetSlot: parseInt(slotSel.value, 10) }));
    row.appendChild(slotSel);

    const del = document.createElement("button");
    del.type = "button";
    del.className = "danger";
    del.textContent = "×";
    del.title = "Remove";
    del.addEventListener("click", () => {
      if (!confirm(t("profiles.remove_confirm", { exe: rule.exe || "?" }))) return;
      sendCmd({ type: "profile-remove", id: rule.id });
    });
    row.appendChild(del);

    wrap.appendChild(row);
  }
}

if (els.profileAddBtn) {
  els.profileAddBtn.addEventListener("click", () => {
    sendCmd({ type: "profile-add",
              exe: "example.exe",
              label: "",
              screen: null,
              presetSlot: 0 });
  });
}

function renderAll() {
  // Mirror state first — the cards-disabled class on <main> gates
  // interactive controls everywhere else, so we want it in place before
  // the per-section render functions touch anything.
  renderMirrorBar();
  renderProfilesCard();
  // Presets (rendered first because they live above Background in the UI)
  renderPresets();
  // Background
  els.bgImage.value = settings.bgImage || "";
  els.bgFit.value   = settings.bgFit   || "cover";
  if (els.bgTileScale) {
    const scale = settings.bgTileScale ?? 100;
    els.bgTileScale.value = String(scale);
    els.bgTileScaleVal.textContent = scale + " %";
  }
  updateBgTileScaleVisibility();
  if (els.widgetTileStyle) {
    els.widgetTileStyle.value = settings.widgetTileStyle || "off";
  }
  if (els.widgetTheme) {
    els.widgetTheme.value = settings.widgetTheme || "default";
    if (typeof window._refreshThemeSwatchActive === "function") {
      window._refreshThemeSwatchActive();
    }
  }
  // v2.3.5-beta: mouse-effect tiles reflect the persisted set.
  // Pre-v2.3.5-beta this was a row of `.mousefx-cb` checkboxes;
  // the new tiles toggle a `.active` class instead.
  // v2.3.9-beta: scoped to `#mousefx-tiles` so the pixelfx grid
  // (which also uses .fx-tile) keeps its own active state.
  {
    const wanted = new Set(
      Array.isArray(settings.mouseEffects) ? settings.mouseEffects : []);
    for (const tile of document.querySelectorAll("#mousefx-tiles .fx-tile")) {
      tile.classList.toggle("active", wanted.has(tile.dataset.fx));
    }
  }
  els.bgDim.value   = String(settings.bgDim ?? 0);
  els.bgDimVal.textContent = (settings.bgDim ?? 0) + " %";
  els.bgDebug.checked = !!settings.showStatus;
  els.ambientMode.checked = !!settings.ambientMode;
  // Offered only while there is something to go back to.
  if (els.looksUndo) els.looksUndo.disabled = !settings.lookUndo;
  _syncAmbientModeChrome();
  renderCycleBar();
  // Glow
  els.glowBars.checked   = settings.showBars !== false;
  els.glowLayout.value   = settings.barLayout || "lay-grid";
  // v2.4.7: canvas-prescale removed — measured no benefit, so a stored
  // value from beta.6 falls back to plain canvas rather than to DOM.
  els.gridRenderer.value =
    settings.gridRenderer === "dom" ? "dom" : "canvas";
  {
    const gq = settings.glassQuality;
    els.glassQuality.value = (gq === "low" || gq === "high") ? gq : "medium";
  }
  {
    // v1.2.12: frame-rate dropdown reads the per-screen cap. Snap to
    // the nearest offered bucket (20/30/60) if the persisted value is
    // something custom.
    const fr = parseInt(settings.frameRate, 10);
    const snapped = (fr === 20 || fr === 30 || fr === 60) ? fr : 30;
    els.frameRate.value = String(snapped);
  }
  els.glowStrength.value = String(settings.glowStrength ?? 100);
  els.glowStrengthVal.textContent = (settings.glowStrength ?? 100) + " %";
  els.glowBrightness.value = String(settings.glowBrightness ?? 100);
  els.glowBrightnessVal.textContent = (settings.glowBrightness ?? 100) + " %";
  els.gridBlur.value     = String(settings.gridBlur ?? 30);
  els.gridBlurVal.textContent     = (settings.gridBlur ?? 30) + " px";
  els.stripesBlur.value  = String(settings.stripesBlur ?? 60);
  els.stripesBlurVal.textContent  = (settings.stripesBlur ?? 60) + " px";
  els.barHeight.value    = String(settings.barHeight ?? 38);
  els.barHeightVal.textContent    = (settings.barHeight ?? 38) + " %";
  els.barWidth.value     = String(settings.barWidth ?? 14);
  els.barWidthVal.textContent     = ((settings.barWidth ?? 14) / 10).toFixed(1) + " %";
  // Effects
  const ambient = settings.ambientEffect || "off";
  els.ambientTiles.querySelectorAll(".ambient-tile").forEach((t) => {
    t.classList.toggle("active", t.dataset.preset === ambient);
  });
  els.ambientTint.checked = !!settings.ambientTint;
  if (els.ambientWeatherReactive) {
    els.ambientWeatherReactive.checked = !!settings.weatherReactiveAmbient;
  }
  els.ambientDensity.value = String(settings.ambientDensity ?? 60);
  els.ambientDensityVal.textContent = String(settings.ambientDensity ?? 60);
  if (els.effectQuality) {
    const q = settings.effectQuality;
    els.effectQuality.value = (q === "balanced" || q === "quality")
      ? q : "performance";
  }
  els.parallax3d.value = String(settings.parallax3d ?? 0);
  els.parallax3dVal.textContent = (settings.parallax3d ?? 0) + " px";
  els.audioGlowMode.value      = settings.audioGlow || "off";
  els.audioGlowIntensity.value = String(settings.audioGlowIntensity ?? 60);
  els.audioGlowIntensityVal.textContent = String(settings.audioGlowIntensity ?? 60);
  els.audioGlowTint.checked    = !!settings.audioGlowTint;
  const pixel = settings.pixelfx || "off";
  els.pixelfxTiles.querySelectorAll(".fx-tile").forEach((b) => {
    b.classList.toggle("active", b.dataset.value === pixel);
  });
  // Widgets — lock state drives both the lock-bar visuals AND the layout
  // preview's draggability.
  renderLockBar();
  renderLayoutPreview();
  renderWidgetList();
  // v2.3.13-beta: the Add-Widget grid is built once at boot; the
  // catalog labels under v2.3.13 are translation-driven, so a
  // language toggle would leave the EN-baked button labels until
  // a reload. Re-build here so a language switch refreshes them.
  try { buildAddGrid(); } catch (_) {}
  // Quick-Looks grid same story — bundle nameKey/descKey already
  // get data-i18n attributes via renderLookBundles, but the tile
  // textContent set at create time stays in the boot language
  // until the next render. Re-paint on language change so the
  // initial fallback string is also refreshed.
  try { renderLookBundles(); } catch (_) {}
  // v1.7.4-beta: library strip's filter chips ("All / Backgrounds /
  // Templates / Pinned") are i18n strings rendered into dynamically-
  // built DOM by renderLibraryStrip(). Without including it here, the
  // chips kept their boot-time English labels until the user touched
  // anything — setLanguage()'s renderAll() refreshed every other
  // dynamic surface but skipped this one. Guarded against the rare
  // case where renderAll() runs before the library catalogue has
  // loaded (the strip's empty-state branch handles that gracefully).
  try { renderLibraryStrip(); } catch (_) {}
  // v2.7.0-beta.1: shell surfaces that read the same push.
  try { syncSegments(); renderStatusChips(); renderSideVersion(); renderHomeDashboard(); } catch (e) {
    console.warn("[home]", e);
  }
}







// Boot
buildAmbientTiles();
buildPixelfxTiles();
buildAddGrid();
renderLookBundles();   // v1.2-dev: static, paints once at page load
connect();
setTimeout(runReady, 0);
