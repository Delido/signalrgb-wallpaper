"""Strings of the tray and its dialogs, and the active language."""

from __future__ import annotations

import locale
import os


# ============================================================================
# Localisation (DE / EN)
# ============================================================================
#
# Single-file string table. `tr(key)` returns the localised string for the
# active language; format parameters get spliced in via str.format. Falls
# back to English then to the key itself, so an untranslated string never
# crashes — it just shows up as the dotted-key, which makes missing entries
# obvious during dev.
#
# Coverage: tray menu, About dialog, the Configurator's main labels, and
# (since v0.7.4-beta) the Builder window — the Builder has its own
# in-page TRANSLATIONS map and fetches the active language from /config.
# ----------------------------------------------------------------------------

TRANSLATIONS = {
    # ── Tray menu ────────────────────────────────────────────────────
    "tray.configurator":        {"en": "Configurator…",           "de": "Konfigurator…"},
    "tray.builder":             {"en": "Build Wallpaper…",        "de": "Wallpaper bauen…"},
    "tray.help":                {"en": "Help…",                   "de": "Hilfe…"},
    "tray.export_diagnostics":  {"en": "Export diagnostics bundle…",
                                 "de": "Diagnose-Paket exportieren…"},
    "tray.open_library_folder": {"en": "Open library folder…",
                                 "de": "Bibliotheksordner öffnen…"},
    "diagnostics.done":         {"en": "Diagnostics bundle saved to {path}",
                                 "de": "Diagnose-Paket gespeichert: {path}"},
    "diagnostics.failed":       {"en": "Diagnostics export failed: {msg}",
                                 "de": "Diagnose-Export fehlgeschlagen: {msg}"},
    "tray.status":              {"en": "System status…",          "de": "Systemstatus…"},
    # ── System Status dialog ────────────────────────────────────────
    "status.title":             {"en": "System status",
                                 "de": "Systemstatus"},
    "status.subtitle":          {"en": "Quick check of every signal that has to be green for the wallpaper to actually light up.",
                                 "de": "Kurzcheck aller Signale, die grün sein müssen, damit das Wallpaper leuchtet."},
    "status.plugin":            {"en": "SignalRGB plugin file installed",
                                 "de": "SignalRGB-Plugin-Datei installiert"},
    "status.signalrgb":         {"en": "SignalRGB.exe running",
                                 "de": "SignalRGB.exe läuft"},
    "status.glimmer":           {"en": "Glimmer running",
                                 "de": "Glimmer läuft"},
    "status.bridge":            {"en": "Bridge reachable on {host}:{port}",
                                 "de": "Bridge erreichbar auf {host}:{port}"},
    "status.pages":             {"en": "Wallpaper pages connected: {n}",
                                 "de": "Verbundene Wallpaper-Seiten: {n}"},
    "status.lhm":               {"en": "LibreHardwareMonitor reachable ({n} sensors)",
                                 "de": "LibreHardwareMonitor erreichbar ({n} Sensoren)"},
    "status.btn.open_plugins":  {"en": "Open plugins folder",
                                 "de": "Plugin-Ordner öffnen"},
    "status.btn.get_signalrgb": {"en": "Download SignalRGB",
                                 "de": "SignalRGB herunterladen"},
    "status.btn.get_lhm":       {"en": "Download LHM",
                                 "de": "LHM herunterladen"},
    "status.btn.help":          {"en": "Open Help",
                                 "de": "Hilfe öffnen"},
    "status.btn.refresh":       {"en": "Refresh",
                                 "de": "Aktualisieren"},
    "tray.pause":               {"en": "Pause glow + animations",
                                 "de": "Glow + Animationen pausieren"},
    "tray.lock_all":            {"en": "🔓 Lock widgets (all screens)",
                                 "de": "🔓 Widgets sperren (alle Bildschirme)"},
    "tray.unlock_all":          {"en": "🔒 Unlock widgets (all screens)",
                                 "de": "🔒 Widgets entsperren (alle Bildschirme)"},
    "tray.advanced":            {"en": "Advanced",                "de": "Erweitert"},
    "tray.legacy_settings":     {"en": "Legacy Settings dialog…",
                                 "de": "Klassischer Settings-Dialog…"},
    "tray.quick_add_widget":    {"en": "Quick add widget",        "de": "Widget schnell hinzufügen"},
    "tray.quick_effects":       {"en": "Quick effects",           "de": "Effekte (Schnellzugriff)"},
    "tray.reload_config":       {"en": "Reload config",           "de": "Konfig neu laden"},
    "tray.reimport_bundles":    {"en": "Re-import wallpaper bundles…",
                                 "de": "Wallpaper-Bundles neu importieren…"},
    "tray.reimport_bundles.toast.ok": {
        "en": "Re-import done. Wallpaper hosts will pick up the new bundle on next apply.",
        "de": "Re-Import fertig. Wallpaper-Hosts laden das neue Bundle beim nächsten Apply."},
    "tray.reimport_bundles.toast.partial": {
        "en": "Re-import partial — see %TEMP%\\signalrgb-reimport.log for details.",
        "de": "Re-Import teilweise — Details in %TEMP%\\signalrgb-reimport.log."},
    "tray.reimport_bundles.toast.fail": {
        "en": "Re-import failed — see %TEMP%\\signalrgb-reimport.log for details.",
        "de": "Re-Import fehlgeschlagen — Details in %TEMP%\\signalrgb-reimport.log."},
    # v2.4.3: the Workshop copy is Steam-managed and can't be touched
    # from here. Saying "done" would leave subscribers believing they
    # already have the update — which is how the v2.4.2 fix failed to
    # reach the user who reported the bug it fixed.
    "tray.reimport_bundles.toast.workshop": {
        "en": "You're subscribed on the Steam Workshop — Steam delivers the "
              "update itself (restart Steam to force a check), then re-apply "
              "the wallpaper in Wallpaper Engine.",
        "de": "Du bist im Steam-Workshop abonniert — Steam liefert das Update "
              "selbst (Steam neu starten erzwingt eine Prüfung). Danach das "
              "Wallpaper in Wallpaper Engine erneut zuweisen."},
    "tray.reload_wallpapers":   {"en": "Reload wallpaper pages",
                                 "de": "Wallpaper-Seiten neu laden"},
    "tray.updates":             {"en": "Updates",                 "de": "Updates"},
    "tray.about":               {"en": "About…",                  "de": "Über…"},
    "tray.quit":                {"en": "Quit",                    "de": "Beenden"},
    "tray.screen_n":            {"en": "Screen {n}",              "de": "Bildschirm {n}"},
    # ── Updates submenu ─────────────────────────────────────────────
    "updates.check_now":        {"en": "Check for updates now",   "de": "Jetzt nach Updates suchen"},
    "updates.enable":           {"en": "Enable update checks",    "de": "Update-Suche aktivieren"},
    "updates.allow_beta":       {"en": "Allow beta versions",     "de": "Beta-Versionen erlauben"},
    "updates.latest":           {"en": "Latest: {tag} — open release page",
                                 "de": "Verfügbar: {tag} — Release-Seite öffnen"},
    "updates.up_to_date":       {"en": "Up to date — last checked {ago}",
                                 "de": "Aktuell — zuletzt geprüft {ago}"},
    "updates.not_checked":      {"en": "Not yet checked",         "de": "Noch nicht geprüft"},
    "updates.last_failed":      {"en": "Last check failed: {err}",
                                 "de": "Letzte Prüfung fehlgeschlagen: {err}"},
    "updates.install_now":      {"en": "⬇  Download + install {tag}",
                                 "de": "⬇  {tag} herunterladen + installieren"},
    "updates.installing_title": {"en": "Installing {tag}",
                                 "de": "Installiere {tag}"},
    "updates.installing_start": {"en": "Starting download…",
                                 "de": "Download startet…"},
    "updates.installing_progress": {"en": "Downloading… {pct}%  ({done_mb} / {total_mb} MB)",
                                 "de": "Lade herunter… {pct}%  ({done_mb} / {total_mb} MB)"},
    "updates.installing_done":  {"en": "Installer launched — bridge will restart automatically.",
                                 "de": "Installer gestartet — Bridge wird automatisch neugestartet."},
    "updates.installing_failed": {"en": "Update failed: {msg}",
                                 "de": "Update fehlgeschlagen: {msg}"},
    "updates.installing_hint":  {"en": "The bridge will exit when the installer takes over. Don't close this window manually.",
                                 "de": "Die Bridge wird sich beenden, sobald der Installer übernimmt. Bitte dieses Fenster nicht manuell schließen."},
    "updates.available_top":    {"en": "⬆  Update available: {tag} — open release page",
                                 "de": "⬆  Update verfügbar: {tag} — Release-Seite öffnen"},
    "updates.installed":        {"en": "Installed: v{ver}",       "de": "Installiert: v{ver}"},
    "updates.balloon_title":    {"en": "SignalRGB Wallpaper update",
                                 "de": "SignalRGB-Wallpaper-Update"},
    "updates.balloon_msg":      {"en": "Version {tag} is available. Open the tray menu to view the release page.",
                                 "de": "Version {tag} ist verfügbar. Öffne das Tray-Menü um die Release-Seite zu öffnen."},
    # ── Effects submenu ─────────────────────────────────────────────
    "effects.ambient_label":    {"en": "Ambient effect",          "de": "Umgebungseffekt"},
    "effects.pixelfx_label":    {"en": "Pixelfx (cursor)",        "de": "Pixelfx (Cursor)"},
    "effects.tint_with_glow":   {"en": "Tint particles with glow colour",
                                 "de": "Partikel mit Glow-Farbe einfärben"},
    "ambient.off":              {"en": "Off",                     "de": "Aus"},
    "ambient.snow":             {"en": "Snow",                    "de": "Schnee"},
    "ambient.rain":             {"en": "Rain",                    "de": "Regen"},
    "ambient.sparks":           {"en": "Sparks",                  "de": "Funken"},
    "ambient.aurora":           {"en": "Aurora",                  "de": "Aurora"},
    "pixelfx.off":              {"en": "Off",                     "de": "Aus"},
    "pixelfx.trail":            {"en": "Mouse trail",             "de": "Mausspur"},
    "pixelfx.glow":             {"en": "Hover glow",              "de": "Cursor-Glow"},
    "pixelfx.ripple":           {"en": "Click ripple (needs Lively interaction)",
                                 "de": "Klick-Welle (benötigt Lively-Interaktion)"},
    "pixelfx.water":            {"en": "Water ripple (needs Lively interaction)",
                                 "de": "Wasserwelle (benötigt Lively-Interaktion)"},
    # ── Widgets submenu ─────────────────────────────────────────────
    "widgets.edit_toggle":      {"en": "Edit widgets on this screen  ({state})",
                                 "de": "Widgets bearbeiten  ({state})"},
    "widgets.state.locked":     {"en": "locked",                  "de": "gesperrt"},
    "widgets.state.edit":       {"en": "EDIT MODE",               "de": "BEARBEITUNGSMODUS"},
    "widgets.placed_count":     {"en": "Currently placed: {n}",   "de": "Aktuell platziert: {n}"},
    "widgets.add_x":            {"en": "Add {label}",             "de": "{label} hinzufügen"},
    # ── About dialog ────────────────────────────────────────────────
    "about.title":              {"en": "About {app}",             "de": "Über {app}"},
    "about.version":            {"en": "Version {ver}",           "de": "Version {ver}"},
    "about.github_handle":      {"en": "@{user} on GitHub",       "de": "@{user} auf GitHub"},
    "about.copyright":          {"en": "© 2026 {author} · MIT Licensed",
                                 "de": "© 2026 {author} · MIT-Lizenz"},
    "about.tagline":            {"en": "Live SignalRGB-driven glow behind your wallpaper, with placeable widgets, ambient effects and a one-shot installer.",
                                 "de": "Live SignalRGB-gesteuertes Glow hinter deinem Wallpaper, mit platzierbaren Widgets, Umgebungseffekten und einem Ein-Klick-Installer."},
    "about.btn.github":         {"en": "Project on GitHub",       "de": "Projekt auf GitHub"},
    "about.btn.license":        {"en": "MIT License",             "de": "MIT-Lizenz"},
    "about.btn.credits":        {"en": "Open-source credits",     "de": "Open-Source-Credits"},
    "about.btn.donate":         {"en": "☕  Buy me a coffee (PayPal)",
                                 "de": "☕  Spendier mir einen Kaffee (PayPal)"},
    "about.btn.close":          {"en": "Close",                   "de": "Schließen"},
    # ── Relative-time helpers used by tray ──────────────────────────
    "ago.s":                    {"en": "{n}s ago",                "de": "vor {n}s"},
    "ago.m":                    {"en": "{n}m ago",                "de": "vor {n}min"},
    "ago.h":                    {"en": "{n}h ago",                "de": "vor {n}h"},
}

_CURRENT_LANG = "en"


def current_lang() -> str:
    """The active language. Import this, not _CURRENT_LANG: that name is
    rebound when the setting changes."""
    return _CURRENT_LANG


def _detect_default_lang() -> str:
    """Return 'de' if the system locale starts with German, else 'en'."""
    try:
        loc = locale.getlocale()[0] or locale.getdefaultlocale()[0] or ""
        if loc.lower().startswith("de"):
            return "de"
    except Exception:
        pass
    env = (os.environ.get("LANG", "") or os.environ.get("LANGUAGE", "")).lower()
    if env.startswith("de"):
        return "de"
    return "en"


def init_language(config: dict) -> None:
    """Resolve the active language from config + system locale and stash it."""
    global _CURRENT_LANG
    pref = (config.get("language") or "auto").lower()
    if pref in ("en", "de"):
        _CURRENT_LANG = pref
    else:
        _CURRENT_LANG = _detect_default_lang()
    print(f"[i18n] language = {_CURRENT_LANG}")


def tr(key: str, **kwargs) -> str:
    entry = TRANSLATIONS.get(key)
    if not entry:
        return key
    text = entry.get(_CURRENT_LANG) or entry.get("en") or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text
