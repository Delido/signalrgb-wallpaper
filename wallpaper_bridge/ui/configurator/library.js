// Wallpaper library, packs, upload.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Wallpaper library — fetched once from /library/list, rendered as a
// horizontal strip of thumbnail tiles in the Background section. Clicking
// a tile uploads the matching PNG to the active screen via the existing
// /screen/N/background endpoint (same code path Builder's Apply uses).
// ─────────────────────────────────────────────────────────────────────────────

let libraryCatalogue = null;

// v2.3.1-beta.1: defensive filter reset extracted into a helper so
// every catalogue refresh (initial load + post-delete refreshLibrary
// + after-pack-install / -uninstall) re-validates the active
// filters. Pre-2.3.1-beta.1 this only ran at initial load — a bulk
// delete or right-click delete that removed the last item of a
// chip's pack / tag silently left an orphan filter in JS memory and
// the grid then rendered as just the "Add image" tile. Now ANY
// catalogue refresh self-corrects.
function _libraryRevalidateFilters() {
  if (!Array.isArray(libraryCatalogue) || libraryCatalogue.length === 0) return;
  if (_libraryPack) {
    const packKeys = new Set();
    for (const it of libraryCatalogue) packKeys.add(it.pack || "user");
    if (!packKeys.has(_libraryPack)) {
      _libraryPack = "";
      try { localStorage.removeItem("cfg.libraryPack"); } catch (_) {}
    }
  }
  if (_libraryTag) {
    const hasTag = libraryCatalogue.some(
      (it) => Array.isArray(it.tags) && it.tags.includes(_libraryTag));
    if (!hasTag) _libraryTag = "";
  }
}

onReady(async function loadLibrary() {
  try {
    const resp = await fetch("/library/list");
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    const cat = await resp.json();
    libraryCatalogue = Array.isArray(cat.items) ? cat.items : [];
  } catch (e) {
    libraryCatalogue = [];
  }
  _libraryRevalidateFilters();
  renderLibraryStrip();
});

// Apply the library sort: pinned tiles first, then explicit user
// order (set by drag-reorder), then by addedAt descending so newest
// uploads bubble to the top, finally by label alphabetical as a
// stable tie-break. Pure function; takes and returns an array.
function sortLibraryItems(items) {
  // v1.7.5: respect the user-picked sort mode from the Library tab's
  // dropdown. Pinned items always float to the top within whichever
  // sort axis is active — the pin is meant to override the natural
  // order.
  const mode = _librarySort;
  return items.slice().sort((a, b) => {
    const ap = a.pinned ? 1 : 0;
    const bp = b.pinned ? 1 : 0;
    if (ap !== bp) return bp - ap;
    if (mode === "name") {
      return (a.label || a.id || "")
        .localeCompare(b.label || b.id || "");
    }
    const aA = typeof a.addedAt === "number" ? a.addedAt : 0;
    const bA = typeof b.addedAt === "number" ? b.addedAt : 0;
    if (mode === "addedAt") {
      // Explicit oldest-first.
      if (aA !== bA) return aA - bA;
      return (a.label || a.id || "").localeCompare(b.label || b.id || "");
    }
    // Default mode "newest" — also the legacy behaviour:
    //   user-set order > addedAt desc > label.
    const aHasOrder = typeof a.order === "number";
    const bHasOrder = typeof b.order === "number";
    if (aHasOrder && bHasOrder) return a.order - b.order;
    if (aHasOrder) return -1;
    if (bHasOrder) return 1;
    if (aA !== bA) return bA - aA;
    return (a.label || a.id || "").localeCompare(b.label || b.id || "");
  });
}

// v1.6.1-beta library categories: which category to show in the
// strip. "all" shows everything; "background" hides templates;
// "template" hides backgrounds; "pinned" shows only pinned items
// regardless of category. State persisted in localStorage so the
// chip survives a page reload.
let _libraryFilter = (function () {
  try { return localStorage.getItem("cfg.libraryFilter") || "all"; }
  catch (_) { return "all"; }
})();
// v2.3.0-beta.1: library multi-select state. Off by default; the
// "Auswahl" toolbar button toggles it. Selection set is a Map of
// filename → true, not persisted (intentionally — leaving select mode
// or refreshing always starts with an empty selection so the next
// session doesn't risk an accidental bulk delete).
let _libSelectMode = false;
const _libSelected = new Set();
function _libToggleSelected(file, btn) {
  if (_libSelected.has(file)) {
    _libSelected.delete(file);
    if (btn) btn.classList.remove("lib-selected");
  } else {
    _libSelected.add(file);
    if (btn) btn.classList.add("lib-selected");
  }
  _libUpdateBulkBar();
}
function _libUpdateBulkBar() {
  const bar = document.getElementById("library-bulk-bar");
  const cnt = document.getElementById("library-bulk-count");
  if (!bar) return;
  bar.hidden = !_libSelectMode;
  if (cnt) {
    cnt.textContent = t("library.multiselect.count",
                         { n: _libSelected.size });
  }
}
function _libSetSelectMode(on) {
  _libSelectMode = !!on;
  document.body.classList.toggle("lib-selecting", _libSelectMode);
  const tgl = document.getElementById("library-multiselect-btn");
  if (tgl) {
    tgl.classList.toggle("active", _libSelectMode);
    tgl.textContent = _libSelectMode
      ? t("library.multiselect.exit")
      : t("library.multiselect.toggle");
  }
  if (!_libSelectMode) _libSelected.clear();
  _libUpdateBulkBar();
}
// v1.7.5: sort mode, search query, active tag — all persisted to
// localStorage so the user's view survives a page reload.
let _librarySort = (function () {
  try { return localStorage.getItem("cfg.librarySort") || "newest"; }
  catch (_) { return "newest"; }
})();
let _librarySearch = "";
let _libraryTag = "";   // empty string = no tag filter
// v1.7.5 wave 2: per-pack filter chip. Empty = "All sources".
let _libraryPack = (function () {
  try { return localStorage.getItem("cfg.libraryPack") || ""; }
  catch (_) { return ""; }
})();
function setLibraryFilter(f) {
  _libraryFilter = f;
  try { localStorage.setItem("cfg.libraryFilter", f); } catch (_) {}
  renderLibraryStrip();
}
function setLibrarySort(mode) {
  _librarySort = mode;
  try { localStorage.setItem("cfg.librarySort", mode); } catch (_) {}
  renderLibraryStrip();
}
function setLibrarySearch(q) {
  _librarySearch = (q || "").trim().toLowerCase();
  renderLibraryStrip();
}
function setLibraryTag(tag) {
  _libraryTag = (_libraryTag === tag) ? "" : tag;
  renderLibraryStrip();
}
function setLibraryPack(pack) {
  _libraryPack = (_libraryPack === pack) ? "" : pack;
  try { localStorage.setItem("cfg.libraryPack", _libraryPack); } catch (_) {}
  renderLibraryStrip();
}
function _itemPassesFilter(item) {
  const cat = item.category || "both";
  switch (_libraryFilter) {
    case "background":
      if (!(cat === "background" || cat === "both")) return false;
      break;
    case "template":
      if (!(cat === "template" || cat === "both")) return false;
      break;
    case "pinned":
      if (!item.pinned) return false;
      break;
  }
  // v1.7.5: substring search over label + id + tags.
  if (_librarySearch) {
    const hay = (item.label || "").toLowerCase()
              + " " + (item.id || "").toLowerCase()
              + " " + (Array.isArray(item.tags)
                       ? item.tags.join(" ").toLowerCase() : "");
    if (!hay.includes(_librarySearch)) return false;
  }
  // v1.7.5: active tag chip — strict equality against the item's
  // tag list. Empty `_libraryTag` means "no tag filter".
  if (_libraryTag) {
    const tags = Array.isArray(item.tags) ? item.tags : [];
    if (!tags.includes(_libraryTag)) return false;
  }
  // v1.7.5 wave 2: pack source chip. "user" matches items without a
  // pack field (own uploads); any other value is a strict equality
  // check against item.pack.
  if (_libraryPack) {
    const itemPack = item.pack || "user";
    if (itemPack !== _libraryPack) return false;
  }
  return true;
}

