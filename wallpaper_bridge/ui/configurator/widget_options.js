// Options window of one widget.
"use strict";

function openOptionsModal(widget) {
  const def = WIDGET_CATALOG[widget.type];
  if (!def) return;
  modalState = { id: widget.id, options: { ...(widget.options || {}) } };
  els.modalTitle.textContent = t("modal.configure", { label: _widgetLabel(def) });
  els.modalBody.innerHTML = "";
  // Hardware-sensor widget: repopulate the sensor-path dropdown from
  // /hwmon/sensors right before each modal open, so a freshly-started
  // LibreHardwareMonitor instance becomes visible without reloading
  // the Configurator. When LHM isn't running we leave the placeholder
  // option in place; the existing value (if any) keeps its
  // backward-compat selection so old widgets don't reset to blank
  // just because LHM crashed.
  if (widget.type === "hardware-sensor") {
    refreshHardwareSensorSchema(def, modalState.options.sensorPath || "");
  }
  // Build a unified list: widget-specific fields followed by the
  // universal block. Defaults backfill into modalState.options when
  // a widget's never been edited so the dropdowns show the right
  // current values instead of empty.
  if (modalState.options.textAlign == null) modalState.options.textAlign = "left";
  if (modalState.options.textScale == null) modalState.options.textScale = 1;
  if (modalState.options.tileStyle == null) modalState.options.tileStyle = "inherit";
  const allFields = [
    ...def.schema,
    { _divider: t("widget.opts.universal") || "Layout (applies to all widgets)" },
    ...UNIVERSAL_WIDGET_FIELDS,
  ];
  for (const field of allFields) {
    if (field._divider) {
      const div = document.createElement("div");
      div.style.cssText = "margin: 12px 0 4px; padding-top: 10px; border-top: 1px solid var(--border); color: var(--text-dim); font-size: var(--fs-xs); text-transform: uppercase; letter-spacing: 0.06em;";
      div.textContent = field._divider;
      els.modalBody.appendChild(div);
      continue;
    }
    const row = document.createElement("div");
    if (field.type === "boolean") {
      row.className = "check-row";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.id = "f-" + field.key;
      cb.checked = !!modalState.options[field.key];
      cb.addEventListener("change", () => { modalState.options[field.key] = cb.checked; });
      const lbl = document.createElement("label");
      lbl.htmlFor = "f-" + field.key;
      lbl.textContent = field.label;
      row.appendChild(cb); row.appendChild(lbl);
    } else {
      row.className = "row";
      const lbl = document.createElement("label");
      lbl.htmlFor = "f-" + field.key;
      lbl.textContent = field.label;
      row.appendChild(lbl);
      let input;
      if (field.type === "select") {
        input = document.createElement("select");
        // v1.2.13: opt-in <optgroup> support. If a field option carries
        // a `group` property we batch consecutive same-group options
        // into one <optgroup>. Options without `group` go straight onto
        // the <select> root. Used by the hardware-sensor picker so a
        // 300-item flat dropdown becomes a categorised tree.
        let currentGroup = null;
        let currentGroupEl = null;
        for (const opt of field.options) {
          const o = document.createElement("option");
          let group = null;
          if (typeof opt === "string") {
            o.value = opt; o.textContent = opt;
          } else {
            o.value = String(opt.value); o.textContent = opt.label;
            group = opt.group || null;
          }
          if (group) {
            if (group !== currentGroup) {
              currentGroupEl = document.createElement("optgroup");
              currentGroupEl.label = group;
              input.appendChild(currentGroupEl);
              currentGroup = group;
            }
            currentGroupEl.appendChild(o);
          } else {
            input.appendChild(o);
            currentGroup = null;
            currentGroupEl = null;
          }
        }
        input.value = String(modalState.options[field.key] ?? "");
        input.addEventListener("change", () => {
          let v = input.value;
          // coerce numeric option values back to numbers
          if (field.options.some((o) => typeof o === "object" && typeof o.value === "number")) {
            v = parseFloat(v);
          }
          modalState.options[field.key] = v;
        });
      } else if (field.type === "textarea") {
        input = document.createElement("textarea");
        input.rows = 3;
        input.value = modalState.options[field.key] || "";
        input.addEventListener("input", () => { modalState.options[field.key] = input.value; });
      } else if (field.type === "number") {
        input = document.createElement("input");
        input.type = "number";
        input.step = "any";
        input.value = String(modalState.options[field.key] ?? "");
        input.addEventListener("change", () => {
          const v = parseFloat(input.value);
          modalState.options[field.key] = isFinite(v) ? v : input.value;
        });
      } else {
        input = document.createElement("input");
        input.type = "text";
        input.value = modalState.options[field.key] || "";
        input.addEventListener("input", () => { modalState.options[field.key] = input.value; });
      }
      input.id = "f-" + field.key;
      row.appendChild(input);
    }
    els.modalBody.appendChild(row);
  }
  els.modal.classList.add("on");
}

els.modalCancel.addEventListener("click", () => { els.modal.classList.remove("on"); modalState = null; });
els.modalSave  .addEventListener("click", () => {
  if (!modalState) return;
  sendCmd({ type: "widget-update", id: modalState.id, options: modalState.options });
  els.modal.classList.remove("on");
  modalState = null;
  toast("Saved widget options", "good");
});
els.modal.addEventListener("click", (e) => {
  if (e.target === els.modal) { els.modal.classList.remove("on"); modalState = null; }
});
