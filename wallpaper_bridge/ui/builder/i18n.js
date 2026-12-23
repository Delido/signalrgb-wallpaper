// Texts (EN / DE).
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Localisation (EN / DE)
//
// Same shape as the Configurator's i18n: a flat string table keyed by
// dotted ids, plus walkers for `data-i18n` (textContent),
// `data-i18n-title` (title attribute) and `data-i18n-html` (innerHTML —
// for strings that contain <strong> / <br>). Language source is the
// bridge's /config endpoint, which already echoes the user's chosen
// language; we fall back to "en" if the fetch fails or the page is
// served from elsewhere.
// ─────────────────────────────────────────────────────────────────────────────

const TRANSLATIONS = {
  "header.title": { en: "SignalRGB Wallpaper Builder", de: "SignalRGB Wallpaper Builder" },
  "header.back":  { en: "Configurator", de: "Configurator" },
  "header.sub":   { en: "Click bright areas to make them transparent, then apply to a screen.",
                    de: "Helle Bereiche anklicken, um sie transparent zu machen, dann auf einen Bildschirm anwenden." },

  // Mode toggle (v1.2.3) — Simple is the new default; Advanced
  // surfaces the brush tools + merge workflow + history panel.
  "mode.simple":   { en: "Simple",   de: "Einfach" },
  "mode.advanced": { en: "Advanced", de: "Erweitert" },
  // v1.2.13: refreshed intro. Span / orientation setup moved to the
  // Configurator's per-tab gear (Bildschirm-Einstellungen) in v1.2.10;
  // the Builder no longer hosts that step. Wording now nudges the
  // user back to the Configurator for the monitor topology and keeps
  // the Builder focused on image composition.
  "simple.workflow_hint": {
    en: "<strong>4 steps:</strong><ol>" +
        "<li>Pick the active screen via the tabs at the top — each tab corresponds to one bridge screen. " +
        "Spans / portrait orientation are set in the Configurator (each tab's ⚙ → Monitor setup); the Wall below mirrors that layout.</li>" +
        "<li>Click an empty tile to pick / drop / paste an image — it opens right here for editing</li>" +
        "<li>Use Auto-Cut (star icon left) on the parts you want transparent, then Save to slot</li>" +
        "<li>\"Apply Wall to screens\" composites every tile into one image per bridge screen</li>" +
        "</ol>",
    de: "<strong>4 Schritte:</strong><ol>" +
        "<li>Aktiven Bildschirm über die Tabs oben wählen — pro Tab ein Bridge-Schirm. " +
        "Spans und Hochformat werden im Konfigurator (pro Tab ⚙ → Bildschirm-Einstellungen) eingestellt; das Wall unten spiegelt das.</li>" +
        "<li>Leere Kachel anklicken um ein Bild zu wählen / ablegen / einzufügen — öffnet sich direkt hier zum Bearbeiten</li>" +
        "<li>Auto-Cut (Sterne-Icon links) auf die Stellen die transparent werden sollen, dann „In Slot speichern“</li>" +
        "<li>„Apply Wall to screens“ kombiniert alle Kacheln zu einem Bild pro Bridge-Schirm</li>" +
        "</ol>",
  },

  // Tool labels (h2 in tool-options panel) — keyed off currentTool.
  "tool.color.name":    { en: "Click pixel",     de: "Pixel anklicken" },
  "tool.bounded.name":  { en: "Click in region", de: "In Bereich klicken" },
  "tool.region.name":   { en: "Drag rectangle",  de: "Rechteck ziehen" },
  "tool.polygon.name":  { en: "Polygon",         de: "Polygon" },
  "tool.ellipse.name":  { en: "Ellipse",         de: "Ellipse" },
  "tool.restore.name":  { en: "Restore brush",   de: "Wiederherstellen-Pinsel" },
  "tool.erase.name":    { en: "Erase brush",     de: "Radier-Pinsel" },
  "tool.pattern.name":  { en: "Pattern brush",   de: "Muster-Pinsel" },
  "tool.crop.name":     { en: "Crop",            de: "Zuschneiden" },
  "tool.crop.tip":      { en: "Crop — drag a rectangle and confirm to resize the canvas",
                          de: "Zuschneiden — Rechteck ziehen und bestätigen, um die Leinwand neu zu dimensionieren" },
  "hint.crop":          { en: "Drag a rectangle to crop the canvas to that region. Press Confirm to commit.",
                          de: "Rechteck ziehen, um die Leinwand auf diesen Bereich zu beschneiden. Mit Bestätigen anwenden." },
  "crop.confirm":       { en: "Confirm crop",    de: "Zuschnitt bestätigen" },
  "crop.cancel":        { en: "Cancel",          de: "Abbrechen" },
  "crop.applied":       { en: "Cropped to {w}×{h}", de: "Auf {w}×{h} zugeschnitten" },

  "tool.ai.name":       { en: "Auto cut",         de: "Auto-Zuschnitt" },
  "tool.ai.tip":        { en: "Auto cut — detect bright / salient regions and cut them in one click",
                          de: "Auto-Zuschnitt — helle / markante Bereiche erkennen und in einem Klick freischneiden" },
  "hint.ai":            { en: "One-click detection of the brightest / most salient regions — ideal for neon panels, UI overlays, glowing edges. All modes run instantly and offline. <b>Luminance alpha</b> is the smooth ramp that matches the bundled v2.0 wallpapers (great for any neon-on-dark photo). <b>Saliency</b> combines colour distance from the image's mean colour with brightness, and usually handles structured / textured backgrounds better than pure brightness thresholding.",
                          de: "Erkennt mit einem Klick die hellsten / markantesten Bereiche — ideal für Neon-Panels, UI-Overlays, glühende Kanten. Alle Modi laufen sofort und offline. <b>Luminanz-Alpha</b> ist der weiche Verlauf, der die mitgelieferten v2.0-Wallpaper produziert hat (gut für jedes Neon-auf-Dunkel-Foto). <b>Saliency</b> kombiniert den Farbabstand zum Mittelwert mit Helligkeit und kommt mit strukturierten / gemusterten Hintergründen meist besser klar als reines Helligkeits-Thresholding." },
  "ai.mode":            { en: "Mode",             de: "Modus" },
  "ai.mode.luminance":  { en: "Luminance alpha (smooth, instant)",
                          de: "Luminanz-Alpha (weich, sofort)" },
  "ai.mode.saliency":   { en: "Auto saliency (instant)",
                          de: "Auto-Saliency (sofort)" },
  "ai.mode.otsu":       { en: "Brightness (Otsu, instant)",
                          de: "Helligkeit (Otsu, sofort)" },
  "ai.mode.model":      { en: "Custom ONNX model (advanced)",
                          de: "Eigenes ONNX-Modell (fortgeschritten)" },
  "ai.threshold":       { en: "Threshold",        de: "Schwelle" },
  "ai.invert":          { en: "Invert (cut dark regions instead)",
                          de: "Umkehren (dunkle Bereiche freischneiden)" },
  "ai.run":             { en: "Run auto cut",     de: "Auto-Zuschnitt starten" },
  "ai.no_canvas":       { en: "Load an image first.",
                          de: "Erst ein Bild laden." },
  "ai.running.luminance": { en: "Mapping luminance to alpha…",
                            de: "Luminanz-Alpha wird berechnet…" },
  "ai.running.saliency": { en: "Computing saliency map…",
                           de: "Saliency-Karte wird berechnet…" },
  "ai.running.otsu":    { en: "Computing histogram…",
                          de: "Histogramm wird berechnet…" },
  "ai.running.model":   { en: "Loading model + running inference… (this can take 10-30 s on first use)",
                          de: "Modell wird geladen + Inferenz läuft… (kann beim ersten Aufruf 10-30 s dauern)" },
  "ai.done":            { en: "Auto cut applied — refine with brushes if needed.",
                          de: "Auto-Zuschnitt angewendet — bei Bedarf mit Pinseln nachbessern." },
  "ai.model_failed":    { en: "Model download failed: {msg}. Try Otsu mode or check your internet connection.",
                          de: "Modell-Download fehlgeschlagen: {msg}. Otsu-Modus probieren oder Internetverbindung prüfen." },

  // Toolbox button tooltips.
  "opt.ref_pick":     { en: "Pick from reference image…",
                        de: "Aus Referenzbild wählen…" },
  "opt.ref_clear":    { en: "Clear ref",            de: "Referenz löschen" },
  "ref_pick.title":   { en: "Pick colour from reference",
                        de: "Farbe aus Referenz wählen" },
  "ref_pick.close":   { en: "Close",                de: "Schließen" },
  "ref_pick.hint":    { en: "Click any colour in the reference. The same tolerance setting from the left panel decides how broad the match is on the source canvas.",
                        de: "Beliebige Farbe in der Referenz anklicken. Die Toleranz-Einstellung aus dem linken Panel bestimmt wie breit der Match auf der Quell-Leinwand ist." },
  "ref_pick.loaded":  { en: "Reference loaded ({w}×{h})",
                        de: "Referenz geladen ({w}×{h})" },
  "ref_pick.applied": { en: "Removed colour {hex} from canvas",
                        de: "Farbe {hex} aus Leinwand entfernt" },
  "tool.color.tip":   { en: "Click pixel — remove similar colours",
                        de: "Pixel anklicken — ähnliche Farben entfernen" },
  "tool.bounded.tip": { en: "Click in region — drag rectangle, then click colours inside",
                        de: "In Bereich klicken — Rechteck ziehen, dann Farben darin anklicken" },
  "tool.region.tip":  { en: "Drag rectangle — remove the area you draw",
                        de: "Rechteck ziehen — gezeichneten Bereich entfernen" },
  "tool.polygon.tip": { en: "Polygon — click corners, drag handles, confirm",
                        de: "Polygon — Ecken anklicken, Griffe ziehen, bestätigen" },
  "tool.ellipse.tip": { en: "Ellipse — drag bbox, resize handles, confirm",
                        de: "Ellipse — Rahmen ziehen, Griffe anpassen, bestätigen" },
  "tool.restore.tip": { en: "Restore brush — paint back transparent pixels",
                        de: "Wiederherstellen — transparente Pixel zurück malen" },
  "tool.erase.tip":   { en: "Erase brush — paint pixels transparent",
                        de: "Radieren — Pixel transparent malen" },
  "tool.pattern.tip": { en: "Pattern brush — halftone / dither / hatching transparent cuts",
                        de: "Muster-Pinsel — Halbton / Dither / Schraffur als transparente Schnitte" },

  // Tool-options labels.
  "opt.tolerance": { en: "Tolerance", de: "Toleranz" },
  "opt.size":      { en: "Size",      de: "Größe" },
  "opt.hardness":  { en: "Hardness",  de: "Härte" },
  "opt.feather":   { en: "Soften edges (2 px feather)", de: "Kanten weichzeichnen (2 px Feder)" },
  "brush.round":   { en: "Round",     de: "Rund" },
  "brush.square":  { en: "Square",    de: "Quadratisch" },

  // Tool-options hints.
  "hint.bounded": { en: "Drag a rectangle first to bound where the colour match applies. Then click colours inside it.",
                    de: "Zuerst ein Rechteck ziehen, um den Farbabgleich einzugrenzen. Dann Farben darin anklicken." },
  "hint.region":  { en: "Drag a rectangle on the canvas. The area becomes transparent on release.",
                    de: "Ein Rechteck auf der Leinwand ziehen. Beim Loslassen wird der Bereich transparent." },
  "hint.polygon": { en: "Click to place corners. Drag corners to reshape. Press <strong>Confirm</strong> in the floating bar to apply.",
                    de: "Klicken, um Ecken zu setzen. Ecken ziehen zum Umformen. <strong>Bestätigen</strong> in der schwebenden Leiste zum Anwenden." },
  "hint.ellipse": { en: "Drag to draw a bounding box. Resize via handles. Press <strong>Confirm</strong> to apply.",
                    de: "Ziehen, um einen Rahmen zu zeichnen. Über Griffe anpassen. <strong>Bestätigen</strong> zum Anwenden." },
  "hint.pattern": { en: "Cuts a structured transparent pattern instead of a solid hole. Pick halftone (dots), dither (Bayer 8×8), or hatching (lines).",
                    de: "Schneidet ein strukturiertes Transparenz-Muster statt eines durchgehenden Lochs. Wahl: Halbton (Punkte), Dither (Bayer 8×8), Schraffur (Linien)." },
  "pattern.type":     { en: "Pattern",            de: "Muster" },
  "pattern.halftone": { en: "Halftone (dots)",    de: "Halbton (Punkte)" },
  "pattern.dither":   { en: "Dither (Bayer 8×8)", de: "Dither (Bayer 8×8)" },
  "pattern.hatching": { en: "Hatching (lines)",   de: "Schraffur (Linien)" },
  "pattern.scale":    { en: "Scale",              de: "Skalierung" },
  "pattern.density":  { en: "Density",            de: "Dichte" },
  "pattern.angle":    { en: "Angle",              de: "Winkel" },

  // History.
  "section.history":  { en: "History",         de: "Verlauf" },
  "btn.undo":         { en: "Undo",            de: "Rückgängig" },
  "btn.redo":         { en: "Redo",            de: "Wiederholen" },
  "btn.reset_edits":  { en: "Reset all edits", de: "Alle Änderungen zurücksetzen" },

  // Zoom toolbar.
  "zoom.out":       { en: "Zoom out",          de: "Verkleinern" },
  "zoom.fit":       { en: "Fit to viewport",   de: "An Ansicht anpassen" },
  "zoom.fit_label": { en: "Fit",               de: "Fit" },
  "zoom.actual":    { en: "Actual size",       de: "Tatsächliche Größe" },
  "zoom.in":        { en: "Zoom in",           de: "Vergrößern" },

  // Placeholder + shape toolbar.
  "placeholder":     { en: '<strong>Drag an image here, or click "Choose image…"</strong>\n        Anything with bright, distinct hotspots works best —<br>\n        night cityscapes, neon art, sci-fi panels, etc.',
                       de: '<strong>Ein Bild hierher ziehen oder „Bild auswählen…“ klicken</strong>\n        Funktioniert am besten mit hellen, deutlichen Hotspots —<br>\n        nächtliche Stadtansichten, Neon-Kunst, Sci-Fi-Panels, etc.' },
  "shape.drawing":   { en: "Drawing shape…",   de: "Form wird gezeichnet…" },
  "btn.confirm":     { en: "Confirm",          de: "Bestätigen" },
  "btn.cancel":      { en: "Cancel",           de: "Abbrechen" },

  // Right panel — Load.
  "section.load":     { en: "Load",            de: "Laden" },
  "btn.choose_image": { en: "Choose image…",   de: "Bild auswählen…" },
  "btn.open_library": { en: "Open from library…", de: "Aus Bibliothek öffnen…" },
  "btn.save_library": { en: "Save to library",    de: "In Bibliothek speichern" },
  "merge.from_library": { en: "From library…",     de: "Aus Bibliothek…" },
  "section.wall":       { en: "Monitor Wall",       de: "Monitor-Wand" },
  "wall.hint":          { en: "Pick a layout, drop one image per monitor, then Apply Wall — each tile goes to its matching screen. Frame aspect ratios use the live viewport size for each screen.",
                          de: "Layout wählen, je ein Bild pro Monitor reinziehen, dann Wand anwenden — jede Kachel geht auf den passenden Bildschirm. Seitenverhältnisse stammen aus dem Live-Viewport jedes Bildschirms." },
  "wall.layout":        { en: "Layout",             de: "Anordnung" },
  "wall.layout.horizontal": { en: "Horizontal row (1×N)", de: "Horizontale Reihe (1×N)" },
  "wall.layout.2x2":    { en: "2×2 grid",           de: "2×2-Raster" },
  "wall.layout.vertical": { en: "Vertical column (N×1)", de: "Vertikale Spalte (N×1)" },
  "wall.layout.free":   { en: "Free-form (drag to arrange)", de: "Freie Anordnung (per Drag)" },
  "wall.rotate":        { en: "Rotate 90°",          de: "90° drehen" },
  "wall.reset_positions": { en: "Reset positions",   de: "Anordnung zurücksetzen" },
  "wall.hint2":         { en: "One tile per monitor. Click a tile to drop in an image (file / library / current canvas). Hit Apply Wall when ready.",
                          de: "Eine Kachel pro Monitor. Klick öffnet ein Menü (Datei / Bibliothek / aktuelle Leinwand). „Wand anwenden“ schickt's los." },
  "wall.apply":         { en: "Apply Wall to screens", de: "Wand anwenden" },
  "wall.clear":         { en: "Clear",              de: "Leeren" },
  "wall.staged":        { en: "staged",             de: "vorgemerkt" },
  "wall.click_to_change": { en: "Click to edit · right-click for menu",
                            de: "Klicken zum Bearbeiten · Rechtsklick für Menü" },
  "wall.drop_here":     { en: "Click / drop image (right-click = more)",
                          de: "Klicken / Bild ablegen (Rechtsklick = mehr)" },
  "wall.tile_aria":     { en: "Monitor {n} ({w}×{h}) — {state}",
                          de: "Monitor {n} ({w}×{h}) — {state}" },
  "wall.tile_filled":   { en: "image staged",     de: "Bild bereit" },
  "wall.tile_empty":    { en: "empty",            de: "leer" },
  "wall.hint3":         { en: "Pick how many monitors + how they're arranged. Each tile is its own slot — click a filled tile and pick \"Edit in main canvas\" to use Auto-Cut / brushes / colour-pick on just that monitor's image.",
                          de: "Anzahl Bildschirme + Anordnung wählen. Jede Kachel ist ein eigener Slot — eine gefüllte Kachel anklicken und „Im Haupteditor öffnen“ wählen, um Auto-Cut / Pinsel / Farbpicker nur auf diesem Bild zu nutzen." },
  "wall.hint4":         { en: "Start here. Tell the Builder how the bridge-reported screens map to real monitors (a 5120×1440 screen might actually be a 2-monitor span). Each resulting tile is its own slot — click an empty tile to load an image, click a filled tile to edit it in the main canvas. Apply rebuilds one image per bridge screen, composited from your tiles.",
                          de: "Hier starten. Sag dem Builder, wie die vom Bridge gemeldeten Bildschirme zu echten Monitoren passen (ein 5120×1440-Schirm kann in Wahrheit ein 2-Monitor-Span sein). Jede daraus entstehende Kachel ist ein eigener Slot — leere Kachel anklicken um Bild zu laden, gefüllte Kachel anklicken um sie im Haupteditor zu bearbeiten. „Apply“ setzt pro Bridge-Schirm ein Composite-Bild aus deinen Kacheln zusammen." },
  "setup.bridge_screen": { en: "Screen {n}", de: "Bildschirm {n}" },
  "setup.mode.single":  { en: "1 monitor (use as-is)",
                          de: "1 Monitor (so verwenden)" },
  "setup.mode.span_h":  { en: "2 monitors — horizontal span",
                          de: "2 Monitore — horizontaler Span" },
  "setup.mode.span_v":  { en: "2 monitors — vertical span",
                          de: "2 Monitore — vertikaler Span" },
  "setup.edit_in_configurator": {
    en: "→ Edit the layout in the Configurator's screen settings popover",
    de: "→ Aufbau im Configurator über das Bildschirm-Einstellungen-Popover ändern",
  },
  "wall.applied_summary_line": {
    en: "Screen {n} ({w}×{h}) ← {tiles}/{total} tile(s)",
    de: "Screen {n} ({w}×{h}) ← {tiles}/{total} Kachel(n)",
  },
  "wall.tile_applied": { en: "applied", de: "angewendet" },
  "setup.orient.landscape_short": { en: "▭", de: "▭" },
  "setup.orient.portrait_short":  { en: "▯", de: "▯" },
  "setup.orient.title": {
    en: "Sub-tile {n} orientation — click to toggle landscape / portrait",
    de: "Unter-Kachel {n} Ausrichtung — klick wechselt Quer-/Hochformat",
  },
  "wall.screen_count":  { en: "Monitors",            de: "Bildschirme" },
  "wall.screen_count.auto": { en: "Auto (from bridge)", de: "Auto (Bridge-Wert)" },
  "wall.menu.file":     { en: "Choose file…",       de: "Datei wählen…" },
  "wall.menu.library":  { en: "From library…",      de: "Aus Bibliothek…" },
  "wall.menu.canvas":   { en: "Use current canvas", de: "Aktuelle Leinwand nutzen" },
  "wall.menu.currentbg":{ en: "Load this screen's current background",
                          de: "Aktuelles Hintergrundbild dieses Screens laden" },
  "wall.currentbg.none":   { en: "No current background on this screen.",
                             de: "Auf diesem Screen ist kein aktuelles Hintergrundbild gesetzt." },
  "wall.currentbg.failed": { en: "Loading current background failed: {msg}",
                             de: "Laden des aktuellen Hintergrunds fehlgeschlagen: {msg}" },
  "wall.currentbg.stale":  { en: "Background file no longer exists on disk — cleared the stale reference. Pick a new image to set a background.",
                             de: "Hintergrund-Datei existiert nicht mehr auf der Festplatte — die veraltete Referenz wurde gelöscht. Neues Bild wählen um einen Hintergrund zu setzen." },
  "wall.menu.edit":     { en: "Edit in main canvas", de: "Im Haupteditor öffnen" },
  "wall.menu.clear":    { en: "Clear",              de: "Leeren" },
  "wall.split_done":    { en: "Image split across {n} tiles",
                          de: "Bild auf {n} Kacheln aufgeteilt" },
  // v1.2.13: inline fit-mode dialog that pops when a clearly span-sized
  // image lands on a span tile. Replaces the v1.2.13.1 per-tile
  // "Split across span…" menu entry.
  "wall.fit.title":     { en: "Image is bigger than this tile",
                          de: "Bild ist größer als diese Kachel" },
  "wall.fit.body":      { en: "<b>{name}</b> is {srcW}×{srcH}, but this " +
                              "tile is only {tileW}×{tileH} and is part " +
                              "of a {n}-tile span. Spread the image " +
                              "across the whole span (one slice per " +
                              "monitor) or keep it inside just this " +
                              "tile (will be cropped / letterboxed)?",
                          de: "<b>{name}</b> ist {srcW}×{srcH}, aber " +
                              "diese Kachel nur {tileW}×{tileH} und ist " +
                              "Teil eines {n}-Kachel-Spans. Bild auf den " +
                              "ganzen Span verteilen (ein Ausschnitt pro " +
                              "Monitor) oder nur in diese Kachel laden " +
                              "(wird zugeschnitten / mit Balken)?" },
  "wall.fit.cancel":    { en: "Cancel",                de: "Abbrechen" },
  "wall.fit.single":    { en: "Just this tile",        de: "Nur diese Kachel" },
  "wall.fit.editor":    { en: "Open in editor",        de: "Im Editor öffnen" },
  "wall.fit.split":     { en: "Split across {n} tiles",
                          de: "Auf {n} Kacheln verteilen" },
  // v1.2.4 — per-slot in-place edit flow
  "wall.editing":        { en: "Editing slot {n} — use any tool, then click Save back to slot {n}.",
                           de: "Slot {n} wird bearbeitet — beliebiges Werkzeug nutzen, dann „Zu Slot {n} speichern“ klicken." },
  "wall.editing_banner": { en: "Editing Wall slot {n}",
                           de: "Wand-Slot {n} wird bearbeitet" },
  "wall.editing_save":   { en: "Save to slot",      de: "In Slot speichern" },
  "wall.editing_cancel": { en: "Cancel",            de: "Abbrechen" },
  "wall.edit_saved":     { en: "Saved to slot {n}.", de: "In Slot {n} gespeichert." },
  "wall.edit_save_failed": { en: "Save failed: {msg}",
                             de: "Speichern fehlgeschlagen: {msg}" },
  "wall.edit_empty":     { en: "Slot is empty — pick an image first, then click Edit again.",
                           de: "Slot ist leer — zuerst ein Bild wählen, dann erneut „Bearbeiten“ klicken." },
  "wall.span_btn":      { en: "⇔ Span canvas",
                          de: "⇔ Canvas spannen" },
  "wall.span_suggestion": { en: "Canvas aspect matches the wall — try Span across monitors.",
                            de: "Canvas-Seitenverhältnis passt zur Wand — versuche „Canvas spannen“." },
  "wall.span_no_canvas": { en: "Load an image into the canvas first.",
                           de: "Erst ein Bild in die Leinwand laden." },
  "wall.span_single_screen": { en: "Span needs at least 2 screens.",
                               de: "„Spannen“ braucht mindestens 2 Bildschirme." },
  "wall.span_done":     { en: "Canvas split across {n} screens — review and Apply Wall.",
                          de: "Canvas auf {n} Bildschirme aufgeteilt — prüfen und „Wand anwenden“." },
  "wall.staged_ready":  { en: "{n}/{total} screens ready — hit Apply Wall to push.",
                          de: "{n}/{total} Bildschirme bereit — „Wand anwenden“ überträgt." },
  "wall.applied":       { en: "Applied {ok}/{total} screen(s)", de: "Auf {ok}/{total} Bildschirm(e) angewendet" },
  "wall.failed":        { en: "Apply Wall failed: {msg}", de: "Wand-Übernahme fehlgeschlagen: {msg}" },
  "wall.lib":           { en: "Library", de: "Bibliothek" },
  "wall.file":          { en: "File",    de: "Datei" },
  "merge.mode":         { en: "Mode",               de: "Modus" },
  "merge.mode.2":       { en: "2 images side-by-side", de: "2 Bilder nebeneinander" },
  "merge.mode.2x2":     { en: "2×2 grid (4 images)",   de: "2×2-Raster (4 Bilder)" },
  "merge.pick_c":       { en: "Pick C…",            de: "C wählen…" },
  "merge.pick_d":       { en: "Pick D…",            de: "D wählen…" },
  "merge.hint.2x2":     { en: "Drop or pick four images — top-left, top-right, bottom-left, bottom-right of a 2×2 grid:",
                          de: "Vier Bilder ablegen oder auswählen — oben links, oben rechts, unten links, unten rechts im 2×2-Raster:" },
  "glow.preview_label": { en: "Show glow preview",
                          de: "Glow-Vorschau anzeigen" },
  "lib.dialog.title": { en: "Library",             de: "Bibliothek" },
  "lib.dialog.empty": { en: "Library is empty. Add wallpapers in the Configurator's Background section first.",
                        de: "Bibliothek ist leer. Erst im Konfigurator unter Hintergrund Wallpaper hinzufügen." },
  "lib.dialog.close": { en: "Close",               de: "Schließen" },
  "lib.save.prompt":  { en: "Save under name:",    de: "Unter Namen speichern:" },
  "lib.save.done":    { en: "Saved {label} to library", de: "{label} in Bibliothek gespeichert" },
  "stat.no_image":    { en: "No image loaded.",de: "Kein Bild geladen." },
  "btn.rotate":       { en: "Rotate 90°",      de: "90° drehen" },
  "btn.flip_h":       { en: "⇄ Flip H",        de: "⇄ H spiegeln" },
  "btn.flip_v":       { en: "⇅ Flip V",        de: "⇅ V spiegeln" },

  // Right panel — Merge.
  "section.merge":   { en: "Merge two images", de: "Zwei Bilder zusammenführen" },
  "merge.hint":      { en: "Drop or pick two images, side-by-side into one canvas:",
                       de: "Zwei Bilder ablegen oder auswählen, nebeneinander in einer Leinwand:" },
  "merge.pick_a":    { en: "Pick A…",          de: "A auswählen…" },
  "merge.pick_b":    { en: "Pick B…",          de: "B auswählen…" },
  "merge.drop_here": { en: "— or drop a file here", de: "— oder Datei hier ablegen" },
  "merge.force_5050":{ en: "Force 50/50",      de: "50/50 erzwingen" },
  "merge.go":        { en: "Merge & load →",   de: "Zusammenführen & laden →" },

  // Right panel — Output.
  "section.output": { en: "Output",   de: "Ausgabe" },
  "out.max_size":   { en: "Max size", de: "Max. Größe" },
  "out.original":   { en: "Original", de: "Original" },
  "btn.save_png":   { en: "Save as PNG…", de: "Als PNG speichern…" },

  // Right panel — Apply / Split.
  "section.apply":  { en: "Apply to screen",      de: "Auf Bildschirm anwenden" },
  "section.split":  { en: "Multi-monitor split",  de: "Multi-Monitor-Aufteilung" },
  "split.show_guide": { en: "Show split guide",   de: "Aufteilungs-Hilfslinie anzeigen" },

  // v2.2.0-beta wave 3: in-editor Apply button + its choose-how dialog.
  "canvas.apply":         { en: "Apply ▾",       de: "Anwenden ▾" },
  "canvas.apply.title":   { en: "Apply current canvas",
                            de: "Aktuelle Leinwand anwenden" },
  "canvas.apply.body":    { en: "Pick how the edited image should land on the wall:",
                            de: "Wähle, wie das bearbeitete Bild auf die Wand soll:" },
  "canvas.apply.span":    { en: "Span across {n} monitors of bridge {b}",
                            de: "Über {n} Monitore von Bildschirm {b} spannen" },
  "canvas.apply.single":  { en: "Stretch onto bridge screen {b} ({w}×{h})",
                            de: "Auf Bildschirm {b} strecken ({w}×{h})" },
  "canvas.apply.cancel":  { en: "Cancel",         de: "Abbrechen" },
  "canvas.apply.no_screens": { en: "No bridge screens detected.",
                               de: "Keine Bridge-Bildschirme erkannt." },

  // Toast templates — formatted at runtime via {placeholders}.
  "toast.decode_failed":  { en: "Failed to decode {name}",          de: "{name} konnte nicht dekodiert werden" },
  // v1.2.2: Builder first-run tour. Sibling to the Configurator
  // tour but tailored to the load → cut → apply workflow.
  "tour.skip":            { en: "Skip",                de: "Überspringen" },
  "tour.next":            { en: "Next",                de: "Weiter" },
  "tour.done":            { en: "Got it",              de: "Verstanden" },
  "tour.progress":        { en: "{n} / {total}",       de: "{n} / {total}" },
  "header.tour":          { en: "Tour",                de: "Tour" },
  "tour.welcome.title":   { en: "Wallpaper Builder",   de: "Wallpaper Builder" },
  "tour.welcome.body":    { en: "Quick tour of the Builder. Hit Skip any time to dismiss.",
                            de: "Kurze Tour durch den Builder. Mit Überspringen jederzeit beenden." },
  "tour.mode.title":      { en: "Simple / Advanced",   de: "Einfach / Erweitert" },
  "tour.mode.body":       { en: "Simple mode (the default) hides the brush + merge + history sections. Switch to Advanced if you need the full toolset.",
                            de: "Einfach (Default) versteckt Pinsel / Merge / History. „Erweitert“ wenn du das volle Toolset brauchst." },
  "tour.setup.title":     { en: "Monitor Setup",       de: "Monitor-Setup" },
  "tour.setup.body":      { en: "Read-only summary of how the bridge sees your monitors. Span layouts (ultrawide-as-two-monitors) are declared in the Configurator's screen-settings popover; this card shows the resulting per-tile breakdown.",
                            de: "Read-only-Übersicht wie die Bridge deine Monitore sieht. Span-Layouts (Ultrawide-als-2-Monitore) werden im Configurator-Popover deklariert; diese Karte zeigt das Ergebnis pro Kachel." },
  "tour.wall.title":      { en: "Monitor Wall",        de: "Monitor-Wand" },
  "tour.wall.body":       { en: "Each tile is one slot. Click a tile to open the action menu — pick file, library, current canvas, or load this screen's current background. Loading drops you into the edit flow.",
                            de: "Jede Kachel ist ein Slot. Klick öffnet das Aktionsmenü — Datei, Bibliothek, aktuelle Leinwand, oder aktuelles Hintergrundbild laden. Lädt direkt in den Editier-Flow." },
  "tour.canvas.title":    { en: "Edit canvas",         de: "Edit-Leinwand" },
  "tour.canvas.body":     { en: "When a tile is open for editing, this canvas shows the slot's image at the target monitor's resolution. Under-sized images get contain-fitted; the rest is transparent (= black on the wallpaper).",
                            de: "Wenn eine Kachel offen ist, zeigt diese Leinwand das Slot-Bild in der Ziel-Monitor-Auflösung. Kleinere Bilder werden contain-fitted; der Rest bleibt transparent (= schwarz im Wallpaper)." },
  "tour.tools.title":     { en: "Tools",               de: "Werkzeuge" },
  "tour.tools.body":      { en: "Click-pixel removes similar colours. Auto-Cut (star icon, Ctrl+Shift+A) detects bright / salient regions automatically. Advanced mode unlocks brushes, polygon, and crop.",
                            de: "Pixel-Klick entfernt ähnliche Farben. Auto-Cut (Stern-Icon, Strg+Umschalt+A) erkennt helle / salient Bereiche automatisch. Erweitert: Pinsel, Polygon, Crop." },
  "tour.save.title":      { en: "Save back to slot",   de: "In Slot speichern" },
  "tour.save.body":       { en: "When you're done editing, the banner above the canvas has a Save button. Writes the edited image back to its wall tile — slot then shows the new preview.",
                            de: "Beim Editieren: Banner über der Leinwand hat einen Speichern-Button. Schreibt das Bild zurück in die Kachel — Slot zeigt die neue Vorschau." },
  // v2.2.0-beta wave 3: in-editor Apply ▾ button. Independent from
  // the Wall apply path — works on the single canvas, picks a bridge
  // screen + lets you decide stretch vs. span split.
  "tour.canvas_apply.title": { en: "Apply ▾ (in editor)",
                               de: "Anwenden ▾ (im Editor)" },
  "tour.canvas_apply.body":  { en: "Once you've loaded + edited an image in the canvas, this button lands it on a chosen bridge screen — stretched or split across a span. Skips the full Monitor-Wall flow when you just have one image.",
                               de: "Wenn du ein Bild geladen + im Canvas bearbeitet hast, schickt dieser Knopf es direkt auf einen gewählten Bridge-Bildschirm — gestreckt oder über Span verteilt. Spart den ganzen Monitor-Wand-Flow wenn du nur ein Bild hast." },
  "tour.apply.title":     { en: "Apply Wall",          de: "Wand anwenden" },
  "tour.apply.body":      { en: "Composites every staged tile into one PNG per bridge screen (size = bridge resolution), with portrait tiles rotated and the rest cover-fitted. Posts to the bridge — wallpaper page repaints.",
                            de: "Baut pro Bridge-Schirm ein Composite-PNG (Größe = Bridge-Auflösung) — Portrait-Kacheln rotiert, Rest cover-fitted. Wird zur Bridge gepostet — Wallpaper-Seite repaintet." },
  "tour.done.title":      { en: "Ready to go",         de: "Fertig" },
  "tour.done.body":       { en: "Ctrl+Z / Ctrl+Y for undo/redo. Right-click a tile for the full action menu. Have fun!",
                            de: "Strg+Z / Strg+Y für Undo/Redo. Rechtsklick auf eine Kachel = volles Aktionsmenü. Viel Spaß!" },
  "toast.merged":         { en: "Merged {w}×{h} loaded.",           de: "{w}×{h} zusammengeführt geladen." },
  "toast.bounded_no_area":{ en: "Drag a rectangle first to set the area, then click a colour inside it.",
                            de: "Erst ein Rechteck ziehen, um den Bereich festzulegen, dann eine Farbe darin anklicken." },
  "toast.bounded_outside":{ en: "Click inside the yellow region. Drag a new rectangle to relocate it.",
                            de: "In den gelben Bereich klicken. Neues Rechteck ziehen, um ihn zu verschieben." },
  "toast.polygon_3_corners_cancel": { en: "Polygon needs at least 3 corners. Cancel to remove the whole shape.",
                                      de: "Polygon braucht mindestens 3 Ecken. Abbrechen entfernt die ganze Form." },
  "toast.polygon_3_corners": { en: "Polygon needs at least 3 corners.",
                               de: "Polygon braucht mindestens 3 Ecken." },
  "toast.ellipse_too_small": { en: "Ellipse is too small.", de: "Ellipse ist zu klein." },
  "toast.saved":            { en: "Saved {name} ({size}).",   de: "{name} gespeichert ({size})." },
  "toast.save_failed":      { en: "Save failed: {msg}",        de: "Speichern fehlgeschlagen: {msg}" },
  "toast.applied":          { en: "Applied to Screen {n} ({size}).",
                              de: "Auf Bildschirm {n} angewendet ({size})." },
  "toast.apply_failed":     { en: "Apply to Screen {n} failed: {msg}",
                              de: "Anwenden auf Bildschirm {n} fehlgeschlagen: {msg}" },
  "toast.split_applied":    { en: "Split applied: L→Screen {l}, R→Screen {r}.",
                              de: "Aufteilung angewendet: L→Bildschirm {l}, R→Bildschirm {r}." },
  "toast.split_failed":     { en: "Split apply failed: {msg}", de: "Aufteilung fehlgeschlagen: {msg}" },
};