function renderLibraryStrip() {
  if (!els.libraryStrip) return;
  els.libraryStrip.innerHTML = "";

  // v1.6.1-beta R2.1: filter chips render into their own row above
  // the grid (separate DOM element added in the HTML), so they
  // don't share a flex-wrap row with the tiles. Pure-CSS styling
  // (.lib-filter-chip + .active modifier) — no inline `style=`.
  const filterRow = document.getElementById("library-filter-row");
  if (filterRow) {
    filterRow.innerHTML = "";
    for (const f of ["all", "background", "template", "pinned"]) {
      const c = document.createElement("button");
      c.type = "button";
      c.className = "lib-filter-chip" + (_libraryFilter === f ? " active" : "");
      c.textContent = t("bg.library.filter." + f);
      c.addEventListener("click", () => setLibraryFilter(f));
      filterRow.appendChild(c);
    }
  }
  // v1.7.5: tag chips. Collected from every catalogue entry's `tags`
  // array. Sorted alphabetically + capped at 20 chips so the row
  // doesn't blow up on libraries with hundreds of tags.
  const tagRow = document.getElementById("library-tag-row");
  if (tagRow) {
    tagRow.innerHTML = "";
    const tagCounts = new Map();
    for (const it of (libraryCatalogue || [])) {
      if (!Array.isArray(it.tags)) continue;
      for (const tg of it.tags) {
        if (!tg) continue;
        tagCounts.set(tg, (tagCounts.get(tg) || 0) + 1);
      }
    }
    if (tagCounts.size > 0) {
      const tags = Array.from(tagCounts.entries())
        .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
        .slice(0, 20)
        .map(e => e[0])
        .sort((a, b) => a.localeCompare(b));
      for (const tag of tags) {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "lib-tag-chip"
          + (_libraryTag === tag ? " active" : "");
        chip.textContent = tag;
        chip.addEventListener("click", () => setLibraryTag(tag));
        tagRow.appendChild(chip);
      }
    }
  }
  // v1.7.5 wave 2: source-pack chips. Each library entry carries an
  // optional `pack` field (set by the installer for essentials, set
  // by the bridge after a pack download, absent for user uploads).
  // We aggregate counts per pack and emit one chip per source so the
  // user can filter the grid by "where this image came from". The
  // row only renders when there are ≥ 2 distinct sources — a fresh
  // install with only the 6 bundled tiles + 0 packs doesn't need
  // the row.
  const packRow = document.getElementById("library-pack-row");
  if (packRow) {
    packRow.innerHTML = "";
    const packCounts = new Map();
    for (const it of (libraryCatalogue || [])) {
      const key = it.pack || "user";
      packCounts.set(key, (packCounts.get(key) || 0) + 1);
    }
    if (packCounts.size >= 2) {
      // Stable order: bundled first, then alphabetical pack ids,
      // user uploads last. Matches the natural reading order.
      const keys = Array.from(packCounts.keys()).sort((a, b) => {
        if (a === "bundled") return -1;
        if (b === "bundled") return 1;
        if (a === "user") return 1;
        if (b === "user") return -1;
        return a.localeCompare(b);
      });
      // "All sources" reset chip leads the row.
      const allChip = document.createElement("button");
      allChip.type = "button";
      allChip.className = "lib-tag-chip"
        + (_libraryPack === "" ? " active" : "");
      allChip.textContent = t("bg.library.pack.all");
      allChip.addEventListener("click", () => setLibraryPack(""));
      packRow.appendChild(allChip);
      for (const key of keys) {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "lib-tag-chip lib-pack-chip"
          + (_libraryPack === key ? " active" : "");
        const label = key === "bundled" ? t("bg.library.pack.bundled")
                    : key === "user"    ? t("bg.library.pack.user")
                    : key;
        chip.textContent = `${label} · ${packCounts.get(key)}`;
        chip.addEventListener("click", () => setLibraryPack(key));
        packRow.appendChild(chip);
      }
    }
  }

  // v1.6.1-beta R2.1: "Add image" lives inside the grid as a dashed
  // tile, so it lines up with the other tiles instead of orphaning
  // below them. Click forwards to the hidden file input.
  const addTile = document.createElement("button");
  addTile.type = "button";
  addTile.className = "lib-tile lib-tile-add";
  addTile.title = t("bg.library.upload");
  addTile.innerHTML =
    '<span class="add-plus">+</span>' +
    '<span class="add-label">' + escapeHtml(t("bg.library.upload")) + '</span>';
  addTile.addEventListener("click", () => {
    const inp = document.getElementById("lib-upload");
    if (inp) inp.click();
  });
  els.libraryStrip.appendChild(addTile);

  if (!libraryCatalogue || libraryCatalogue.length === 0) {
    // Empty-state hint takes a full row inside the grid via grid-column.
    const empty = document.createElement("span");
    empty.className = "lib-empty";
    empty.dataset.i18n = "bg.library.empty";
    empty.textContent = t("bg.library.empty");
    empty.style.cssText = "grid-column: 1 / -1; padding: 6px 2px;";
    els.libraryStrip.appendChild(empty);
    return;
  }
  let renderedCount = 0;
  // v1.7.5 wave 2: when "All sources" is the active pack filter AND
  // there are at least two distinct sources, render the grid in
  // sub-sections (Bundled / pack ids / Your uploads) separated by
  // small <h4> headers — keeps pack content from melting into the
  // user's own uploads. Otherwise (specific pack chip selected, or
  // single source) the grid stays a flat list.
  const _passing = sortLibraryItems(libraryCatalogue)
    .filter(_itemPassesFilter);
  let _groups;
  if (_libraryPack === "" && _passing.length > 0) {
    const _m = new Map();
    for (const _it of _passing) {
      const _k = _it.pack || "user";
      if (!_m.has(_k)) _m.set(_k, []);
      _m.get(_k).push(_it);
    }
    if (_m.size >= 2) {
      const _ord = (a, b) => {
        if (a === "bundled") return -1;
        if (b === "bundled") return 1;
        if (a === "user")    return 1;
        if (b === "user")    return -1;
        return a.localeCompare(b);
      };
      _groups = Array.from(_m.entries())
        .sort((a, b) => _ord(a[0], b[0]));
    } else {
      _groups = [["", _passing]];
    }
  } else {
    _groups = [["", _passing]];
  }
  for (const [_groupKey, _groupItems] of _groups) {
    if (_groupKey) {
      const _h = document.createElement("h4");
      _h.className = "lib-group-head";
      const _lbl = _groupKey === "bundled" ? t("bg.library.pack.bundled")
                 : _groupKey === "user"    ? t("bg.library.pack.user")
                 : _groupKey;
      _h.textContent = _lbl + " · " + _groupItems.length;
      els.libraryStrip.appendChild(_h);
    }
  for (const item of _groupItems) {
    renderedCount++;
    const btn = document.createElement("button");
    btn.className = "lib-tile" + (item.pinned ? " pinned" : "");
    btn.title = item.label || item.id;
    btn.dataset.file = item.file;
    btn.draggable = true;
    // v1.2.13: tile rendering for video items. CSS background-image
    // can't decode video; without a poster the tile shows up as a
    // blank rectangle. Two fallback layers in order of preference:
    //   1. catalogue carries a .thumb.png companion (uploaded via
    //      the extractVideoPoster() path on the bg-file picker) →
    //      use it as a static CSS background, same as for images.
    //   2. no companion poster (older video uploads, or extraction
    //      failed at upload time) → embed a <video preload="metadata">
    //      element whose first frame the browser renders as a still
    //      poster. Per-tile decode is cheap because the video is
    //      never played (no autoplay, no controls).
    // For pure-image items the original CSS background path is kept.
    const _libVideoExt = /\.(mp4|webm|mov|m4v|mkv)$/i;
    const itemIsVideo = _libVideoExt.test(item.file || "");
    const hasPosterCompanion = item.thumb && item.thumb !== item.file
      && !_libVideoExt.test(item.thumb);
    if (itemIsVideo && !hasPosterCompanion) {
      const v = document.createElement("video");
      v.className = "lib-tile-video";
      v.src = "/library/" + encodeURIComponent(item.file);
      v.muted = true;
      v.playsInline = true;
      v.preload = "metadata";
      v.disablePictureInPicture = true;
      btn.appendChild(v);
    } else {
      // v1.7.5: ?v=<mtime> cache buster. CEF + Chromium honour the
      // ETag added in the same release, but only AFTER they've
      // revalidated once. Folding mtime into the URL changes the
      // cache key so a regenerated thumb is fetched fresh on the
      // next library refresh without waiting for a hard reload.
      const _thumb = item.thumb || item.file;
      const _v = item.mtimeThumb || item.mtime || item.addedAt || 0;
      btn.style.backgroundImage = "url(/library/"
        + encodeURIComponent(_thumb) + "?v=" + _v + ")";
    }
    const lbl = document.createElement("span");
    lbl.className = "label";
    lbl.textContent = item.label || item.id;
    btn.appendChild(lbl);
    // v1.6.1-beta: small category badge in the top-left corner.
    // 🖼 background, 🎨 template, 🔄 both. Skip for "both" so
    // existing libraries (every entry defaults to "both") don't
    // get visually noisier on upgrade.
    const cat = item.category || "both";
    if (cat !== "both") {
      const cb = document.createElement("span");
      cb.className = "lib-tile-cat";
      cb.style.cssText =
        "position:absolute; top:4px; left:4px; padding:1px 4px;" +
        " background:rgba(0,0,0,0.55); border-radius: var(--r-md);" +
        " font-size: var(--fs-xs); pointer-events:none;";
      cb.textContent = cat === "background" ? "🖼" : "🎨";
      cb.title = t("bg.library.cat." + cat);
      btn.appendChild(cb);
    }
    const del = document.createElement("button");
    del.className = "del";
    del.textContent = "×";
    del.title = "Delete";
    del.addEventListener("click", (e) => {
      e.stopPropagation();
      deleteLibraryItem(item);
    });
    btn.appendChild(del);
    // v2.3.0-beta.1: apply selection styling if this file is in the
    // multi-select set. The set survives renders; the visual state
    // gets re-applied here for each new tile element.
    if (_libSelectMode && _libSelected.has(item.file)) {
      btn.classList.add("lib-selected");
    }
    // v2.2.0-beta wave 2: span hover-overlays removed — they
    // cluttered every tile in span mode and the right-click /
    // Apply-dialog routes already cover the same use-case.
    // v2.2.0-beta wave 2: simplified interaction model.
    //   click  → opens the context menu at the click position
    //   dblclick → still applies immediately for power users
    //   hover  → posts the image url to the live-preview iframe so
    //            the wallpaper canvas previews the image in place
    //   leave  → restore the iframe to the real bg
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      _restoreLivePreviewBg();
      // v2.3.0-beta.1: in multi-select mode, clicks toggle the
      // tile's selection state instead of opening the context menu.
      if (_libSelectMode) {
        _libToggleSelected(item.file, btn);
        return;
      }
      showLibraryContextMenu(item, e.clientX, e.clientY);
    });
    btn.addEventListener("dblclick", (e) => {
      e.preventDefault();
      if (_libSelectMode) return;
      _restoreLivePreviewBg();
      applyLibraryItem(item);
    });
    btn.addEventListener("mouseenter", () => _previewLibraryItemInLive(item));
    btn.addEventListener("mouseleave", () => _restoreLivePreviewBg());
    btn.addEventListener("contextmenu", (e) => {
      e.preventDefault();
      _restoreLivePreviewBg();
      showLibraryContextMenu(item, e.clientX, e.clientY);
    });
    btn.addEventListener("dragstart", (e) => {
      _libDragFile = item.file;
      btn.classList.add("dragging");
      _restoreLivePreviewBg();
      hideLibraryContextMenu();
      try {
        e.dataTransfer.effectAllowed = "move";
        e.dataTransfer.setData("text/plain", item.file);
      } catch (_) {}
    });
    btn.addEventListener("dragend", () => {
      btn.classList.remove("dragging");
      _libDragFile = null;
      els.libraryStrip.querySelectorAll(".lib-tile.drop-before, .lib-tile.drop-after")
        .forEach((t) => t.classList.remove("drop-before", "drop-after"));
    });
    btn.addEventListener("dragover", (e) => {
      if (!_libDragFile) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
      const r = btn.getBoundingClientRect();
      const after = (e.clientX - r.left) > r.width / 2;
      btn.classList.toggle("drop-before", !after);
      btn.classList.toggle("drop-after",   after);
    });
    btn.addEventListener("dragleave", () => {
      btn.classList.remove("drop-before", "drop-after");
    });
    btn.addEventListener("drop", (e) => {
      e.preventDefault();
      const src = _libDragFile || (e.dataTransfer && e.dataTransfer.getData("text/plain"));
      const after = btn.classList.contains("drop-after");
      btn.classList.remove("drop-before", "drop-after");
      if (!src || src === item.file) return;
      reorderLibrary(src, item.file, after);
    });
    els.libraryStrip.appendChild(btn);
  }
  }   // end group iteration
  // v1.6.1-beta R2.1: empty-state hint when an active filter (chip
  // other than "all") matches nothing — without it the grid just
  // shows the add-tile and looks broken.
  if (renderedCount === 0 && _libraryFilter !== "all") {
    const hint = document.createElement("span");
    hint.className = "lib-empty";
    hint.style.cssText = "grid-column: 1 / -1; padding: 6px 2px;";
    hint.textContent = t("bg.library.filter_empty");
    els.libraryStrip.appendChild(hint);
  }
}

