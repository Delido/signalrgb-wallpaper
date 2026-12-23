// Texts (EN / DE) and applyI18n().
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Localisation (DE / EN)
//
// Active language comes from the bridge's settings push (`language` field
// at the top level), set by init_language() in bridge.py from config +
// system locale. We re-translate any element with a `data-i18n` attribute,
// and dynamic strings call `t(key)` inline.
// ─────────────────────────────────────────────────────────────────────────────

const TRANSLATIONS = {
  "header.title":           { en: "SignalRGB Wallpaper Configurator", de: "SignalRGB-Wallpaper-Konfigurator" },
  "header.open_builder":    { en: "Open Builder…",        de: "Builder öffnen…" },
  "conn.connecting":        { en: "connecting…",          de: "verbinde…" },
  "conn.disconnected":      { en: "disconnected — retrying…", de: "getrennt — versuche erneut…" },
  "conn.connected":         { en: "connected · Screen {n}", de: "verbunden · Bildschirm {n}" },

  // v2.4.11 setup status. Written for someone who has never heard of a
  // WebSocket and does not know what "the canvas" is — each string
  // names the app to open and the thing to do in it, because the point
  // is to unblock someone staring at a black screen.
  "setup.title":            { en: "Setup isn't finished yet",
                              de: "Die Einrichtung ist noch nicht fertig" },
  "setup.step.plugin":      {
    en: "The SignalRGB plugin file is missing. Re-run the installer and leave the "
      + "\"SignalRGB plugin\" option ticked — without it SignalRGB cannot talk to the wallpaper.",
    de: "Die SignalRGB-Plugin-Datei fehlt. Führe das Installationsprogramm erneut aus und "
      + "lass die Option „SignalRGB-Plugin“ angehakt — ohne sie kann SignalRGB nicht mit "
      + "dem Wallpaper sprechen." },
  "setup.step.signalrgb":   {
    en: "SignalRGB isn't running. Start it — the wallpaper gets its colours from there.",
    de: "SignalRGB läuft nicht. Starte es — das Wallpaper bekommt seine Farben von dort." },
  "setup.step.frames":      {
    en: "SignalRGB is running but isn't sending anything. Open SignalRGB, go to Devices, "
      + "and drag \"Desktop Wallpaper\" onto the layout. Until it sits on the canvas it "
      + "receives no colours — which looks exactly like a black wallpaper.",
    de: "SignalRGB läuft, sendet aber nichts. Öffne SignalRGB, geh auf Geräte und zieh "
      + "„Desktop Wallpaper“ auf die Fläche. Solange es nicht dort liegt, bekommt es keine "
      + "Farben — und das sieht genau aus wie ein schwarzes Wallpaper." },
  "setup.step.assigned":    {
    en: "No wallpaper is running on at least one screen. Open Lively or Wallpaper Engine "
      + "and set \"SignalRGB Glow\" as the wallpaper for that monitor.",
    de: "Auf mindestens einem Bildschirm läuft kein Wallpaper. Öffne Lively oder Wallpaper "
      + "Engine und setze „SignalRGB Glow“ als Hintergrund für diesen Monitor." },
  "setup.more":             { en: "{n} more step(s) after this one.",
                              de: "Danach folgen noch {n} Schritt(e)." },
  "setup.fix.plugin_folder": { en: "Open plugins folder", de: "Plugin-Ordner öffnen" },

  "section.bg":             { en: "Background",           de: "Hintergrund" },
  "section.glow":           { en: "Glow",                 de: "Glow" },
  "section.effects":        { en: "Effects",              de: "Effekte" },
  "section.widgets":        { en: "Widgets",              de: "Widgets" },
  "section.system":         { en: "System",               de: "System" },
  "system.hint":            { en: "Bridge-level toggles + maintenance actions that used to live in the tray menu's Advanced submenu.",
                              de: "Bridge-Optionen + Wartungs-Aktionen, die früher im Tray-Menü unter „Erweitert“ lagen." },
  "system.preset_hotkeys":  { en: "Global preset hotkeys",
                              de: "Globale Preset-Hotkeys" },
  "system.preset_hotkeys_hint": { en: "Ctrl+Shift+1…0 applies preset slot 1…10 on the focused screen (or screen 1 when nothing is focused).",
                              de: "Strg+Umschalt+1…0 wendet Preset-Slot 1…10 auf den fokussierten Bildschirm an (oder Bildschirm 1, wenn nichts fokussiert ist)." },
  // v1.4.0-beta: OpenRGB output channel labels (System card).
  "openrgb.header":         { en: "OpenRGB output (beta)",
                              de: "OpenRGB-Ausgabe (Beta)" },
  "openrgb.hint":           { en: "Mirror the wallpaper's live glow colour onto your OpenRGB-controlled hardware (RAM, fans, keyboards, …). Requires OpenRGB running with its SDK Server enabled (Settings → SDK Server in OpenRGB).",
                              de: "Spiegelt die Glow-Farbe deines Wallpapers auf deine OpenRGB-Hardware (RAM, Lüfter, Tastaturen, …). OpenRGB muss mit aktiviertem SDK-Server laufen (Einstellungen → SDK-Server in OpenRGB)." },
  "openrgb.enabled":        { en: "Enabled",                de: "Aktiviert" },
  "openrgb.host":           { en: "Host",                   de: "Host" },
  "openrgb.port":           { en: "Port",                   de: "Port" },
  "openrgb.source":         { en: "Source screen",          de: "Quell-Bildschirm" },
  "openrgb.status.idle":    { en: "—",                      de: "—" },
  "openrgb.status.connected":   { en: "connected · {n} device(s)",
                                  de: "verbunden · {n} Gerät(e)" },
  "openrgb.status.connecting":  { en: "connecting…",        de: "verbinde…" },
  "openrgb.status.disconnected":{ en: "disconnected ({err})",
                                  de: "getrennt ({err})" },
  "openrgb.status.disabled":    { en: "disabled",           de: "deaktiviert" },
  "openrgb.devices.empty":      { en: "(no devices enumerated yet)",
                                  de: "(noch keine Geräte erkannt)" },
  // v1.5.0-beta spatial-mapping editor.
  "openrgb.mapping.header":     { en: "Device positions on live preview",
                                  de: "Geräte-Positionen auf Live-Vorschau" },
  "openrgb.mapping.hint":       { en: "Drag each marker onto the spot on the wallpaper whose colour that device should follow. Default: centre.",
                                  de: "Ziehe jeden Marker auf die Stelle des Wallpapers, deren Farbe das Gerät spiegeln soll. Standard: Mitte." },
  "openrgb.mapping.waiting":    { en: "Waiting for live wallpaper frames…",
                                  de: "Warte auf Live-Wallpaper-Frames…" },
  "openrgb.mapping.no_source":  { en: "Source screen has no connected wallpaper — start the wallpaper to see the preview.",
                                  de: "Quell-Bildschirm hat kein verbundenes Wallpaper — Wallpaper starten, um Vorschau zu sehen." },

  // v1.5.0-beta: per-screen colour-source picker labels.
  "sources.header":             { en: "Colour source per screen (beta)",
                                  de: "Farbquelle pro Bildschirm (Beta)" },
  "sources.hint":               { en: "Picks where each screen's live glow colour comes from. SignalRGB is the default — the wallpaper follows whatever effect SignalRGB is running. Switch a screen to OpenRGB to mirror the current LEDs of an OpenRGB device, or to sACN to listen for an incoming E1.31 universe.",
                                  de: "Wählt für jeden Bildschirm, woher die Glow-Farbe kommt. SignalRGB ist Standard — das Wallpaper folgt dem laufenden SignalRGB-Effekt. Auf OpenRGB stellen, um die aktuellen LEDs eines OpenRGB-Geräts zu spiegeln, oder auf sACN, um ein eingehendes E1.31-Universe zu empfangen." },
  "sources.type.signalrgb":     { en: "SignalRGB",         de: "SignalRGB" },
  "sources.type.openrgb":       { en: "OpenRGB",           de: "OpenRGB" },
  "sources.type.sacn":          { en: "sACN / E1.31",      de: "sACN / E1.31" },
  "sources.type.openrgb_sdk":   { en: "OpenRGB SDK",       de: "OpenRGB SDK" },
  // v1.6.2-beta: OpenRGB-SDK *server* labels.
  "openrgb_sdk.header":         { en: "OpenRGB SDK server (beta)",
                                  de: "OpenRGB-SDK-Server (Beta)" },
  "openrgb_sdk.hint":           { en: "Exposes the bridge to the OpenRGB GUI as virtual matrix devices (one per screen). Open OpenRGB → you'll see \"Wallpaper Screen 1\" alongside your real hardware → apply any effect → the wallpaper glow follows. Pick \"OpenRGB SDK\" in the per-screen source list below to enable on a screen.",
                                  de: "Macht die Bridge gegenüber der OpenRGB-GUI zu virtuellen Matrix-Geräten (eines pro Bildschirm). OpenRGB öffnen → siehst „Wallpaper Screen 1\" neben deiner echten Hardware → beliebigen Effekt anwenden → das Wallpaper-Glow folgt. Wähle „OpenRGB SDK\" in der Farbquellen-Liste unten, um einen Bildschirm zu aktivieren." },
  "openrgb_sdk.enabled":        { en: "Enabled",           de: "Aktiviert" },
  "openrgb_sdk.port":           { en: "Port",              de: "Port" },
  "openrgb_sdk.port_hint":      { en: "Default 6743 (avoids conflict with OpenRGB's own server on 6742).",
                                  de: "Standard 6743 (vermeidet Konflikt mit OpenRGBs eigenem Server auf 6742)." },
  "openrgb_sdk.running":        { en: "running · {n} client(s)",
                                  de: "läuft · {n} Client(s)" },
  "openrgb_sdk.stopped":        { en: "stopped",            de: "gestoppt" },
  "openrgb_sdk.unavailable":    { en: "unavailable (server module not loaded)",
                                  de: "nicht verfügbar (Server-Modul nicht geladen)" },
  "openrgb_sdk.bind_failed":    { en: "bind failed: {msg}",
                                  de: "Bind fehlgeschlagen: {msg}" },
  "openrgb_sdk.device":         { en: "{name}: {w}×{h} matrix ({leds} LEDs)",
                                  de: "{name}: {w}×{h}-Matrix ({leds} LEDs)" },
  "sources.host":               { en: "Host",              de: "Host" },
  "sources.port":               { en: "Port",              de: "Port" },
  "sources.device":             { en: "Device #",          de: "Gerät-Nr." },
  "sources.universe":           { en: "Universe",          de: "Universe" },
  "sources.screen":             { en: "Screen {n}",        de: "Bildschirm {n}" },
  "sources.status.openrgb_in":  { en: "OpenRGB input: {state}",
                                  de: "OpenRGB-Eingang: {state}" },
  "sources.status.sacn_in":     { en: "sACN input: {state}",
                                  de: "sACN-Eingang: {state}" },

  // v1.5.0-beta: sACN/E1.31 output labels.
  "sacn.header":                { en: "sACN / E1.31 output (beta)",
                                  de: "sACN / E1.31-Ausgabe (Beta)" },
  "sacn.hint":                  { en: "Streams the per-screen averaged glow colour as DMX over IP (E1.31 / sACN) on the standard multicast group. Pick this up with xLights, QLC+, Hyperion, or any hardware DMX / sACN controller. First three DMX channels of each universe carry R / G / B.",
                                  de: "Sendet die gemittelte Glow-Farbe pro Bildschirm als DMX-über-IP (E1.31 / sACN) auf die Standard-Multicast-Gruppe. Empfänger: xLights, QLC+, Hyperion oder beliebige DMX/sACN-Hardware. Die ersten drei DMX-Kanäle pro Universe sind R / G / B." },
  "sacn.enabled":               { en: "Enabled",           de: "Aktiviert" },
  "sacn.destination":           { en: "Destination",       de: "Ziel" },
  "sacn.dest.multicast":        { en: "Multicast (default)",
                                  de: "Multicast (Standard)" },
  "sacn.dest.unicast":          { en: "Unicast (specific IP)",
                                  de: "Unicast (feste IP)" },
  "sacn.priority":              { en: "Priority (0-200)",  de: "Priorität (0-200)" },
  "sacn.universe_for":          { en: "Universe for Screen {n}",
                                  de: "Universe für Bildschirm {n}" },
  "sacn.status.idle":           { en: "—",                 de: "—" },
  "sacn.status.streaming":      { en: "streaming · {n} packet(s) sent",
                                  de: "sendet · {n} Paket(e) ausgegeben" },
  "sacn.status.disabled":       { en: "disabled",          de: "deaktiviert" },
  "sacn.status.error":          { en: "error: {err}",      de: "Fehler: {err}" },

  // v1.6.0-beta Theme system + Mouse FX labels.
  "widgets.theme.label":        { en: "Theme",              de: "Theme" },
  "widgets.theme.default":      { en: "Default — glow-tinted (v1.5)",
                                  de: "Standard — Glow-getintet (v1.5)" },
  "widgets.theme.dracula":      { en: "Dracula",            de: "Dracula" },
  "widgets.theme.nord":         { en: "Nord",               de: "Nord" },
  "widgets.theme.tokyo":        { en: "Tokyo Night",        de: "Tokyo Night" },
  "widgets.theme.catppuccin":   { en: "Catppuccin Mocha",   de: "Catppuccin Mocha" },
  "widgets.theme.solarized":    { en: "Solarized Dark",     de: "Solarized Dark" },
  "widgets.theme.crt":          { en: "Vintage CRT",        de: "Vintage CRT" },
  "widgets.theme.light":        { en: "Light Mode",         de: "Heller Modus" },
  "widgets.theme.gruvbox":      { en: "Gruvbox Dark",       de: "Gruvbox Dark" },
  "widgets.theme.rose":         { en: "Rose Pine",          de: "Rose Pine" },
  "widgets.theme.cyberpunk":    { en: "Cyberpunk Neon ⚡",   de: "Cyberpunk Neon ⚡" },
  "widgets.theme.hint":         { en: "Repaints every widget at once with a coordinated colour palette + font stack. Independent of <em>Tile style</em> above — pick a shell variant for chrome and a theme for colours.",
                                  de: "Färbt alle Widgets gleichzeitig mit einer abgestimmten Farb-Palette + Font-Stack neu. Unabhängig vom <em>Tile-Style</em> oben — wähle eine Shell-Variante für die Hülle und ein Theme für die Farben." },
  "mousefx.label":              { en: "Cursor effects on the wallpaper (stackable)",
                                  de: "Cursor-Effekte auf dem Wallpaper (stapelbar)" },
  "mousefx.repulsion":          { en: "Widget Float 🧲",    de: "Widget-Schwung 🧲" },
  "mousefx.chromatic":          { en: "Chromatic Halo 🌈",  de: "Chromatischer Halo 🌈" },
  "mousefx.spotlight":          { en: "Spotlight 🔦",       de: "Spotlight 🔦" },
  "mousefx.ripple":             { en: "Liquid Distortion 🌊",
                                  de: "Flüssige Verzerrung 🌊" },
  // v2.3.5-beta: tile-grid copy. Pre-v2.3.5-beta this was four
  // labelled checkboxes; we now split each effect's emoji+name from
  // its one-line description so the tile head + sub-line read
  // cleanly.
  "mousefx.ripple_name":        { en: "Liquid Distortion", de: "Flüssige Verzerrung" },
  "mousefx.ripple_desc":        { en: "Pulls background pixels with the cursor",
                                  de: "Zieht Hintergrund-Pixel mit dem Cursor" },
  // v2.3.1: shared badge for effects that only render correctly
  // under Lively (Wallpaper Engine's bundled CEF doesn't render
  // createRadialGradient or feDisplacementMap the same way).
  "fx.lively_only":             { en: "Lively only",      de: "Nur Lively" },
  "fx.lively_only_hint":        {
    en: "Effects marked “Lively only” build their distortion from an SVG displacement map, which Wallpaper Engine's bundled browser cannot load. They work correctly under Lively.",
    de: "Mit „Nur Lively\" markierte Effekte bauen ihre Verzerrung aus einer SVG-Displacement-Map, die der mitgelieferte Browser von Wallpaper Engine nicht laden kann. Unter Lively funktionieren sie korrekt."
  },
  "mousefx.chromatic_name":     { en: "Chromatic Halo",    de: "Chromatischer Halo" },
  "mousefx.chromatic_desc":     { en: "R/G/B glow around the cursor",
                                  de: "R/G/B-Glow rund um den Cursor" },
  "mousefx.spotlight_name":     { en: "Spotlight",         de: "Spotlight" },
  "mousefx.spotlight_desc":     { en: "Dims everything outside a cursor disc",
                                  de: "Dunkelt alles außerhalb einer Cursor-Scheibe ab" },
  "mousefx.repulsion_name":     { en: "Widget Float",      de: "Widget-Schwung" },
  "mousefx.repulsion_desc":     { en: "Widgets ease away from the cursor on display",
                                  de: "Widgets weichen dem Cursor im Normalbetrieb aus" },
  "mousefx.hint":               { en: "These react to mouse movement over your desktop while the wallpaper is running — not in the Configurator. All four stack; toggle independently. Paused automatically while a fullscreen app has focus.",
                                  de: "Diese reagieren auf Mausbewegungen über deinem Desktop während das Wallpaper läuft — nicht im Configurator. Alle vier stapelbar, unabhängig schaltbar. Pausiert automatisch wenn eine Vollbild-App im Vordergrund ist." },

  // v1.5.0-beta MQTT bridge labels.
  "mqtt.header":                { en: "Home Assistant / MQTT bridge (beta)",
                                  de: "Home Assistant / MQTT-Bridge (Beta)" },
  "mqtt.hint":                  { en: "Publishes per-screen state to your MQTT broker and accepts control commands on the matching `*/set` topics. Drop-in for Home Assistant, Node-RED, IFTTT-style automations.",
                                  de: "Veröffentlicht den Status pro Bildschirm an deinen MQTT-Broker und akzeptiert Steuerbefehle auf den passenden `*/set`-Topics. Einsetzbar mit Home Assistant, Node-RED, IFTTT-artigen Automatisierungen." },
  "mqtt.enabled":               { en: "Enabled",            de: "Aktiviert" },
  "mqtt.host":                  { en: "Broker host",        de: "Broker-Host" },
  "mqtt.port":                  { en: "Port",               de: "Port" },
  "mqtt.username":              { en: "Username",           de: "Benutzername" },
  "mqtt.password":              { en: "Password",           de: "Passwort" },
  "mqtt.clientid":              { en: "Client ID",          de: "Client-ID" },
  "mqtt.prefix":                { en: "Topic prefix",       de: "Topic-Präfix" },
  "mqtt.discovery_prefix":      { en: "HA discovery prefix",
                                  de: "HA-Discovery-Präfix" },
  "mqtt.discovery_hint":        { en: "(blank to disable)",
                                  de: "(leer = aus)" },
  "mqtt.status.disabled":       { en: "disabled",           de: "deaktiviert" },
  "mqtt.status.connected":      { en: "connected · {n} publish(es)",
                                  de: "verbunden · {n} Veröffentlichung(en)" },
  "mqtt.status.connecting":     { en: "connecting…",        de: "verbinde…" },
  "mqtt.status.error":          { en: "error: {err}",       de: "Fehler: {err}" },

  // v1.5.0-beta REST API token labels.
  "api.header":                 { en: "REST API token (beta)",
                                  de: "REST-API-Token (Beta)" },
  "api.hint":                   { en: "Auto-generated per install. Loopback requests bypass auth so the Configurator + same-host integrations work without configuration. External clients send it as <code>Authorization: Bearer &lt;token&gt;</code>. OpenAPI spec at <code>/api/openapi.json</code>.",
                                  de: "Pro Installation automatisch generiert. Loopback-Anfragen umgehen die Authentifizierung, damit Configurator + Integrationen auf demselben Host ohne Konfiguration laufen. Externe Clients senden ihn als <code>Authorization: Bearer &lt;token&gt;</code>. OpenAPI-Spec unter <code>/api/openapi.json</code>." },
  "api.token":                  { en: "Token",              de: "Token" },
  "api.copy":                   { en: "Copy & forget",      de: "Kopieren & vergessen" },
  "api.show":                   { en: "Show",               de: "Anzeigen" },
  "api.hide":                   { en: "Hide",               de: "Verbergen" },
  "api.regenerate":             { en: "Regenerate…",        de: "Neu erzeugen…" },
  "api.copied_forget":          { en: "Token copied · clipboard auto-clears in 30 s",
                                  de: "Token kopiert · Zwischenablage löscht sich in 30 s" },
  "api.spec_link":              { en: "View OpenAPI spec",
                                  de: "OpenAPI-Spec ansehen" },
  "api.regen_confirm":          { en: "Regenerate the API token? Any external client currently using it will need the new value.",
                                  de: "Den API-Token neu erzeugen? Externe Clients mit dem alten Token müssen den neuen Wert nutzen." },
  "api.copied":                 { en: "Token copied to clipboard",
                                  de: "Token in Zwischenablage kopiert" },

  // v1.5.0-beta plugins labels.
  "plugins.header":             { en: "3rd-party widget plugins (beta)",
                                  de: "Drittanbieter-Widget-Plugins (Beta)" },
  "plugins.hint":               { en: "Drop a folder with a <code>manifest.json</code> under <code>%LOCALAPPDATA%\\SignalRGBWallpaper\\plugins\\</code> and hit <em>Rescan</em>. Each plugin runs in a sandboxed iframe on the wallpaper page. Contract documented in <code>docs/plugin-api.md</code>.",
                                  de: "Lege einen Ordner mit einer <code>manifest.json</code> unter <code>%LOCALAPPDATA%\\SignalRGBWallpaper\\plugins\\</code> ab und klicke <em>Neu scannen</em>. Jedes Plugin läuft in einem sandboxed iframe auf der Wallpaper-Seite. Spezifikation in <code>docs/plugin-api.md</code>." },
  "plugins.rescan":             { en: "Rescan plugins folder",
                                  de: "Plugins-Ordner neu scannen" },
  "plugins.open_folder":        { en: "Open plugins folder…",
                                  de: "Plugins-Ordner öffnen…" },
  "plugins.empty":              { en: "(no plugins installed)",
                                  de: "(keine Plugins installiert)" },

  "system.reload_config":   { en: "Reload config from disk",
                              de: "Config von Festplatte neu laden" },
  // v1.6.4-beta: missing i18n entries for the system-action toasts.
  // v1.6.5-beta: rephrased to match the existing infinitive/button-
  // label style (`system.reload_config` = "Reload config from disk")
  // instead of the gerund-with-ellipsis style ("Checking…").
  "system.check_updates_now": { en: "Check for updates now",
                                de: "Jetzt nach Updates suchen" },
  "system.open_releases":   { en: "Open releases page",
                              de: "Releases-Seite öffnen" },
  "system.reload_wallpapers": { en: "Reload wallpaper pages",
                              de: "Wallpaper-Seiten neu laden" },
  "system.reimport_bundles": { en: "Re-import wallpaper bundles…",
                              de: "Wallpaper-Bundles neu importieren…" },
  "system.autostart":       { en: "Start the bridge automatically on logon",
                              de: "Bridge bei der Anmeldung automatisch starten" },
  "system.autostart_hint":  { en: "Adds the bridge to Windows startup for the current user.",
                              de: "Trägt die Bridge in den Windows-Autostart des aktuellen Benutzers ein." },
  "system.autostart_dev":   { en: "Only available in the installed bridge, not in a dev run.",
                              de: "Nur in der installierten Bridge verfügbar, nicht im Dev-Lauf." },
  "system.fullscreen_pause": { en: "Pause on fullscreen apps",
                              de: "Bei Vollbild-Apps pausieren" },
  "system.fullscreen_pause_hint": { en: "Automatically pause glow + animations when a fullscreen game/video is in the foreground.",
                              de: "Glow + Animationen automatisch pausieren, wenn ein Vollbild-Spiel/-Video im Vordergrund ist." },
  "system.update_check":    { en: "Check for updates on startup",
                              de: "Beim Start nach Updates suchen" },
  "system.update_betas":    { en: "Include beta releases",
                              de: "Beta-Releases einschließen" },
  "system.check_now":       { en: "Check now",            de: "Jetzt prüfen" },
  "system.open_release":    { en: "Open releases page",   de: "Releases-Seite öffnen" },
  "screen_popover.trigger_title": { en: "Screen settings (mirror, layout, reset)",
                              de: "Bildschirm-Einstellungen (Spiegeln, Layout, Zurücksetzen)" },
  "setup.label":            { en: "Layout",                de: "Aufbau" },
  "setup.mode.single":      { en: "1 monitor",             de: "1 Monitor" },
  "setup.mode.span_h":      { en: "2 — H span",            de: "2 — H-Span" },
  "setup.mode.span_v":      { en: "2 — V span",            de: "2 — V-Span" },
  "setup.orient.label":     { en: "Orientation",           de: "Ausrichtung" },
  "setup.orient.landscape": { en: "landscape",             de: "Querformat" },
  "setup.orient.portrait":  { en: "portrait",              de: "Hochformat" },
  "setup.layout.single":      { en: "1 monitor",          de: "1 Monitor" },
  "setup.layout.side_by_side":{ en: "2 side by side",     de: "2 nebeneinander" },
  "setup.layout.stacked":     { en: "2 stacked",          de: "2 übereinander" },
  "setup.rotate.btn":         { en: "Monitor {n} · {shape}",
                                de: "Monitor {n} · {shape}" },
  "setup.orient.landscape_short": { en: "▭", de: "▭" },
  "setup.orient.portrait_short":  { en: "▯", de: "▯" },
  "setup.orient.title": {
    en: "Sub-tile {n} — click to toggle landscape / portrait",
    de: "Unter-Kachel {n} — Klick wechselt Quer-/Hochformat",
  },
  "setup.popover_hint": {
    en: "Used by the Builder's Monitor Wall — declare a span if the bridge viewport actually covers more than one physical monitor.",
    de: "Wird von der Monitor-Wand im Builder genutzt — Span deklarieren wenn das Bridge-Viewport tatsächlich mehrere physische Monitore abdeckt.",
  },
  "section.profiles":       { en: "Per-app profiles",     de: "Pro-App-Profile" },
  "profiles.hint":          { en: "When a matching .exe is focused, swap the chosen screen's preset slot automatically. Reverts to the previous state when the foreground changes away. One rule active at a time — order in the list = priority on conflict.",
                              de: "Wenn eine passende .exe im Vordergrund ist, wird der gewählte Preset-Slot automatisch angewendet. Beim Wechsel weg von der App wird der vorherige Zustand wiederhergestellt. Es ist immer nur eine Regel aktiv — die Reihenfolge in der Liste ist die Priorität bei Konflikten." },
  "profiles.add":           { en: "Add rule…",            de: "Regel hinzufügen…" },
  "profiles.empty":         { en: "No rules yet — add one to auto-switch presets when an app launches.",
                              de: "Noch keine Regeln — eine hinzufügen, um Presets bei App-Start automatisch zu wechseln." },
  "profiles.exe":           { en: "Exe (e.g. cyberpunk2077.exe)",
                              de: "Exe (z. B. cyberpunk2077.exe)" },
  "profiles.label_ph":      { en: "Label (optional)",     de: "Bezeichnung (optional)" },
  "profiles.screen_all":    { en: "All screens",          de: "Alle Bildschirme" },
  "profiles.screen_n":      { en: "Screen {n}",           de: "Bildschirm {n}" },
  "profiles.slot":          { en: "Slot {n}",             de: "Slot {n}" },
  "profiles.remove_confirm":{ en: "Remove rule {exe}?",   de: "Regel {exe} entfernen?" },
  "section.backup":         { en: "Backup & Restore",     de: "Sichern & Wiederherstellen" },
  "backup.hint":            { en: "Export every setting plus the wallpaper library and per-screen backgrounds as one ZIP. Restore drops the ZIP back into %LOCALAPPDATA%\\SignalRGBWallpaper and reloads — useful for fresh installs, multi-PC setups, or \"try something risky\" recovery.",
                              de: "Alle Einstellungen plus Wallpaper-Bibliothek und Bildschirm-Hintergründe als ein ZIP exportieren. Wiederherstellen entpackt das ZIP nach %LOCALAPPDATA%\\SignalRGBWallpaper und lädt neu — gut für frische Installationen, mehrere PCs oder „etwas Riskantes ausprobieren“-Recovery." },
  "backup.export":          { en: "Export everything…",   de: "Alles exportieren…" },
  "backup.import":          { en: "Restore from ZIP…",    de: "Aus ZIP wiederherstellen…" },
  "backup.confirm":         { en: "Restore from this ZIP? Your current config.json will be replaced and library/screens files in the ZIP will overwrite matching ones on disk. Files only on disk are kept.",
                              de: "Aus diesem ZIP wiederherstellen? Deine aktuelle config.json wird ersetzt; Library- und Screen-Dateien im ZIP überschreiben gleichnamige auf der Platte. Nur auf der Platte vorhandene Dateien bleiben erhalten." },
  "backup.done":            { en: "Restored — config replaced, {library} library file(s) and {screens} screen file(s) copied",
                              de: "Wiederhergestellt — Config ersetzt, {library} Library-Datei(en) und {screens} Screen-Datei(en) kopiert" },
  "backup.failed":          { en: "Restore failed: {msg}",
                              de: "Wiederherstellen fehlgeschlagen: {msg}" },

  "bg.path":                { en: "Image path",           de: "Bildpfad" },
  "bg.library":             { en: "Library",              de: "Bibliothek" },
  "bg.library.empty":       { en: "(no library wallpapers installed)",
                              de: "(keine Bibliotheks-Wallpaper installiert)" },
  "bg.library.applied":     { en: "Applied {label}",      de: "{label} angewendet" },
  "bg.library.upload":      { en: "Add image…",           de: "Bild hinzufügen…" },
  "bg.library.uploaded":    { en: "Added {label} to library",
                              de: "{label} zur Bibliothek hinzugefügt" },
  "bg.library.delete_confirm": {
    en: "Delete {label} from the library? This removes the file from %LOCALAPPDATA%\\SignalRGBWallpaper\\library and cannot be undone.",
    de: "{label} aus der Bibliothek löschen? Datei wird aus %LOCALAPPDATA%\\SignalRGBWallpaper\\library entfernt und kann nicht wiederhergestellt werden." },
  "bg.library.deleted":     { en: "Removed {label}",      de: "{label} entfernt" },
  "bg.library.apply":       { en: "Apply",                de: "Anwenden" },
  "bg.library.undo":        { en: "Undo",                 de: "Rückgängig" },
  "bg.library.undone":      { en: "Reverted",             de: "Zurückgesetzt" },
  "bg.library.ctx.apply":     { en: "Apply",              de: "Anwenden" },
  "bg.library.ctx.apply_4k":  { en: "Apply in 4K",        de: "Anwenden in 4K" },
  "bg.library.ctx.edit":      { en: "Edit in Builder…",   de: "Im Builder öffnen…" },
  "bg.library.ctx.pin":       { en: "Pin to top",         de: "Oben anheften" },
  "bg.library.ctx.unpin":     { en: "Unpin",              de: "Lösen" },
  "bg.library.ctx.rename":    { en: "Rename…",            de: "Umbenennen…" },
  // v2.2.0-beta: in-place rotate / flip on the library WebP.
  "bg.library.ctx.rotate90cw":  { en: "↻ Rotate 90° clockwise",     de: "↻ 90° rechts drehen" },
  "bg.library.ctx.rotate90ccw": { en: "↺ Rotate 90° counter-clockwise", de: "↺ 90° links drehen" },
  "bg.library.ctx.rotate180":   { en: "↕ Rotate 180°",              de: "↕ 180° drehen" },
  "bg.library.ctx.flipH":       { en: "⇆ Flip horizontally",        de: "⇆ Horizontal spiegeln" },
  "bg.library.ctx.flipV":       { en: "⇅ Flip vertically",          de: "⇅ Vertikal spiegeln" },
  "bg.library.transform_ok":    { en: "Image transformed.",         de: "Bild bearbeitet." },
  "bg.library.ctx.duplicate": { en: "Duplicate",          de: "Duplizieren" },
  "bg.library.ctx.delete":    { en: "Delete…",            de: "Löschen…" },
  // v1.7.5: tags + per-screen apply.
  "bg.library.ctx.tags":           { en: "Edit tags…",         de: "Tags bearbeiten…" },
  "bg.library.ctx.apply_to_screen":{ en: "Apply to Screen {n}",
                                     de: "Auf Bildschirm {n} anwenden" },
  "bg.library.tags_prompt":        { en: "Tags (comma-separated):",
                                     de: "Tags (komma-getrennt):" },
  "bg.library.tags_saved":         { en: "Tags updated",
                                     de: "Tags aktualisiert" },
  "bg.library.tags_dialog.title":  { en: "Edit tags",
                                     de: "Tags bearbeiten" },
  "bg.library.tags_dialog.hint":   { en: "Pick from existing tags below, or add new ones — separate multiple with commas.",
                                     de: "Wähle aus den vorhandenen Tags, oder ergänze neue — mehrere mit Komma trennen." },
  "bg.library.tags_dialog.new_label":      { en: "Add new tags",
                                             de: "Neue Tags hinzufügen" },
  "bg.library.tags_dialog.new_placeholder":{ en: "e.g. dark, minimal",
                                             de: "z.B. dunkel, minimal" },
  "bg.library.tags_dialog.save":   { en: "Save",
                                     de: "Speichern" },
  // v1.7.5: per-span-tile apply.
  "bg.library.ctx.span.left":      { en: "left half",   de: "linke Hälfte" },
  "bg.library.ctx.span.right":     { en: "right half",  de: "rechte Hälfte" },
  "bg.library.ctx.span.top":       { en: "top half",    de: "obere Hälfte" },
  "bg.library.ctx.span.bottom":    { en: "bottom half", de: "untere Hälfte" },
  "bg.library.ctx.tile_prefix_multi":  { en: "Screen {n}",  de: "Bildschirm {n}" },
  "bg.library.ctx.tile_prefix_single": { en: "Tile",        de: "Hälfte" },
  "bg.library.applied_to_tile":    { en: "{label} → Screen {screen} tile {n}",
                                     de: "{label} → Bildschirm {screen} Hälfte {n}" },
  "bg.library.pinned_toast":  { en: "Pinned {label}",     de: "{label} angeheftet" },
  "bg.library.unpinned_toast":{ en: "Unpinned {label}",   de: "{label} gelöst" },
  // v1.6.1-beta: library category labels.
  "bg.library.ctx.cat.background": { en: "🖼  Use as Background",
                                     de: "🖼  Als Hintergrund nutzen" },
  "bg.library.ctx.cat.template":   { en: "🎨  Use as Template (Builder source)",
                                     de: "🎨  Als Vorlage (Builder-Quelle)" },
  "bg.library.ctx.cat.both":       { en: "🔄  Both — Background + Template",
                                     de: "🔄  Beides — Hintergrund + Vorlage" },
  "bg.library.cat.background":     { en: "Background", de: "Hintergrund" },
  "bg.library.cat.template":       { en: "Template",   de: "Vorlage" },
  "bg.library.cat.both":           { en: "Both",       de: "Beides" },
  "bg.library.cat_set_toast":      { en: "{label} → {cat}",
                                     de: "{label} → {cat}" },
  "bg.library.filter.all":         { en: "All",         de: "Alle" },
  // v1.7.5 wave 2: source-pack chip labels.
  "bg.library.pack.all":           { en: "All sources", de: "Alle Quellen" },
  "bg.library.pack.bundled":       { en: "Bundled",     de: "Mitgeliefert" },
  "bg.library.pack.user":          { en: "Your uploads", de: "Eigene Uploads" },
  "bg.library.filter.background":  { en: "🖼 Backgrounds", de: "🖼 Hintergründe" },
  "bg.library.filter.template":    { en: "🎨 Templates",   de: "🎨 Vorlagen" },
  "bg.library.filter.pinned":      { en: "📌 Pinned",      de: "📌 Angeheftet" },
  "bg.library.filter_empty":       { en: "Nothing matches this filter.",
                                     de: "Keine Einträge in dieser Kategorie." },
  "cycle.pool.backgrounds":        { en: "Backgrounds only",
                                     de: "Nur Hintergründe" },
  "bg.library.reorder_failed":{ en: "Reorder failed: {msg}", de: "Sortierung fehlgeschlagen: {msg}" },
  "bg.library.rename_prompt": { en: "New name:",          de: "Neuer Name:" },
  "bg.library.renamed":     { en: "Renamed {from} → {to}",
                              de: "{from} → {to} umbenannt" },
  "bg.library.duplicated":  { en: "Duplicated as {label}",
                              de: "Als {label} dupliziert" },
  "bg.choose":              { en: "Choose image…",        de: "Bild auswählen…" },
  "bg.open_builder":        { en: "Open Builder…",        de: "Builder öffnen…" },
  "bg.open_library":        { en: "Open library folder",  de: "Bibliotheks-Ordner öffnen" },
  "bg.fit":                 { en: "Fit",                  de: "Anpassen" },
  "bg.fit.cover":           { en: "cover (crop to fill)", de: "cover (auf Bildschirm zuschneiden)" },
  "bg.fit.contain":         { en: "contain (letterbox)",  de: "contain (mit Rand)" },
  "bg.fit.fill":            { en: "fill (stretch)",       de: "fill (stretchen)" },
  "bg.tile_scale":          { en: "Tile scale",                 de: "Kachel-Größe" },
  "bg.fit.tile":            { en: "tile (repeat X and Y)",      de: "tile (X und Y wiederholen)" },
  "bg.fit.tilex":           { en: "tile X (repeat horizontally)", de: "tile X (horizontal wiederholen)" },
  "bg.fit.tiley":           { en: "tile Y (repeat vertically)",   de: "tile Y (vertikal wiederholen)" },
  "bg.dim":                 { en: "Dim",                  de: "Abdunkeln" },
  "bg.ambient_mode":        { en: "Ambilight mode",       de: "Ambilight-Modus" },
  "bg.ambient_mode_hint":   { en: "Pure black behind the glow, no image. For using a screen as a light source.",
                              de: "Reines Schwarz hinter dem Glow, kein Bild. Für Bildschirme, die als Lichtquelle dienen." },
  "bg.debug_overlay":       { en: "Show debug overlay (top-left status line on the wallpaper)",
                              de: "Debug-Overlay anzeigen (Status-Zeile oben links im Wallpaper)" },
  "cycle.enable":           { en: "Auto-cycle through library wallpapers",
                              de: "Bibliotheks-Wallpaper automatisch durchwechseln" },
  "cycle.interval":         { en: "Every",                de: "Alle" },
  "cycle.minutes":          { en: "min",                  de: "Min." },
  "cycle.pool":             { en: "From",                 de: "Aus" },
  "cycle.pool.all":         { en: "All library",          de: "Ganze Bibliothek" },
  "cycle.pool.pinned":      { en: "Pinned only",          de: "Nur angeheftete" },
  "cycle.order":            { en: "Order",                de: "Reihenfolge" },
  "cycle.order.sequential": { en: "Sequential",           de: "Der Reihe nach" },
  "cycle.order.random":     { en: "Random",               de: "Zufällig" },
  "cycle.next_in":          { en: "Next change in {min} min",
                              de: "Nächster Wechsel in {min} Min." },
  "cycle.due_soon":         { en: "Next change due any moment now",
                              de: "Nächster Wechsel jeden Moment" },
  "cycle.off":              { en: "Auto-cycle off",       de: "Auto-Wechsel aus" },
  "bridge.screens":         { en: "Screens:",             de: "Bildschirme:" },
  "screens.label_simple":   { en: "Screen {n}",           de: "Bildschirm {n}" },
  "screens.tab_tooltip":    { en: "Click to switch · Right-click for span / mirror / reset",
                              de: "Klick zum Wechseln · Rechtsklick für Span / Spiegel / Zurücksetzen" },
  "section.screens":        { en: "Screens",                 de: "Bildschirme" },
  "screens.card_hint":      { en: "How many monitors the bridge should drive. Each screen gets its own independent settings — wallpaper, glow, effects, widgets. Most users keep this at 1.",
                              de: "Wie viele Monitore die Bridge ansteuern soll. Jeder Bildschirm hat eigene Einstellungen — Wallpaper, Glow, Effekte, Widgets. Bei den meisten User bleibt das auf 1." },
  "setup.card_head":        { en: "Screen layout",           de: "Bildschirm-Layout" },
  "setup.card_hint":        { en: "Configure how this bridge screen maps to physical monitors. Span if one canvas covers two monitors; mirror to clone another screen.",
                              de: "Legt fest, auf welche echten Monitore dieser Bildschirm geht. „Aufteilen“ nutzt du, wenn ein Bild über zwei Monitore läuft; „Spiegeln“, um einen anderen Bildschirm zu klonen." },
  "setup.open_btn":         { en: "⚙ Configure layout…",     de: "⚙ Layout konfigurieren…" },
  "screens.label_with_res": { en: "Screen {n} — {w}×{h}", de: "Bildschirm {n} — {w}×{h}" },
  "overview.label":         { en: "Overview",             de: "Übersicht" },
  "mirror.label":           { en: "Mirror",               de: "Spiegeln" },
  "mirror.option.none":     { en: "Independent",          de: "Eigenständig" },
  "mirror.option.screen":   { en: "Mirror Screen {n}",    de: "Bildschirm {n} spiegeln" },
  "mirror.hint_off":        { en: "Independent — this screen has its own settings.",
                              de: "Eigenständig — dieser Bildschirm hat eigene Einstellungen." },
  "mirror.hint_on":         { en: "Mirroring Screen {n} — edits are disabled. Choose Independent to take control.",
                              de: "Spiegelt Bildschirm {n} — Bearbeiten ist deaktiviert. „Eigenständig“ wählen, um die Kontrolle zu übernehmen." },
  "reset_screen.label":     { en: "Reset this screen…", de: "Diesen Bildschirm zurücksetzen…" },
  "reset_screen.confirm":   { en: "Reset every setting on Screen {n} to defaults? Presets and the mirror state are kept; widgets, glow, effects, and background are wiped.",
                              de: "Alle Einstellungen auf Bildschirm {n} auf Standard zurücksetzen? Voreinstellungen und Spiegel-Status bleiben erhalten; Widgets, Glow, Effekte und Hintergrund werden geleert." },
  "reset_screen.done":      { en: "Screen {n} reset to defaults",
                              de: "Bildschirm {n} auf Standard zurückgesetzt" },
  "undo.applied":           { en: "Undid last change (Ctrl+Y to redo)",
                              de: "Letzte Änderung rückgängig (Strg+Y für Wiederholen)" },
  "redo.applied":           { en: "Redid change",
                              de: "Änderung wiederholt" },
  "header.replay_tour":     { en: "Tour",                 de: "Tour" },
  "header.replay_tour.title": { en: "Show the first-run tour again",
                                de: "Erstaufruf-Tour erneut anzeigen" },
  // v2.3.1: header button + What's-new modal.
  "header.whats_new":       { en: "✨ What's new",        de: "✨ Neu" },
  "header.whats_new.title": { en: "Release notes for the current version",
                              de: "Release-Notes für die aktuelle Version" },
  "whats_new.title":        { en: "What's new",            de: "Was ist neu" },
  "whats_new.btn.dismiss":  { en: "Got it",                de: "Verstanden" },
  "whats_new.btn.full_changelog": { en: "Open full changelog",
                                    de: "Vollständiges Changelog öffnen" },
  "header.toggle_preview":  { en: "📺 Preview",           de: "📺 Vorschau" },
  "header.toggle_preview.title": { en: "Live preview",   de: "Live-Vorschau" },
  "bg.open_library.title":  { en: "Open library",        de: "Bibliothek öffnen" },
  "tour.skip":              { en: "Skip",                 de: "Überspringen" },
  "tour.next":              { en: "Next",                 de: "Weiter" },
  "tour.done":              { en: "Got it",               de: "Verstanden" },
  "tour.progress":          { en: "{n} / {total}",        de: "{n} / {total}" },

  // First-run wizard (v2.4.4-beta.16).
  // v2.4.4-beta.16: one plain sentence per card saying what it is for.
  // The cards were titled but never explained, so "Glow" and "Effects"
  // read as two names for the same thing to anyone who had not already
  // worked out the difference.
  "glow.intro":             {
    en: "The coloured light your SignalRGB layout casts across the screen. This is the part that actually reacts to your lighting.",
    de: "Das farbige Licht, das dein SignalRGB-Layout über den Bildschirm wirft. Das ist der Teil, der wirklich auf deine Beleuchtung reagiert."
  },
  "effects.intro":          {
    en: "Animations that run on top of the background — snow, rain, aurora and so on. They are decorative and independent of your lighting.",
    de: "Animationen über dem Hintergrund — Schnee, Regen, Polarlicht und so weiter. Sie sind reine Deko und unabhängig von deiner Beleuchtung."
  },
  "library.intro":          {
    en: "Every background image available to you. Click one to use it; drop your own files here to add them.",
    de: "Alle verfügbaren Hintergrundbilder. Klicke eins an, um es zu verwenden — eigene Dateien kannst du hier ablegen."
  },
  "system.reset_all":       { en: "Reset all screen settings…",
                              de: "Alle Bildschirm-Einstellungen zurücksetzen…" },
  "system.reset_all_hint":  {
    en: "Puts background, glow, effects and widgets back to defaults on every screen. Your presets, per-app profiles, image library and the options above are kept. A copy of the configuration is saved first.",
    de: "Setzt Hintergrund, Glow, Effekte und Widgets auf allen Bildschirmen auf die Standardwerte zurück. Deine Voreinstellungen, App-Profile, die Bildbibliothek und die Optionen oben bleiben erhalten. Vorher wird eine Kopie der Konfiguration gesichert."
  },
  "system.reset_all_confirm": {
    en: "Reset every screen to default settings?\n\nBackground, glow, effects and widgets go back to defaults on all screens. Presets, per-app profiles and your image library are kept, and a copy of the configuration is saved first.",
    de: "Alle Bildschirme auf die Standardeinstellungen zurücksetzen?\n\nHintergrund, Glow, Effekte und Widgets werden auf allen Bildschirmen zurückgesetzt. Voreinstellungen, App-Profile und deine Bildbibliothek bleiben erhalten, und vorher wird eine Kopie der Konfiguration gesichert."
  },
  "system.reset_all_done":  { en: "All screens reset to defaults",
                              de: "Alle Bildschirme zurückgesetzt" },
  "scope.global":           {
    en: "These settings apply to the whole app, not to a single screen.",
    de: "Diese Einstellungen gelten für die ganze Anwendung, nicht für einen einzelnen Bildschirm."
  },
  "conn.group.input":       { en: "Where the colour comes from",
                              de: "Woher die Farbe kommt" },
  "conn.group.output":      { en: "Where the colour goes",
                              de: "Wohin die Farbe geht" },
  "conn.group.other":       { en: "Other",                de: "Sonstiges" },
  "system.versions.label":  { en: "Versions",             de: "Versionen" },
  "system.versions.bridge_prefix":    { en: "Bridge",    de: "Bridge" },
  "system.versions.wallpaper_prefix": { en: "wallpaper", de: "Wallpaper" },
  "sensors.label":          { en: "Sensors",              de: "Sensoren" },
  "sensors.check":          { en: "Check",                de: "Prüfen" },
  "sensors.sig.online":     { en: "SignalRGB: {n} sensors",
                              de: "SignalRGB: {n} Sensoren" },
  "sensors.sig.monitoring_off": {
    en: "SignalRGB: switch on Settings → Monitoring in SignalRGB",
    de: "SignalRGB: in SignalRGB unter Settings → Monitoring einschalten" },
  "sensors.sig.incompatible": {
    en: "SignalRGB: this version does not provide sensors — update SignalRGB (works with 2.5.80)",
    de: "SignalRGB: diese Version stellt keine Sensoren bereit — SignalRGB aktualisieren (funktioniert mit 2.5.80)" },
  "sensors.sig.unavailable": {
    en: "SignalRGB {v}: too old for sensors — update SignalRGB",
    de: "SignalRGB {v}: zu alt für Sensoren — SignalRGB aktualisieren" },
  "sensors.sig.not_running": { en: "SignalRGB is not running",
                               de: "SignalRGB läuft nicht" },
  "sensors.sig.idle":       { en: "SignalRGB: not checked yet",
                              de: "SignalRGB: noch nicht geprüft" },
  "system.glow_coalesce":   { en: "Bundle slow colour changes (saves GPU)",
                              de: "Langsame Farbwechsel bündeln (spart GPU)" },
  "system.glow_coalesce_hint": {
    en: "Changes too small to see are sent at most four times a second; fast effects are not affected. Switch off if a slow effect looks steppy.",
    de: "Unsichtbar kleine Änderungen werden höchstens viermal pro Sekunde übertragen; schnelle Effekte sind nicht betroffen. Ausschalten, falls ein langsamer Effekt stufig wirkt." },
  "sensors.mode":           { en: "SignalRGB sensors",    de: "SignalRGB-Sensoren" },
  "sensors.mode.single":    { en: "Only the ones in use", de: "Nur genutzte" },
  "sensors.mode.full":      { en: "All sensors",          de: "Alle Sensoren" },
  "sensors.mode_hint":      {
    en: "\u201cOnly the ones in use\u201d asks SignalRGB once a second for exactly the sensors your widgets show and costs it almost nothing. \u201cAll sensors\u201d receives every update \u2014 about half a percent of CPU in SignalRGB, which can pay off with many sensor widgets.",
    de: "\u201eNur genutzte\u201c fragt SignalRGB einmal pro Sekunde genau die Sensoren ab, die deine Widgets zeigen, und kostet es fast nichts. \u201eAlle Sensoren\u201c empf\u00e4ngt jede \u00c4nderung \u2014 etwa ein halbes Prozent CPU in SignalRGB, was sich bei vielen Sensor-Widgets lohnen kann." },
  "sensors.mode_now.single": { en: "reading only the sensors in use", de: "fragt nur genutzte Sensoren ab" },
  "sensors.mode_now.full":   { en: "receiving all sensors",          de: "empf\u00e4ngt alle Sensoren" },
  "sensors.mode_fallback":   { en: "all sensors \u2014 a sensor name exists twice on this PC",
                               de: "alle Sensoren \u2014 ein Sensorname kommt auf diesem PC doppelt vor" },
  "sensors.sig.paused":     { en: "SignalRGB: reading paused while the wallpaper is paused",
                              de: "SignalRGB: Abfrage ruht, solange das Wallpaper pausiert" },
  "sensors.lhm.online":     { en: "LibreHardwareMonitor: {n} sensors",
                              de: "LibreHardwareMonitor: {n} Sensoren" },
  "sensors.lhm.offline":    { en: "LibreHardwareMonitor: not running (optional)",
                              de: "LibreHardwareMonitor: läuft nicht (optional)" },
  "sensors.picker_none":    { en: "(no sensors — {hint})",
                              de: "(keine Sensoren — {hint})" },
  "system.versions.uptodate": { en: "— up to date",
                                de: "— aktuell" },
  "system.versions.none":   {
    en: "no wallpaper connected right now",
    de: "gerade kein Wallpaper verbunden"
  },
  // The line above already shows both numbers, so this says what to do
  // about them rather than repeating them.
  "system.bundle_outdated": {
    en: "{want} is available. It keeps working as it is — re-import the bundle for newer effects and fixes.",
    de: "{want} ist verfügbar. Es läuft weiter wie es ist — für neuere Effekte und Korrekturen das Bundle neu importieren."
  },
  "system.language":        { en: "Language",             de: "Sprache" },
  "system.language.auto":   { en: "Automatic (system)",   de: "Automatisch (System)" },
  "adv.show":               { en: "More settings",        de: "Mehr Einstellungen" },
  "adv.hide":               { en: "Fewer settings",       de: "Weniger Einstellungen" },
  "wizard.step":            { en: "Step {n} of {total}",  de: "Schritt {n} von {total}" },
  "wizard.next":            { en: "Next",                 de: "Weiter" },
  "wizard.skip":            { en: "Skip setup",           de: "Überspringen" },
  "wizard.finish":          { en: "Show me around",       de: "Kurze Tour zeigen" },
  "wizard.look.title":      { en: "Pick a starting look",
                              de: "Wähle einen Startpunkt" },
  "wizard.look.body":       {
    en: "Each one sets up the glow, an ambient effect and a few widgets for you. You can change anything afterwards — and pick a different one any time from the Looks card.",
    de: "Jeder richtet Glow, einen Ambient-Effekt und ein paar Widgets für dich ein. Du kannst danach alles ändern — und jederzeit über die Looks-Karte einen anderen wählen."
  },
  "wizard.bg.title":        { en: "Choose a background",  de: "Wähle einen Hintergrund" },
  "wizard.bg.body":         {
    en: "Optional. These come with the bundle; the Library tab has the full set, and you can add your own images there.",
    de: "Optional. Diese sind im Bundle enthalten; die Bibliothek zeigt alle — dort kannst du auch eigene Bilder hinzufügen."
  },
  "wizard.done.title":      { en: "That's the setup done", de: "Fertig eingerichtet" },
  "wizard.done.body":       {
    en: "Your wallpaper is live. If it still looks black, open the System tab — the status banner there says which step is missing. Want a quick tour of where everything lives?",
    de: "Dein Wallpaper läuft. Falls es noch schwarz ist, schau in den System-Tab — das Status-Banner dort sagt, welcher Schritt fehlt. Möchtest du eine kurze Tour?"
  },
  "tour.welcome.title":     { en: "Welcome to SignalRGB Wallpaper",
                              de: "Willkommen bei SignalRGB Wallpaper" },
  "tour.welcome.body":      { en: "30-second tour of the Configurator. Hit Skip any time to dismiss.",
                              de: "30-Sekunden-Tour durch den Konfigurator. Mit „Überspringen“ jederzeit beenden." },
  "tour.tabs.title":        { en: "Screens",              de: "Bildschirme" },
  "tour.tabs.body":         { en: "One tab per monitor. Each has independent settings — background, glow, widgets, effects.",
                              de: "Ein Tab pro Monitor. Jeder hat unabhängige Einstellungen — Hintergrund, Glow, Widgets, Effekte." },
  // v2.2.0-beta: gear button hidden in favour of the Bildschirm-Layout
  // card directly in the Look tab; tour points at that card now.
  "tour.tab_gear.title":    { en: "Per-screen layout",   de: "Pro-Bildschirm-Layout" },
  "tour.tab_gear.body":     { en: "The Look tab has a Screen-Layout card — declare span layouts for ultrawides that are really two monitors, switch a screen to Mirror, or Reset this screen from there.",
                              de: "Im Look-Tab gibt's eine „Bildschirm-Layout\"-Karte — Span-Layouts für Ultrawides die in Wahrheit 2 Monitore sind, Spiegel-Modus, oder Bildschirm zurücksetzen kommen da rein." },
  // v2.2.0-beta wave 2: floating preview toggle in the header — own
  // tour stop so users notice the new global preview path.
  "tour.preview_toggle.title": { en: "Live preview",          de: "Live-Vorschau" },
  "tour.preview_toggle.body":  { en: "Toggles a floating preview of the wallpaper while you tweak settings — independent of which tab you're on. Survives scroll, follows the active screen.",
                                 de: "Schaltet eine schwebende Vorschau des Wallpapers an während du Einstellungen änderst — unabhängig vom Tab. Bleibt beim Scrollen, folgt dem aktiven Bildschirm." },
  "tour.section_tabs.title": { en: "Section tabs",         de: "Bereichs-Tabs" },
  "tour.section_tabs.body":  { en: "Six tabs split the settings: Look (background + glow + screen layout), Library (wallpaper picker), Effects, Widgets, Integrations (OpenRGB / sACN / MQTT / API / plugins), System (presets + profiles + backup).",
                               de: "Sechs Tabs teilen die Einstellungen: Look (Hintergrund + Glow + Layout), Library (Wallpaper-Auswahl), Effekte, Widgets, Integrationen (OpenRGB / sACN / MQTT / API / Plugins), System (Voreinstellungen + Profile + Backup)." },
  "tab.look":               { en: "Look",                 de: "Look" },
  "tab.library":            { en: "Library",              de: "Bibliothek" },
  // v1.7.5: Library tab-specific strings.
  "section.library":        { en: "Library",              de: "Bibliothek" },
  "library.hint":           { en: "Bundled wallpapers + your own uploads. Click a tile to preview, double-click to apply. Right-click for category / pin / delete.",
                              de: "Mitgelieferte Wallpaper + deine Uploads. Klick zum Vorschauen, Doppelklick zum Anwenden. Rechtsklick für Kategorie / Anheften / Löschen." },
  "library.search_placeholder": { en: "Search by name or tag...",
                                  de: "Suche nach Name oder Tag..." },
  "library.sort.newest":    { en: "Newest first",         de: "Neueste zuerst" },
  "library.sort.name":      { en: "Name (A-Z)",           de: "Name (A-Z)" },
  "library.sort.oldest":    { en: "Oldest first",         de: "Älteste zuerst" },
  "library.tags.all":       { en: "All tags",             de: "Alle Tags" },
  "library.empty_search":   { en: "No matches.",          de: "Keine Treffer." },
  "library.filter_label":   { en: "Category",             de: "Kategorie" },
  "library.source_label":   { en: "Source",               de: "Quelle" },
  "library.tags_label":     { en: "Tags",                 de: "Tags" },
  "library.autocut_label":  { en: "✨ Auto-cut on upload",
                              de: "✨ Auto-Cut beim Upload" },
  "library.multiselect.toggle":      { en: "☐ Select",         de: "☐ Auswahl" },
  "library.multiselect.exit":        { en: "✕ Exit selection", de: "✕ Auswahl beenden" },
  "library.multiselect.count":       { en: "{n} selected",     de: "{n} ausgewählt" },
  "library.multiselect.select_all":  { en: "Select all",       de: "Alle auswählen" },
  "library.multiselect.clear":       { en: "Clear",            de: "Aufheben" },
  "library.multiselect.delete":      { en: "🗑 Delete selected", de: "🗑 Auswahl löschen" },
  "library.multiselect.delete_confirm": { en: "Delete {n} items? This can't be undone.",
                                          de: "{n} Einträge löschen? Das kann nicht rückgängig gemacht werden." },
  "library.multiselect.delete_done": { en: "{ok} deleted, {fail} failed",
                                       de: "{ok} gelöscht, {fail} fehlgeschlagen" },
  "library.autocut_title":  { en: "Apply Luminance-Alpha auto-cut to incoming images (same effect as the bundled v2.0 wallpapers — bright pixels become transparent, dark backdrop stays opaque).",
                              de: "Wendet Luminanz-Alpha Auto-Cut auf neue Bilder an (gleicher Effekt wie die mitgelieferten v2.0-Wallpaper — helle Pixel werden transparent, dunkler Hintergrund bleibt deckend)." },
  // v2.3.0-beta: in-app pack browser is back (see configurator.html
  // section #library-packs-section for the v2.0.1 → v2.3.0-beta
  // rationale).
  "packs.section":          { en: "📦 Wallpaper packs (download)",
                              de: "📦 Wallpaper-Packs (Download)" },
  "packs.hint":             { en: "User-triggered downloads. Each pack ZIP is SHA-256-verified against the manifest and refuses any non-image entry before extracting — no executable / script content from a pack can ever land on disk.",
                              de: "Vom User gestartete Downloads. Jeder Pack-ZIP wird per SHA-256 gegen das Manifest verifiziert und Nicht-Bild-Einträge werden vorm Entpacken abgelehnt — kein ausführbarer / Skript-Inhalt aus einem Pack landet auf der Platte." },
  "packs.refresh":          { en: "Refresh list",            de: "Liste neu laden" },
  "packs.loading":          { en: "Loading pack catalogue…", de: "Pack-Katalog wird geladen…" },
  "packs.load_failed":      { en: "Couldn't load the pack catalogue: {msg}",
                              de: "Pack-Katalog konnte nicht geladen werden: {msg}" },
  "packs.empty":            { en: "No packs available right now.",
                              de: "Derzeit keine Packs verfügbar." },
  "packs.meta":             { en: "{count} images · {size}",
                              de: "{count} Bilder · {size}" },
  "packs.action.load":      { en: "Load",                    de: "Laden" },
  "packs.action.update":    { en: "Update",                  de: "Aktualisieren" },
  "packs.action.uninstall": { en: "Uninstall",               de: "Deinstallieren" },
  "packs.uninstall_confirm":{ en: "Remove all images from the {label} pack?",
                              de: "Alle Bilder aus dem Pack {label} entfernen?" },
  "packs.uninstalled":      { en: "Removed {n} images from {label}",
                              de: "{n} Bilder aus {label} entfernt" },
  "packs.uninstall_failed": { en: "Uninstall failed: {msg}",
                              de: "Deinstallation fehlgeschlagen: {msg}" },
  "packs.badge.installed":  { en: "Installed",               de: "Installiert" },
  "packs.badge.update":     { en: "Update available",        de: "Update verfügbar" },
  "packs.downloading":      { en: "Downloading {label}…",    de: "Lade {label}…" },
  "packs.installed":        { en: "Installed {label} ({n} images)",
                              de: "{label} installiert ({n} Bilder)" },
  "packs.install_failed":   { en: "Install failed: {msg}",   de: "Installation fehlgeschlagen: {msg}" },
  "packs.manual_link":      { en: "Browse packs on GitHub →",
                              de: "Packs auf GitHub öffnen →" },
  "packs.open_folder":      { en: "📂 Open library folder",
                              de: "📂 Bibliotheksordner öffnen" },
  "bg.goto_library":        { en: "Browse library...",    de: "Bibliothek öffnen..." },
  "bg.current_thumb":       { en: "No background",        de: "Kein Hintergrund" },
  "bg.goto_library_hint":   { en: "Browse, search and apply bundled + your own wallpapers.",
                              de: "Stöbern, suchen und anwenden — mitgelieferte und eigene." },
  "tab.effects":            { en: "Effects",              de: "Effekte" },
  "tab.widgets":            { en: "Widgets",              de: "Widgets" },
  "tab.integrations":       { en: "Integrations",         de: "Integrationen" },
  "tab.system":             { en: "System",               de: "System" },
  // v2.4.4-beta.16 task-oriented tabs. The old tab.* keys stay because
  // section headings and the tour still reference them.
  "tab.appearance":         { en: "Appearance",           de: "Aussehen" },
  "tab.content":            { en: "Content",              de: "Inhalte" },
  "tab.connect":            { en: "Connections",          de: "Verbindungen" },
  // v2.7.0-beta.1: dashboard shell.
  "tab.home":               { en: "Overview",             de: "Übersicht" },
  "sub.background":         { en: "Background & library", de: "Hintergrund & Bibliothek" },
  "sub.looks":              { en: "Quick Looks & presets", de: "Quick Looks & Presets" },
  "sub.glow":               { en: "Glow",                 de: "Glow" },
  "sub.effects":            { en: "Effects",              de: "Effekte" },
  "side.builder":           { en: "Builder",              de: "Builder" },
  "side.whats_new":         { en: "What's new",           de: "Was ist neu" },
  "side.tour":              { en: "Help & tour",          de: "Hilfe & Tour" },
  "side.version":           { en: "Bridge v{v}",          de: "Bridge v{v}" },
  "side.port":              { en: "Port {p}",             de: "Port {p}" },
  "chip.signalrgb":         { en: "SignalRGB",            de: "SignalRGB" },
  "chip.sending":           { en: "sending · {fps} fps",  de: "sendet · {fps} fps" },
  "chip.idle":              { en: "running, no frames",   de: "läuft, keine Frames" },
  "chip.not_running":       { en: "not running",          de: "läuft nicht" },
  "chip.paused":            { en: "paused",               de: "pausiert" },
  "chip.fullscreen":        { en: "paused · fullscreen",  de: "pausiert · Vollbild" },
  "chip.pages":             { en: "Wallpaper pages",      de: "Wallpaper-Seiten" },
  "chip.pages_n":           { en: "{n} connected",        de: "{n} verbunden" },
  "chip.autostart":         { en: "Autostart",            de: "Autostart" },
  "chip.on":                { en: "on",                   de: "an" },
  "chip.off":               { en: "off",                  de: "aus" },
  "chip.sensors":           { en: "Sensors",              de: "Sensoren" },
  "chip.sensors_n":         { en: "{n} from SignalRGB",   de: "{n} aus SignalRGB" },
  "home.active_look":       { en: "Current background",   de: "Aktueller Hintergrund" },
  "home.backgrounds":       { en: "Backgrounds",          de: "Hintergründe" },
  "home.no_bg":             { en: "No background image",  de: "Kein Hintergrundbild" },
  "home.own_image":         { en: "Your own image",       de: "Eigenes Bild" },
  "side.title":             { en: "SignalRGB Wallpaper",  de: "SignalRGB Wallpaper" },
  "home.search":            { en: "Search settings…",     de: "Einstellung suchen…" },
  "home.search_none":       { en: "Nothing found for “{q}”", de: "Nichts gefunden für „{q}“" },
  "home.summaries":         { en: "Summaries",            de: "Zusammenfassungen" },
  "home.widgets_n":         { en: "{n} widgets",          de: "{n} Widgets" },
  "home.effect":            { en: "Effect: {name}",       de: "Effekt: {name}" },
  "home.effect_off":        { en: "No effect",            de: "Kein Effekt" },
  "home.glow":              { en: "Glow {n} %",           de: "Glow {n} %" },
  "home.glow_off":          { en: "Glow off",             de: "Glow aus" },
  "home.fs_on":             { en: "Pauses for fullscreen", de: "Pause bei Vollbild" },
  "home.fs_off":            { en: "Runs in fullscreen",   de: "Läuft bei Vollbild" },
  "home.flow":              { en: "Data flow",            de: "Datenfluss" },
  "home.flow_bridge":       { en: "Bridge",               de: "Bridge" },
  "home.flow_pages":        { en: "Wallpaper",            de: "Wallpaper" },
  "home.screens":           { en: "Screens",              de: "Bildschirme" },
  "home.screen_n":          { en: "Screen {n}",           de: "Bildschirm {n}" },
  "home.screen_mirror":     { en: "mirrors screen {n}",   de: "spiegelt Bildschirm {n}" },
  "home.screen_no_page":    { en: "no page connected",    de: "keine Seite verbunden" },
  "home.areas":             { en: "Areas",                de: "Bereiche" },
  "home.preview":           { en: "Live preview",         de: "Live-Vorschau" },
  "home.preview_hint":      { en: "Starts on click and stops when closed — it renders the whole wallpaper a second time.",
                              de: "Startet erst auf Klick und stoppt beim Schließen — sie rendert das ganze Wallpaper ein zweites Mal." },
  "home.preview_open":      { en: "Open preview",         de: "Vorschau öffnen" },
  "home.quick_looks":       { en: "Quick Looks",          de: "Quick Looks" },
  "home.area.bg":           { en: "Background",           de: "Hintergrund" },
  "home.area.glow":         { en: "Glow",                 de: "Glow" },
  "home.area.effects":      { en: "Effects",              de: "Effekte" },
  "home.area.widgets":      { en: "Widgets",              de: "Widgets" },
  "home.area.presets":      { en: "Presets",              de: "Presets" },
  "home.area.connect":      { en: "Connections",          de: "Verbindungen" },
  "section.integrations":   { en: "Connections",          de: "Verbindungen" },
  "integrations.hint":      {
    en: "Optional. Send your lighting to other software, or let other software drive this wallpaper. Everything here is beta — none of it is needed for the wallpaper itself.",
    de: "Optional. Schicke deine Beleuchtung an andere Software oder lass andere Software dieses Wallpaper steuern. Alles hier ist Beta — für das Wallpaper selbst wird nichts davon gebraucht."
  },
  "tour.looks.title":       { en: "Quick Looks",          de: "Quick Looks" },
  "tour.looks.body":        { en: "Pre-built bundles: streamer overlay, focus mode, pomodoro, news desk, … One click swaps effects + widgets without touching your background. Auto-snapshots current state to preset 1 so you can revert.",
                              de: "Vorgebaute Bundles: Streamer-Overlay, Focus-Mode, Pomodoro, News-Desk, … Ein Klick tauscht Effekte + Widgets ohne den Hintergrund anzufassen. Auto-Snapshot in Preset 1 — wenn's nicht gefällt: revert." },
  "tour.bg.title":          { en: "Background",           de: "Hintergrund" },
  "tour.bg.body":           { en: "Pick a wallpaper from the library, upload your own (image or video), or open the Builder to cut glow-transparent regions into one.",
                              de: "Wallpaper aus der Bibliothek wählen, eigenes hochladen (Bild oder Video), oder im Builder Glow-Transparenzen rausschneiden." },
  "tour.widgets.title":     { en: "Widgets",              de: "Widgets" },
  "tour.widgets.body":      { en: "Clock, weather, calendar, system meters, RSS, music, sticky notes, countdown, quote of the day, picture frame. Drag to position; right-click for options. Live preview above.",
                              de: "Uhr, Wetter, Kalender, System-Meter, RSS, Musik, Sticky Notes, Countdown, Zitat des Tages, Bilderrahmen. Ziehen zum Positionieren; Rechtsklick für Optionen. Live-Vorschau oben." },
  "tour.presets.title":     { en: "Presets",              de: "Voreinstellungen" },
  "tour.presets.body":      { en: "4 snapshot slots per screen capturing background + glow + effects + widgets. Ctrl+Shift+1..4 to swap if you turn the hotkeys on in the System section.",
                              de: "4 Snapshot-Slots pro Bildschirm. Strg+Umschalt+1..4 zum Wechseln, wenn du Hotkeys in der System-Section aktivierst." },
  "tour.system.title":      { en: "System",               de: "System" },
  "tour.system.body":       { en: "Bridge toggles + maintenance: pause on fullscreen, update channel, preset hotkeys, reload pages, re-import bundles. Used to live in the tray's Advanced submenu.",
                              de: "Bridge-Toggles + Wartung: Vollbild-Pause, Update-Kanal, Preset-Hotkeys, Wallpaper-Seiten neu laden, Bundles neu importieren. Früher unter Tray → Erweitert." },
  "tour.builder.title":     { en: "Build Wallpaper",      de: "Wallpaper bauen" },
  "tour.builder.body":      { en: "Need glow to actually show? Open the Builder. Click an empty Monitor Wall tile to load an image, edit it in place (Auto-Cut, brushes, polygon), then Apply Wall composites all tiles into one PNG per screen.",
                              de: "Damit Glow durchscheint: Builder öffnen. Leere Monitor-Wand-Kachel anklicken, Bild laden, im Editor bearbeiten (Auto-Cut, Pinsel, Polygon). „Apply Wall“ baut pro Bildschirm ein Composite zusammen." },
  "tour.done.title":        { en: "You're set",           de: "Fertig" },
  "tour.done.body":         { en: "Ctrl+Z undoes the last setting, Ctrl+Y redoes. Tray icon has Help, System status, About, the update checker, and a Diagnostics-export entry for bug reports.",
                              de: "Strg+Z macht rückgängig, Strg+Y wiederholt. Tray-Icon: Hilfe, Systemstatus, Über, Update-Checker, Diagnose-Export für Bug-Reports." },
  "apply_all.label":        { en: "Apply to all",         de: "Auf alle anwenden" },
  "apply_all.confirm":      { en: "Copy {section} settings from Screen {n} to all other screens?",
                              de: "{section}-Einstellungen von Bildschirm {n} auf alle anderen kopieren?" },
  "apply_all.done":         { en: "{section} copied to {count} screen(s)",
                              de: "{section} auf {count} Bildschirm(e) kopiert" },
  "apply_all.failed":       { en: "Apply-to-all failed: {msg}",
                              de: "Übernahme fehlgeschlagen: {msg}" },
  "section.presets":        { en: "Presets",              de: "Voreinstellungen" },
  "presets.hint":           {
    en: "Save the current background + glow + dim + blur + effects + widgets as a snapshot, then switch back with one click. Slots are per screen.",
    de: "Aktuelle Kombination aus Hintergrund + Glow + Abdunklung + Blur + Effekten + Widgets als Snapshot speichern und mit einem Klick wieder zurückwechseln. Slots sind pro Bildschirm." },
  "presets.apply":          { en: "Apply",                de: "Anwenden" },
  "presets.save":           { en: "Save",                 de: "Speichern" },
  "presets.empty":          { en: "(empty)",              de: "(leer)" },
  "presets.widget_one":     { en: "widget",               de: "Widget" },
  "presets.widget_many":    { en: "widgets",              de: "Widgets" },
  "presets.saved_toast":    { en: "Saved preset {n}",     de: "Voreinstellung {n} gespeichert" },
  "presets.slot_label":     { en: "Slot {n}",             de: "Slot {n}" },

  "glow.show":              { en: "Show glow layer",      de: "Glow-Schicht anzeigen" },
  "glow.layout":            { en: "Layout",               de: "Layout" },
  "glow.strength":          { en: "Spread",               de: "Ausbreitung" },
  "glow.brightness":        { en: "Brightness",           de: "Helligkeit" },
  "glow.spread_hint":       {
    en: "Spread multiplies Grid blur — at 50 % a 30 px blur becomes 15 px. Too little blur and the glow grid's individual cells become visible as blocks; raise Grid blur to compensate.",
    de: "Ausbreitung multipliziert den Raster-Weichzeichner — bei 50 % werden aus 30 px nur 15 px. Zu wenig Weichzeichnung lässt die einzelnen Rasterkästchen als Blöcke sichtbar werden; dann den Raster-Weichzeichner erhöhen."
  },
  "glow.grid_blur":         { en: "Grid blur",            de: "Grid-Unschärfe" },
  "glow.grid_renderer":     { en: "Grid renderer",        de: "Grid-Renderer" },
  "glow.glass_quality":     { en: "Glass quality",        de: "Glas-Qualität" },
  "glow.frame_rate":        { en: "Frame rate",           de: "Bildrate" },
  // v2.3.13-beta: dropdown OPTIONS for the four selects above.
  "glow.layout.grid":       { en: "Pixel grid (2D)",      de: "Pixel-Raster (2D)" },
  "glow.layout.vstripes":   { en: "Vertical stripes",     de: "Vertikale Streifen" },
  "glow.layout.hstripes":   { en: "Horizontal stripes",   de: "Horizontale Streifen" },
  "glow.layout.pills":      { en: "Centered pills",       de: "Zentrierte Pillen" },
  "glow.layout.off":        { en: "Hidden",               de: "Versteckt" },
  // v2.3.1: relabelled — Canvas is the recommended path for most
  // modern setups (one putImageData per frame vs. up to 1024 DOM
  // style writes → free main thread → smooth ambient/cursor effects).
  // DOM stays as the lower-GPU fallback for older hardware where
  // canvas bilinear-upscale + blur is heavier than the per-zone
  // style writes.
  "glow.grid_renderer.canvas": { en: "Canvas (recommended)",
                                  de: "Canvas (empfohlen)" },
  "glow.grid_renderer.dom":    { en: "DOM (legacy)",
                                  de: "DOM (alt)" },
  "glow.grid_renderer_hint":   {
    en: "Canvas: smoother ambient effects on high-refresh monitors (240 Hz etc.). DOM only if your GPU struggles with the canvas blur.",
    de: "Canvas: smoothere Ambient-Effekte auf High-Refresh-Monitoren (240 Hz etc.). DOM nur wenn deine GPU mit dem Canvas-Blur überfordert ist."
  },
  "glow.glass_quality.low":    { en: "Low (no blur)",     de: "Niedrig (ohne Blur)" },
  "glow.glass_quality.medium": { en: "Medium",            de: "Mittel" },
  "glow.glass_quality.high":   { en: "High",              de: "Hoch" },
  "glow.frame_rate.performance": { en: "Performance (20 Hz)", de: "Performance (20 Hz)" },
  "glow.frame_rate.balanced":    { en: "Balanced (30 Hz)",    de: "Ausgewogen (30 Hz)" },
  "glow.frame_rate.quality":     { en: "Quality (60 Hz)",     de: "Qualität (60 Hz)" },
  // v1.2.13: Span-mode Library Apply dialog.
  "bg.library.span.title":  { en: "Apply image to span screen",
                              de: "Bild auf Span-Screen anwenden" },
  "bg.library.span.body":   { en: "This screen drives multiple physical " +
                                    "monitors. Stretching a still image " +
                                    "across all tiles usually doesn't " +
                                    "look great — open it in the Builder " +
                                    "to place <b>{label}</b> on a single " +
                                    "tile or compose it with other " +
                                    "images.",
                              de: "Dieser Screen treibt mehrere physische " +
                                    "Monitore. Ein Standbild über alle " +
                                    "Tiles zu spannen sieht meist nicht " +
                                    "gut aus — im Builder kannst du " +
                                    "<b>{label}</b> auf eine einzelne " +
                                    "Kachel legen oder mit weiteren " +
                                    "Bildern komponieren." },
  "bg.library.span.cancel": { en: "Cancel", de: "Abbrechen" },
  "bg.library.span.stretch":{ en: "Stretch across", de: "Beide spannen" },
  "bg.library.span.builder":{ en: "Open in Builder…",
                              de: "Im Builder öffnen…" },
  // v1.7.5 wave 2: per-tile Apply buttons in the span-screen dialog.
  "bg.library.span.left":   { en: "Left half",   de: "Linke Hälfte" },
  "bg.library.span.right":  { en: "Right half",  de: "Rechte Hälfte" },
  "bg.library.span.top":    { en: "Top half",    de: "Obere Hälfte" },
  "bg.library.span.bottom": { en: "Bottom half", de: "Untere Hälfte" },
  "glow.stripes_blur":      { en: "Stripes blur",         de: "Streifen-Unschärfe" },
  "glow.bar_height":        { en: "Pill height",          de: "Pillen-Höhe" },
  "glow.bar_width":         { en: "Pill width",           de: "Pillen-Breite" },
  "glow.bar_size_hint":     {
    en: "Pill height and width only apply to the Pills layout.",
    de: "Pillen-Höhe und -Breite wirken nur im Layout „Pillen“."
  },

  "effects.ambient":        { en: "Ambient preset",       de: "Umgebungseffekt" },
  "effects.tint":           { en: "Tint particles with the live glow colour",
                              de: "Partikel mit live Glow-Farbe einfärben" },
  // v2.3.3-beta: weather-reactive ambient overlay toggle.
  "effects.weather_reactive": { en: "Match the real weather (uses the Weather widget's location)",
                                de: "Auf echtes Wetter reagieren (nutzt den Standort des Wetter-Widgets)" },
  "effects.density":        { en: "Density",              de: "Dichte" },
  // v1.7.3-beta: tooltip for cursor-aware ambient tiles (Wormhole +
  // future). Surfaces on hover; the mouse-badge icon is the at-a-
  // glance signal.
  "effects.cursor_aware":   { en: "follows the mouse cursor",
                              de: "folgt dem Mauszeiger" },
  // v1.6.3-beta: per-screen effect-canvas quality bucket.
  "effects.quality":           { en: "Quality",             de: "Qualität" },
  "effects.quality.performance": { en: "Performance (0.5×, DPR 1)",
                                  de: "Performance (0.5×, DPR 1)" },
  "effects.quality.balanced":  { en: "Balanced (0.75×, DPR 1)",
                                  de: "Ausgewogen (0.75×, DPR 1)" },
  "effects.quality.quality":   { en: "Quality (1.0×, DPR 2, 60 Hz)",
                                  de: "Qualität (1.0×, DPR 2, 60 Hz)" },
  "effects.quality_hint":     { en: "Higher = sharper particles, more GPU.",
                                  de: "Höher = schärfere Partikel, mehr GPU." },
  "effects.pixelfx":        { en: "Pixelfx (cursor)",     de: "Pixelfx (Cursor)" },
  "effects.parallax":       { en: "3D parallax",          de: "3D-Parallax" },
  "effects.audio_glow":           { en: "Audio glow",         de: "Audio-Glow" },
  "effects.audio_glow.off":       { en: "Off",                de: "Aus" },
  "effects.audio_glow.pulse":     { en: "Pulse",              de: "Puls" },
  "effects.audio_glow.spectrum":  { en: "Spectrum bars",      de: "Spektrum-Balken" },
  "effects.audio_glow.wave":      { en: "Waveform",           de: "Wellenform" },
  "effects.audio_glow.intensity": { en: "Intensity",          de: "Intensität" },
  "effects.audio_glow.tint":      { en: "Tint with the live glow colour",
                                    de: "Mit Live-Glow-Farbe einfärben" },
  "effects.hint_audio_glow":      {
    en: "Whole-screen layer driven by the same FFT feed the Audio Spectrum widget uses. Requires Lively / Wallpaper Engine to be actively playing audio through the system mixer — silent input means no visible effect.",
    de: "Vollflächiger Layer, der dieselbe FFT-Datenquelle wie das Audio-Spektrum-Widget nutzt. Lively / Wallpaper Engine muss aktiv Audio über den System-Mixer wiedergeben — ohne Audio-Eingang gibt es keinen sichtbaren Effekt." },
  "effects.hint_pixelfx":   {
    en: "Trail and hover-glow work with Lively click-through enabled (position is pushed by the host). Click ripple needs real mouse events — toggle <em>Wallpaper interaction</em> in Lively to see it.",
    de: "Mausspur und Hover-Glow funktionieren auch mit Lively-Click-Through (Position kommt vom Host). Klick-Welle braucht echte Mausevents — <em>Wallpaper interaction</em> in Lively aktivieren um's zu sehen."
  },
  // v2.3.9-beta: pixelfx tile labels + per-mode descriptions for the
  // new fx-tile grid (formerly a flat .seg row).
  "pixelfx.off_name":     { en: "Off",           de: "Aus" },
  "pixelfx.off_desc":     { en: "No cursor effect",
                            de: "Kein Cursor-Effekt" },
  "pixelfx.trail_name":   { en: "Trail",         de: "Spur" },
  "pixelfx.trail_desc":   { en: "Tinted streak following the cursor",
                            de: "Eingefärbte Spur folgt dem Cursor" },
  "pixelfx.glow_name":    { en: "Hover glow",    de: "Hover-Glow" },
  "pixelfx.glow_desc":    { en: "Soft tinted halo around the cursor",
                            de: "Weicher Halo um den Cursor" },
  "pixelfx.ripple_name":  { en: "Click ripple",  de: "Klick-Ring" },
  "pixelfx.ripple_desc":  { en: "Small coloured rings on click",
                            de: "Kleine farbige Ringe bei Klick" },
  "pixelfx.water_name":   { en: "Water ripple",  de: "Wasserwelle" },
  "pixelfx.water_desc":   { en: "Full-screen surface ripple on click",
                            de: "Vollflächige Wasserwelle bei Klick" },
  "effects.hint_parallax":  {
    en: "Slides the background image against your cursor for a fake-depth effect. 0 = off. 30 is subtle, 80 is dramatic.",
    de: "Verschiebt das Hintergrundbild gegen den Cursor für einen Fake-3D-Effekt. 0 = aus. 30 ist dezent, 80 dramatisch."
  },

  "widgets.lock.locked":      { en: "Widgets locked",     de: "Widgets gesperrt" },
  "widgets.lock.unlocked":    { en: "Widgets unlocked",   de: "Widgets entsperrt" },
  "widgets.lock.hint.locked": { en: "Drag and resize are off. Click to unlock.",
                                de: "Verschieben und Resize aus. Klick zum Entsperren." },
  "widgets.lock.hint.unlocked": {
    en: "Drag widgets in the preview below, or directly on the wallpaper. Click to lock.",
    de: "Widgets in der Vorschau unten oder direkt auf der Wallpaper ziehen. Klick zum Sperren."
  },
  "widgets.btn.unlock":     { en: "Unlock to edit",       de: "Zum Bearbeiten entsperren" },
  "widgets.btn.lock":       { en: "Lock widgets",         de: "Widgets sperren" },
  "widgets.tile.label":     { en: "Tile style",           de: "Kachel-Stil" },
  "widgets.tile.off":       { en: "Off — transparent overlays (v1.0 default)",
                              de: "Aus — transparente Overlays (v1.0-Standard)" },
  "widgets.tile.glass":     { en: "Glass — frosted acrylic",
                              de: "Glas — milchige Acryl-Optik" },
  "widgets.tile.solid":     { en: "Solid — opaque dark fill",
                              de: "Solid — deckende dunkle Füllung" },
  "widgets.tile.clear":     { en: "Clear — minimal outline",
                              de: "Klar — minimaler Rahmen" },
  "widgets.tile.hint":      { en: "Wraps every widget in a uniform container — same background, border, corner radius, padding, type scale. Off keeps the v1.0 transparent-overlay look every existing user is already running.",
                              de: "Wickelt jedes Widget in einen einheitlichen Container — gleicher Hintergrund, Rand, Radius, Padding, Type-Scale. Aus behält den transparenten Overlay-Look aus v1.0." },
  "widgets.preview.head":   { en: "Layout preview · drag widgets to position",
                              de: "Layout-Vorschau · Widgets zum Positionieren ziehen" },
  "widgets.preview.snap":   { en: "Snap to grid",         de: "Am Raster ausrichten" },
  "widgets.preview.live_head":    { en: "Live preview · WYSIWYG iframe of the actual wallpaper page",
                                    de: "Live-Vorschau · WYSIWYG-iframe der echten Wallpaper-Page" },
  "widgets.preview.live_refresh": { en: "Reload preview",  de: "Vorschau neu laden" },
  "widgets.preview.live_toggle":  { en: "Show live preview", de: "Live-Vorschau anzeigen" },
  "widgets.preview.maximize":     { en: "Maximize preview (Esc to exit)",
                                    de: "Vorschau vergrößern (Esc zum Schließen)" },
  "widgets.preview.floating_hint": { en: "Live preview is floating — close it to bring back here.",
                                     de: "Live-Vorschau schwebt rechts unten — schließen, um sie hier einzubinden." },
  "widgets.preview.floating_restore": { en: "Bring back inline",
                                        de: "Zurück hier einbinden" },
  "section.looks":          { en: "Quick Looks",                de: "Quick Looks" },
  "looks.hint":             { en: "Pre-built combinations — background + effects + widgets — for the most common desktop archetypes. Pick one to replace the current screen's configuration with the bundle.",
                              de: "Fertige Kombinationen aus Hintergrund, Effekten und Widgets für typische Anwendungsfälle. Ein Klick ersetzt die aktuelle Konfiguration dieses Bildschirms." },
  "looks.confirm":          { en: "Apply \"{name}\" to {screen}? This replaces effects, widget tile-style, and the widget layout. Existing widgets will be removed. The background stays as-is.",
                              de: "„{name}\" auf {screen} anwenden? Ersetzt Effekte, Widget-Stil und das Widget-Layout. Bestehende Widgets werden entfernt. Der Hintergrund bleibt erhalten." },
  "looks.applied":          { en: "Applied {name}",             de: "{name} angewendet" },
  "looks.undo":             { en: "Undo last Quick Look",        de: "Letzten Quick Look rückgängig" },
  "looks.undo_hint":        { en: "Restores the screen as it was before the last Quick Look. Your presets are not touched.",
                              de: "Stellt den Bildschirm wie vor dem letzten Quick Look wieder her. Deine Presets bleiben unberührt." },
  "looks.undone":           { en: "Previous look restored",      de: "Vorheriger Look wiederhergestellt" },
  "looks.screen_n":         { en: "Screen {n}",                  de: "Bildschirm {n}" },
  // v2.3.13-beta: per-bundle name + description i18n keys. Each
  // LOOK_BUNDLES entry references the matching key via `nameKey`
  // and `descKey`; renderLookBundles routes both through `t()`.
  "looks.cyberpunk.name":   { en: "Cyberpunk Streamer",
                              de: "Cyberpunk Streamer" },
  "looks.cyberpunk.desc":   { en: "Neon-cyan glow, constellation effect, glass widgets, big now-playing + minimal clock. Built for late-night streaming.",
                              de: "Neon-Cyan-Glow, Sternbild-Effekt, Glass-Widgets, großes Now-Playing + minimale Uhr. Gebaut für nächtliche Streams." },
  "looks.minimal.name":     { en: "Minimal Productivity",
                              de: "Minimal Produktiv" },
  "looks.minimal.desc":     { en: "No effects, just clock + calendar + sticky note. The wallpaper-disappears-and-you-just-see-content look.",
                              de: "Keine Effekte, nur Uhr + Kalender + Notiz. Das „Wallpaper verschwindet und nur der Inhalt bleibt\"-Setup." },
  "looks.ambilight.name":   { en: "Ambilight",                   de: "Ambilight" },
  "looks.ambilight.desc":   { en: "Turns a screen into a light source: full-surface glow, heavy blur, black background, nothing else drawn. Built for side monitors next to the one you are actually watching.",
                              de: "Macht aus einem Bildschirm eine Lichtquelle: flächiges Glow, starke Weichzeichnung, schwarzer Hintergrund, sonst nichts. Für Nebenmonitore neben dem, auf den du eigentlich schaust." },
  "looks.hardware-monitor.name": { en: "Hardware Monitor",        de: "Hardware-Monitor" },
  "looks.hardware-monitor.desc": {
    en: "CPU and GPU load as rings, GPU temperature as a bar, CPU temperature as a graph, plus clock and calendar. Sensors are found automatically from SignalRGB.",
    de: "CPU- und GPU-Last als Ringe, GPU-Temperatur als Balken, CPU-Temperatur als Graph, dazu Uhr und Kalender. Die Sensoren werden automatisch aus SignalRGB gefunden." },
  "looks.sensors_missing":  { en: "Sensor widgets need data — {hint}",
                              de: "Die Sensor-Widgets brauchen Daten — {hint}" },
  "looks.gaming.name":      { en: "Gaming",                      de: "Gaming" },
  "looks.gaming.desc":      { en: "Vortex effect, only CPU/GPU/RAM meters in the corner. Stays out of the way of the game.",
                              de: "Vortex-Effekt, nur CPU/GPU/RAM-Meter in der Ecke. Bleibt aus dem Spielgeschehen raus." },
  "looks.music.name":       { en: "Music Studio",                de: "Music Studio" },
  "looks.music.desc":       { en: "Full-screen audio-reactive waveform, big now-playing + audio-spectrum widget. Made for headphones-on producers.",
                              de: "Vollbild Audio-reaktive Wellenform, großes Now-Playing + Audio-Spektrum-Widget. Für Kopfhörer-Producer." },
  "looks.holiday.name":     { en: "Holiday Vibes",               de: "Feiertags-Vibes" },
  "looks.holiday.desc":     { en: "Snow + fireflies + just a clock. For end-of-year cozy mode.",
                              de: "Schnee + Glühwürmchen + nur eine Uhr. Für gemütlichen Jahresend-Modus." },
  "looks.news.name":        { en: "News Desk",                   de: "News-Desk" },
  "looks.news.desc":        { en: "Aurora ambient + RSS feed + clock + weather, glass tile shell. Drop-in dashboard for the always-on second monitor.",
                              de: "Aurora-Ambient + RSS-Feed + Uhr + Wetter, Glass-Tile-Shell. Drop-in-Dashboard für den Always-on-Zweitmonitor." },
  "looks.focus.name":       { en: "Focus Mode",                  de: "Fokus-Modus" },
  "looks.focus.desc":       { en: "No effects, single big countdown + sticky note. For deep-work blocks where the wallpaper has to disappear.",
                              de: "Keine Effekte, ein großer Countdown + Notiz. Für Deep-Work-Blöcke wo das Wallpaper verschwinden soll." },
  "looks.stream-overlay.name": { en: "Stream Overlay",           de: "Stream-Overlay" },
  "looks.stream-overlay.desc": { en: "Now-playing pinned bottom-left, clock top-right, audio spectrum strip across the bottom. Transparent tiles so the bg shines through — built for OBS scenes that already have alpha.",
                                 de: "Now-Playing unten links, Uhr oben rechts, Audio-Spektrum-Strip unten. Transparente Tiles damit der BG durchscheint — für OBS-Scenes mit Alpha-Kanal." },
  "looks.pomodoro.name":    { en: "Pomodoro",                    de: "Pomodoro" },
  "looks.pomodoro.desc":    { en: "25-minute focus countdown + sticky note with the technique recap. Quote of the day for a context-shift between rounds.",
                              de: "25-Minuten-Fokus-Countdown + Notiz mit Technik-Recap. Zitat des Tages für einen Kontextwechsel zwischen Runden." },
  "looks.minimal-calendar.name": { en: "Minimal Calendar",       de: "Minimal Kalender" },
  "looks.minimal-calendar.desc": { en: "Just the date — a big analog clock + a tall calendar. No effects, no glow. For users who want the wallpaper to be the calendar.",
                                   de: "Nur das Datum — eine große Analog-Uhr + ein großer Kalender. Keine Effekte, kein Glow. Für User die das Wallpaper als Kalender wollen." },
  "widgets.add_label":      { en: "Add a widget:",        de: "Widget hinzufügen:" },
  "widgets.empty":          { en: "No widgets on this screen yet — pick one below to add.",
                              de: "Noch keine Widgets auf diesem Bildschirm — unten eines auswählen." },
  "widget.btn.configure":   { en: "Configure",            de: "Konfigurieren" },
  "widget.btn.remove":      { en: "Remove",               de: "Entfernen" },
  "widget.opts.universal":  { en: "Layout (applies to all widgets)",
                              de: "Layout (gilt für alle Widgets)" },

  "modal.btn.save":         { en: "Save",                 de: "Speichern" },
  "modal.btn.cancel":       { en: "Cancel",               de: "Abbrechen" },
  "modal.configure":        { en: "Configure: {label}",   de: "Konfigurieren: {label}" },
  // v2.3.13-beta: widget catalog labels + add/remove toast templates.
  // Read via _widgetLabel(def) so every catalog reference uses the
  // translated form. The English labels also live as fallbacks on
  // the WIDGET_CATALOG entries themselves.
  "widget.clock.label":           { en: "Clock",            de: "Uhr" },
  "widget.calendar.label":        { en: "Calendar",         de: "Kalender" },
  "widget.weather.label":         { en: "Weather",          de: "Wetter" },
  "widget.sticky-note.label":     { en: "Sticky note",      de: "Notiz" },
  "widget.countdown.label":       { en: "Countdown",        de: "Countdown" },
  "widget.picture-frame.label":   { en: "Picture",          de: "Bild" },
  "widget.quote.label":           { en: "Quote",            de: "Zitat" },
  "widget.cpu-meter.label":       { en: "CPU",              de: "CPU" },
  "widget.ram-meter.label":       { en: "RAM",              de: "RAM" },
  "widget.audio-spectrum.label":  { en: "Audio",            de: "Audio" },
  "widget.hardware-sensor.label": { en: "Hardware Sensor",  de: "Hardware-Sensor" },
  "widget.now-playing.label":     { en: "Now playing",      de: "Aktueller Titel" },
  "widget.rss.label":             { en: "RSS",              de: "RSS" },
  "widget.add_tooltip":           { en: "Add {label}",      de: "{label} hinzufügen" },
  "widget.added_toast":           { en: "Added {label}",    de: "{label} hinzugefügt" },
  "widget.removed_toast":         { en: "Removed {label}",  de: "{label} entfernt" },
};