let _lang = "en";

function t(key, params) {
  const entry = TRANSLATIONS[key];
  let s = (entry && (entry[_lang] || entry.en)) || key;
  if (params) {
    for (const k in params) s = s.replace(new RegExp("\\{" + k + "\\}", "g"), params[k]);
  }
  return s;
}

function applyI18n() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.getAttribute("data-i18n"));
  });
  document.querySelectorAll("[data-i18n-html]").forEach((el) => {
    el.innerHTML = t(el.getAttribute("data-i18n-html"));
  });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => {
    el.setAttribute("title", t(el.getAttribute("data-i18n-title")));
  });
}

function setLanguage(lang) {
  if (lang === _lang) return;
  if (lang !== "en" && lang !== "de") return;
  _lang = lang;
  applyI18n();
}

// Ask the bridge what language to use. Auto-mode in the bridge already
// resolves to "en" or "de" based on the Windows locale before the
// response goes out, so the builder only ever sees a concrete value.
(function fetchLanguage() {
  try {
    const xhr = new XMLHttpRequest();
    xhr.open("GET", "/config", true);
    xhr.timeout = 1500;
    xhr.onload = () => {
      if (xhr.status !== 200) return;
      try {
        const cfg = JSON.parse(xhr.responseText);
        if (cfg && (cfg.language === "en" || cfg.language === "de")) setLanguage(cfg.language);
      } catch (_) {}
    };
    xhr.send();
  } catch (_) {}
})();

// Initial pass so the static HTML strings render in the default language
// before the async fetch completes. Cheap (DOM has ~50 nodes to scan).
applyI18n();
