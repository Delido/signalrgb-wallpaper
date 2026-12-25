// System and Connections cards.
"use strict";

// v1.2.1: System section state + wiring.
// bridgeState mirrors the bridge-scoped toggles the bridge publishes
// on every settings push. Local renderSystemSection() pushes those
// values into the System card's checkboxes; each checkbox's change
// listener sends a bridge-setting-update back. The maintenance
// buttons send a system-action with the named action.
let bridgeState = {};

function renderSystemSection() {
  const map = {
    "sys-autostart":       "autostart",
    "sys-glow-coalesce":   "glowCoalesce",
    "sys-preset-hotkeys":  "presetHotkeysEnabled",
    "sys-fullscreen-pause": "fullscreenPause",
    "sys-update-check":    "updateCheckEnabled",
    "sys-update-betas":    "allowBetas",
  };
  for (const [elId, key] of Object.entries(map)) {
    const el = document.getElementById(elId);
    if (!el) continue;
    el.checked = !!bridgeState[key];
  }
  // v2.6.1: autostart writes the HKCU Run key, which only makes sense
  // for the installed exe — a dev run greys the toggle out.
  const asEl = document.getElementById("sys-autostart");
  const asHint = document.getElementById("sys-autostart-hint");
  if (asEl && "autostartSupported" in bridgeState) {
    asEl.disabled = !bridgeState.autostartSupported;
    if (asHint) {
      const k = bridgeState.autostartSupported ? "system.autostart_hint" : "system.autostart_dev";
      asHint.dataset.i18n = k;
      asHint.textContent = t(k);
    }
  }
  // Language is a <select>, not a checkbox, so it sits outside the map
  // above. Falls back to "auto" when the bridge has not sent a value.
  const langSel = document.getElementById("sys-language");
  if (langSel) langSel.value = bridgeState.language || "auto";
  const modeSel = document.getElementById("sys-sensor-mode");
  if (modeSel) modeSel.value = bridgeState.signalrgbSensorMode || "single";
  // v1.4.0-beta: OpenRGB output sub-section. bridgeState.openrgbOutput is
  // shipped by the bridge as { enabled, host, port, sourceScreen }.
  const og = (bridgeState && bridgeState.openrgbOutput) || {};
  const ogEn = document.getElementById("openrgb-enabled");
  const ogHost = document.getElementById("openrgb-host");
  const ogPort = document.getElementById("openrgb-port");
  const ogSrc  = document.getElementById("openrgb-source-screen");
  if (ogEn)   ogEn.checked = !!og.enabled;
  if (ogHost) ogHost.value = og.host || "127.0.0.1";
  if (ogPort) ogPort.value = (og.port != null) ? og.port : 6742;
  if (ogSrc) {
    // The screen count lives in the settings *message*, not in
    // msg.data — the Configurator assigns `settings = msg.data`, so
    // settings.screenCount was always undefined and every one of
    // these fell back to 1. On a two-screen setup the colour-source
    // list, the sACN universes and the OpenRGB source picker all
    // showed a single row. applyScreenCount() keeps the module-level
    // `screenCount` current on every push, so use that.
    const sc = Math.max(1, screenCount || 1);   // v2.4.4-beta.20: was settings.screenCount, which never exists
    const want = (og.sourceScreen != null) ? og.sourceScreen : 0;
    if (ogSrc.options.length !== sc) {
      ogSrc.innerHTML = "";
      for (let i = 0; i < sc; i++) {
        const opt = document.createElement("option");
        opt.value = String(i);
        opt.textContent = "Screen " + (i + 1);
        ogSrc.appendChild(opt);
      }
    }
    ogSrc.value = String(Math.min(want, sc - 1));
  }
}

