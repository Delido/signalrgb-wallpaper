"""Wallpaper library on disk: catalogue, tags, order, downloadable packs."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.request
from pathlib import Path

from .config import config_path
from .env import BRIDGE_DIR
from .version import APP_VERSION


def _candidate_documents_dirs() -> list[Path]:
    """Every plausible location for the user's "Documents" folder, in
    preference order. Windows redirects Documents to OneDrive on a lot
    of installs — `Path.home() / "Documents"` will exist but be empty
    when that happens, while Inno Setup's `{userdocs}` token routes
    through `SHGetFolderPath(CSIDL_PERSONAL)` and writes to the actual
    OneDrive-backed path. We mirror that resolution here so the
    System-status dialog finds the plugin file in the same place the
    installer dropped it.

    Order:
      1. HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\
         Shell Folders\\Personal — authoritative, matches `{userdocs}`
      2. Detected `~/OneDrive*/Documents` and `~/OneDrive*/Dokumente`
         siblings for users where the registry value lags a sync
      3. Plain `~/Documents` / `~/Dokumente` as the legacy fallback
    """
    seen: set[str] = set()
    out: list[Path] = []
    def add(p: Path | None):
        if p is None:
            return
        try:
            resolved = p.resolve()
        except Exception:
            resolved = p
        key = str(resolved).lower()
        if key in seen:
            return
        seen.add(key)
        out.append(resolved)

    # 1) Registry "Personal" value — the one Windows itself uses.
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
        ) as k:
            value, _ = winreg.QueryValueEx(k, "Personal")
            add(Path(os.path.expandvars(value)))
    except Exception:
        pass
    # User Shell Folders carries the unexpanded version (with env vars
    # like %USERPROFILE%) which can be more accurate when the cache
    # in Shell Folders is stale.
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        ) as k:
            value, _ = winreg.QueryValueEx(k, "Personal")
            add(Path(os.path.expandvars(value)))
    except Exception:
        pass

    # 2) Any OneDrive root under the home folder (personal + corp).
    try:
        home = Path.home()
        for child in home.iterdir():
            name = child.name
            if name.lower().startswith("onedrive") and child.is_dir():
                for doc_name in ("Documents", "Dokumente"):
                    cand = child / doc_name
                    if cand.is_dir():
                        add(cand)
    except Exception:
        pass

    # 3) Plain home/Documents and the German variant.
    for doc_name in ("Documents", "Dokumente"):
        add(Path.home() / doc_name)

    return out


_LIBRARY_SAFE_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789-_"

def _library_slug(label: str, lib: Path) -> str:
    """Make a filesystem-safe slug from a user-provided label, avoiding
    collisions with existing files in `lib`. Trimmed to 60 chars."""
    s = "".join(c if c in _LIBRARY_SAFE_CHARS else "-" for c in (label or "").lower())
    while "--" in s: s = s.replace("--", "-")
    s = s.strip("-") or "untitled"
    s = s[:60]
    base = s
    i = 2
    # v1.2-dev: extension list extended to cover GIF + video so a
    # "spaceship.mp4" upload doesn't collide with an earlier
    # "spaceship.png" of the same slug.
    while any((lib / (base + ext)).exists() for ext in
              (".png", ".jpg", ".jpeg", ".webp", ".gif",
               ".mp4", ".webm", ".mov", ".m4v", ".mkv")):
        base = f"{s}-{i}"
        i += 1
    return base


# v1.7.5: runtime fallback for tag-less entries. Mirrors the build-time
# `_TAG_RULES` in installer/generate_library.py — kept here so an
# upgrade install (where library.json carries `onlyifdoesntexist` and
# the shipped catalogue is never written) still surfaces meaningful
# tag chips on bundled items.
_BRIDGE_TAG_RULES = {
    "cyberpunk":      ["cyberpunk", "neon", "night"],
    "neon":           ["neon", "night"],
    "aurora":         ["aurora", "nature", "night"],
    "synthwave":      ["synthwave", "retro"],
    "tokyo":          ["cyberpunk", "neon", "night", "asian"],
    "rgb":            ["rgb", "gaming", "interior"],
    "skyline":        ["skyline", "city"],
    "city":           ["city"],
    "street":         ["street", "city"],
    "alley":          ["street", "city"],
    "boulevard":      ["street", "city"],
    "backstreet":     ["street", "city"],
    "highway":        ["street", "city"],
    "storefront":     ["street", "city"],
    "vista":          ["city"],
    "holo":           ["cyberpunk", "futuristic"],
    "setup":          ["rgb", "gaming"],
    "studio":         ["rgb", "gaming"],
    "abstract":       ["abstract"],
    "curve":          ["abstract"],
    "geometric":      ["abstract"],
    "panels":         ["abstract"],
    "grid":           ["synthwave", "abstract"],
    "anime":          ["anime"],
    "window":         ["abstract"],
    "mountains":      ["synthwave", "nature"],
    "horizon":        ["synthwave"],
    "sun":            ["synthwave"],
    "pines":          ["nature"],
    "sky":            ["nature"],
    "night":          ["night"],
    "wet":            ["street", "city"],
    "pink":           ["neon"],
    "underwater":     ["underwater", "nature"],
    "jellies":        ["underwater", "nature"],
    "sea":            ["underwater", "nature"],
    "bioluminescent": ["bioluminescent", "nature"],
    "mushroom":       ["bioluminescent", "nature"],
    "forest":         ["nature"],
    "grove":          ["nature"],
    "spaceship":      ["scifi", "futuristic", "interior"],
    "stellar":        ["scifi", "abstract"],
    "quantum":        ["abstract"],
    "plasma":         ["abstract"],
    "web":            ["abstract"],
    "burst":          ["abstract"],
    "wave":           ["abstract"],
    "twin":           ["cyberpunk", "city"],
    "towers":         ["cyberpunk", "city"],
    "cyan":           ["cyberpunk"],
    "magenta":        ["neon"],
    "foggy":          ["night"],
    "bridge":         ["scifi"],
    "curtain":        ["aurora", "nature"],
    "rainy":          ["street"],
    "futuristic":     ["futuristic", "scifi"],
}


def _tags_for_slug_bridge(slug: str) -> list[str]:
    parts = set(slug.lower().split("-"))
    tags: list[str] = []
    seen: set[str] = set()
    for part in parts:
        for taglist in _BRIDGE_TAG_RULES.get(part, ()):
            if taglist not in seen:
                seen.add(taglist)
                tags.append(taglist)
    return tags


# v2.2.2: atomic write + RLock guarding the library.json read-modify-
# write sequence. Pre-v2.2.2 the rebuild + update_item + apply_order
# paths all did `cat_path.write_text(...)` directly. Two problems:
#   1. A crash mid-write leaves an empty / truncated library.json
#      which the next bridge start can't parse → empty Library tab.
#   2. v2.2.0 moved the heavy autocut / transform work into a thread
#      executor. That thread + the asyncio main loop can both hit
#      library.json simultaneously (e.g. user pins an entry while an
#      autocut upload finishes). The later writer wins; the earlier
#      mutation gets silently overwritten. Latent silent data loss.
# `save_config` already used the tmp + replace pattern for config.json;
# this lifts the same approach to library.json + adds an explicit
# lock so the executor + main loop serialise on every catalogue
# mutation.
_LIBRARY_LOCK = threading.RLock()


def _library_write_atomic(cat_path: Path, payload: dict) -> None:
    """Write library.json atomically: dump to a sibling .tmp, then
    rename over the target. The rename is atomic on every modern
    filesystem (NTFS / ReFS / ext4 / APFS), so a reader concurrent
    with the write sees either the old file or the new — never a
    half-written one."""
    tmp = cat_path.with_suffix(cat_path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    tmp.replace(cat_path)


def _library_rebuild_catalogue(lib: Path) -> None:
    """Rescan the library folder and rewrite library.json with one entry
    per image. Files matching `<stem>.thumb.png` are paired as thumbs
    with their main image; everything else becomes a tile without an
    explicit thumb (the Configurator falls back to the main file).

    User-state fields (`pinned`, `order`, `addedAt`) are preserved from
    the previous catalogue if the file still exists — that way an
    upload/delete/rename doesn't wipe the user's pin and drag-reorder
    state. `addedAt` is initialised from file mtime for new entries so
    "sort by newest first" works out of the box for fresh uploads."""
    with _LIBRARY_LOCK:
        _library_rebuild_catalogue_locked(lib)


def _library_rebuild_catalogue_locked(lib: Path) -> None:
    """Body of _library_rebuild_catalogue without the lock — for
    internal callers that already hold _LIBRARY_LOCK."""
    prev_by_file: dict[str, dict] = {}
    cat_path = lib / "library.json"
    if cat_path.exists():
        try:
            prev = json.loads(cat_path.read_text(encoding="utf-8"))
            for it in prev.get("items", []):
                if isinstance(it, dict) and "file" in it:
                    prev_by_file[it["file"]] = it
        except Exception:
            pass

    items = []
    # GIF + video extensions added in v1.2-dev — wallpaper page now
    # routes any *.mp4 / *.webm / *.mov / *.m4v / *.mkv through a
    # <video> element instead of the image-div. GIFs already animated
    # via the CSS background-image path; they're listed here because
    # the library catalogue is what populates the Configurator's
    # picker strip.
    files = sorted([p for p in lib.iterdir()
                    if p.is_file() and p.suffix.lower() in
                    (".png", ".jpg", ".jpeg", ".webp", ".gif",
                     ".mp4", ".webm", ".mov", ".m4v", ".mkv")])
    stems = {p.name for p in files}
    # v1.7.5: dedup by stem so a stem present as both `<stem>.png` and
    # `<stem>.webp` (typical upgrade path: v1.7.4 shipped PNGs, v1.7.5
    # ships WebP — Inno only adds files so both linger on disk until
    # the user manually cleans) collapses into ONE entry. Preference:
    # webp > avif > png > jpg > jpeg > everything else. The
    # [InstallDelete] block in the .iss also wipes the known legacy
    # PNG slugs on install so the duplicates disappear on first
    # upgrade — this is the defence-in-depth path for any future
    # extension change.
    _ext_priority = {".webp": 0, ".avif": 1, ".png": 2, ".jpg": 3,
                     ".jpeg": 3, ".gif": 4}
    _by_stem: dict[str, Path] = {}
    for fp in files:
        stem = fp.stem
        # v1.7.5: skip thumb + 4K siblings — they're paired with
        # their parent slug later.
        if stem.endswith(".thumb") or stem.endswith(".4k"):
            continue
        current = _by_stem.get(stem)
        if current is None:
            _by_stem[stem] = fp
            continue
        cur_prio = _ext_priority.get(current.suffix.lower(), 99)
        new_prio = _ext_priority.get(fp.suffix.lower(), 99)
        if new_prio < cur_prio:
            _by_stem[stem] = fp
    files = sorted(_by_stem.values())
    stems = {p.name for p in lib.iterdir() if p.is_file()}
    for fp in files:
        stem = fp.stem
        if stem.endswith(".thumb") or stem.endswith(".4k"):
            continue
        thumb = None
        for cand in (stem + ".thumb.png", stem + ".thumb.jpg", stem + ".thumb.webp"):
            if cand in stems:
                thumb = cand
                break
        # v1.7.5: 4K sibling — same logic as thumb. Optional; if
        # absent, library.json entry omits `file4k` and the
        # Configurator falls back to the FHD file.
        file4k = None
        for cand in (stem + ".4k.webp", stem + ".4k.png", stem + ".4k.jpg"):
            if cand in stems:
                file4k = cand
                break
        prev_it = prev_by_file.get(fp.name) or {}
        try:
            added_at_default = int(fp.stat().st_mtime * 1000)
        except OSError:
            added_at_default = int(time.time() * 1000)
        # v1.7.5: mtime per file (main + thumb) so the configurator
        # can append ?v=<mtime> to the URL it renders. Without this
        # the CEF cache happily reuses old thumb bytes after a
        # bundle regen — the same file path returns different
        # content but the URL is identical, so the browser never
        # re-fetches. With ?v= different, the cache key differs.
        try:
            mtime_main = int(fp.stat().st_mtime * 1000)
        except OSError:
            mtime_main = added_at_default
        mtime_thumb = mtime_main
        if thumb:
            try:
                mtime_thumb = int((lib / thumb).stat().st_mtime * 1000)
            except OSError:
                pass
        # v1.6.1-beta library categories: "background" (suitable for
        # the wallpaper / auto-cycle pool), "template" (Builder
        # source material — not meant to be shown raw), "both".
        # v1.7.5: default changed from "both" to "background". Real-
        # world: ~95 % of user uploads + every bundled / generated
        # image is a finished wallpaper, not a Builder source. The
        # old default surfaced every uncategorised image in BOTH
        # filter chips ("Hintergründe" + "Vorlagen"), which made
        # the Vorlagen chip useless. "background" is the safer
        # default; users who actually edit images in the Builder
        # set "template" explicitly via the per-entry right-click.
        category = prev_it.get("category") or "background"
        if category not in ("background", "template", "both"):
            category = "background"
        entry = {
            "id":       stem,
            "label":    stem.replace("-", " ").replace("_", " ").title(),
            "file":     fp.name,
            "thumb":    thumb or fp.name,
            "mtime":    mtime_main,
            "mtimeThumb": mtime_thumb,
            "pinned":   bool(prev_it.get("pinned", False)),
            "category": category,
            "order":    prev_it.get("order"),
            "addedAt":  prev_it.get("addedAt", added_at_default),
        }
        if file4k:
            entry["file4k"] = file4k
        # v1.7.5: preserve user-curated `tags` (string list) through
        # the rebuild so the Library tab's chip filter stays stable
        # across bridge restarts + uploads. Generator-produced
        # tags for bundled items also live in this field; the
        # rebuild keeps whatever was there.
        prev_tags = prev_it.get("tags")
        if isinstance(prev_tags, list) and prev_tags:
            entry["tags"] = [str(t)[:32] for t in prev_tags
                              if isinstance(t, str) and t.strip()]
        else:
            # v1.7.5: no prev tags — derive from slug so bundled items
            # surface meaningful chips on first run AND on upgrades
            # where the shipped library.json never overwrites the
            # user's existing one (onlyifdoesntexist Inno flag).
            derived = _tags_for_slug_bridge(stem)
            if derived:
                entry["tags"] = derived
        # v1.7.5 wave 2: preserve `pack` so per-pack filter chips
        # in the Library tab survive a catalogue rebuild (uploads,
        # rename, app restart). Bundled essentials get `pack:
        # "bundled"` written by generate_library.py; pack installs
        # tag their slugs in install_library_pack.
        prev_pack = prev_it.get("pack")
        if isinstance(prev_pack, str) and prev_pack.strip():
            entry["pack"] = prev_pack.strip()[:32]
            # v2.3.0-beta hotfix: pack_version was preserved INFORMALLY
            # by only persisting it on the pack we'd most recently
            # installed — every catalogue rebuild stripped the version
            # off older packs. `_packs_installed_state` keys off
            # pack_version > 0 to decide which packs are installed, so
            # the older packs silently flipped back to "Laden" in the
            # UI after each new install. Preserve it here so multiple
            # packs can be installed at once and the UI keeps showing
            # all of them as installed.
            prev_ver = prev_it.get("pack_version")
            try:
                pv = int(prev_ver) if prev_ver is not None else 0
            except Exception:
                pv = 0
            if pv > 0:
                entry["pack_version"] = pv
        if entry["order"] is None:
            del entry["order"]
        items.append(entry)

    _library_write_atomic(cat_path, {"version": 1, "items": items})


def _library_update_item(lib: Path, file: str, mutator) -> dict | None:
    """Apply mutator(entry_dict) to the library.json item matching
    `file`, persist, and return the updated entry. Returns None if no
    such entry exists. Used by the pin/reorder endpoints — they touch
    user-state fields but not the directory contents, so a full
    catalogue rebuild isn't needed."""
    with _LIBRARY_LOCK:
        cat_path = lib / "library.json"
        if not cat_path.exists():
            return None
        try:
            cat = json.loads(cat_path.read_text(encoding="utf-8"))
        except Exception:
            return None
        items = cat.get("items", [])
        target = None
        for it in items:
            if isinstance(it, dict) and it.get("file") == file:
                target = it
                break
        if target is None:
            return None
        mutator(target)
        cat["items"] = items
        _library_write_atomic(cat_path, cat)
        return target