// ── Library hover-preview ────────────────────────────────────────────────
// A single reusable popup that follows the hovered tile and shows a
// larger 16:9 view of the wallpaper with an animated RGB gradient
// behind. Since wallpapers carry transparent cut-outs (the entire point
// of this app), the gradient bleeds through and previews how the
// SignalRGB glow will look.
let _libPreviewEl = null;
let _libPreviewHideTimer = null;
let _libPreviewItem = null;
let _libPreviewPinned = false;
let _libDragFile = null;

function ensureLibraryPreviewPopup() {
  if (_libPreviewEl) return _libPreviewEl;
  const el = document.createElement("div");
  el.className = "lib-preview-popup";
  // v1.2.13: ship both an <img> and a <video> in the template; the
  // showLibraryPreview() switch picks one based on the item's file
  // type so the popup actually previews videos instead of falling
  // back to a broken-image icon.
  el.innerHTML =
    '<div class="lib-preview-glow"></div>' +
    '<img class="lib-preview-img" alt="">' +
    '<video class="lib-preview-video" muted playsinline loop autoplay ' +
           'preload="metadata" disablepictureinpicture></video>' +
    '<div class="lib-preview-bar">' +
      '<span class="lib-preview-label"></span>' +
      '<button class="lib-preview-apply" type="button"></button>' +
    '</div>';
  el.addEventListener("mouseenter", () => {
    if (_libPreviewHideTimer) {
      clearTimeout(_libPreviewHideTimer); _libPreviewHideTimer = null;
    }
  });
  el.addEventListener("mouseleave", () => scheduleHideLibraryPreview(180));
  const applyBtn = el.querySelector(".lib-preview-apply");
  applyBtn.addEventListener("click", () => {
    const item = _libPreviewItem;
    hideLibraryPreview();
    if (item) applyLibraryItem(item);
  });
  document.body.appendChild(el);
  _libPreviewEl = el;
  return el;
}

function scheduleHideLibraryPreview(delay) {
  if (_libPreviewPinned) return;
  if (_libPreviewHideTimer) clearTimeout(_libPreviewHideTimer);
  _libPreviewHideTimer = setTimeout(() => hideLibraryPreview(), delay);
}

function hideLibraryPreview() {
  if (_libPreviewEl) {
    _libPreviewEl.classList.remove("show");
    _libPreviewEl.classList.remove("pinned");
    // v1.2.13: stop the video element if we were previewing a clip,
    // else the popup keeps decoding in a hidden state and burns GPU.
    const v = _libPreviewEl.querySelector(".lib-preview-video");
    if (v) {
      try { v.pause(); } catch (_) {}
      v.removeAttribute("src");
      try { v.load(); } catch (_) {}
    }
  }
  _libPreviewItem = null;
  _libPreviewPinned = false;
  if (_libPreviewHideTimer) {
    clearTimeout(_libPreviewHideTimer); _libPreviewHideTimer = null;
  }
}

function showLibraryPreview(item, anchorRect, pinned) {
  const el = ensureLibraryPreviewPopup();
  _libPreviewItem = item;
  _libPreviewPinned = !!pinned;
  el.classList.toggle("pinned", _libPreviewPinned);
  // v1.2.13: route videos to the <video> child so the popup can
  // play / show a real frame; images keep using the <img>. We also
  // pause + clear the inactive element so a previously-opened video
  // doesn't keep decoding in the background when the user hovers
  // an image next.
  const imgEl = el.querySelector(".lib-preview-img");
  const vidEl = el.querySelector(".lib-preview-video");
  const isVideo = /\.(mp4|webm|mov|m4v|mkv)$/i.test(item.file || "");
  if (isVideo) {
    imgEl.style.display = "none";
    imgEl.removeAttribute("src");
    vidEl.style.display = "";
    vidEl.src = "/library/" + encodeURIComponent(item.file);
    try { vidEl.load(); } catch (_) {}
    try { vidEl.play().catch(() => {}); } catch (_) {}
  } else {
    vidEl.style.display = "none";
    try { vidEl.pause(); } catch (_) {}
    vidEl.removeAttribute("src");
    try { vidEl.load(); } catch (_) {}
    imgEl.style.display = "";
    imgEl.src = "/library/" + encodeURIComponent(item.file);
  }
  el.querySelector(".lib-preview-label").textContent = item.label || item.id;
  el.querySelector(".lib-preview-apply").textContent = t("bg.library.apply");

  // 16:9 image area + 32px footer. Clamp to viewport with 12px margin.
  const margin = 12;
  const W = Math.min(480, window.innerWidth  - margin * 2);
  const H = Math.min(302, window.innerHeight - margin * 2);
  let x = anchorRect.left + (anchorRect.width / 2) - W / 2;
  x = Math.max(margin, Math.min(window.innerWidth - W - margin, x));
  let y = anchorRect.bottom + 8;
  if (y + H > window.innerHeight - margin) {
    y = anchorRect.top - H - 8;
    if (y < margin) y = margin;
  }
  el.style.left   = x + "px";
  el.style.top    = y + "px";
  el.style.width  = W + "px";
  el.style.height = H + "px";
  el.classList.add("show");
}

// Dismiss on Escape, scroll, or click anywhere outside the popup.
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") hideLibraryPreview();
});
window.addEventListener("scroll", () => hideLibraryPreview(), true);
document.addEventListener("mousedown", (e) => {
  if (!_libPreviewEl || !_libPreviewEl.classList.contains("show")) return;
  if (_libPreviewEl.contains(e.target)) return;
  if (e.target.closest && e.target.closest(".lib-tile")) return;
  hideLibraryPreview();
});

