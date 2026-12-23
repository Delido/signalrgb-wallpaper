"""Names, versions and project URLs. No imports, so tools can read it cheaply.

The build, the release script and CI read APP_VERSION / WALLPAPER_VERSION
from this file by regex: keep both as plain top-level string assignments."""

# ============================================================================
# Constants
# ============================================================================

APP_NAME    = "SignalRGB Wallpaper Bridge"
APP_VERSION = "2.8.0-beta.2"

# v1.5.0-beta: the wallpaper-bundle code (wallpaper/index.html + its
# adjacent assets) is versioned INDEPENDENTLY of APP_VERSION. The
# bundle's "out of date" banner check uses this constant, NOT
# APP_VERSION — so a bridge-only release (like v1.4 / v1.5, both of
# which touched bridge.py + Configurator only) doesn't make every
# installed Lively / WE wallpaper bundle suddenly appear stale.
#
# When to bump WALLPAPER_VERSION:
#   • Any change to wallpaper/index.html, its JS, or its data shape
#   • Any change that requires re-uploading the WE Workshop item /
#     re-importing the Lively bundles
# When NOT to bump:
#   • Bridge-only features (new endpoints, new outputs, config
#     refactors, sources/sACN/OpenRGB plumbing, …)
#   • Configurator-only changes (configurator.html lives outside
#     the wallpaper bundle and ships only inside the bridge exe)
#
# Today: 1.3.0 is the last release that actually changed wallpaper
# code (the Matrix-render-pipeline rewrite + glass-tile / pause-GPU
# fixes from the v1.2.7..13 beta line, cut as 1.3.0). v1.4 + v1.5
# are bridge-only.
WALLPAPER_VERSION = "2.5.1"

# v2.5.0: the oldest wallpaper bundle this bridge still considers
# fully functional.
#
# WALLPAPER_VERSION goes up whenever anything under wallpaper/ changes,
# which is often and usually cosmetic. Treating every one of those as
# "your bundle is out of date" put a banner on the desktop after
# updates that changed nothing the old page depended on — four times
# during the 2.4.4 beta run alone.
#
# This constant answers a narrower question: is the installed page too
# old to WORK? It only moves when a change actually breaks older pages
# — a message type changing shape, a setting the page must understand
# to render correctly, a removed endpoint. A new effect or a new
# optional setting does not qualify: the page ignores unknown setting
# keys (applyProperty's switch has no default branch) and unknown
# message types, so it keeps doing exactly what it did before.
#
# Below it  → the desktop banner, as before. The page genuinely cannot
#             do what the bridge expects of it.
# Above it, but older than WALLPAPER_VERSION → no banner. The
#             Configurator and the log mention it; the wallpaper itself
#             stays clean.
#
# Bump this ONLY together with a note in CHANGELOG saying what breaks.
MIN_WALLPAPER_VERSION = "2.4.0"

# v1.2.13: WS protocol version. Sent on every settings push so a
# wallpaper page (or Configurator tab) loaded from an older bundle
# can detect a breaking change before it dispatches a malformed
# `widgets-set` / `quick-look-apply` etc. Bump when an existing
# message TYPE changes shape; new messages alone don't need a bump
# (the bridge drops unknown types silently). The version-mismatch
# banner v1.2.12 added is the user-visible companion.
WS_PROTOCOL_VERSION = 2

# v1.2.13: bumped CONFIG_VERSION (still defined below at module
# scope, where the persistence code lives) is the canonical
# config-schema marker — see _migrate_config() near load_config()
# for the actual migration steps. This comment-only constant is
# kept as documentation: any rename / shape change to an existing
# key requires bumping CONFIG_VERSION and adding a migration
# branch, not just a new setdefault().

# Diagnostic kill-switch retained from v1.2.9. When False the entire
# NowPlayingPoller / SMTC code path is removed at startup (no winrt
# import, no SMTCManager handle, no IPC). v1.2.10 re-enables it by
# default because the proper fix is the widget-aware idle-gate
# below — pollers now only run when a widget that consumes their
# data is actually placed somewhere. Flip to False to re-arm the
# diagnostic build for further debugging.
ENABLE_NOWPLAYING = True
APP_AUTHOR  = "Sebastian Mendyka"

APP_GITHUB_USER = "Delido"
APP_REPO    = f"https://github.com/{APP_GITHUB_USER}/signalrgb-wallpaper"
APP_AUTHOR_URL = f"https://github.com/{APP_GITHUB_USER}"
APP_CREDITS_URL = f"{APP_REPO}/blob/main/docs/credits.md"
APP_DONATE_URL  = "https://paypal.me/SMendyka"
