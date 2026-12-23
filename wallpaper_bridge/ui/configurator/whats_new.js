// "What's new" window.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// v2.3.1: "What's new" modal — auto-fires once per APP_VERSION,
// re-openable via the header button. Bridge ships the release-notes
// body inline in `bridgeState.releaseNotes` (already localised via
// body_en / body_de keys) so we never touch the network.
// ─────────────────────────────────────────────────────────────────────────────
let _whatsNewShown = false;

// Tiny Markdown subset → HTML. Handles paragraphs (blank-line
// split), `**bold**`, `*italic*`, `` `code` ``, leading "- " or
// "• " as <li>, and "**Section header**" lines as <h3>. Anything
// fancier (links, tables, images) gets escaped through to text.
// Kept inline because pulling a real Markdown lib for ~5 short
// release notes per release is overkill.
function _renderReleaseNotesMarkdown(src) {
  if (!src) return "";
  const esc = (s) => s.replace(/[&<>]/g, (c) => ({
    "&":"&amp;","<":"&lt;",">":"&gt;"
  }[c]));
  const inline = (s) => esc(s)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])\*([^*\s][^*]*[^*\s]|[^*\s])\*(?=[\s).,;:!?]|$)/g,
             "$1<em>$2</em>");
  const blocks = src.replace(/\r\n/g, "\n").split(/\n\n+/);
  const out = [];
  for (const block of blocks) {
    const lines = block.split("\n");
    // Bullet list — every line starts with "- " or "• "
    if (lines.every(l => /^\s*[-•]\s+/.test(l))) {
      out.push("<ul>" +
        lines.map(l =>
          "<li>" + inline(l.replace(/^\s*[-•]\s+/, "")) + "</li>"
        ).join("") +
        "</ul>");
      continue;
    }
    // Single-line **header** → h3
    if (lines.length === 1 && /^\*\*[^*]+\*\*$/.test(lines[0].trim())) {
      out.push("<h3>" + inline(lines[0].trim().replace(/^\*\*|\*\*$/g, "")) + "</h3>");
      continue;
    }
    out.push("<p>" + lines.map(inline).join("<br>") + "</p>");
  }
  return out.join("");
}

function _renderWhatsNewModal(notes, opts) {
  if (!notes) return;
  const lang = (typeof _lang !== "undefined" && _lang === "de") ? "de" : "en";
  const title = notes["title_" + lang] || notes.title_en || t("whats_new.title");
  const body  = notes["body_" + lang]  || notes.body_en  || "";
  els.whatsNewTitle.textContent = title;
  els.whatsNewBody.innerHTML = _renderReleaseNotesMarkdown(body);
  if (bridgeState && bridgeState.changelogUrl) {
    els.whatsNewChangelog.href = bridgeState.changelogUrl;
  } else {
    els.whatsNewChangelog.href = "https://github.com/Delido/signalrgb-wallpaper/blob/main/CHANGELOG.md";
  }
  els.whatsNewModal.classList.add("on");
  // Stash whether the close should write lastSeenAppVersion — we
  // only persist on the auto-fire path, not when the user opens
  // the modal via the header button (which is idempotent).
  els.whatsNewModal.dataset.persistOnClose = opts && opts.persistOnClose ? "1" : "";
}

function _closeWhatsNewModal() {
  if (!els.whatsNewModal.classList.contains("on")) return;
  const persist = els.whatsNewModal.dataset.persistOnClose === "1";
  els.whatsNewModal.classList.remove("on");
  els.whatsNewModal.dataset.persistOnClose = "";
  if (persist && bridgeState && bridgeState.appVersion) {
    sendCmd({ type: "bridge-setting-update",
              key: "lastSeenAppVersion", value: bridgeState.appVersion });
  }
}

function _maybeShowWhatsNew(state) {
  if (_whatsNewShown) return;
  if (!state || !state.appVersion) return;
  // PREVIEW_MODE: the live-preview iframe gets the same bridge
  // settings push as the main Configurator. Suppress the modal
  // there so the user doesn't see two stacked popups.
  if (typeof PREVIEW_MODE !== "undefined" && PREVIEW_MODE) return;
  const current = String(state.appVersion);
  const lastSeen = String(state.lastSeenAppVersion || "");
  if (current && current !== lastSeen) {
    _whatsNewShown = true;
    _renderWhatsNewModal(state.releaseNotes, { persistOnClose: true });
  }
}

// Header "✨ Neu" button — opens the modal with current bridge's
// release notes regardless of lastSeenAppVersion. No persist on
// close (the user has obviously seen the notes by now).
if (els.headerWhatsNew) {
  els.headerWhatsNew.addEventListener("click", () => {
    const notes = bridgeState && bridgeState.releaseNotes;
    if (notes) _renderWhatsNewModal(notes, { persistOnClose: false });
  });
}
if (els.whatsNewDismiss) {
  els.whatsNewDismiss.addEventListener("click", _closeWhatsNewModal);
}
// Backdrop click + Esc to dismiss.
if (els.whatsNewModal) {
  els.whatsNewModal.addEventListener("click", (e) => {
    if (e.target === els.whatsNewModal) _closeWhatsNewModal();
  });
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && els.whatsNewModal &&
      els.whatsNewModal.classList.contains("on")) {
    _closeWhatsNewModal();
  }
});
