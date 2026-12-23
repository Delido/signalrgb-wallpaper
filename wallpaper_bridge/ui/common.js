// Shared by the Configurator and the Builder. Loaded first.
"use strict";

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

// Start-up work that needs functions from files loaded later. A fetch or
// a 0 ms timer started while the scripts are still loading can come back
// before the last one has run, so it has to go through here.
const _readyQueue = [];
function onReady(fn) { _readyQueue.push(fn); }
function runReady() {
  for (const fn of _readyQueue.splice(0)) {
    // One failing part must not take the rest of the page with it.
    try { fn(); } catch (e) { console.error("start-up:", e); }
  }
}