let _lang = "en";
function t(key, params) {
  const entry = TRANSLATIONS[key];
  if (!entry) return key;
  let text = entry[_lang] || entry.en || key;
  if (params) {
    for (const k of Object.keys(params)) {
      text = text.replace("{" + k + "}", params[k]);
    }
  }
  return text;
}
// v2.2.0-beta: Configurator v3 — dedicated floating preview window
// with its own iframe instance. The inline preview in the Widgets
// tab stays where it is — the two now operate completely
// independently, no DOM swapping. The header "Vorschau" toggle just
// shows / hides the floating wrap.
(function setupFloatingPreview() {
  document.addEventListener("DOMContentLoaded", () => {
    const btn = document.getElementById("header-toggle-preview");
    if (!btn) return;

    function ensureFloatingHost() {
      let host = document.getElementById("floating-preview");
      if (host) return host;
      host = document.createElement("div");
      host.id = "floating-preview";
      host.className = "floating-preview";
      host.innerHTML =
        '<div class="floating-preview-head">' +
          '<span class="floating-preview-title">Live preview</span>' +
          '<button type="button" class="floating-preview-close" ' +
          'title="Close (Esc)">✕</button>' +
        '</div>' +
        '<div class="floating-preview-frame">' +
          '<iframe id="floating-preview-iframe" ' +
            'title="Live wallpaper preview (floating)" ' +
            'sandbox="allow-scripts allow-same-origin"></iframe>' +
        '</div>';
      document.body.appendChild(host);
      host.querySelector(".floating-preview-close")
          .addEventListener("click", close);
      return host;
    }

    function syncFloatingIframe() {
      const ifr = document.getElementById("floating-preview-iframe");
      const frame = document.querySelector(
        "#floating-preview .floating-preview-frame");
      if (!ifr || !frame) return;
      if (typeof _liveIframeSrc === "function") {
        const src = _liveIframeSrc();
        if (ifr.src !== src) ifr.src = src;
      }
      const nativeW = (settings && settings.viewportW) || 1920;
      const nativeH = (settings && settings.viewportH) || 1080;
      // The frame is initially height-less because the iframe is
      // position:absolute. Don't bail on rect.height — compute scale
      // from width and *set* the height ourselves so the frame
      // visibly inflates.
      const rect = frame.getBoundingClientRect();
      if (!rect.width) return;
      const scale = rect.width / nativeW;
      ifr.style.width  = nativeW + "px";
      ifr.style.height = nativeH + "px";
      ifr.style.transform = "scale(" + scale + ")";
      frame.style.height = (nativeH * scale) + "px";
    }

    function open() {
      const host = ensureFloatingHost();
      host.classList.add("show");
      document.body.classList.add("preview-floating");
      btn.classList.add("active");
      try { localStorage.setItem("cfg.previewFloating", "1"); } catch (_) {}
      requestAnimationFrame(syncFloatingIframe);
    }
    function close() {
      const host = document.getElementById("floating-preview");
      if (host) host.classList.remove("show");
      // A hidden iframe keeps running the whole wallpaper page (rAF
      // loops, WebGL, WS). Navigate it away like setLivePreviewVisible
      // does; open() reloads it via syncFloatingIframe.
      const ifr = document.getElementById("floating-preview-iframe");
      if (ifr) { try { ifr.src = "about:blank"; } catch (_) {} }
      document.body.classList.remove("preview-floating");
      btn.classList.remove("active");
      try { localStorage.setItem("cfg.previewFloating", "0"); } catch (_) {}
    }

    let want = false;
    try { want = localStorage.getItem("cfg.previewFloating") === "1"; }
    catch (_) {}
    if (want) open();

    btn.addEventListener("click", () => {
      if (document.body.classList.contains("preview-floating")) close();
      else open();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape"
          && document.body.classList.contains("preview-floating")) {
        close();
      }
    });
    // Re-sync the floating iframe whenever settings change (active
    // screen switch, bgImage update, …). Cheap: just calls
    // syncFloatingIframe which no-ops when host isn't visible.
    window._syncFloatingPreviewSrc = () => {
      if (document.body.classList.contains("preview-floating")) {
        syncFloatingIframe();
      }
    };
  });
})();