// ── Library right-click context menu ────────────────────────────────────
let _libCtxEl = null;

function ensureLibraryContextMenu() {
  if (_libCtxEl) return _libCtxEl;
  const el = document.createElement("div");
  el.className = "lib-ctx-menu";
  document.body.appendChild(el);
  _libCtxEl = el;
  return el;
}

function hideLibraryContextMenu() {
  if (_libCtxEl) _libCtxEl.classList.remove("show");
}

function showLibraryContextMenu(item, x, y) {
  const el = ensureLibraryContextMenu();
  el.innerHTML = "";

  const make = (label, action, danger) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "lib-ctx-item" + (danger ? " danger" : "");
    b.textContent = label;
    b.addEventListener("click", () => {
      hideLibraryContextMenu();
      action();
    });
    return b;
  };
  const sep = () => {
    const s = document.createElement("div");
    s.className = "lib-ctx-sep";
    return s;
  };

  el.appendChild(make(t("bg.library.ctx.apply"),     () => applyLibraryItem(item)));
  // v1.7.5: explicit 4K row. Only shown if the item ships a 4K
  // sibling. The default "Anwenden" path still picks 4K on a 4K
  // monitor automatically — this row is for users who want to push
  // 4K to an FHD monitor (sharper text on hi-DPI scaling) or vice
  // versa.
  if (item.file4k) {
    el.appendChild(make(t("bg.library.ctx.apply_4k"),
      () => applyLibraryItem(item, undefined, "4k")));
  }

  // v1.7.5: Per-screen apply. Indices below are 0-based to match
  // `activeScreen` + the bridge's /screen/<n>/ endpoints; only the
  // human-facing label gets +1 so Screen 1 reads as "Screen 1".
  const screenN = Math.max(1, screenCount | 0);
  if (screenN > 1) {
    for (let i = 0; i < screenN; i++) {
      const i0 = i;
      const label = t("bg.library.ctx.apply_to_screen", { n: i0 + 1 })
                  + (i0 === activeScreen ? "  •" : "");
      el.appendChild(make(label, () => applyLibraryItem(item, i0)));
    }
  }

  // v1.7.5: Per-tile apply in span mode. For each screen that's set
  // to span-h / span-v, the user gets two extra rows ("links / rechts"
  // or "oben / unten") that route the image into a specific half via
  // canvas composite. Skipped for video items.
  const itemIsVid = /\.(mp4|webm|mov|m4v|mkv)$/i.test(item.file || "");
  if (!itemIsVid) {
    const screens = (_lastConfigSnapshot && Array.isArray(_lastConfigSnapshot.screens))
      ? _lastConfigSnapshot.screens : [];
    let emittedSpanHeader = false;
    for (let i = 0; i < screenN; i++) {
      const s = screens[i] || {};
      const mode = (s.monitorSetup && s.monitorSetup.mode)
                || (i === activeScreen
                    && settings.monitorSetup && settings.monitorSetup.mode)
                || "single";
      if (mode !== "span-h" && mode !== "span-v") continue;
      if (!emittedSpanHeader) {
        el.appendChild(sep());
        emittedSpanHeader = true;
      }
      const [a, b] = mode === "span-h"
        ? [t("bg.library.ctx.span.left"),  t("bg.library.ctx.span.right")]
        : [t("bg.library.ctx.span.top"),   t("bg.library.ctx.span.bottom")];
      const labelA = (screenN > 1
        ? t("bg.library.ctx.tile_prefix_multi", { n: i + 1 }) + " — " + a
        : a);
      const labelB = (screenN > 1
        ? t("bg.library.ctx.tile_prefix_multi", { n: i + 1 }) + " — " + b
        : b);
      el.appendChild(make(labelA,
        () => applyLibraryItemToSpanTile(item, i, 0, mode)));
      el.appendChild(make(labelB,
        () => applyLibraryItemToSpanTile(item, i, 1, mode)));
    }
  }

  el.appendChild(make(t("bg.library.ctx.edit"),      () => editLibraryItemInBuilder(item)));
  el.appendChild(sep());
  const pinLabel = item.pinned
    ? t("bg.library.ctx.unpin")
    : t("bg.library.ctx.pin");
  el.appendChild(make(pinLabel,                      () => pinLibraryItem(item, !item.pinned)));
  // v1.6.1-beta: category picker. One row per category, the active
  // one rendered with a leading check (· no-op when clicked).
  const cat = item.category || "both";
  const catEntry = (key, label) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "lib-ctx-item";
    b.textContent = (cat === key ? "● " : "○ ") + label;
    b.addEventListener("click", () => {
      hideLibraryContextMenu();
      if (cat !== key) setLibraryCategory(item, key);
    });
    return b;
  };
  el.appendChild(sep());
  el.appendChild(catEntry("background", t("bg.library.ctx.cat.background")));
  el.appendChild(catEntry("template",   t("bg.library.ctx.cat.template")));
  el.appendChild(catEntry("both",       t("bg.library.ctx.cat.both")));
  el.appendChild(sep());
  // v2.2.0-beta: in-place rotate / flip. Server side rewrites the
  // WebP (+ thumb + 4K siblings) via Pillow. No Builder roundtrip
  // for what's mostly a "this photo loaded sideways" moment.
  if (!itemIsVid) {
    el.appendChild(make(t("bg.library.ctx.rotate90cw"),
      () => transformLibraryItem(item, "rotate90cw")));
    el.appendChild(make(t("bg.library.ctx.rotate90ccw"),
      () => transformLibraryItem(item, "rotate90ccw")));
    el.appendChild(make(t("bg.library.ctx.rotate180"),
      () => transformLibraryItem(item, "rotate180")));
    el.appendChild(make(t("bg.library.ctx.flipH"),
      () => transformLibraryItem(item, "flipH")));
    el.appendChild(make(t("bg.library.ctx.flipV"),
      () => transformLibraryItem(item, "flipV")));
    el.appendChild(sep());
  }
  // v1.7.5: tag editor — comma-separated prompt. Cheap UI, the bridge
  // normalises (lowercase + dedup + length-cap) so we don't have to.
  el.appendChild(make(t("bg.library.ctx.tags"),      () => editLibraryTags(item)));
  el.appendChild(make(t("bg.library.ctx.rename"),    () => renameLibraryItem(item)));
  el.appendChild(make(t("bg.library.ctx.duplicate"), () => duplicateLibraryItem(item)));
  el.appendChild(sep());
  el.appendChild(make(t("bg.library.ctx.delete"),    () => deleteLibraryItem(item), true));

  // Show first (so we can measure), then clamp to viewport.
  el.classList.add("show");
  const r = el.getBoundingClientRect();
  let nx = x, ny = y;
  if (nx + r.width  > window.innerWidth  - 8) nx = window.innerWidth  - r.width  - 8;
  if (ny + r.height > window.innerHeight - 8) ny = window.innerHeight - r.height - 8;
  el.style.left = Math.max(8, nx) + "px";
  el.style.top  = Math.max(8, ny) + "px";
}

document.addEventListener("mousedown", (e) => {
  if (!_libCtxEl || !_libCtxEl.classList.contains("show")) return;
  if (_libCtxEl.contains(e.target)) return;
  hideLibraryContextMenu();
}, true);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") hideLibraryContextMenu();
});
window.addEventListener("scroll", () => hideLibraryContextMenu(), true);

function editLibraryItemInBuilder(item) {
  // The Builder reads ?library=<file> on load and pre-fills the canvas
  // with that PNG. See builder.html init.
  window.open("/builder?library=" + encodeURIComponent(item.file), "_blank");
}