# v2.3.0-beta: pack discovery + install. Pre-v2.0.1 had an in-app
# pack browser; v2.0.1 ripped it out because the auto-download path
# (unsigned bridge.exe in %LOCALAPPDATA% writing fresh bytes to the
# library folder + fetching from raw.githubusercontent.com) tripped
# Defender's ML loader heuristics. v2.3.0-beta re-introduces the
# feature with the v2.2.x mitigations in place:
#   • Bridge.exe lives in Program Files (admin-only ACL → less
#     persistence-pattern-shaped to Defender).
#   • Pack ZIPs are explicit user-triggered downloads, not silent.
#   • Every ZIP entry must be a known image extension; .exe / .dll /
#     .bat / .ps1 / anything-not-an-image is refused mid-stream so
#     the extracted footprint is provably "image data only", which
#     is much harder for the ML model to classify as loader-shaped.
#   • SHA-256 of the downloaded ZIP is checked against the digest
#     in the discovery manifest (which the bridge fetches from the
#     project's GitHub Pages site — same host as the rendered docs,
#     low-suspicion traffic compared to raw.githubusercontent.com).
PACKS_MANIFEST_URL = "https://delido.github.io/signalrgb-wallpaper/library-packs.json"
PACKS_ALLOWED_ENTRY_EXTS = {".webp", ".png", ".jpg", ".jpeg",
                            ".gif", ".bmp", ".avif"}