(function wireSystemSection() {
  const toggleMap = {
    "sys-autostart":        "autostart",
    "sys-glow-coalesce":    "glowCoalesce",
    "sys-preset-hotkeys":   "presetHotkeysEnabled",
    "sys-fullscreen-pause": "fullscreenPause",
    "sys-update-check":     "updateCheckEnabled",
    "sys-update-betas":     "allowBetas",
  };
  for (const [elId, key] of Object.entries(toggleMap)) {
    const el = document.getElementById(elId);
    if (!el) continue;
    el.addEventListener("change", () => {
      bridgeState[key] = el.checked;
      sendCmd({ type: "bridge-setting-update", key, value: el.checked });
    });
  }
  // The language picker sends the same bridge-setting-update the
  // checkboxes do; the bridge re-resolves _CURRENT_LANG and pushes
  // settings back, which is what re-translates this page.
  const modeSel = document.getElementById("sys-sensor-mode");
  if (modeSel) {
    modeSel.addEventListener("change", () => {
      bridgeState.signalrgbSensorMode = modeSel.value;
      sendCmd({ type: "bridge-setting-update", key: "signalrgbSensorMode", value: modeSel.value });
    });
  }
  const langSel = document.getElementById("sys-language");
  if (langSel) {
    langSel.addEventListener("change", () => {
      bridgeState.language = langSel.value;
      sendCmd({ type: "bridge-setting-update", key: "language", value: langSel.value });
    });
  }

  // Reset is deliberately not in actionMap: everything there fires
  // straight through, and this one needs a confirmation naming what it
  // does and does not touch.
  const resetBtn = document.getElementById("sys-reset-all");
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      if (!confirm(t("system.reset_all_confirm"))) return;
      sendCmd({ type: "system-action", action: "reset-all-screens" });
      toast(t("system.reset_all_done"), "good");
    });
  }

  const actionMap = {
    "sys-update-check-now": "check-updates-now",
    "sys-open-releases":    "open-releases",
    "sys-reload-config":    "reload-config",
    "sys-reload-wallpapers": "reload-wallpapers",
    "sys-reimport-bundles": "reimport-bundles",
  };
  for (const [btnId, action] of Object.entries(actionMap)) {
    const btn = document.getElementById(btnId);
    if (!btn) continue;
    btn.addEventListener("click", () => {
      sendCmd({ type: "system-action", action });
      toast(t(action === "reimport-bundles"
        ? "system.reimport_bundles" : ("system." + action.replace(/-/g, "_"))), "good");
    });
  }
  // v1.4.0-beta: OpenRGB output controls. Each field pushes the whole
  // openrgbOutput block back so the bridge's nested-key handler doesn't
  // have to special-case partial updates.
  function _pushOpenRgb(patch) {
    const cur = (bridgeState && bridgeState.openrgbOutput) || {};
    const next = Object.assign(
      { enabled: false, host: "127.0.0.1", port: 6742, sourceScreen: 0 },
      cur, patch);
    bridgeState.openrgbOutput = next;
    sendCmd({ type: "bridge-setting-update", key: "openrgbOutput", value: next });
  }
  const ogEn = document.getElementById("openrgb-enabled");
  if (ogEn) ogEn.addEventListener("change", () => _pushOpenRgb({ enabled: ogEn.checked }));
  const ogHost = document.getElementById("openrgb-host");
  if (ogHost) ogHost.addEventListener("change", () => _pushOpenRgb({ host: ogHost.value.trim() || "127.0.0.1" }));
  const ogPort = document.getElementById("openrgb-port");
  if (ogPort) ogPort.addEventListener("change", () => {
    const n = parseInt(ogPort.value, 10);
    if (!isFinite(n) || n < 1 || n > 65535) { ogPort.value = 6742; }
    _pushOpenRgb({ port: parseInt(ogPort.value, 10) });
  });
  const ogSrc = document.getElementById("openrgb-source-screen");
  if (ogSrc) ogSrc.addEventListener("change", () => _pushOpenRgb({ sourceScreen: parseInt(ogSrc.value, 10) || 0 }));

  // Status poller — only runs while the System card is expanded AND
  // OpenRGB is enabled, to avoid background HTTP traffic when the user
  // isn't looking at it.
  let _ogPollTimer = null;
  async function _pollOpenRgbStatus() {
    const pill = document.getElementById("openrgb-status-pill");
    const devs = document.getElementById("openrgb-devices");
    if (!pill || !devs) return;
    const og = (bridgeState && bridgeState.openrgbOutput) || {};
    if (!og.enabled) {
      pill.textContent = t("openrgb.status.disabled") || "disabled";
      devs.textContent = "";
      // v1.5.0-beta spatial-mapping: also tear down the editor + its
      // preview WS while disabled. Without this branch the editor
      // would linger from the moment the user un-ticks Enabled until
      // the next status poll wired the visibility update.
      if (_mappingWrap) _mappingWrap.style.display = "none";
      _closePreviewWs();
      return;
    }
    // v1.5.0-beta-hotfix7: hoist `s` out of the try block so the
    // visibility update below can read it. Previously declared as
    // `const s = await r.json()` inside the try; the spatial-mapping
    // code referenced it from the outer scope which silently threw a
    // ReferenceError that the defensive catch-all swallowed → the
    // editor visibility was never flipped on even when conditions
    // (enabled + 1 device with 29 LEDs) clearly held.
    let s = null;
    try {
      const r = await fetch("/openrgb/status", { cache: "no-store" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      s = await r.json();
      if (s.connected) {
        pill.textContent = (t("openrgb.status.connected") || "connected · {n} device(s)")
          .replace("{n}", String(s.devices ? s.devices.length : 0));
        if (s.devices && s.devices.length) {
          devs.textContent = s.devices.map(d => `${d.name} (${d.ledCount} LEDs)`).join(" · ");
        } else if (s.parseErrors && s.parseErrors.length) {
          // v1.5.0-beta-hotfix2: surface the per-device parse failures
          // straight into the status row so the user (and any future
          // maintainer) can tell a stuck enumerate from a real
          // empty-device situation. `bridgeVersion` + `protocolUsed`
          // come along for the ride so a forgotten installer step
          // (stale exe) is obvious from the UI.
          const ver = s.bridgeVersion ? ` · bridge ${s.bridgeVersion}` : "";
          const proto = s.protocolUsed ? ` · proto ${s.protocolUsed}` : "";
          devs.innerHTML = "<b>Parse errors</b>" + ver + proto + ":<br>" +
            s.parseErrors.map(e => `• ${String(e).replace(/&/g,"&amp;").replace(/</g,"&lt;")}`).join("<br>");
        } else {
          const ver = s.bridgeVersion ? ` · bridge ${s.bridgeVersion}` : "";
          devs.textContent = (t("openrgb.devices.empty") || "(no devices enumerated yet)") + ver;
        }
      } else if (s.lastError) {
        pill.textContent = (t("openrgb.status.disconnected") || "disconnected ({err})")
          .replace("{err}", s.lastError);
        // v1.5.0-beta-hotfix5: keep the last-known device list visible
        // even when disconnected, so a flapping push-fail / reconnect
        // cycle still shows what was successfully enumerated. Helps a
        // user (or future-me) tell "parse worked, push broke" from
        // "we never saw a device" without reading bridge logs.
        if (s.devices && s.devices.length) {
          devs.innerHTML = "<i>Last seen:</i> " +
            s.devices.map(d => `${d.name} (${d.ledCount} LEDs)`).join(" · ");
        } else {
          devs.textContent = "";
        }
      } else {
        pill.textContent = t("openrgb.status.connecting") || "connecting…";
        devs.textContent = "";
      }
    } catch (e) {
      pill.textContent = (t("openrgb.status.disconnected") || "disconnected ({err})")
        .replace("{err}", String(e.message || e));
      devs.textContent = "";
    }
    // v1.5.0-beta spatial-mapping: cache the device list (with live
    // mappings injected by the bridge) for the editor's hit-test +
    // marker rendering. Drive the mini WS lifecycle off the same
    // signal: open when output is enabled AND there are devices to
    // place, close otherwise.
    try {
      const cur = (bridgeState && bridgeState.openrgbOutput) || {};
      const enabled = !!cur.enabled;
      const devices = (s && Array.isArray(s.devices)) ? s.devices : [];
      window._openrgbLastDevices = devices.map(d => {
        const m = (d.mapping && typeof d.mapping === "object") ? d.mapping : {};
        // v1.5.0-beta strip mode: preserve optional mode/x2/y2 fields
        // through the cache so the marker renderer + drag handlers
        // see them. Falls back to point-mode defaults for legacy
        // entries without these fields.
        const out = {
          id: d.id,
          name: d.name,
          ledCount: d.ledCount,
          mapping: { x: +m.x || 0.5, y: +m.y || 0.5 },
        };
        if (m.mode === "line"
            && typeof m.x2 === "number" && typeof m.y2 === "number") {
          out.mapping.mode = "line";
          out.mapping.x2 = +m.x2;
          out.mapping.y2 = +m.y2;
        }
        return out;
      });
      const placeable = window._openrgbLastDevices.filter(
        d => (d.ledCount | 0) > 0);
      if (_mappingWrap) {
        _mappingWrap.style.display = (enabled && placeable.length) ? "" : "none";
      }
      if (_mappingLegend) {
        if (enabled && placeable.length) {
          const src = (typeof s.sourceScreen === "number")
            ? s.sourceScreen : (cur.sourceScreen || 0);
          _renderDeviceModeList(window._openrgbLastDevices,
                                placeable.length, src);
        } else {
          _mappingLegend.innerHTML = "";
        }
      }
      if (enabled && placeable.length) {
        const src = (typeof s.sourceScreen === "number")
          ? s.sourceScreen : (cur.sourceScreen || 0);
        _ensurePreviewWs(src);
      } else {
        _closePreviewWs();
      }
      _scheduleMappingDraw();
    } catch (_) { /* defensive */ }
  }
  function _pushOpenRgbMapping(patch) {
    // patch is {deviceId: {x, y}} merged into the existing mapping
    // on the openrgbOutput sub-dict — same shape the bridge validator
    // expects. The bridge's settings handler always rewrites the whole
    // sub-dict, so we send the merged copy.
    const cur = (bridgeState && bridgeState.openrgbOutput) || {};
    const curMap = (cur.deviceMapping && typeof cur.deviceMapping === "object")
      ? cur.deviceMapping : {};
    const nextMap = Object.assign({}, curMap, patch);
    _pushOpenRgb({ deviceMapping: nextMap });
  }
  function _restartOpenRgbPoll() {
    if (_ogPollTimer) { clearInterval(_ogPollTimer); _ogPollTimer = null; }
    _pollOpenRgbStatus();
    _ogPollTimer = setInterval(_pollOpenRgbStatus, 2000);
  }

  // v1.6.2-beta: OpenRGB-SDK *server* status poll. Mirrors the
  // OpenRGB-output polling above but for the inverse channel —
  // shows running state, connected client count, and the virtual
  // device list (one per screen) so the user can confirm the GUI
  // sees us at the advertised port.
  const _sdkEnabledEl = document.getElementById("openrgb-sdk-enabled");
  const _sdkPortEl    = document.getElementById("openrgb-sdk-port");
  const _sdkPillEl    = document.getElementById("openrgb-sdk-status-pill");
  const _sdkDevicesEl = document.getElementById("openrgb-sdk-devices");
  let   _sdkPollTimer = null;

  function _pushSdkServer(patch) {
    const cur = (bridgeState && bridgeState.openrgbSdkServer) || {};
    const next = Object.assign({}, cur, patch);
    bridgeState.openrgbSdkServer = next;
    sendCmd({ type: "bridge-setting-update",
               key: "openrgbSdkServer", value: next });
  }

  if (_sdkEnabledEl) {
    _sdkEnabledEl.addEventListener("change", () => {
      _pushSdkServer({ enabled: !!_sdkEnabledEl.checked });
    });
  }
  if (_sdkPortEl) {
    _sdkPortEl.addEventListener("change", () => {
      const v = Math.max(1, Math.min(65535,
                  parseInt(_sdkPortEl.value, 10) || 6743));
      _sdkPortEl.value = v;
      _pushSdkServer({ port: v });
    });
  }

  async function _pollOpenRgbSdkStatus() {
    if (!_sdkPillEl || !_sdkDevicesEl) return;
    const cfg = (bridgeState && bridgeState.openrgbSdkServer) || {};
    if (_sdkEnabledEl) _sdkEnabledEl.checked = !!cfg.enabled;
    if (_sdkPortEl && document.activeElement !== _sdkPortEl) {
      _sdkPortEl.value = cfg.port || 6743;
    }
    if (!cfg.enabled) {
      _sdkPillEl.textContent = t("openrgb_sdk.stopped") || "stopped";
      _sdkDevicesEl.textContent = "";
      return;
    }
    try {
      const r = await fetch("/openrgb-sdk/status", { cache: "no-store" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const s = await r.json();
      if (s.available === false) {
        _sdkPillEl.textContent = t("openrgb_sdk.unavailable")
          || "unavailable (server module not loaded)";
        _sdkDevicesEl.textContent = "";
        return;
      }
      if (!s.running) {
        if (s.lastError) {
          _sdkPillEl.textContent = (t("openrgb_sdk.bind_failed")
            || "bind failed: {msg}").replace("{msg}", s.lastError);
        } else {
          _sdkPillEl.textContent = t("openrgb_sdk.stopped") || "stopped";
        }
        _sdkDevicesEl.textContent = "";
        return;
      }
      _sdkPillEl.textContent = (t("openrgb_sdk.running")
        || "running · {n} client(s)").replace("{n}",
          String(s.clientCount || 0));
      const lines = (s.devices || []).map(d => (t("openrgb_sdk.device")
        || "{name}: {w}×{h} matrix ({leds} LEDs)")
        .replace("{name}", d.name)
        .replace("{w}", d.matrix ? d.matrix[0] : "?")
        .replace("{h}", d.matrix ? d.matrix[1] : "?")
        .replace("{leds}", d.ledCount));
      _sdkDevicesEl.textContent = lines.join(" · ");
    } catch (e) {
      _sdkPillEl.textContent = (t("openrgb_sdk.bind_failed")
        || "bind failed: {msg}").replace("{msg}",
        String((e && e.message) || e));
      _sdkDevicesEl.textContent = "";
    }
  }
  function _restartOpenRgbSdkPoll() {
    if (_sdkPollTimer) { clearInterval(_sdkPollTimer); _sdkPollTimer = null; }
    _pollOpenRgbSdkStatus();
    _sdkPollTimer = setInterval(_pollOpenRgbSdkStatus, 2000);
  }
  _restartOpenRgbSdkPoll();

  // ── v1.5.0-beta spatial-mapping live-preview editor ────────────────
  //
  // A dedicated WS subscribes to the source screen's broadcast (same
  // binary frame stream the wallpaper page renders). On every frame
  // we parse the RGB grid out of the SignalRGB-wire payload, paint
  // it scaled onto the editor canvas, and overlay one draggable
  // marker per OpenRGB device at its configured (x, y). Drag commits
  // the new normalised position to bridgeState.openrgbOutput
  // .deviceMapping and pushes via bridge-setting-update. Lifecycle is
  // bound to the System card being open AND the output being
  // enabled AND at least one device having been enumerated — outside
  // that envelope the WS is closed so we don't burn bandwidth.

  const _mappingCanvas = document.getElementById("openrgb-mapping-canvas");
  const _mappingWrap   = document.getElementById("openrgb-mapping-wrap");
  const _mappingLegend = document.getElementById("openrgb-mapping-legend");
  let _previewWs = null;
  let _previewWsScreen = -1;
  let _latestGrid = null;     // {w, h, rgb: Uint8Array} or null
  let _dragDeviceId = null;
  let _dragHandle = "a";      // "a" (start / point) or "b" (line end)
  let _dragOffsetX = 0;
  let _dragOffsetY = 0;
  // v1.5.0-beta-hotfix: redraw throttling. SignalRGB can push 60-200
  // Hz; redrawing the canvas at full WS rate AND running the
  // pre-existing live-wallpaper-preview iframe AND the real
  // wallpaper in Lively/WE = three concurrent renders, which the
  // user observed as 95 °C CPU + YouTube stuttering. We coalesce
  // into one rAF-scheduled redraw per browser frame (so the
  // effective max is the screen refresh rate, usually 60 Hz, and
  // most browsers cap rAF for background tabs).
  let _drawScheduled = false;
  const _MARKER_R = 8;        // radius in px on the editor canvas

  function _ensurePreviewWs(screen) {
    if (_previewWs && _previewWsScreen === screen
        && _previewWs.readyState <= 1) return;
    _closePreviewWs();
    try {
      const url = "ws://" + location.host + "/?screen=" + screen;
      const ws = new WebSocket(url);
      ws.binaryType = "arraybuffer";
      ws.onmessage = (ev) => {
        if (typeof ev.data === "string") return;
        _ingestPreviewFrame(new Uint8Array(ev.data));
      };
      ws.onclose = () => {
        if (_previewWs === ws) _previewWs = null;
      };
      ws.onerror = () => { try { ws.close(); } catch (_) {} };
      _previewWs = ws;
      _previewWsScreen = screen;
    } catch (e) {
      console.warn("[openrgb-mapping] preview WS init failed:", e);
    }
  }
  function _closePreviewWs() {
    if (_previewWs) {
      try { _previewWs.close(); } catch (_) {}
      _previewWs = null;
      _previewWsScreen = -1;
    }
    _latestGrid = null;
  }
  function _ingestPreviewFrame(buf) {
    if (buf.length < 7) return;
    if (buf[0] !== 0x53 || buf[1] !== 0x52) return;   // not an SR frame
    const w = (buf[3] << 8) | buf[4];
    const h = (buf[5] << 8) | buf[6];
    if (!w || !h) return;
    const need = 7 + w * h * 3;
    if (buf.length < need) return;
    // Copy out the slice so the next WS arrival doesn't mutate the
    // buffer we're about to draw from.
    _latestGrid = { w, h, rgb: buf.slice(7, need) };
    _scheduleMappingDraw();
  }

  function _scheduleMappingDraw() {
    if (_drawScheduled) return;
    // Skip the redraw entirely when the editor isn't on screen — a
    // collapsed System card or a hidden browser tab burns no CPU.
    if (document.hidden) return;
    if (_mappingWrap && _mappingWrap.style.display === "none") return;
    _drawScheduled = true;
    requestAnimationFrame(() => {
      _drawScheduled = false;
      _drawMappingEditor();
    });
  }

  function _currentDevices() {
    return (window._openrgbLastDevices || []);
  }

  function _drawMappingEditor() {
    if (!_mappingCanvas) return;
    const ctx = _mappingCanvas.getContext("2d");
    if (!ctx) return;
    const cw = _mappingCanvas.width;
    const ch = _mappingCanvas.height;
    // Background frame (if we have one)
    if (_latestGrid) {
      const { w, h, rgb } = _latestGrid;
      // Build an ImageData at native grid size then upscale via
      // drawImage with smoothing. Cheap (16×9 = 144 pixels) and the
      // browser handles the bilinear upsample.
      const off = document.createElement("canvas");
      off.width = w; off.height = h;
      const offCtx = off.getContext("2d");
      const img = offCtx.createImageData(w, h);
      let p = 0, q = 0;
      for (let i = 0; i < w * h; i++) {
        img.data[q++] = rgb[p++];
        img.data[q++] = rgb[p++];
        img.data[q++] = rgb[p++];
        img.data[q++] = 255;
      }
      offCtx.putImageData(img, 0, 0);
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(off, 0, 0, w, h, 0, 0, cw, ch);
    } else {
      ctx.fillStyle = "#111";
      ctx.fillRect(0, 0, cw, ch);
      ctx.fillStyle = "#888";
      ctx.font = "14px system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(
        t("openrgb.mapping.waiting") || "Waiting for live wallpaper frames…",
        cw / 2, ch / 2);
    }
    // Markers
    const devices = _currentDevices();
    function _sampleAt(xn, yn) {
      if (!_latestGrid) return "#fff";
      const sx = Math.max(0, Math.min(_latestGrid.w - 1,
        Math.floor(xn * _latestGrid.w)));
      const sy = Math.max(0, Math.min(_latestGrid.h - 1,
        Math.floor(yn * _latestGrid.h)));
      const o = (sy * _latestGrid.w + sx) * 3;
      return `rgb(${_latestGrid.rgb[o]},${_latestGrid.rgb[o+1]},${_latestGrid.rgb[o+2]})`;
    }
    function _drawMarker(px, py, fillCss, ringColour) {
      ctx.beginPath();
      ctx.arc(px, py, _MARKER_R + 2, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(0,0,0,0.6)";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(px, py, _MARKER_R, 0, Math.PI * 2);
      ctx.fillStyle = fillCss;
      ctx.fill();
      ctx.strokeStyle = ringColour || "#fff";
      ctx.lineWidth = 2;
      ctx.stroke();
    }
    function _drawLabel(px, py, text) {
      ctx.font = "11px system-ui, sans-serif";
      ctx.fillStyle = "rgba(0,0,0,0.7)";
      const tw = ctx.measureText(text).width;
      const ly = py + _MARKER_R + 14;
      ctx.fillRect(px - tw / 2 - 4, ly - 9, tw + 8, 14);
      ctx.fillStyle = "#fff";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(text, px, ly - 2);
    }
    for (const d of devices) {
      if (!d || (d.ledCount | 0) <= 0) continue;
      const m = d.mapping || { x: 0.5, y: 0.5 };
      const isLine = (m.mode === "line"
                      && typeof m.x2 === "number"
                      && typeof m.y2 === "number");
      const px = m.x * cw, py = m.y * ch;
      const label = (d.name || ("#" + d.id)) + " (" + d.ledCount + ")";
      if (isLine) {
        const px2 = m.x2 * cw, py2 = m.y2 * ch;
        // v1.5.0-beta strip mode: gradient line between endpoints.
        // ctx.createLinearGradient with start + end colours sampled
        // from the live grid gives a faithful preview of what the
        // bridge will push to the device's N LEDs.
        const g = ctx.createLinearGradient(px, py, px2, py2);
        g.addColorStop(0, _sampleAt(m.x, m.y));
        g.addColorStop(1, _sampleAt(m.x2, m.y2));
        ctx.strokeStyle = g;
        ctx.lineWidth = 6;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(px2, py2);
        ctx.stroke();
        // Endpoint A (start) — square-ish ring for distinction
        _drawMarker(px, py, _sampleAt(m.x, m.y), "#fff");
        // Endpoint B (end) — yellow ring so the user can tell
        // which end is which without clicking.
        _drawMarker(px2, py2, _sampleAt(m.x2, m.y2), "#fc0");
        // Label sits under the midpoint of the line so it follows
        // both endpoints when either is dragged.
        _drawLabel((px + px2) / 2, (py + py2) / 2, label);
      } else {
        _drawMarker(px, py, _sampleAt(m.x, m.y), "#fff");
        _drawLabel(px, py, label);
      }
    }
  }

  function _hitTestMarker(x, y) {
    const cw = _mappingCanvas.width;
    const ch = _mappingCanvas.height;
    const devices = _currentDevices();
    const r2 = (_MARKER_R + 4) * (_MARKER_R + 4);
    // Walk in reverse so the visually-on-top marker (last drawn) wins.
    // For line-mode devices test BOTH endpoints; "b" wins ties if the
    // user clicks exactly between (rare) since endpoint B is drawn
    // second and is the more recently-edited end most of the time.
    for (let i = devices.length - 1; i >= 0; i--) {
      const d = devices[i];
      if (!d || (d.ledCount | 0) <= 0) continue;
      const m = d.mapping || { x: 0.5, y: 0.5 };
      const isLine = (m.mode === "line"
                      && typeof m.x2 === "number"
                      && typeof m.y2 === "number");
      if (isLine) {
        const dx2 = m.x2 * cw - x, dy2 = m.y2 * ch - y;
        if (dx2 * dx2 + dy2 * dy2 <= r2) {
          return { device: d, handle: "b",
                   offsetX: m.x2 * cw - x, offsetY: m.y2 * ch - y };
        }
      }
      const dx = m.x * cw - x, dy = m.y * ch - y;
      if (dx * dx + dy * dy <= r2) {
        return { device: d, handle: "a",
                 offsetX: m.x * cw - x, offsetY: m.y * ch - y };
      }
    }
    return null;
  }

  function _canvasCoordsFromEvent(ev) {
    const rect = _mappingCanvas.getBoundingClientRect();
    // Canvas may be CSS-scaled (max-width:480px). Translate client to
    // intrinsic coordinates so the hit-test stays accurate.
    const x = ((ev.clientX - rect.left) / rect.width)  * _mappingCanvas.width;
    const y = ((ev.clientY - rect.top)  / rect.height) * _mappingCanvas.height;
    return { x, y };
  }

  if (_mappingCanvas) {
    _mappingCanvas.addEventListener("pointerdown", (ev) => {
      const c = _canvasCoordsFromEvent(ev);
      const hit = _hitTestMarker(c.x, c.y);
      if (!hit) return;
      _dragDeviceId = hit.device.id;
      _dragHandle   = hit.handle || "a";
      _dragOffsetX = hit.offsetX;
      _dragOffsetY = hit.offsetY;
      _mappingCanvas.setPointerCapture(ev.pointerId);
      ev.preventDefault();
    });
    _mappingCanvas.addEventListener("pointermove", (ev) => {
      if (_dragDeviceId == null) return;
      const c = _canvasCoordsFromEvent(ev);
      const cw = _mappingCanvas.width;
      const ch = _mappingCanvas.height;
      const px = Math.max(0, Math.min(cw, c.x + _dragOffsetX));
      const py = Math.max(0, Math.min(ch, c.y + _dragOffsetY));
      const xn = px / cw;
      const yn = py / ch;
      const devices = _currentDevices();
      const d = devices.find(x => x.id === _dragDeviceId);
      if (d) {
        const cur = d.mapping || { x: 0.5, y: 0.5 };
        if (_dragHandle === "b") {
          d.mapping = Object.assign({}, cur, { x2: xn, y2: yn,
                                                mode: "line" });
        } else {
          d.mapping = Object.assign({}, cur, { x: xn, y: yn });
        }
      }
      _scheduleMappingDraw();
    });
    function _releaseDrag(ev) {
      if (_dragDeviceId == null) return;
      const devices = _currentDevices();
      const d = devices.find(x => x.id === _dragDeviceId);
      if (d && d.mapping) {
        const m = d.mapping;
        const block = {
          x: +m.x.toFixed(4),
          y: +m.y.toFixed(4),
        };
        if (m.mode === "line"
            && typeof m.x2 === "number" && typeof m.y2 === "number") {
          block.mode = "line";
          block.x2 = +m.x2.toFixed(4);
          block.y2 = +m.y2.toFixed(4);
        }
        _pushOpenRgbMapping({ [String(d.id)]: block });
      }
      _dragDeviceId = null;
      try { _mappingCanvas.releasePointerCapture(ev.pointerId); }
      catch (_) {}
    }
    _mappingCanvas.addEventListener("pointerup", _releaseDrag);
    _mappingCanvas.addEventListener("pointercancel", _releaseDrag);
  }

  // v1.5.0-beta strip mode: per-device legend with a Point/Line
  // toggle. Renders into the legend area below the canvas (the
  // text "Sampling from screen N · M placeable device(s)" gets
  // replaced by per-device rows). Toggling Line on initialises
  // (x2, y2) at +0.2 to the right of the start point so the user
  // immediately sees a line they can drag; toggling Point off
  // strips the mode/x2/y2 fields back to a single sample.
  function _renderDeviceModeList(devices, placeableCount, sourceScreen) {
    if (!_mappingLegend) return;
    _mappingLegend.innerHTML = "";
    if (!placeableCount) {
      _mappingLegend.textContent = "";
      return;
    }
    const head = document.createElement("div");
    head.style.cssText = "margin-bottom:4px;";
    head.textContent = "Sampling from screen " + (sourceScreen + 1)
      + " · " + placeableCount + " placeable device(s)";
    _mappingLegend.appendChild(head);
    for (const d of devices) {
      if (!d || (d.ledCount | 0) <= 0) continue;
      const row = document.createElement("div");
      row.style.cssText = "display:flex; gap:8px; align-items:center; padding:2px 0;";
      const name = document.createElement("span");
      name.style.cssText = "flex:1; opacity:0.85;";
      name.textContent = (d.name || ("#" + d.id))
        + " · " + d.ledCount + " LEDs";
      row.appendChild(name);
      const m = d.mapping || { x: 0.5, y: 0.5 };
      const isLine = (m.mode === "line");
      const btn = document.createElement("button");
      btn.className = "btn";
      btn.type = "button";
      btn.style.cssText = "font-size: var(--fs-xs); padding:2px 8px;";
      btn.textContent = isLine ? "Line ↔" : "Point ●";
      btn.title = isLine
        ? "Switch to point mode (single sample replicated across all LEDs)"
        : "Switch to line/strip mode (sample N points along a line)";
      btn.addEventListener("click", () => {
        if (isLine) {
          // Point mode: drop mode/x2/y2.
          _pushOpenRgbMapping({
            [String(d.id)]: {
              x: +m.x.toFixed(4),
              y: +m.y.toFixed(4),
            },
          });
        } else {
          // Line mode: seed endpoint B at +0.2 to the right
          // (clamped to canvas), so the line is immediately
          // visible + grabbable.
          const x2 = Math.min(1, +m.x + 0.2);
          _pushOpenRgbMapping({
            [String(d.id)]: {
              x: +m.x.toFixed(4),
              y: +m.y.toFixed(4),
              mode: "line",
              x2: +x2.toFixed(4),
              y2: +m.y.toFixed(4),
            },
          });
        }
      });
      row.appendChild(btn);
      _mappingLegend.appendChild(row);
    }
  }

  // ── v1.5.0-beta: per-screen sources + sACN output ────────────────

  function _pushSources(patch) {
    // patch is { screenIdx: {type, …} } merged into the existing map.
    const cur = (bridgeState && bridgeState.sources) || {};
    const next = Object.assign({}, cur);
    for (const [k, v] of Object.entries(patch)) next[k] = v;
    bridgeState.sources = next;
    sendCmd({ type: "bridge-setting-update", key: "sources", value: next });
  }

  // An extra tool, so it is offered only where it exists: while it runs,
  // or on a screen that already uses it.
  function _offerGlimmer(current) {
    return current === "glimmer" || !!(_lastHealth && _lastHealth.glimmer_running);
  }
  let _glimmerOffered = false;
  document.addEventListener("bridge-health", () => {
    if (_offerGlimmer() === _glimmerOffered) return;
    // Rebuilding would close a list the user has open; next poll then.
    const wrap = document.getElementById("sources-list");
    if (wrap && !wrap.contains(document.activeElement)) _renderSourcesList();
  });

  function _renderSourcesList() {
    const wrap = document.getElementById("sources-list");
    if (!wrap) return;
    const sc = Math.max(1, screenCount || 1);   // v2.4.4-beta.20: was settings.screenCount, which never exists
    const sources = (bridgeState && bridgeState.sources) || {};
    wrap.innerHTML = "";
    _glimmerOffered = _offerGlimmer();
    for (let n = 0; n < sc; n++) {
      const cur = sources[String(n)] || { type: "signalrgb" };
      const row = document.createElement("div");
      row.className = "row";
      row.style.cssText = "flex-wrap:wrap; gap:6px; align-items:center; padding:6px 0; border-bottom:1px solid var(--border,#333);";
      const label = document.createElement("label");
      label.textContent = (t("sources.screen") || "Screen {n}").replace("{n}", n + 1);
      label.style.cssText = "min-width:90px; font-weight:500;";
      row.appendChild(label);
      const sel = document.createElement("select");
      sel.id = "src-type-" + n;
      for (const opt of [
        ["signalrgb",  t("sources.type.signalrgb")  || "SignalRGB"],
        ["openrgb",    t("sources.type.openrgb")    || "OpenRGB"],
        ["sacn",       t("sources.type.sacn")       || "sACN / E1.31"],
        // v1.6.2-beta: SDK-server-driven source. No per-screen extras
        // — the server's listen port is configured globally above.
        ["openrgb-sdk", t("sources.type.openrgb_sdk") || "OpenRGB SDK"],
        ...(_offerGlimmer(cur.type) ? [["glimmer", t("sources.type.glimmer")]] : []),
      ]) {
        const o = document.createElement("option");
        o.value = opt[0]; o.textContent = opt[1];
        sel.appendChild(o);
      }
      sel.value = cur.type || "signalrgb";
      row.appendChild(sel);

      // Per-type sub-controls in their own inline container.
      const sub = document.createElement("span");
      sub.style.cssText = "display:flex; gap:6px; flex-wrap:wrap; align-items:center;";
      row.appendChild(sub);

      function _renderSub(type) {
        sub.innerHTML = "";
        if (type === "openrgb") {
          const host = document.createElement("input");
          host.type = "text"; host.placeholder = "127.0.0.1";
          host.style.maxWidth = "140px";
          host.value = cur.host || "127.0.0.1";
          sub.appendChild(_labelled(t("sources.host") || "Host", host));
          const port = document.createElement("input");
          port.type = "number"; port.min = "1"; port.max = "65535";
          port.style.maxWidth = "90px";
          port.value = (cur.port != null) ? cur.port : 6742;
          sub.appendChild(_labelled(t("sources.port") || "Port", port));
          const dev = document.createElement("input");
          dev.type = "number"; dev.min = "0"; dev.max = "63"; dev.step = "1";
          dev.style.maxWidth = "70px";
          dev.value = (cur.deviceIndex != null) ? cur.deviceIndex : 0;
          sub.appendChild(_labelled(t("sources.device") || "Device #", dev));
          const _commit = () => _pushSources({
            [String(n)]: {
              type: "openrgb",
              host: host.value.trim() || "127.0.0.1",
              port: Math.max(1, Math.min(65535, parseInt(port.value, 10) || 6742)),
              deviceIndex: Math.max(0, parseInt(dev.value, 10) || 0),
            }
          });
          host.addEventListener("change", _commit);
          port.addEventListener("change", _commit);
          dev.addEventListener("change", _commit);
        } else if (type === "sacn") {
          const uni = document.createElement("input");
          uni.type = "number"; uni.min = "1"; uni.max = "63999";
          uni.style.maxWidth = "100px";
          uni.value = (cur.universe != null) ? cur.universe : (n + 1);
          sub.appendChild(_labelled(t("sources.universe") || "Universe", uni));
          uni.addEventListener("change", () => _pushSources({
            [String(n)]: {
              type: "sacn",
              universe: Math.max(1, Math.min(63999, parseInt(uni.value, 10) || (n + 1))),
            }
          }));
        }
      }
      _renderSub(sel.value);
      sel.addEventListener("change", () => {
        const newType = sel.value;
        // When switching, send a minimal block; the backend will fill defaults.
        const block = { type: newType };
        if (newType === "openrgb") {
          Object.assign(block, {
            host: cur.host || "127.0.0.1",
            port: cur.port || 6742,
            deviceIndex: cur.deviceIndex || 0,
          });
        } else if (newType === "sacn") {
          block.universe = cur.universe || (n + 1);
        }
        _pushSources({ [String(n)]: block });
        _renderSub(newType);
      });
      wrap.appendChild(row);
    }
  }

  function _labelled(text, el) {
    const lbl = document.createElement("label");
    lbl.style.cssText = "font-size:0.85em; opacity:0.7; display:flex; gap:4px; align-items:center;";
    lbl.appendChild(document.createTextNode(text + ":"));
    lbl.appendChild(el);
    return lbl;
  }

  // sACN output controls.
  function _pushSacn(patch) {
    const cur = (bridgeState && bridgeState.sacnOutput) || {};
    const baseUniverses = {};
    const sc = Math.max(1, screenCount || 1);   // v2.4.4-beta.20: was settings.screenCount, which never exists
    for (let i = 0; i < sc; i++) baseUniverses[String(i)] = i + 1;
    const next = Object.assign(
      { enabled: false, destination: "multicast", unicastHost: "", priority: 100,
        universes: baseUniverses },
      cur, patch);
    if (patch.universes) {
      next.universes = Object.assign({}, cur.universes || baseUniverses, patch.universes);
    }
    bridgeState.sacnOutput = next;
    sendCmd({ type: "bridge-setting-update", key: "sacnOutput", value: next });
  }

  function _renderSacnControls() {
    const cur = (bridgeState && bridgeState.sacnOutput) || {};
    const en = document.getElementById("sacn-enabled");
    if (en) en.checked = !!cur.enabled;
    const dest = document.getElementById("sacn-destination");
    if (dest) dest.value = cur.destination || "multicast";
    const uniH = document.getElementById("sacn-unicast-host");
    if (uniH) {
      uniH.value = cur.unicastHost || "";
      uniH.style.display = (dest && dest.value === "unicast") ? "" : "none";
    }
    const prio = document.getElementById("sacn-priority");
    if (prio) prio.value = (cur.priority != null) ? cur.priority : 100;
    // Per-screen universe inputs.
    const wrap = document.getElementById("sacn-universes");
    if (wrap) {
      wrap.innerHTML = "";
      const sc = Math.max(1, screenCount || 1);   // v2.4.4-beta.20: was settings.screenCount, which never exists
      const universes = cur.universes || {};
      for (let n = 0; n < sc; n++) {
        const row = document.createElement("div");
        row.className = "row";
        row.style.cssText = "padding:4px 0;";
        const lbl = document.createElement("label");
        lbl.textContent = (t("sacn.universe_for") || "Universe for Screen {n}")
          .replace("{n}", n + 1);
        lbl.style.cssText = "min-width:200px;";
        row.appendChild(lbl);
        const inp = document.createElement("input");
        inp.type = "number"; inp.min = "1"; inp.max = "63999";
        inp.style.maxWidth = "100px";
        inp.value = (universes[String(n)] != null) ? universes[String(n)] : (n + 1);
        inp.addEventListener("change", () => _pushSacn({
          universes: { [String(n)]: Math.max(1, Math.min(63999,
            parseInt(inp.value, 10) || (n + 1))) },
        }));
        row.appendChild(inp);
        wrap.appendChild(row);
      }
    }
  }

  // Wire static sACN controls (enabled/destination/priority/unicast-host).
  const _sacnEn = document.getElementById("sacn-enabled");
  if (_sacnEn) _sacnEn.addEventListener("change", () => _pushSacn({ enabled: _sacnEn.checked }));
  const _sacnDest = document.getElementById("sacn-destination");
  if (_sacnDest) _sacnDest.addEventListener("change", () => {
    const uniH = document.getElementById("sacn-unicast-host");
    if (uniH) uniH.style.display = (_sacnDest.value === "unicast") ? "" : "none";
    _pushSacn({ destination: _sacnDest.value });
  });
  const _sacnUH = document.getElementById("sacn-unicast-host");
  if (_sacnUH) _sacnUH.addEventListener("change",
    () => _pushSacn({ unicastHost: _sacnUH.value.trim() }));
  const _sacnPrio = document.getElementById("sacn-priority");
  if (_sacnPrio) _sacnPrio.addEventListener("change", () => {
    let v = parseInt(_sacnPrio.value, 10);
    if (!isFinite(v) || v < 0) v = 0;
    if (v > 200) v = 200;
    _sacnPrio.value = v;
    _pushSacn({ priority: v });
  });

  // Hook the existing settings-update callback so the lists re-render
  // when bridgeState changes (screenCount change, source switched in
  // another tab, …).
  const _origRenderSystem = renderSystemSection;
  window.renderSystemSection = renderSystemSection = function() {
    _origRenderSystem();
    _renderSourcesList();
    _renderSacnControls();
  };

  // ── status pollers for the three new channels ────────────────────

  let _sacnPollTimer = null;
  async function _pollSacnStatus() {
    const pill = document.getElementById("sacn-status-pill");
    if (!pill) return;
    const cur = (bridgeState && bridgeState.sacnOutput) || {};
    if (!cur.enabled) {
      pill.textContent = t("sacn.status.disabled") || "disabled";
      return;
    }
    try {
      const r = await fetch("/sacn/status", { cache: "no-store" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const s = await r.json();
      if (s.lastError) {
        pill.textContent = (t("sacn.status.error") || "error: {err}")
          .replace("{err}", s.lastError);
      } else {
        pill.textContent = (t("sacn.status.streaming")
          || "streaming · {n} packet(s) sent")
          .replace("{n}", String(s.txCount || 0));
      }
    } catch (e) {
      pill.textContent = (t("sacn.status.error") || "error: {err}")
        .replace("{err}", String(e.message || e));
    }
  }
  function _restartSacnPoll() {
    if (_sacnPollTimer) { clearInterval(_sacnPollTimer); _sacnPollTimer = null; }
    _pollSacnStatus();
    _sacnPollTimer = setInterval(_pollSacnStatus, 2000);
  }

  // Poll while the System card is open. The card uses the standard
  // `collapsed` class toggle — when it's removed we start, when it's
  // re-added we stop.
  const sysCard = document.getElementById("card-system");
  if (sysCard) {
    const _sync = () => {
      if (!sysCard.classList.contains("collapsed")) {
        _restartOpenRgbPoll();
        _restartSacnPoll();
      } else {
        if (_ogPollTimer) { clearInterval(_ogPollTimer); _ogPollTimer = null; }
        if (_sacnPollTimer) { clearInterval(_sacnPollTimer); _sacnPollTimer = null; }
        // v1.5.0-beta spatial-mapping: stop the dedicated preview WS
        // when the System card is collapsed — no canvas visible
        // means no need to drain frames.
        _closePreviewWs();
      }
    };
    new MutationObserver(_sync).observe(sysCard, { attributes: true, attributeFilter: ["class"] });
    _sync();
  }

  // ── v1.5.0-beta MQTT bridge controls ─────────────────────────────
  function _pushMqtt(patch) {
    const cur = (bridgeState && bridgeState.mqttBridge) || {};
    const next = Object.assign(
      { enabled: false, host: "localhost", port: 1883, username: "",
        password: "", clientId: "signalrgb-wallpaper",
        topicPrefix: "signalrgb-wallpaper",
        discoveryPrefix: "homeassistant" },
      cur, patch);
    bridgeState.mqttBridge = next;
    sendCmd({ type: "bridge-setting-update", key: "mqttBridge", value: next });
  }
  function _renderMqttControls() {
    const cur = (bridgeState && bridgeState.mqttBridge) || {};
    const set = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.value = val == null ? "" : String(val);
    };
    const en = document.getElementById("mqtt-enabled");
    if (en) en.checked = !!cur.enabled;
    set("mqtt-host",     cur.host || "");
    set("mqtt-port",     cur.port != null ? cur.port : 1883);
    set("mqtt-username", cur.username || "");
    set("mqtt-password", cur.password || "");
    set("mqtt-clientid", cur.clientId || "");
    set("mqtt-prefix",   cur.topicPrefix || "");
    set("mqtt-discovery-prefix",
        cur.discoveryPrefix != null ? cur.discoveryPrefix : "homeassistant");
    const hint = document.getElementById("mqtt-topics-hint");
    if (hint) {
      const p = (cur.topicPrefix || "signalrgb-wallpaper");
      hint.innerHTML =
        "Topics: <code>" + p + "/bridge/online</code> · " +
        "<code>" + p + "/screen/&lt;n&gt;/preset/set</code> · " +
        "<code>" + p + "/screen/&lt;n&gt;/pause/set</code>";
    }
  }
  const _mqttEn = document.getElementById("mqtt-enabled");
  if (_mqttEn) _mqttEn.addEventListener("change",
    () => _pushMqtt({ enabled: _mqttEn.checked }));
  function _wireMqttField(id, key, parser) {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener("change", () => {
      const v = parser ? parser(el.value) : el.value;
      _pushMqtt({ [key]: v });
    });
  }
  _wireMqttField("mqtt-host", "host");
  _wireMqttField("mqtt-port", "port",
    v => Math.max(1, Math.min(65535, parseInt(v, 10) || 1883)));
  _wireMqttField("mqtt-username", "username");
  _wireMqttField("mqtt-password", "password");
  _wireMqttField("mqtt-clientid", "clientId");
  _wireMqttField("mqtt-prefix", "topicPrefix");
  _wireMqttField("mqtt-discovery-prefix", "discoveryPrefix");

  let _mqttPollTimer = null;
  async function _pollMqttStatus() {
    const pill = document.getElementById("mqtt-status-pill");
    if (!pill) return;
    const cur = (bridgeState && bridgeState.mqttBridge) || {};
    if (!cur.enabled) {
      pill.textContent = t("mqtt.status.disabled") || "disabled";
      return;
    }
    try {
      const r = await fetch("/mqtt/status", { cache: "no-store" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const s = await r.json();
      if (s.connected) {
        pill.textContent = (t("mqtt.status.connected")
          || "connected · {n} publish(es)")
          .replace("{n}", String(s.publishCount || 0));
      } else if (s.lastError) {
        pill.textContent = (t("mqtt.status.error") || "error: {err}")
          .replace("{err}", s.lastError);
      } else {
        pill.textContent = t("mqtt.status.connecting") || "connecting…";
      }
    } catch (e) {
      pill.textContent = (t("mqtt.status.error") || "error: {err}")
        .replace("{err}", String(e.message || e));
    }
  }
  function _restartMqttPoll() {
    if (_mqttPollTimer) { clearInterval(_mqttPollTimer); _mqttPollTimer = null; }
    _pollMqttStatus();
    _mqttPollTimer = setInterval(_pollMqttStatus, 2000);
  }
  // Re-render MQTT controls + start poll on settings ingest.
  const _origRenderSystem2 = renderSystemSection;
  window.renderSystemSection = renderSystemSection = function() {
    _origRenderSystem2();
    _renderMqttControls();
    _renderApiToken();
    _renderPluginsList(window._lastPluginsCatalogue || []);
  };
  // Tie MQTT polling into the existing system-card visibility sync.
  const _sysCard2 = document.getElementById("card-system");
  if (_sysCard2) {
    const _sync2 = () => {
      if (!_sysCard2.classList.contains("collapsed")) {
        _restartMqttPoll();
      } else if (_mqttPollTimer) {
        clearInterval(_mqttPollTimer);
        _mqttPollTimer = null;
      }
    };
    new MutationObserver(_sync2).observe(_sysCard2,
      { attributes: true, attributeFilter: ["class"] });
    _sync2();
  }

  // ── v1.5.0-beta API token controls ───────────────────────────────
  //
  // Token is held by the bridge in bridgeState.apiToken but never
  // shown by default — the field is a <input type="password"> with a
  // bullet-string placeholder. The user can:
  //   • Hold "Show" to reveal it while pressed (auto-hides on release)
  //   • Click "Copy & forget" to push it to the clipboard, then
  //     auto-clear the clipboard ~30 s later (matches Bitwarden's UX)
  //
  // The "value" attribute stays at the bullet placeholder regardless
  // of what bridgeState.apiToken contains, so a screenshot of the
  // Configurator can't leak the secret even when password-managers /
  // accessibility tools enumerate the DOM.
  function _renderApiToken() {
    const inp = document.getElementById("api-token-field");
    if (!inp) return;
    // Bullet placeholder visible regardless of length; the real
    // value is read on-demand from bridgeState.apiToken below.
    inp.value = "•••••••••••••••••";
    inp.type = "password";
  }
  let _apiTokenClipTimer = null;
  function _hideApiToken() {
    const inp = document.getElementById("api-token-field");
    if (!inp) return;
    inp.type = "password";
    inp.value = "•••••••••••••••••";
    const showBtn = document.getElementById("api-token-show");
    if (showBtn) showBtn.textContent = t("api.show") || "Show";
  }
  // Press-to-show: hold the button while you read, release auto-hides.
  const _apiShow = document.getElementById("api-token-show");
  if (_apiShow) {
    const _reveal = () => {
      const inp = document.getElementById("api-token-field");
      const tok = (bridgeState && bridgeState.apiToken) || "";
      if (inp && tok) { inp.type = "text"; inp.value = tok; }
      _apiShow.textContent = t("api.hide") || "Hide";
    };
    _apiShow.addEventListener("pointerdown", _reveal);
    _apiShow.addEventListener("pointerup",   _hideApiToken);
    _apiShow.addEventListener("pointerleave", _hideApiToken);
    _apiShow.addEventListener("pointercancel", _hideApiToken);
  }
  const _apiCopy = document.getElementById("api-token-copy");
  if (_apiCopy) _apiCopy.addEventListener("click", () => {
    const tok = (bridgeState && bridgeState.apiToken) || "";
    if (!tok) return;
    const _doCopy = async () => {
      try {
        await navigator.clipboard.writeText(tok);
      } catch (_) {
        // Older / sandboxed browsers fall back to execCommand. We
        // need to briefly reveal the field for the selection to be
        // valid — set, copy, hide, all in one synchronous frame so
        // the bullet placeholder snaps back before the next paint.
        const inp = document.getElementById("api-token-field");
        if (inp) {
          const wasType = inp.type;
          inp.type = "text"; inp.value = tok;
          inp.select(); inp.setSelectionRange(0, tok.length);
          try { document.execCommand("copy"); } catch (__) {}
          inp.type = wasType; inp.value = "•••••••••••••••••";
        }
      }
      toast(t("api.copied_forget")
        || "Token copied · clipboard auto-clears in 30 s", "good");
      // Auto-clear the clipboard after 30 s. Best-effort: if the
      // user has copied something else in the meantime, leave it
      // alone (read back + compare). The clipboard read API needs
      // explicit permission in some browsers; we silently fail in
      // that case + just overwrite blindly.
      if (_apiTokenClipTimer) clearTimeout(_apiTokenClipTimer);
      _apiTokenClipTimer = setTimeout(async () => {
        _apiTokenClipTimer = null;
        try {
          let current = "";
          try { current = await navigator.clipboard.readText(); }
          catch (_) { current = tok; }   // assume still ours
          if (current === tok) {
            await navigator.clipboard.writeText("");
            console.log("[api-token] clipboard auto-cleared");
          }
        } catch (_) { /* permission denied — leave it */ }
      }, 30000);
    };
    _doCopy();
  });
  const _apiRegen = document.getElementById("api-token-regen");
  if (_apiRegen) _apiRegen.addEventListener("click", () => {
    const confirmMsg = t("api.regen_confirm")
      || "Regenerate the API token?";
    if (!confirm(confirmMsg)) return;
    sendCmd({ type: "system-action", action: "regenerate-api-token" });
  });

  // ── v1.5.0-beta plugins list ─────────────────────────────────────
  function _renderPluginsList(plugins) {
    const wrap = document.getElementById("plugins-list");
    if (!wrap) return;
    wrap.innerHTML = "";
    if (!plugins || !plugins.length) {
      wrap.textContent = t("plugins.empty") || "(no plugins installed)";
      return;
    }
    for (const p of plugins) {
      const row = document.createElement("div");
      row.style.cssText = "display:flex; align-items:center; gap:8px; padding:4px 0; border-bottom:1px dashed var(--border,#333);";
      const ic = document.createElement("span");
      ic.style.cssText = "width:22px; height:22px; display:inline-block; opacity:0.8;";
      if (p.iconSvg && p.iconSvg.indexOf("<svg") === 0) {
        ic.innerHTML = p.iconSvg;
      } else {
        ic.textContent = "🧩";
      }
      row.appendChild(ic);
      const meta = document.createElement("span");
      meta.style.cssText = "flex:1;";
      meta.innerHTML = "<b>" + (p.label || p.name) + "</b> " +
        "<span style='opacity:0.6;'>v" + (p.version || "?") +
        (p.author ? " · " + p.author : "") + "</span>";
      row.appendChild(meta);
      const typ = document.createElement("code");
      typ.style.cssText = "font-size:0.85em; opacity:0.7;";
      typ.textContent = "plugin/" + p.name;
      row.appendChild(typ);
      wrap.appendChild(row);
    }
  }
  // Catalogue arrives with each settings push (`msg.plugins`).
  const _plugRescan = document.getElementById("plugins-rescan");
  if (_plugRescan) _plugRescan.addEventListener("click", () => {
    sendCmd({ type: "system-action", action: "rescan-plugins" });
  });
  const _plugOpen = document.getElementById("plugins-open-folder");
  if (_plugOpen) _plugOpen.addEventListener("click", () => {
    sendCmd({ type: "system-action", action: "open-plugins-folder" });
  });
})();

if (els.mirrorSelect) {
  els.mirrorSelect.addEventListener("change", () => {
    const v = els.mirrorSelect.value;
    const target = v === "" ? null : parseInt(v, 10);
    setSetting("mirrorOf", target);
  });
}

if (popoverMirrorSel) {
  popoverMirrorSel.addEventListener("change", () => {
    const v = popoverMirrorSel.value;
    const target = v === "" ? null : parseInt(v, 10);
    setSetting("mirrorOf", target);
  });
}

if (popoverResetBtn) {
  popoverResetBtn.addEventListener("click", () => {
    if (els.resetScreenBtn) els.resetScreenBtn.click();
    hideScreenPopover();
  });
}