// v1.7.5: composite-in-place per-span-tile apply. The bridge stores
// one background per screen; in span-h / span-v mode that single
// image is split visually into 2 tiles by the wallpaper. To "apply
// to monitor 1 of a span" we:
//   1. fetch the current screen background bytes
//   2. draw them onto a canvas sized to the screen's full viewport
//   3. cover-fit the new library image into the target tile rect,
//      leaving the other tile area untouched
//   4. POST the composite as the new screen background
// This intentionally diverges from the Builder Wall slot tracking
// (which keeps separate blobs per tile in localStorage). The user
// can still open Builder Wall later for structured editing — the
// composite just shows up as the screen bg there.
async function applyLibraryItemToSpanTile(item, screenIdx, tileIdx, spanMode) {
  // screenIdx is 0-based — matches activeScreen + the bridge's
  // /screen/<n>/background URL convention.
  try {
    const snap = _lastConfigSnapshot && Array.isArray(_lastConfigSnapshot.screens)
      ? _lastConfigSnapshot.screens[screenIdx] : null;
    const W = (snap && snap.viewportW) || settings.viewportW || 1920;
    const H = (snap && snap.viewportH) || settings.viewportH || 1080;

    let tx = 0, ty = 0, tw = W, th = H;
    if (spanMode === "span-h") {
      tw = Math.floor(W / 2);
      tx = tileIdx * tw;
    } else if (spanMode === "span-v") {
      th = Math.floor(H / 2);
      ty = tileIdx * th;
    }

    const canvas = document.createElement("canvas");
    canvas.width  = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d");

    // v1.7.5: preserve the OTHER tile's pixels — but ONLY in that
    // tile's region, never under the target tile. The library WebPs
    // ship with saliency-cut alpha (bright neon -> transparent so
    // SignalRGB underlay shows through). If we drew prev_bg as a
    // full-canvas opaque base, the target tile's transparent neon
    // areas would show prev_bg pixels instead of the underlay.
    // Clip prev_bg to the inverse rect, library to the target rect.
    //
    // v2.4.9: prefer `settings` over `_lastConfigSnapshot` when this is
    // the active screen, and confirm against /config otherwise.
    //
    // The snapshot is refreshed by a 5 s poll (refreshTabLabels), so
    // applying to the second half within five seconds of the first read
    // a stale bgImage: the composite got built on the state from BEFORE
    // the first half and silently discarded it. Reported as "the second
    // half wipes the first" on both Lively and Wallpaper Engine, and
    // visible in the bridge log as a save whose byte count exactly
    // matches the pre-first-half image.
    //
    // `settings` is pushed over the WS immediately after every
    // background upload (bridge.py's /screen/<N>/background route calls
    // push_settings), so for the active screen it is current by the
    // time the user can click again. For any other screen it holds the
    // wrong screen's values, hence the /config read.
    let prevPath = "";
    if (screenIdx === activeScreen && settings && settings.bgImage) {
      prevPath = settings.bgImage;
    } else {
      try {
        const cfgR = await fetch("/config", { cache: "no-store" });
        if (cfgR.ok) {
          const cfg = await cfgR.json();
          const live = Array.isArray(cfg.screens) ? cfg.screens[screenIdx] : null;
          if (live && live.bgImage) prevPath = live.bgImage;
        }
      } catch (_) { /* fall through to the snapshot */ }
      if (!prevPath) prevPath = (snap && snap.bgImage) || "";
    }
    if (prevPath) {
      try {
        const r = await fetch("/image?path=" + encodeURIComponent(prevPath),
                              { cache: "no-store" });
        if (r.ok) {
          const prevImg = await blobToImageBitmap(await r.blob());
          ctx.save();
          ctx.beginPath();
          if (spanMode === "span-h") {
            const ox = tileIdx === 0 ? tw : 0;
            ctx.rect(ox, 0, tw, H);
          } else { // span-v
            const oy = tileIdx === 0 ? th : 0;
            ctx.rect(0, oy, W, th);
          }
          ctx.clip();
          ctx.drawImage(prevImg, 0, 0, W, H);
          ctx.restore();
        }
      } catch (_) { /* no prev bg — other tile stays transparent */ }
    }

    // Cover-fit the library image into the target tile rect with
    // alpha preserved.
    const srcFile = _libraryFileFor(item, snap, "auto");
    const libR = await fetch("/library/" + encodeURIComponent(srcFile));
    if (!libR.ok) throw new Error("library HTTP " + libR.status);
    const lib = await blobToImageBitmap(await libR.blob());
    const scale = Math.max(tw / lib.width, th / lib.height);
    const dw = lib.width * scale;
    const dh = lib.height * scale;
    const dx = tx + (tw - dw) / 2;
    const dy = ty + (th - dh) / 2;
    ctx.save();
    ctx.beginPath();
    ctx.rect(tx, ty, tw, th);
    ctx.clip();
    ctx.drawImage(lib, dx, dy, dw, dh);
    ctx.restore();

    const composite = await new Promise((res) =>
      canvas.toBlob(res, "image/png"));
    const up = await fetch("/screen/" + screenIdx + "/background", {
      method: "POST",
      headers: { "Content-Type": "image/png" },
      body: composite,
    });
    if (!up.ok) throw new Error("upload HTTP " + up.status);

    toast(t("bg.library.applied_to_tile",
            { label: item.label || item.id, n: tileIdx + 1,
              screen: screenIdx + 1 }), "good");
  } catch (e) {
    toast("Tile apply failed: " + e.message, "bad");
  }
}

async function blobToImageBitmap(blob) {
  // createImageBitmap is the modern fast path; fall back to <img>
  // for environments where it's missing (none we ship to, but cheap).
  if (typeof createImageBitmap === "function") {
    try { return await createImageBitmap(blob); } catch (_) {}
  }
  const url = URL.createObjectURL(blob);
  try {
    const img = new Image();
    await new Promise((res, rej) => {
      img.onload = res; img.onerror = rej; img.src = url;
    });
    return img;
  } finally {
    setTimeout(() => URL.revokeObjectURL(url), 0);
  }
}

// v1.7.5: tag editor. Modal with two parts:
//   1. checkbox list of every tag that already exists in the
//      library — fast pick from the curated set without typing
//   2. free-text field for one-off new tags
// Bridge normalises (trim + lowercase + dedup + length/count cap)
// so the dialog can stay dumb. Empty submission wipes tags.
// v2.2.0-beta: in-place rotate / flip via the bridge's PIL pipeline.
// Saves the user from the Library -> Builder -> Apply roundtrip
// for what's usually a one-click correction. Server handles main +
// thumb + 4K siblings together so they stay consistent.
async function transformLibraryItem(item, op) {
  try {
    const r = await fetch("/library/transform", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ file: item.file, op }),
    });
    if (!r.ok) throw new Error("HTTP " + r.status);
    toast(t("bg.library.transform_ok"), "good");
    await refreshLibrary();
  } catch (e) {
    toast("Transform failed: " + e.message, "bad");
  }
}

async function editLibraryTags(item) {
  const current = Array.isArray(item.tags)
    ? item.tags.map((s) => String(s).toLowerCase()) : [];
  // Collect every distinct tag the catalogue carries so the picker
  // shows the actual vocabulary the user has been using. Sort by
  // frequency desc so the most-used tags show up first.
  const counts = new Map();
  for (const it of libraryCatalogue || []) {
    if (!Array.isArray(it.tags)) continue;
    for (const tg of it.tags) {
      const t0 = String(tg).toLowerCase();
      if (t0) counts.set(t0, (counts.get(t0) || 0) + 1);
    }
  }
  const known = [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([t0]) => t0);
  // Make sure current tags appear in the picker even if no other
  // item uses them (rare — the catalogue rebuild keeps user tags).
  for (const tg of current) if (!known.includes(tg)) known.push(tg);

  const picked = new Set(current);
  const overlay = document.createElement("div");
  overlay.className = "lib-tags-overlay";
  overlay.innerHTML = `
    <div class="lib-tags-dialog">
      <header>${t("bg.library.tags_dialog.title")}</header>
      <p class="hint">${t("bg.library.tags_dialog.hint")}</p>
      <div class="lib-tags-grid"></div>
      <label class="lib-tags-extra">
        <span>${t("bg.library.tags_dialog.new_label")}</span>
        <input type="text" placeholder="${t("bg.library.tags_dialog.new_placeholder")}" />
      </label>
      <footer>
        <button type="button" class="btn-secondary">${t("modal.btn.cancel")}</button>
        <button type="button" class="btn-primary">${t("bg.library.tags_dialog.save")}</button>
      </footer>
    </div>`;
  document.body.appendChild(overlay);

  const grid = overlay.querySelector(".lib-tags-grid");
  const extraInput = overlay.querySelector(".lib-tags-extra input");
  for (const tg of known) {
    const lbl = document.createElement("label");
    lbl.className = "lib-tags-chip";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.value = tg;
    cb.checked = picked.has(tg);
    cb.addEventListener("change", () => {
      if (cb.checked) picked.add(tg); else picked.delete(tg);
      lbl.classList.toggle("on", cb.checked);
    });
    if (cb.checked) lbl.classList.add("on");
    lbl.appendChild(cb);
    lbl.appendChild(document.createTextNode(tg));
    grid.appendChild(lbl);
  }

  const cleanup = () => overlay.remove();
  const [btnCancel, btnSave] = overlay.querySelectorAll("footer button");
  btnCancel.addEventListener("click", cleanup);
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) cleanup();
  });
  document.addEventListener("keydown", function onEsc(e) {
    if (e.key === "Escape") {
      document.removeEventListener("keydown", onEsc);
      cleanup();
    }
  });

  btnSave.addEventListener("click", async () => {
    const extra = (extraInput.value || "").split(",")
      .map((s) => s.trim()).filter((s) => s.length > 0);
    const tags = [...picked, ...extra];
    cleanup();
    try {
      const up = await fetch("/library/tags", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ file: item.file, tags }),
      });
      if (!up.ok) throw new Error("HTTP " + up.status);
      toast(t("bg.library.tags_saved"), "good");
      await refreshLibrary();
    } catch (e) {
      toast("Tags update failed: " + e.message, "bad");
    }
  });

  setTimeout(() => extraInput.focus(), 0);
}