PACKS_MAX_ZIP_BYTES = 200 * 1024 * 1024  # 200 MB ceiling per pack ZIP


def _packs_fetch_manifest() -> str:
    """Fetch the discovery manifest from GitHub Pages, return the raw
    bytes (caller parses)."""
    req = urllib.request.Request(
        PACKS_MANIFEST_URL,
        headers={"User-Agent": f"SignalRGBWallpaper-Packs/{APP_VERSION}"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read(2 * 1024 * 1024).decode("utf-8")


def _packs_installed_state(lib: Path) -> dict[str, int]:
    """Walk library.json and collapse it to {pack_id: max_version}.
    `pack` and `pack_version` fields are written by _packs_install
    when a pack is unpacked; entries the user added by hand carry no
    pack metadata."""
    cat_path = lib / "library.json"
    if not cat_path.exists():
        return {}
    try:
        with _LIBRARY_LOCK:
            cat = json.loads(cat_path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    out: dict[str, int] = {}
    for it in cat.get("items", []):
        if not isinstance(it, dict):
            continue
        pk = it.get("pack")
        if not isinstance(pk, str) or not pk:
            continue
        try:
            v = int(it.get("pack_version", 0))
        except Exception:
            v = 0
        if v > out.get(pk, 0):
            out[pk] = v
    return out


def _packs_install(pack_id: str, url: str, expected_sha256: str,
                   expected_size: int, pack_version: int) -> dict:
    """Download pack ZIP → SHA-256 verify → image-only extract → bump
    library.json. Runs in the executor; raises on any failure (the
    /packs/install endpoint catches and returns 400). Returns a small
    summary dict for the response."""
    if expected_size and expected_size > PACKS_MAX_ZIP_BYTES:
        raise ValueError(
            f"pack too large ({expected_size} > {PACKS_MAX_ZIP_BYTES})")
    lib = library_dir()
    lib.mkdir(parents=True, exist_ok=True)
    # Download to a sibling .part file so a crashed install never
    # leaves a half-zip in place looking like the real thing.
    tmp_dir = Path(os.environ.get(
        "TEMP", str(Path.home() / "AppData" / "Local" / "Temp")))
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_zip = tmp_dir / f"signalrgb-pack-{pack_id}.zip.part"
    if tmp_zip.exists():
        try: tmp_zip.unlink()
        except OSError: pass
    req = urllib.request.Request(
        url,
        headers={"User-Agent": f"SignalRGBWallpaper-Packs/{APP_VERSION}"})
    hasher = hashlib.sha256()
    total = 0
    with urllib.request.urlopen(req, timeout=60) as resp, open(tmp_zip, "wb") as fp:
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            fp.write(chunk)
            hasher.update(chunk)
            total += len(chunk)
            if total > PACKS_MAX_ZIP_BYTES:
                try: tmp_zip.unlink()
                except OSError: pass
                raise ValueError(
                    f"pack exceeded streaming size cap ({total} bytes)")
    local_sha = hasher.hexdigest()
    if local_sha != expected_sha256:
        try: tmp_zip.unlink()
        except OSError: pass
        raise ValueError(
            f"SHA-256 mismatch: expected {expected_sha256}, "
            f"got {local_sha}")
    # Defence in depth: walk the ZIP entries BEFORE extracting and
    # refuse anything that isn't an image or the manifest.json we
    # expect. Defender's classification weighs heavily on the
    # extracted-file profile; "ZIP that contained nothing but
    # images" is the safest possible shape.
    import zipfile
    extracted_files: list[str] = []
    try:
        with zipfile.ZipFile(tmp_zip, "r") as zf:
            for info in zf.infolist():
                name = info.filename
                if "/" in name or "\\" in name or ".." in name:
                    raise ValueError(
                        f"pack entry has path components: {name!r}")
                if name == "manifest.json":
                    continue
                ext = os.path.splitext(name)[1].lower()
                if ext not in PACKS_ALLOWED_ENTRY_EXTS:
                    raise ValueError(
                        f"pack contains non-image entry: {name!r}")
            # All entries pass the whitelist → extract.
            with _LIBRARY_LOCK:
                for info in zf.infolist():
                    name = info.filename
                    if name == "manifest.json":
                        continue
                    dst = lib / Path(name).name
                    with zf.open(info) as src, open(dst, "wb") as out:
                        while True:
                            blk = src.read(256 * 1024)
                            if not blk:
                                break
                            out.write(blk)
                    extracted_files.append(dst.name)
                _library_rebuild_catalogue_locked(lib)
                # Stamp every freshly-extracted item with pack +
                # pack_version so future "Update available" detection
                # works. Walks library.json once, mutates in place,
                # writes atomically.
                cat_path = lib / "library.json"
                if cat_path.exists():
                    try:
                        cat = json.loads(cat_path.read_text(encoding="utf-8"))
                    except Exception:
                        cat = {"version": 1, "items": []}
                    by_name = {n: True for n in extracted_files}
                    for it in cat.get("items", []):
                        if isinstance(it, dict) and it.get("file") in by_name:
                            it["pack"] = pack_id
                            it["pack_version"] = pack_version
                    _library_write_atomic(cat_path, cat)
    finally:
        try: tmp_zip.unlink()
        except OSError: pass
    return {
        "pack_id":       pack_id,
        "pack_version":  pack_version,
        "extracted":     len(extracted_files),
        "files":         extracted_files,
    }


def _packs_uninstall(pack_id: str) -> dict:
    """Delete every library file (+ .thumb / .4k siblings) tagged
    pack == pack_id, then rebuild library.json. Items the user added
    by hand (no pack stamp) are never touched. Returns a small summary
    for the endpoint response."""
    lib = library_dir()
    with _LIBRARY_LOCK:
        cat_path = lib / "library.json"
        if not cat_path.exists():
            return {"pack_id": pack_id, "removed": 0, "files": []}
        try:
            cat = json.loads(cat_path.read_text(encoding="utf-8"))
        except Exception:
            return {"pack_id": pack_id, "removed": 0, "files": []}
        victims: list[str] = []
        for it in cat.get("items", []):
            if (isinstance(it, dict)
                    and it.get("pack") == pack_id
                    and isinstance(it.get("file"), str)):
                victims.append(it["file"])
        removed_files: list[str] = []
        for name in victims:
            stem = Path(name).stem
            for cand in (
                lib / name,
                lib / f"{stem}.thumb.png",
                lib / f"{stem}.thumb.jpg",
                lib / f"{stem}.thumb.webp",
                lib / f"{stem}.4k.png",
                lib / f"{stem}.4k.jpg",
                lib / f"{stem}.4k.webp",
            ):
                try:
                    if cand.exists() and cand.is_file():
                        cand.unlink()
                        removed_files.append(cand.name)
                except OSError:
                    pass
        _library_rebuild_catalogue_locked(lib)
    return {
        "pack_id": pack_id,
        "removed": len(victims),
        "files":   removed_files,
    }


def _library_apply_order(lib: Path, order: list[str]) -> int:
    """Assign sequential `order` indices to entries whose `file` field
    matches the given list. Entries not in the list keep their
    existing order (if any) but are pushed past the end of the new
    list. Returns the number of items that received an order."""
    with _LIBRARY_LOCK:
        cat_path = lib / "library.json"
        if not cat_path.exists():
            return 0
        try:
            cat = json.loads(cat_path.read_text(encoding="utf-8"))
        except Exception:
            return 0
        items = cat.get("items", [])
        by_file = {it.get("file"): it for it in items if isinstance(it, dict)}
        n = 0
        for idx, file in enumerate(order):
            it = by_file.get(file)
            if it is not None:
                it["order"] = idx
                n += 1
        # Entries not in the new order: push past the end so they sort
        # last but stay reachable. Stable across multiple reorder rounds.
        tail = len(order)
        for it in items:
            if isinstance(it, dict) and it.get("file") not in order:
                it["order"] = tail
                tail += 1
        cat["items"] = items
        _library_write_atomic(cat_path, cat)
        return n


def library_dir() -> Path:
    """Curated starter-wallpaper library. The installer drops PNGs +
    library.json here; the Configurator's `Library` section browses
    them. Users can also drop their own PNGs in here by hand — the
    bridge serves anything that's whitelisted by name, and missing
    library.json just yields an empty browser. When running from
    Python source (no installer), prefer the build-time output under
    `wallpaper_bridge/library/` so dev iterations don't require a
    full install cycle."""
    user_dir = config_path().parent / "library"
    if user_dir.exists() and any(user_dir.iterdir()):
        return user_dir
    # Dev fallback: the build-time library next to the bridge source.
    dev_dir = BRIDGE_DIR / "library"
    if dev_dir.exists():
        return dev_dir
    user_dir.mkdir(parents=True, exist_ok=True)
    return user_dir