// v2.2.0-beta: tooltips set via JS at element-creation time (because
// the legacy applyI18n() unconditionally clobbers textContent on any
// element carrying data-i18n, which would nuke SVG / input children).
// This hook re-applies them on language switch.
function _refreshV220Tooltips() {
  const max = document.getElementById("live-preview-maximize");
  if (max) max.title = t("widgets.preview.maximize");
  const ac = document.getElementById("library-autocut-toggle");
  if (ac) ac.title = t("library.autocut_title");
}

// v2.3.13-beta: HTML attributes that may carry their own
// translated string via `data-i18n-<attr>="key"` (independent
// from the element's main `data-i18n` textContent key). Lets a
// single button carry both a translated label and a translated
// title tooltip via two separate keys.
const I18N_ATTR_TARGETS = ["title", "placeholder", "aria-label", "alt"];

function applyI18n() {
  for (const el of document.querySelectorAll("[data-i18n]")) {
    const key = el.getAttribute("data-i18n");
    const html = el.hasAttribute("data-i18n-html");
    // `data-i18n-attr="placeholder"` overrides the default
    // textContent target — the SAME translated value goes into the
    // named attribute instead. Kept for backward compat with the
    // pre-v2.3.13 library-search input which uses this form.
    const targetAttr = el.getAttribute("data-i18n-attr");
    // Build {name} param map; skip reserved attrs that drive
    // routing (html, attr) and any dedicated per-attribute key
    // slots like data-i18n-title (those are handled below).
    const params = {};
    for (const attr of el.attributes) {
      if (!attr.name.startsWith("data-i18n-")) continue;
      const param = attr.name.slice("data-i18n-".length);
      if (param === "html" || param === "attr") continue;
      if (I18N_ATTR_TARGETS.indexOf(param) >= 0) continue;
      params[param] = attr.value;
    }
    const txt = t(key, Object.keys(params).length ? params : undefined);
    if (targetAttr) {
      el.setAttribute(targetAttr, txt);
    } else if (html) {
      el.innerHTML = txt;
    } else {
      el.textContent = txt;
    }
    // Independent attribute translation slots. Each `data-i18n-<attr>`
    // names a SEPARATE translation key whose value populates that
    // attribute. Used for tooltip + label pairs on the same element.
    for (const attrName of I18N_ATTR_TARGETS) {
      const attrKey = el.getAttribute("data-i18n-" + attrName);
      if (attrKey) el.setAttribute(attrName, t(attrKey));
    }
  }
  document.title = t("header.title");
  _refreshV220Tooltips();
}
function setLanguage(lang) {
  if (lang === _lang) return;
  if (lang !== "en" && lang !== "de") return;
  _lang = lang;
  applyI18n();
  renderAll();   // refresh dynamic strings too
  // v1.2.13: re-derive the WS-state header indicator (els.conn).
  // applyI18n only touches data-i18n elements, but the connected
  // state has a {n} placeholder we shoved into textContent directly
  // → applyI18n would either skip it (no data-i18n) or re-render
  // the literal "{n}" placeholder. _refreshConnText reads the live
  // WS readyState and picks the right key + parameters.
  try { _refreshConnText(); } catch (_) {}
}

function _refreshConnText() {
  if (!els || !els.conn) return;
  // readyState constants: 0 CONNECTING, 1 OPEN, 2 CLOSING, 3 CLOSED.
  // We treat anything that isn't OPEN as "connecting" so the header
  // doesn't whipsaw during a brief reconnect.
  const state = (ws && typeof ws.readyState === "number") ? ws.readyState : 3;
  if (state === 1) {
    els.conn.removeAttribute("data-i18n");
    els.conn.textContent = t("conn.connected", { n: activeScreen + 1 });
    els.conn.className = "conn ok";
  } else if (state === 3) {
    els.conn.setAttribute("data-i18n", "conn.disconnected");
    els.conn.textContent = t("conn.disconnected");
    els.conn.className = "conn bad";
  } else {
    els.conn.setAttribute("data-i18n", "conn.connecting");
    els.conn.textContent = t("conn.connecting");
    els.conn.className = "conn bad";
  }
}