async function renameLibraryItem(item) {
  const oldLabel = item.label || item.id;
  const newLabel = prompt(t("bg.library.rename_prompt"), oldLabel);
  if (newLabel == null) return;
  const trimmed = newLabel.trim();
  if (!trimmed || trimmed === oldLabel) return;
  try {
    const r = await fetch("/library/" + encodeURIComponent(item.file));
    if (!r.ok) throw new Error("HTTP " + r.status);
    const blob = await r.blob();
    // v1.6.1-beta: preserve the source entry's category during rename.
    const renameCat = (item.category || "both");
    const up = await fetch("/library/upload?name=" + encodeURIComponent(trimmed)
                           + "&category=" + encodeURIComponent(renameCat), {
      method: "POST",
      headers: { "Content-Type": blob.type || "image/png" },
      body: blob,
    });
    if (!up.ok) throw new Error("upload HTTP " + up.status);
    const del = await fetch("/library/" + encodeURIComponent(item.file),
                            { method: "DELETE" });
    if (!del.ok) console.warn("rename: old file delete failed", del.status);
    toast(t("bg.library.renamed", { from: oldLabel, to: trimmed }), "good");
    await refreshLibrary();
  } catch (e) {
    toast("Rename failed: " + e.message, "bad");
  }
}

async function duplicateLibraryItem(item) {
  const newLabel = (item.label || item.id) + " Copy";
  try {
    const r = await fetch("/library/" + encodeURIComponent(item.file));
    if (!r.ok) throw new Error("HTTP " + r.status);
    const blob = await r.blob();
    // v1.6.1-beta: preserve the source entry's category during duplicate.
    const dupCat = (item.category || "both");
    const up = await fetch("/library/upload?name=" + encodeURIComponent(newLabel)
                           + "&category=" + encodeURIComponent(dupCat), {
      method: "POST",
      headers: { "Content-Type": blob.type || "image/png" },
      body: blob,
    });
    if (!up.ok) throw new Error("upload HTTP " + up.status);
    toast(t("bg.library.duplicated", { label: newLabel }), "good");
    await refreshLibrary();
  } catch (e) {
    toast("Duplicate failed: " + e.message, "bad");
  }
}

// Toggle the pin state for one library entry. Bridge persists the
// flag inside library.json. We mutate the in-memory catalogue too
// so the strip re-renders without a /library/list round-trip.
async function pinLibraryItem(item, pinned) {
  try {
    const r = await fetch("/library/pin", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ file: item.file, pinned: !!pinned }),
    });
    if (!r.ok) throw new Error("HTTP " + r.status);
    item.pinned = !!pinned;
    renderLibraryStrip();
    toast(t(pinned ? "bg.library.pinned_toast" : "bg.library.unpinned_toast",
            { label: item.label || item.id }), "good");
  } catch (e) {
    toast("Pin failed: " + e.message, "bad");
  }
}

// v1.6.1-beta library categories: POST /library/category persists
// the per-item role flag. Tile + cycle-pool re-render after.
async function setLibraryCategory(item, category) {
  try {
    const r = await fetch("/library/category", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ file: item.file, category: category }),
    });
    if (!r.ok) throw new Error("HTTP " + r.status);
    item.category = category;
    renderLibraryStrip();
    toast(t("bg.library.cat_set_toast", {
      label: item.label || item.id, cat: t("bg.library.cat." + category),
    }), "good");
  } catch (e) {
    toast("Category update failed: " + e.message, "bad");
  }
}

// Drag-reorder: place srcFile before/after dstFile in the visible
// sort order. We compute the new order client-side from the already-
// sorted strip, POST it, then refresh so the bridge's truth wins.
async function reorderLibrary(srcFile, dstFile, after) {
  if (!libraryCatalogue || srcFile === dstFile) return;
  const sorted = sortLibraryItems(libraryCatalogue);
  const order = sorted.map((it) => it.file).filter((f) => f !== srcFile);
  const dstIdx = order.indexOf(dstFile);
  if (dstIdx < 0) return;
  order.splice(dstIdx + (after ? 1 : 0), 0, srcFile);
  try {
    const r = await fetch("/library/reorder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ order }),
    });
    if (!r.ok) throw new Error("HTTP " + r.status);
    await refreshLibrary();
  } catch (e) {
    toast(t("bg.library.reorder_failed", { msg: e.message }), "bad");
  }
}

async function refreshLibrary() {
  try {
    const resp = await fetch("/library/list", { cache: "no-store" });
    const cat = await resp.json();
    libraryCatalogue = Array.isArray(cat.items) ? cat.items : [];
  } catch (_) {
    libraryCatalogue = [];
  }
  // v2.3.1-beta.1: bulk-delete (or single delete via context menu)
  // can leave _libraryTag / _libraryPack pointing at a value no
  // remaining item carries. Re-validate every refresh so the grid
  // never goes blank because of an orphan in-memory filter.
  _libraryRevalidateFilters();
  renderLibraryStrip();
}

// v2.0.1: in-app Wallpaper-Pack downloader removed. The matching
// <details> block in the Library tab now points at the GitHub
// release where the pack ZIPs live; the user extracts the
// contents into %LOCALAPPDATA%\SignalRGBWallpaper\library\n// and the bridge picks them up on the next refreshLibrary().


async function deleteLibraryItem(item) {
  const label = item.label || item.id;
  if (!confirm(t("bg.library.delete_confirm", { label }))) return;
  try {
    const resp = await fetch("/library/" + encodeURIComponent(item.file),
                             { method: "DELETE" });
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    toast(t("bg.library.deleted", { label }), "good");
    await refreshLibrary();
  } catch (e) {
    toast("Delete failed: " + e.message, "bad");
  }
}

// Upload via the visible "Add image…" input. We strip the extension
// from the original filename, send the bytes to /library/upload?name=…,
// then refresh the strip so the new tile appears immediately.
const _libUpload = document.getElementById("lib-upload");
if (_libUpload) {
  _libUpload.addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = "";   // allow re-uploading the same name in one session
    if (!file) return;
    await uploadFileToLibrary(file);
  });
}

// v2.2.0-beta: Library hint "Open folder" button + auto-cut toggle
// persistence wire-up.
document.addEventListener("DOMContentLoaded", () => {
  const btn = document.getElementById("lib-open-folder-btn");
  if (btn) btn.addEventListener("click", async () => {
    try {
      const r = await fetch("/library/openfolder", { method: "POST" });
      if (!r.ok) throw new Error("HTTP " + r.status);
    } catch (e) {
      toast("Open folder failed: " + e.message, "bad");
    }
  });
  const autocut = document.getElementById("library-autocut");
  if (autocut) {
    try {
      autocut.checked = localStorage.getItem("cfg.libraryAutoCut") === "1";
    } catch (_) {}
    autocut.addEventListener("change", () => {
      try {
        localStorage.setItem("cfg.libraryAutoCut",
                             autocut.checked ? "1" : "0");
      } catch (_) {}
    });
  }
  // v2.3.0-beta.1: library multi-select wiring.
  const msBtn = document.getElementById("library-multiselect-btn");
  if (msBtn) {
    msBtn.addEventListener("click", () => _libSetSelectMode(!_libSelectMode));
  }
  const bSelAll = document.getElementById("library-bulk-select-all");
  if (bSelAll) {
    bSelAll.addEventListener("click", () => {
      if (!Array.isArray(libraryCatalogue)) return;
      // v2.3.0-beta.2 fix: only select items that pass the active
      // category / source / tag / search filter — picking "Alle
      // auswählen" while filtered to a single source used to pull in
      // every catalogue entry, then the user saw 66 selected and
      // deleted the wrong stuff. _itemPassesFilter is the same
      // predicate the grid renderer uses, so the selection always
      // matches what's visible on screen.
      for (const it of libraryCatalogue) {
        if (it && it.file && _itemPassesFilter(it)) {
          _libSelected.add(it.file);
        }
      }
      document.querySelectorAll(".lib-tile").forEach((el) => {
        if (el.dataset && el.dataset.file
            && _libSelected.has(el.dataset.file)) {
          el.classList.add("lib-selected");
        }
      });
      _libUpdateBulkBar();
    });
  }
  const bClear = document.getElementById("library-bulk-clear");
  if (bClear) {
    bClear.addEventListener("click", () => {
      _libSelected.clear();
      document.querySelectorAll(".lib-tile.lib-selected")
        .forEach((el) => el.classList.remove("lib-selected"));
      _libUpdateBulkBar();
    });
  }
  const bDel = document.getElementById("library-bulk-delete");
  if (bDel) {
    bDel.addEventListener("click", async () => {
      const files = Array.from(_libSelected);
      if (files.length === 0) return;
      if (!confirm(t("library.multiselect.delete_confirm",
                     { n: files.length }))) return;
      bDel.disabled = true;
      let ok = 0, fail = 0;
      for (const f of files) {
        try {
          const r = await fetch("/library/" + encodeURIComponent(f),
                                { method: "DELETE" });
          if (r.ok) ok++; else fail++;
        } catch (_) {
          fail++;
        }
      }
      toast(t("library.multiselect.delete_done",
              { ok, fail }), fail ? "bad" : "good");
      _libSelected.clear();
      _libSetSelectMode(false);
      bDel.disabled = false;
      try { if (typeof refreshLibrary === "function") refreshLibrary(); } catch (_) {}
    });
  }
  // v2.3.0-beta: pack browser. Manifest only fetched on first open
  // of the <details> so closed-by-default browsers don't hit GitHub
  // Pages until the user actually asks. Refresh button re-fetches.
  const packsDetails = document.getElementById("library-packs-section");
  const packsRefresh = document.getElementById("packs-refresh-btn");
  if (packsDetails) {
    let loadedOnce = false;
    packsDetails.addEventListener("toggle", () => {
      if (packsDetails.open && !loadedOnce) {
        loadedOnce = true;
        loadPackCatalogue();
      }
    });
  }
  if (packsRefresh) {
    packsRefresh.addEventListener("click", () => loadPackCatalogue());
  }
});

function _formatBytes(n) {
  if (!n) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
  return n.toFixed(n >= 100 ? 0 : 1) + " " + units[i];
}

async function loadPackCatalogue() {
  const statusEl = document.getElementById("packs-status");
  const listEl   = document.getElementById("packs-list");
  if (!statusEl || !listEl) return;
  statusEl.textContent = t("packs.loading");
  listEl.innerHTML = "";
  try {
    const r = await fetch("/packs/list", { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const data = await r.json();
    const packs = Array.isArray(data.packs) ? data.packs : [];
    if (!packs.length) {
      statusEl.textContent = t("packs.empty");
      return;
    }
    statusEl.textContent = "";
    for (const p of packs) renderPackTile(listEl, p);
  } catch (e) {
    statusEl.textContent = t("packs.load_failed", { msg: e.message });
  }
}

function renderPackTile(listEl, p) {
  const lang = (typeof _lang === "string" && _lang) ? _lang : "en";
  const label = (p.label && (p.label[lang] || p.label.en)) || p.id;
  const tile = document.createElement("div");
  tile.className = "pack-tile";
  // v2.3.0-beta.2: preview thumbnail per pack. The image lives next to
  // the manifest on GitHub Pages — one preview-0 WebP per pack id —
  // so the URL is constructible from pack.id without bloating the
  // manifest itself. onerror falls back to the dark solid bg so a
  // missing preview (e.g. a brand-new pack added before the previews
  // got copied to the site) doesn't show a broken-image icon.
  const preview = document.createElement("div");
  preview.className = "pack-preview";
  const previewUrl =
    "https://delido.github.io/signalrgb-wallpaper/library-packs-previews/"
    + encodeURIComponent(p.id) + ".webp";
  // Use an Image() to check availability before attaching as bg, so a
  // 404 silently keeps the solid placeholder instead of triggering a
  // broken-image background.
  const probe = new Image();
  probe.onload = () => {
    preview.style.backgroundImage = "url(" + previewUrl + ")";
  };
  probe.src = previewUrl;
  tile.appendChild(preview);
  const nameRow = document.createElement("div");
  nameRow.className = "pack-name";
  nameRow.textContent = label;
  // Status badge
  const installedVer = parseInt(p.installed_version || 0, 10);
  const manifestVer  = parseInt(p.version || 0, 10);
  const isInstalled  = installedVer > 0;
  const updateAvail  = isInstalled && manifestVer > installedVer;
  if (isInstalled && !updateAvail) {
    const b = document.createElement("span");
    b.className = "pack-badge installed";
    b.textContent = t("packs.badge.installed");
    nameRow.appendChild(b);
  } else if (updateAvail) {
    const b = document.createElement("span");
    b.className = "pack-badge update";
    b.textContent = t("packs.badge.update") + " (v" + installedVer + " → v" + manifestVer + ")";
    nameRow.appendChild(b);
  }
  tile.appendChild(nameRow);
  const meta = document.createElement("div");
  meta.className = "pack-meta";
  meta.textContent = t("packs.meta", {
    count: p.image_count,
    size:  _formatBytes(p.size_bytes),
  });
  tile.appendChild(meta);
  const desc = document.createElement("div");
  desc.className = "pack-desc";
  desc.textContent = p.description || "";
  tile.appendChild(desc);
  const actionWrap = document.createElement("div");
  actionWrap.className = "pack-action";
  if (!isInstalled || updateAvail) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-primary";
    btn.textContent = updateAvail
      ? t("packs.action.update")
      : t("packs.action.load");
    btn.addEventListener("click", () => installPack(p, label, btn));
    actionWrap.appendChild(btn);
  }
  // v2.3.0-beta.1: uninstall lives next to the load action so it's
  // visible whenever the pack is installed (independent of whether
  // an update is also offered). Confirms before nuking to dodge
  // accidental-click data loss.
  if (isInstalled) {
    const unbtn = document.createElement("button");
    unbtn.type = "button";
    unbtn.className = "btn";
    unbtn.style.marginLeft = "6px";
    unbtn.textContent = t("packs.action.uninstall");
    unbtn.addEventListener("click", () => uninstallPack(p, label, unbtn));
    actionWrap.appendChild(unbtn);
  }
  tile.appendChild(actionWrap);
  listEl.appendChild(tile);
}

async function uninstallPack(pack, label, btn) {
  if (!confirm(t("packs.uninstall_confirm", { label }))) return;
  btn.disabled = true;
  const oldText = btn.textContent;
  btn.textContent = "…";
  try {
    const r = await fetch("/packs/uninstall", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pack_id: pack.id }),
    });
    if (!r.ok) {
      let detail = "HTTP " + r.status;
      try { detail = (await r.text()) || detail; } catch (_) {}
      throw new Error(detail);
    }
    const res = await r.json();
    toast(t("packs.uninstalled", { label, n: res.removed || 0 }), "good");
    loadPackCatalogue();
    try { if (typeof refreshLibrary === "function") refreshLibrary(); } catch (_) {}
  } catch (e) {
    toast(t("packs.uninstall_failed", { msg: e.message }), "bad");
    btn.disabled = false;
    btn.textContent = oldText;
  }
}

async function installPack(pack, label, btn) {
  btn.disabled = true;
  const oldText = btn.textContent;
  btn.textContent = "…";
  toast(t("packs.downloading", { label }), "good");
  try {
    const r = await fetch("/packs/install", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        pack_id:      pack.id,
        url:          pack.url,
        sha256:       pack.sha256,
        size_bytes:   pack.size_bytes,
        pack_version: pack.version,
      }),
    });
    if (!r.ok) {
      let detail = "HTTP " + r.status;
      try { detail = (await r.text()) || detail; } catch (_) {}
      throw new Error(detail);
    }
    const res = await r.json();
    toast(t("packs.installed", { label, n: res.extracted || 0 }), "good");
    // Reload pack catalogue (refresh badges + buttons) AND the
    // library grid so the new tiles surface immediately.
    loadPackCatalogue();
    try { if (typeof refreshLibrary === "function") refreshLibrary(); } catch (_) {}
  } catch (e) {
    toast(t("packs.install_failed", { msg: e.message }), "bad");
    btn.disabled = false;
    btn.textContent = oldText;
  }
}

// v2.2.0-beta: shared file → library uploader. Used by the explicit
// "Add image…" picker and by the document-wide drag-and-drop handler.
// Always tags the new entry as a background — the right-click "Use
// as Template" toggle is still one click away if the user wanted it
// for the Builder instead.
async function uploadFileToLibrary(file) {
  const label = file.name.replace(/\.(png|jpe?g|webp|gif|bmp|mp4|webm|mov|m4v)$/i, "");
  const autocut = !!(document.getElementById("library-autocut")
                     && document.getElementById("library-autocut").checked);
  try {
    const buf = await file.arrayBuffer();
    const url = "/library/upload?name=" + encodeURIComponent(label)
              + "&category=background"
              + (autocut ? "&autocut=1" : "");
    const resp = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": file.type || "application/octet-stream" },
      body: buf,
    });
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    toast(t("bg.library.uploaded", { label }), "good");
    await refreshLibrary();
  } catch (err) {
    toast("Upload failed: " + err.message, "bad");
  }
}

// v2.2.0-beta: document-wide drag-and-drop. Drop an image / video
// file anywhere on the Configurator and it lands in the library.
// We mark the active drag-area with a body class so we can fade
// in an overlay hint without re-rendering anything.
(function setupDocumentDragDrop() {
  let dragDepth = 0;
  document.addEventListener("dragenter", (e) => {
    if (!e.dataTransfer || !e.dataTransfer.types.includes("Files")) return;
    dragDepth++;
    document.body.classList.add("dnd-active");
  });
  document.addEventListener("dragleave", () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) document.body.classList.remove("dnd-active");
  });
  document.addEventListener("dragover", (e) => {
    if (!e.dataTransfer || !e.dataTransfer.types.includes("Files")) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
  });
  document.addEventListener("drop", async (e) => {
    dragDepth = 0;
    document.body.classList.remove("dnd-active");
    if (!e.dataTransfer || !e.dataTransfer.files
        || !e.dataTransfer.files.length) return;
    e.preventDefault();
    // Filter to image / video extensions — any other dropped file
    // type would just fail on the bridge side with a confusing
    // 400 error.
    const accepted = /\.(png|jpe?g|webp|gif|bmp|mp4|webm|mov|m4v)$/i;
    for (const f of e.dataTransfer.files) {
      if (!accepted.test(f.name)) continue;
      await uploadFileToLibrary(f);
    }
  });
})();

// v1.2.13: dialog the user gets when they hit Apply on a STILL-image
// library item while the active screen is in a span layout (one
// bridge screen driving two physical monitors). The naive "set
// bgImage" path stretches the single image across the whole
// composite, which usually isn't what the user wants. Videos skip
// this entirely (see the call site) because the Builder's per-tile
// composition is image-only — there's nothing useful it could do
// with an MP4. Resolves to:
//   "stretch" → run the normal applyLibraryItem path (set as the
//               screen's bgImage, span-stretch follows from there)
//   "builder" → open /builder?screen=N&library=<file> in a new tab
//               so the user can compose per-tile via the Monitor
//               Wall workflow that already supports library imports
//   "cancel"  → close, do nothing
function askSpanLibraryChoice(item, spanMode) {
  return new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "modal-backdrop on";
    overlay.style.zIndex = "200";
    const label = escapeHtml(item.label || item.id);
    // v1.7.5 wave 2: lead with the two per-tile options (left/right
    // or top/bottom) — that's the common case the dialog is for.
    // Stretch + Builder demoted to secondary actions.
    const [tile0Label, tile1Label] = spanMode === "span-v"
      ? [t("bg.library.span.top"),  t("bg.library.span.bottom")]
      : [t("bg.library.span.left"), t("bg.library.span.right")];
    overlay.innerHTML =
      '<div class="modal">' +
        '<header><h2>' + t("bg.library.span.title") + '</h2></header>' +
        '<div class="body" style="font-size: var(--fs-md); line-height:1.5;">' +
          t("bg.library.span.body", { label: label }) +
        '</div>' +
        '<div class="actions" style="flex-wrap:wrap; gap:6px;">' +
          '<button class="btn" data-choice="cancel">' +
            t("bg.library.span.cancel") + '</button>' +
          '<button class="btn" data-choice="stretch">' +
            t("bg.library.span.stretch") + '</button>' +
          '<button class="btn" data-choice="builder">' +
            t("bg.library.span.builder") + '</button>' +
          '<button class="btn btn-primary" data-choice="tile0">' +
            tile0Label + '</button>' +
          '<button class="btn btn-primary" data-choice="tile1">' +
            tile1Label + '</button>' +
        '</div>' +
      '</div>';
    function finish(choice) {
      overlay.remove();
      resolve(choice);
    }
    overlay.addEventListener("click", (e) => {
      // Click outside the modal card = cancel
      if (e.target === overlay) finish("cancel");
    });
    overlay.querySelectorAll("button[data-choice]").forEach((b) => {
      b.addEventListener("click", () => finish(b.dataset.choice));
    });
    document.body.appendChild(overlay);
    // Focus the highlighted default so Enter confirms it.
    const primary = overlay.querySelector(".btn-primary");
    if (primary) try { primary.focus(); } catch (_) {}
  });
}

// v1.7.5: pick the right library URL for the screen's actual viewport.
// "auto" (default) -> file4k when the target screen reports >= 1.5x
// the FHD width, FHD otherwise. "fhd"/"4k" let the context-menu force
// a choice. Items without file4k always fall through to the FHD file.
function _libraryFileFor(item, screen, mode) {
  const has4k = !!item.file4k;
  if (mode === "4k" && has4k) return item.file4k;
  if (mode === "fhd")        return item.file;
  if (has4k) {
    const w = (screen && screen.viewportW) || settings.viewportW || 1920;
    if (w >= 2880) return item.file4k;   // 4K range covers 1440p+ too
  }
  return item.file;
}

async function applyLibraryItem(item, screenOverride, resMode) {
  // Pull the full-res PNG and POST it to the bridge as the screen's
  // background. Same endpoint Builder uses; bridge then echoes the new
  // bgImage path back over WS so the wallpaper page refreshes.
  //
  // v1.7.5: screenOverride lets the library context-menu route the
  // image to a specific screen (1-based index) instead of the
  // currently-focused tab. When passed we also skip the span chooser
  // because the user has already picked a concrete monitor.
  //
  // Before overwriting, we snapshot the current background bytes via
  // the /image proxy so a 5-second Undo toast can POST them back if the
  // user changes their mind. The bridge deletes the previous screen-N-*
  // file on each apply, so the snapshot must happen *before* the new
  // POST — there is no other way to recover the bytes afterwards.

  // v1.7.5: 0-based — matches activeScreen + the bridge's
  // /screen/<n>/background URL convention.
  const targetScreen = (typeof screenOverride === "number"
    && screenOverride >= 0) ? screenOverride : activeScreen;

  // v1.2.13: span-mode UX. If this screen drives multiple physical
  // monitors via a span, ask the user how to apply rather than
  // silently stretching a single image across both. Skipped for:
  //   • single-mode screens (the overwhelming majority of users)
  //   • video items, because the Builder's per-tile composition is
  //     a still-image-only workflow — there's nothing useful it
  //     could do with an MP4, and span-stretching a video usually
  //     looks fine because the motion masks distortion. Videos fall
  //     straight through to the normal apply path.
  //   • explicit screenOverride → user already picked a target.
  const monitorMode = (settings && settings.monitorSetup
    && settings.monitorSetup.mode) || "single";
  const itemIsVideo = /\.(mp4|webm|mov|m4v|mkv)$/i.test(item.file || "");
  if (monitorMode !== "single" && !itemIsVideo
      && typeof screenOverride !== "number") {
    const choice = await askSpanLibraryChoice(item, monitorMode);
    if (choice === "cancel") return;
    if (choice === "builder") {
      window.open(
        "/builder?screen=" + targetScreen
          + "&library=" + encodeURIComponent(item.file),
        "_blank"
      );
      return;
    }
    // v1.7.5 wave 2: tile0/tile1 → composite-in-place on the chosen
    // half. Returns immediately so we don't fall through to the
    // full-screen apply path below.
    if (choice === "tile0" || choice === "tile1") {
      await applyLibraryItemToSpanTile(
        item, targetScreen,
        choice === "tile0" ? 0 : 1,
        monitorMode);
      return;
    }
    // "stretch" → fall through to the normal apply path.
  }

  try {
    let undoBlob = null;
    const prevPath = settings.bgImage || "";
    if (prevPath) {
      try {
        const r = await fetch(
          "/image?path=" + encodeURIComponent(prevPath),
          { cache: "no-store" }
        );
        if (r.ok) undoBlob = await r.blob();
      } catch (_) { /* undo just won't be offered */ }
    }

    const snap = _lastConfigSnapshot && Array.isArray(_lastConfigSnapshot.screens)
      ? _lastConfigSnapshot.screens[targetScreen] : null;
    const srcFile = _libraryFileFor(item, snap, resMode || "auto");
    const resp = await fetch("/library/" + encodeURIComponent(srcFile));
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    const blob = await resp.blob();
    const up = await fetch("/screen/" + targetScreen + "/background", {
      method: "POST",
      headers: { "Content-Type": "image/png" },
      body: blob,
    });
    if (!up.ok) throw new Error("upload HTTP " + up.status);

    const msg = t("bg.library.applied", { label: item.label || item.id });
    if (undoBlob && undoBlob.size > 0) {
      const screenAtApply = targetScreen;
      toast(msg, "good", async () => {
        try {
          const undoResp = await fetch(
            "/screen/" + screenAtApply + "/background",
            { method: "POST",
              headers: { "Content-Type": "image/png" },
              body: undoBlob }
          );
          if (!undoResp.ok) throw new Error("HTTP " + undoResp.status);
          toast(t("bg.library.undone"), "good");
        } catch (e) {
          toast("Undo failed: " + e.message, "bad");
        }
      });
    } else {
      toast(msg, "good");
    }
  } catch (e) {
    toast("Library apply failed: " + e.message, "bad");
  }
}

function summariseSnapshot(snap) {
  const bits = [];
  const widgetCount = Array.isArray(snap.widgets) ? snap.widgets.length : 0;
  bits.push(widgetCount + " " + t(widgetCount === 1 ? "presets.widget_one" : "presets.widget_many"));
  if (snap.barLayout)     bits.push(snap.barLayout.replace(/^lay-/, ""));
  if (snap.ambientEffect && snap.ambientEffect !== "off") bits.push(snap.ambientEffect);
  if (snap.pixelfx       && snap.pixelfx       !== "off") bits.push("pixelfx:" + snap.pixelfx);
  if (snap.parallax3d                                  )  bits.push("parallax " + snap.parallax3d);
  if (snap.audioGlow     && snap.audioGlow     !== "off") bits.push("audio:" + snap.audioGlow);
  return bits.join(" · ");
}
