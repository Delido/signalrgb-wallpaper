"""The Configurator's "What's new" texts. Written by tools/release_prep.py."""

from __future__ import annotations


# ─────────────────────────────────────────────────────────────────────────────
# v2.3.1: release-notes table for the Configurator's "What's new"
# modal. Each entry is a small dict {body_en, body_de} rendered as
# light Markdown (paragraphs split on blank lines, leading "- " or
# "• " becomes a real <li>, **bold** stays inline). Keep entries
# short and user-facing — full per-commit detail lives in CHANGELOG.md.
#
# The modal auto-fires once when the user's lastSeenAppVersion
# doesn't match APP_VERSION (post-update). A header button lets
# them re-open it later; "Open full changelog" jumps to the
# GitHub-hosted CHANGELOG.md.
#
# To add a new version: prepend an entry keyed by the bare version
# string ("2.4.0", not "v2.4.0"). _release_notes_for() falls back
# to a generic stub if a version isn't listed here yet.
# ─────────────────────────────────────────────────────────────────────────────
RELEASE_NOTES = {
    "2.9.0-beta.1": {
        "title_en": "What's new in v2.9.0-beta.1",
        "title_de": "Was ist neu in v2.9.0-beta.1",
        "body_en": (
            "**Glimmer works instead of SignalRGB.** If Glimmer is "
            "running, the bridge finds it by itself: colours, setup and "
            "status work without SignalRGB and without the plugin file. "
            "Its temperatures, fan speeds and battery levels are "
            "available in the hardware sensor widget.\n\n**Honest status.** "
            "The Configurator showed SignalRGB as running even when it "
            "was closed, and kept showing the last frame rate after the "
            "colours had stopped. Both are fixed.\n\nRe-import the "
            "wallpaper bundles for the new notice text; everything else "
            "works without it."
        ),
        "body_de": (
            "**Glimmer geht jetzt anstelle von SignalRGB.** L\u00e4uft "
            "Glimmer, findet die Bridge es von selbst: Farben, "
            "Einrichtung und Status funktionieren ohne SignalRGB und ohne "
            "Plugin-Datei. Temperaturen, L\u00fcfterdrehzahlen und Akkust\u00e4nde "
            "stehen im Hardware-Sensor-Widget zur Auswahl.\n\n**Ehrlicher "
            "Status.** Der Configurator zeigte SignalRGB als laufend an, "
            "auch wenn es geschlossen war, und behielt die letzte "
            "Bildrate, wenn keine Farben mehr kamen. Beides ist behoben.\n\n"
            "F\u00fcr den neuen Hinweistext die Wallpaper-Bundles neu "
            "importieren; alles andere geht auch ohne."
        ),
    },
    "2.8.1": {
        "title_en": "What's new in v2.8.1",
        "title_de": "Was ist neu in v2.8.1",
        "body_en": (
            "**Security update, please install.** A web site open in your "
            "browser could send commands to the bridge on your PC: "
            "replace your settings through the restore function, change "
            "the library, or read your settings including the REST API "
            "token. The bridge now refuses such requests. It was never "
            "reachable from the network, and we know of no case where "
            "this was used.\n\nIf you use the REST API token, create a new "
            "one under System. The wallpaper itself is unchanged; no "
            "re-import needed.\n\nThanks to Ugur Celik (ucsurf) for the "
            "report."
        ),
        "body_de": (
            "**Sicherheitsupdate, bitte installieren.** Eine im Browser "
            "ge\u00f6ffnete Webseite konnte der Bridge auf deinem PC Befehle "
            "schicken: \u00fcber die Wiederherstellung deine Einstellungen "
            "ersetzen, die Bibliothek \u00e4ndern oder deine Einstellungen "
            "samt REST-API-Token auslesen. Die Bridge lehnt solche "
            "Anfragen jetzt ab. Aus dem Netzwerk war sie nie erreichbar, "
            "und uns ist kein Fall bekannt, in dem das ausgenutzt wurde.\n\n"
            "Wenn du den REST-API-Token nutzt, erzeuge unter System einen "
            "neuen. Das Wallpaper selbst ist unver\u00e4ndert, ein Neu-Import "
            "ist nicht n\u00f6tig.\n\nDanke an Ugur Celik (ucsurf) f\u00fcr die "
            "Meldung."
        ),
    },
    "2.8.0": {
        "title_en": "What's new in v2.8.0",
        "title_de": "Was ist neu in v2.8.0",
        "body_en": (
            "**New Configurator and Builder.** Sections in a sidebar, "
            "screens as tabs, status at a glance, and an Overview with a "
            "settings search and all Quick Looks. The Content page shows "
            "your layout on your real background.\n\n**Widgets that fit "
            "together.** Same padding, corners, header and text sizes "
            "everywhere, and the text grows with the tile: a big clock "
            "shows a big time. If you had raised a widget's text size to "
            "make up for tiny digits, set it back to 100 %.\n\n**Much less "
            "load.** Unchanged glow frames are not redrawn, changes too "
            "small to see are bundled, and an open Configurator no longer "
            "slows down the browser.\n\n**Also new:** autostart switch "
            "under System, and a small pill at the top edge instead of "
            "the big \"SignalRGB isn't sending\" card.\n\n**Fixed:**\n\n- RSS "
            "feeds such as Hacker News load now.\n- Widgets coloured by "
            "the glow stay readable when the glow is dark.\n- Low glass "
            "quality no longer paints over themes and sticky notes, and "
            "the Light theme is readable everywhere.\n- \"React to real "
            "weather\" works.\n- \"Apply to all\" includes widgets, theme, "
            "tile style, brightness, tile size and mouse effects.\n\n"
            "**Please re-import the wallpaper bundles** to get the new "
            "widgets."
        ),
        "body_de": (
            "**Neuer Configurator und Builder.** Bereiche in einer "
            "Seitenleiste, Bildschirme als Tabs, Status auf einen Blick "
            "und eine \u00dcbersicht mit Einstellungssuche und allen Quick "
            "Looks. Die Seite \u201eInhalte\u201c zeigt die Anordnung auf deinem "
            "echten Hintergrund.\n\n**Widgets, die zusammenpassen.** "
            "\u00dcberall gleiche Abst\u00e4nde, Ecken, Kopfzeilen und "
            "Schriftgr\u00f6\u00dfen, und die Schrift w\u00e4chst mit der Kachel: Eine "
            "gro\u00dfe Uhr zeigt eine gro\u00dfe Zeit. Wer die Textgr\u00f6\u00dfe eines "
            "Widgets wegen zu kleiner Ziffern hochgestellt hatte, stellt "
            "sie am besten zur\u00fcck auf 100 %.\n\n**Deutlich weniger Last.** "
            "Unver\u00e4nderte Glow-Bilder werden nicht neu gezeichnet, "
            "unsichtbar kleine \u00c4nderungen geb\u00fcndelt, und ein offener "
            "Configurator bremst den Browser nicht mehr aus.\n\n**Au\u00dferdem "
            "neu:** Autostart-Schalter unter System, und statt der gro\u00dfen "
            "Karte \u201eSignalRGB sendet nichts\u201c eine kleine Leiste am oberen "
            "Rand.\n\n**Behoben:**\n\n- RSS-Feeds wie Hacker News laden "
            "jetzt.\n- Widgets in Glow-Farbe bleiben auch bei dunklem Glow "
            "lesbar.\n- Niedrige Glas-Qualit\u00e4t \u00fcbermalt Themes und "
            "Notizzettel nicht mehr, und das helle Theme ist \u00fcberall "
            "lesbar.\n- \u201eAuf echtes Wetter reagieren\u201c funktioniert.\n- \u201eAuf "
            "alle anwenden\u201c nimmt auch Widgets, Theme, Kachel-Stil, "
            "Helligkeit, Kachelgr\u00f6\u00dfe und Maus-Effekte mit.\n\n**Bitte die "
            "Wallpaper-Bundles neu importieren**, damit die neuen Widgets "
            "erscheinen."
        ),
    },
    "2.8.0-beta.2": {
        "title_en": "What's new in v2.8.0-beta.2",
        "title_de": "Was ist neu in v2.8.0-beta.2",
        "body_en": (
            "**Fixed: unreadable text in Quick Look widgets.** Widgets "
            "that take their colour from the glow turned dark blue on "
            "dark when the glow was dark. They keep the hue but are now "
            "always bright enough to read (dark enough on the Light "
            "theme).\n\n**Fixed: RSS feeds.** Most feeds, Hacker News "
            "included, refuse to be read by a web page, so the widget "
            "only said \"Failed to fetch\". The bridge now fetches them.\n\n"
            "**Small tiles** drop secondary lines instead of cutting "
            "through them, and the News Desk, Gaming and Cyberpunk looks "
            "have better sizes.\n\nNeeds a re-import of the wallpaper "
            "bundles."
        ),
        "body_de": (
            "**Behoben: unlesbare Schrift in den Quick-Look-Widgets.** "
            "Widgets, die ihre Farbe aus dem Glow nehmen, wurden bei "
            "dunklem Glow dunkelblau auf dunkel. Der Farbton bleibt, die "
            "Schrift ist jetzt aber immer hell genug (im hellen Theme "
            "dunkel genug).\n\n**Behoben: RSS-Feeds.** Die meisten Feeds, "
            "auch Hacker News, lassen sich nicht direkt aus einer "
            "Webseite lesen, darum stand dort nur \u201eFailed to fetch\u201c. "
            "Jetzt holt sie die Bridge.\n\n**Kleine Kacheln** lassen "
            "Nebenzeilen weg, statt sie abzuschneiden, und News-Desk, "
            "Gaming und Cyberpunk haben bessere Gr\u00f6\u00dfen.\n\nDaf\u00fcr m\u00fcssen die "
            "Wallpaper-Bundles neu importiert werden."
        ),
    },
    "2.8.0-beta.1": {
        "title_en": "What's new in v2.8.0-beta.1",
        "title_de": "Was ist neu in v2.8.0-beta.1",
        "body_en": (
            "**Widgets that fit together.** All widgets now share the "
            "same padding, corners, header and text sizes, and the text "
            "grows with the tile: a big clock shows a big time instead of "
            "tiny digits in an empty box. This needs a re-import of the "
            "wallpaper bundles. If you had raised a widget's text size to "
            "make up for it, set it back to 100 %.\n\n**Content page "
            "rebuilt.** Large layout preview on your real background on "
            "the left, adding widgets and their look on the right.\n\n"
            "**Fixed:**\n\n- Low glass quality painted every tile dark "
            "blue: themes had no effect and sticky notes were unreadable.\n"
            "- The Light theme had white text and lines in several "
            "widgets.\n- \"React to real weather\" did nothing when switched "
            "on.\n- \"Apply to all\" skipped widgets, theme, tile style, "
            "brightness, tile size and mouse effects.\n\nUnder the hood the "
            "program was split into small modules. Please report anything "
            "that behaves differently."
        ),
        "body_de": (
            "**Widgets, die zusammenpassen.** Alle Widgets haben jetzt "
            "gleiche Abst\u00e4nde, Ecken, Kopfzeilen und Schriftgr\u00f6\u00dfen, und "
            "die Schrift w\u00e4chst mit der Kachel: Eine gro\u00dfe Uhr zeigt eine "
            "gro\u00dfe Zeit statt winziger Ziffern in einem leeren Kasten. "
            "Daf\u00fcr m\u00fcssen die Wallpaper-Bundles neu importiert werden. "
            "Wer die Textgr\u00f6\u00dfe eines Widgets deshalb hochgestellt hatte, "
            "stellt sie am besten zur\u00fcck auf 100 %.\n\n**Seite \u201eInhalte\u201c "
            "neu gebaut.** Links die gro\u00dfe Anordnung auf deinem echten "
            "Hintergrund, rechts Widgets hinzuf\u00fcgen und ihr Aussehen.\n\n"
            "**Behoben:**\n\n- Niedrige Glas-Qualit\u00e4t f\u00e4rbte jede Kachel "
            "dunkelblau: Themes wirkten nicht, Notizzettel waren "
            "unlesbar.\n- Das helle Theme hatte in mehreren Widgets wei\u00dfe "
            "Schrift und Linien.\n- \u201eAuf echtes Wetter reagieren\u201c tat nach "
            "dem Einschalten nichts.\n- \u201eAuf alle anwenden\u201c lie\u00df Widgets, "
            "Theme, Kachel-Stil, Helligkeit, Kachelgr\u00f6\u00dfe und Maus-Effekte "
            "aus.\n\nUnter der Haube ist das Programm in kleine Module "
            "aufgeteilt. Bitte melden, wenn sich etwas anders verh\u00e4lt."
        ),
    },
    "2.7.0": {
        "title_en": "What's new in v2.7.0",
        "title_de": "Was ist neu in v2.7.0",
        "body_en": (
            "**New Configurator and Builder.** Sections sit in a sidebar, "
            "screens are tabs at the top, status chips show at a glance "
            "whether SignalRGB, the wallpaper pages and the sensors are "
            "running. The new Overview has every screen, every area with "
            "its current value, a settings search and all Quick Looks. "
            "Appearance is split into four pages, and the browser's back "
            "button works.\n\n**Much less load.**\n\n- An open Configurator "
            "no longer slows down the whole browser.\n- Unchanged glow "
            "frames are not redrawn, and changes too small to see are "
            "bundled (**System \u2192 More settings \u2192 Bundle slow colour "
            "changes**).\n- SignalRGB sensors are read one by one, and not "
            "at all during a long pause. They come back on their own "
            "afterwards.\n\n**New: autostart switch** under System.\n\n"
            "**Quieter notice.** \"SignalRGB isn't sending\" is now a small "
            "pill at the top edge. This one needs a re-import of the "
            "wallpaper bundles; everything else works without it.\n\n"
            "**Fixed since the last beta:** visible HTML tags in three "
            "hints, and the monitor rows in the Builder no longer stick "
            "out of their card."
        ),
        "body_de": (
            "**Neuer Configurator und Builder.** Die Bereiche sitzen in "
            "einer Seitenleiste, die Bildschirme sind Tabs oben, und "
            "Status-Chips zeigen auf einen Blick, ob SignalRGB, die "
            "Wallpaper-Seiten und die Sensoren laufen. Die neue \u00dcbersicht "
            "zeigt alle Bildschirme, jeden Bereich mit seinem aktuellen "
            "Wert, eine Einstellungssuche und alle Quick Looks. Aussehen "
            "ist in vier Seiten aufgeteilt, und der Zur\u00fcck-Knopf des "
            "Browsers funktioniert.\n\n**Deutlich weniger Last.**\n\n- Ein "
            "offener Configurator bremst nicht mehr den ganzen Browser "
            "aus.\n- Unver\u00e4nderte Glow-Bilder werden nicht neu gezeichnet, "
            "unsichtbar kleine \u00c4nderungen geb\u00fcndelt (**System \u2192 Mehr "
            "Einstellungen \u2192 Langsame Farbwechsel b\u00fcndeln**).\n- "
            "SignalRGB-Sensoren werden einzeln gelesen und w\u00e4hrend einer "
            "langen Pause gar nicht. Danach kommen sie von selbst zur\u00fcck.\n\n"
            "**Neu: Autostart-Schalter** unter System.\n\n**Dezenterer "
            "Hinweis.** \u201eSignalRGB sendet nichts\u201c ist jetzt eine kleine "
            "Leiste am oberen Rand. Daf\u00fcr m\u00fcssen die Wallpaper-Bundles "
            "neu importiert werden; alles andere l\u00e4uft auch ohne.\n\n**Seit "
            "der letzten Beta behoben:** sichtbare HTML-Tags in drei "
            "Hinweisen, und die Monitor-Zeilen im Builder ragen nicht "
            "mehr aus ihrer Karte."
        ),
    },
    "2.7.0-beta.10": {
        "title_en": "What's new in v2.7.0-beta.10",
        "title_de": "Was ist neu in v2.7.0-beta.10",
        "body_en": (
            "**Less GPU with slow effects like Neon Shift.** Slow effects "
            "change the colours by only 1\u20132 of 255 steps per frame \u2014 "
            "invisible under the glow's blur \u2014 but every change made "
            "Windows recompose the whole desktop. The bridge now bundles "
            "such tiny changes and sends them at most about four times a "
            "second; a visible change still goes out at once, so fast "
            "effects are not affected.\n\nIf a slow effect looks steppy to "
            "you, switch it off under **System \u2192 More settings \u2192 Bundle "
            "slow colour changes**."
        ),
        "body_de": (
            "**Weniger GPU bei langsamen Effekten wie Neon Shift.** "
            "Langsame Effekte \u00e4ndern die Farben pro Frame nur um 1\u20132 von "
            "255 Stufen \u2014 unter dem Weichzeichner unsichtbar \u2014, aber jede "
            "\u00c4nderung lie\u00df Windows den ganzen Desktop neu zusammensetzen. "
            "Die Bridge b\u00fcndelt solche winzigen \u00c4nderungen jetzt und "
            "schickt sie h\u00f6chstens etwa viermal pro Sekunde; eine "
            "sichtbare \u00c4nderung geht weiterhin sofort raus, schnelle "
            "Effekte sind also nicht betroffen.\n\nWirkt ein langsamer "
            "Effekt f\u00fcr dich stufig, l\u00e4sst sich das unter **System \u2192 Mehr "
            "Einstellungen \u2192 Langsame Farbwechsel b\u00fcndeln** ausschalten."
        ),
    },
    "2.7.0-beta.9": {
        "title_en": "What's new in v2.7.0-beta.9",
        "title_de": "Was ist neu in v2.7.0-beta.9",
        "body_en": (
            "**Less GPU with a static colour.** SignalRGB keeps sending "
            "25\u201330 frames per second even when nothing changes, and the "
            "wallpaper redrew every one of them \u2014 including the "
            "full-screen blur, which Windows then had to recompose into "
            "the desktop. The bridge now forwards a frame only when it "
            "changed (plus one per second as a sign of life). Your "
            "OpenRGB / sACN outputs still get every frame.\n\n**The "
            "\"SignalRGB isn't sending anything\" / \"Bridge offline\" notice "
            "is now a small pill at the top edge** instead of a card in "
            "the middle of the screen, and after 20 seconds it shrinks to "
            "a warning icon.\n\n**Re-import the wallpaper bundles** to get "
            "the new notice (Lively: remove and import the new zip; "
            "Wallpaper Engine updates from the Workshop). The GPU saving "
            "works without re-importing."
        ),
        "body_de": (
            "**Weniger GPU bei statischer Farbe.** SignalRGB schickt auch "
            "dann 25\u201330 Bilder pro Sekunde, wenn sich nichts \u00e4ndert, und "
            "das Wallpaper hat jedes davon neu gezeichnet \u2014 samt "
            "Weichzeichner \u00fcber den ganzen Bildschirm, den Windows dann "
            "wieder in den Desktop einrechnen musste. Die Bridge leitet "
            "ein Bild jetzt nur noch weiter, wenn es sich ge\u00e4ndert hat "
            "(plus eines pro Sekunde als Lebenszeichen). OpenRGB- und "
            "sACN-Ausg\u00e4nge bekommen weiterhin jedes Bild.\n\n**Der Hinweis "
            "\u201eSignalRGB sendet nichts\u201c / \u201eBridge offline\u201c ist jetzt eine "
            "kleine Leiste am oberen Rand** statt einer Karte mitten auf "
            "dem Bildschirm und schrumpft nach 20 Sekunden zu einem "
            "Warnsymbol.\n\n**Wallpaper-Bundles neu importieren**, damit "
            "der neue Hinweis erscheint (Lively: Wallpaper entfernen und "
            "die neue Zip importieren; Wallpaper Engine aktualisiert \u00fcber "
            "den Workshop). Die GPU-Ersparnis wirkt auch ohne Re-Import."
        ),
    },
    "2.7.0-beta.8": {
        "title_en": "What's new in v2.7.0-beta.8",
        "title_de": "Was ist neu in v2.7.0-beta.8",
        "body_en": (
            "**Fixed: sensor widgets stayed empty after a long pause.** "
            "After the wallpaper had been paused for more than a minute "
            "(a fullscreen game), the SignalRGB sensors did not come back "
            "when it resumed \u2014 the widgets showed only dashes until the "
            "bridge was restarted. They now return within a few seconds.\n"
        ),
        "body_de": (
            "**Behoben: Sensor-Widgets blieben nach einer langen Pause "
            "leer.** War das Wallpaper l\u00e4nger als eine Minute pausiert "
            "(Vollbild-Spiel), kamen die SignalRGB-Sensoren danach nicht "
            "zur\u00fcck \u2014 die Widgets zeigten nur Striche, bis die Bridge "
            "neu gestartet wurde. Jetzt sind sie nach wenigen Sekunden "
            "wieder da.\n"
        ),
    },
    "2.7.0-beta.7": {
        "title_en": "What's new in v2.7.0-beta.7",
        "title_de": "Was ist neu in v2.7.0-beta.7",
        "body_en": (
            "**SignalRGB sensors now cost SignalRGB almost nothing.** "
            "Instead of receiving every change of all sensors (about half "
            "a percent of CPU in SignalRGB), the bridge now asks once a "
            "second for exactly the sensors your widgets show.\n\n"
            "For many sensor widgets, **System \u2192 More settings \u2192 "
            "SignalRGB sensors** switches back to *All sensors*. The "
            "sensor line in System shows which mode runs. If a sensor "
            "name exists twice on your PC (for example two \"CPU Fan\"), "
            "the bridge uses *All sensors* for it automatically.\n"
        ),
        "body_de": (
            "**SignalRGB-Sensoren kosten SignalRGB jetzt fast nichts "
            "mehr.** Statt jede \u00c4nderung aller Sensoren zu empfangen "
            "(etwa ein halbes Prozent CPU in SignalRGB), fragt die Bridge "
            "einmal pro Sekunde genau die Sensoren ab, die deine Widgets "
            "zeigen.\n\n"
            "Bei vielen Sensor-Widgets schaltet **System \u2192 Mehr "
            "Einstellungen \u2192 SignalRGB-Sensoren** zur\u00fcck auf "
            "*Alle Sensoren*. Die Sensorzeile unter System zeigt, welcher "
            "Modus l\u00e4uft. Kommt ein Sensorname auf deinem PC doppelt "
            "vor (etwa zweimal \u201eCPU Fan\u201c), nimmt die Bridge daf\u00fcr "
            "automatisch *Alle Sensoren*.\n"
        ),
    },
    "2.7.0-beta.6": {
        "title_en": "What's new in v2.7.0-beta.6",
        "title_de": "Was ist neu in v2.7.0-beta.6",
        "body_en": (
            "**Less load on SignalRGB while you play.** Reading "
            "SignalRGB's hardware sensors costs SignalRGB about half a "
            "percent of the whole CPU, and it kept running while the "
            "wallpaper was paused for a fullscreen game. Once the "
            "wallpaper has been paused for a minute, the bridge now "
            "disconnects from SignalRGB; when it resumes, the sensors are "
            "back within about two seconds. A quick alt-tab changes "
            "nothing.\n"
        ),
        "body_de": (
            "**Weniger Last f\u00fcr SignalRGB beim Spielen.** Das Auslesen "
            "der Hardware-Sensoren kostet SignalRGB etwa ein halbes "
            "Prozent der gesamten CPU \u2014 und lief weiter, w\u00e4hrend "
            "das Wallpaper f\u00fcr ein Vollbild-Spiel pausiert war. Ist "
            "das Wallpaper eine Minute pausiert, trennt sich die Bridge "
            "jetzt von SignalRGB; nach der Pause sind die Sensoren nach "
            "etwa zwei Sekunden wieder da. Kurzes Alt-Tab \u00e4ndert "
            "nichts.\n"
        ),
    },
    "2.7.0-beta.5": {
        "title_en": "What's new in v2.7.0-beta.5",
        "title_de": "Was ist neu in v2.7.0-beta.5",
        "body_en": (
            "**The mouse's back button stays in the Configurator.** "
            "Switching sections now adds a browser history entry, so "
            "back and forward step through the pages you visited "
            "instead of leaving the Configurator.\n\n"
            "**Fixed:** the Overview counted an open live preview as a "
            "wallpaper page (\"3 / 2\") \u00b7 \"More settings\" stayed in "
            "English.\n\n"
            "Wallpaper bundle 2.4.22 only changes how the preview "
            "identifies itself \u2014 re-importing is optional.\n"
        ),
        "body_de": (
            "**Die Zur\u00fcck-Taste der Maus bleibt im Configurator.** "
            "Ein Bereichswechsel legt jetzt einen Verlaufseintrag an, "
            "sodass Zur\u00fcck und Vor durch die besuchten Seiten gehen, "
            "statt den Configurator zu verlassen.\n\n"
            "**Behoben:** Die \u00dcbersicht hat eine offene Live-Vorschau "
            "als Wallpaper-Seite mitgez\u00e4hlt (\u201e3 / 2\u201c) \u00b7 "
            "\u201eMehr Einstellungen\u201c blieb auf Englisch.\n\n"
            "Wallpaper-Bundle 2.4.22 \u00e4ndert nur, wie sich die Vorschau "
            "meldet \u2014 neu importieren ist optional.\n"
        ),
    },
    "2.7.0-beta.4": {
        "title_en": "What's new in v2.7.0-beta.4",
        "title_de": "Was ist neu in v2.7.0-beta.4",
        "body_en": (
            "**Appearance is split into four pages.** Seven cards on one "
            "page was too much. The sidebar now lists them under "
            "Appearance: **Background & library**, **Quick Looks & "
            "presets**, **Glow** and **Effects**. Each page shows only "
            "its own cards, and the Configurator remembers the one you "
            "used last. Search hits and the Overview jump straight to "
            "the right page.\n"
        ),
        "body_de": (
            "**Aussehen ist in vier Seiten aufgeteilt.** Sieben Karten "
            "auf einer Seite waren zu viel. Die Seitenleiste listet sie "
            "jetzt unter Aussehen: **Hintergrund & Bibliothek**, "
            "**Quick Looks & Presets**, **Glow** und **Effekte**. Jede "
            "Seite zeigt nur ihre Karten, und der Configurator merkt "
            "sich die zuletzt benutzte. Suchtreffer und die \u00dcbersicht "
            "springen direkt auf die richtige Seite.\n"
        ),
    },
    "2.7.0-beta.3": {
        "title_en": "What's new in v2.7.0-beta.3",
        "title_de": "Was ist neu in v2.7.0-beta.3",
        "body_en": (
            "**Fixed: the Overview showed only one screen** \u2014 always "
            "the one clicked last. It now shows the background of every "
            "screen side by side; the active one is outlined, and a "
            "click opens that screen's background settings. The "
            "summaries below name the screen they describe.\n"
        ),
        "body_de": (
            "**Behoben: Die \u00dcbersicht zeigte nur einen Bildschirm** "
            "\u2014 immer den zuletzt angeklickten. Jetzt stehen die "
            "Hintergr\u00fcnde aller Bildschirme nebeneinander; der aktive "
            "ist umrandet, und ein Klick \u00f6ffnet die "
            "Hintergrund-Einstellungen dieses Bildschirms. Die "
            "Zusammenfassungen darunter nennen den Bildschirm, f\u00fcr den "
            "sie gelten.\n"
        ),
    },
    "2.7.0-beta.2": {
        "title_en": "What's new in v2.7.0-beta.2",
        "title_de": "Was ist neu in v2.7.0-beta.2",
        "body_en": (
            "**The redesign reaches the cards and the Builder.**\n\n"
            "Inside the Configurator's cards, checkboxes became switches "
            "on the right of each row, short choices (language, frame "
            "rate, quality, renderer, audio glow, sACN destination) are "
            "segment buttons, and sliders, fields and buttons share one "
            "look.\n\n"
            "The Builder uses the same colours and shapes: its panels are "
            "cards, the toolbox is a dark strip, Simple / Advanced is a "
            "segment switch, and a link in the top left leads back to "
            "the Configurator.\n"
        ),
        "body_de": (
            "**Das Redesign erreicht die Karten und den Builder.**\n\n"
            "In den Karten des Configurators sind aus Checkboxen "
            "Schalter rechts in der Zeile geworden, kurze Auswahlen "
            "(Sprache, Bildrate, Qualit\u00e4t, Renderer, Audio-Glow, "
            "sACN-Ziel) sind Segment-Buttons, und Regler, Felder und "
            "Buttons haben einen einheitlichen Look.\n\n"
            "Der Builder nutzt dieselben Farben und Formen: Seine Panels "
            "sind Karten, die Werkzeugleiste ist eine dunkle Leiste, "
            "Einfach / Erweitert ist ein Segment-Schalter, und oben links "
            "f\u00fchrt ein Link zur\u00fcck zum Configurator.\n"
        ),
    },
    "2.7.0-beta.1": {
        "title_en": "What's new in v2.7.0-beta.1",
        "title_de": "Was ist neu in v2.7.0-beta.1",
        "body_en": (
            "**New Configurator look.** "
            "Sections sit in a sidebar on the left, screens are tabs in "
            "the top bar, and status chips show at a glance whether "
            "SignalRGB is sending, how many wallpaper pages are "
            "connected and whether autostart is on.\n\n"
            "**New start page: Overview.** Current background, a "
            "settings search, summaries (widgets, effect, glow, "
            "fullscreen pause), the data flow SignalRGB → Bridge "
            "→ wallpaper, every screen and every area with its "
            "current value, and all Quick Looks. Every tile jumps "
            "straight to the setting behind it.\n\n"
            "Builder, What's new and the tour moved into the sidebar. "
            "On wide windows Appearance and System use two columns.\n\n"
            "This is the first step of the redesign: the cards "
            "themselves keep their controls for now.\n"
        ),
        "body_de": (
            "**Neuer Configurator-Look.** "
            "Die Bereiche sitzen links in einer Seitenleiste, "
            "die Bildschirme sind Tabs in der oberen Leiste, und "
            "Status-Chips zeigen auf einen Blick, ob SignalRGB sendet, "
            "wie viele Wallpaper-Seiten verbunden sind und ob der "
            "Autostart an ist.\n\n"
            "**Neue Startseite: Übersicht.** Aktueller Hintergrund, "
            "eine Einstellungssuche, Zusammenfassungen (Widgets, Effekt, "
            "Glow, Vollbild-Pause), der Datenfluss SignalRGB → "
            "Bridge → Wallpaper, alle Bildschirme und Bereiche mit "
            "ihrem aktuellen Wert und alle Quick Looks. Jede Kachel "
            "springt direkt zur Einstellung dahinter.\n\n"
            "Builder, Was ist neu und die Tour sind in die Seitenleiste "
            "gewandert. In breiten Fenstern nutzen Aussehen und System "
            "zwei Spalten.\n\n"
            "Das ist der erste Schritt des Redesigns: die Karten selbst "
            "behalten vorerst ihre Bedienelemente.\n"
        ),
    },
    "2.6.1-beta.1": {
        "title_en": "What's new in v2.6.1-beta.1",
        "title_de": "Was ist neu in v2.6.1-beta.1",
        "body_en": (
            "**Fixed: an open Configurator slowed down the whole "
            "browser** 2014 YouTube videos in other windows stalled. "
            "The 17 small effect previews ran at full monitor refresh "
            "rate all the time, even when the Effects tab was closed. "
            "They now only animate while you can see them, at 30 fps. "
            "The floating live preview also stops when you close it.\n\n"
            "**New: autostart setting.** **System → Start the bridge "
            "automatically on logon** switches Windows startup on or off "
            "— useful when the bridge was installed via winget "
            "without autostart. Updates keep your choice.\n"
        ),
        "body_de": (
            "**Behoben: Ein offener Configurator hat den ganzen Browser "
            "ausgebremst** — YouTube-Videos in anderen Fenstern "
            "blieben stehen. Die 17 kleinen Effekt-Vorschauen liefen "
            "dauerhaft mit voller Bildwiederholrate, auch bei "
            "geschlossenem Effekte-Tab. Sie laufen jetzt nur noch, wenn "
            "sie sichtbar sind, mit 30 fps. Auch die schwebende "
            "Live-Vorschau stoppt jetzt beim Schließen.\n\n"
            "**Neu: Autostart-Einstellung.** **System → Bridge bei "
            "der Anmeldung automatisch starten** schaltet den "
            "Windows-Autostart ein oder aus — praktisch, wenn die "
            "Bridge per winget ohne Autostart installiert wurde. Updates "
            "behalten deine Wahl.\n"
        ),
    },
    "2.6.0": {
        "title_en": "What\'s new in v2.6.0",
        "title_de": "Was ist neu in v2.6.0",
        "body_en": (
            "**New: hardware sensors straight from SignalRGB.** Recent "
            "SignalRGB versions measure temperatures, loads, clocks, "
            "fans and pumps themselves, and the Hardware sensor widget "
            "now lists them — no LibreHardwareMonitor needed. **System "
            "\u2192 Sensors** shows whether your SignalRGB can do this "
            "and what to do if not (update, switch on Monitoring, or "
            "start SignalRGB).\n\n"
            "**New looks for CPU, RAM and Hardware sensor:** a ring "
            "with the value in the middle, a segmented bar, or a graph "
            "of the last minute. Pick one under the widget's gear "
            "\u2192 **Look**. Colours follow your widget theme or the "
            "glow colour; the classic look stays the default.\n\n"
            "**New Quick Look: Hardware Monitor** — CPU and GPU load as "
            "rings, GPU temperature as a bar, CPU temperature as a "
            "graph, plus clock and calendar. Its sensors are found "
            "automatically on your PC.\n\n"
            "**New: Ambilight mode** (first option under "
            "**Background**) turns a screen into a light source: pure "
            "black behind the glow, no image. Built for side monitors "
            "next to the one you watch; there is a matching "
            "**Ambilight** Quick Look.\n\n"
            "**New: a Brightness slider** for the glow, right under "
            "Spread. Spread never dimmed anything — it changes how far "
            "the glow bleeds. Grid blur now goes up to 400 px.\n\n"
            "**Fixed:** a Quick Look overwrote Preset 1 (and with it "
            "app profiles and the Ctrl+Shift+1 hotkey) — it now has its "
            "own **Undo** · switching Quick Looks left settings of the "
            "previous one behind · \"SignalRGB isn't sending anything\" "
            "flashed every second, and appeared while a game was "
            "running in the background · clicking the background "
            "thumbnail emptied the Configurator · the Hardware sensor "
            "sparkline was never drawn.\n\n"
            "**Re-import the wallpaper bundles.** In Lively remove the "
            "wallpaper and import the new zip; in Wallpaper Engine the "
            "Workshop item updates by itself.\n"
        ),
        "body_de": (
            "**Neu: Hardware-Sensoren direkt aus SignalRGB.** Aktuelle "
            "SignalRGB-Versionen messen Temperaturen, Last, Takt, "
            "L\u00fcfter und Pumpen selbst, und das "
            "Hardware-Sensor-Widget listet sie jetzt direkt — ohne "
            "LibreHardwareMonitor. **System \u2192 Sensoren** zeigt, ob "
            "dein SignalRGB das kann, und was sonst zu tun ist "
            "(aktualisieren, Monitoring einschalten oder SignalRGB "
            "starten).\n\n"
            "**Neue Looks f\u00fcr CPU, RAM und Hardware-Sensor:** ein "
            "Ring mit dem Wert in der Mitte, ein Segment-Balken oder "
            "ein Graph der letzten Minute. Auswahl \u00fcber das "
            "Zahnrad des Widgets \u2192 **Look**. Die Farben folgen dem "
            "Widget-Theme oder der Glow-Farbe; der klassische Look "
            "bleibt Standard.\n\n"
            "**Neuer Quick Look: Hardware-Monitor** — CPU- und GPU-Last "
            "als Ringe, GPU-Temperatur als Balken, CPU-Temperatur als "
            "Graph, dazu Uhr und Kalender. Die Sensoren werden auf "
            "deinem PC automatisch gefunden.\n\n"
            "**Neu: Ambilight-Modus** (erste Option unter "
            "**Hintergrund**) macht aus einem Bildschirm eine "
            "Lichtquelle: reines Schwarz hinter dem Glow, kein Bild. "
            "Gedacht f\u00fcr Nebenmonitore neben dem, auf den du "
            "schaust; dazu gibt es den Quick Look **Ambilight**.\n\n"
            "**Neu: ein Helligkeitsregler** f\u00fcr das Glow, direkt "
            "unter Ausbreitung. Die Ausbreitung hat nie etwas "
            "abgedunkelt — sie bestimmt, wie weit das Glow "
            "ausl\u00e4uft. Die Raster-Weichzeichnung geht jetzt bis "
            "400 px.\n\n"
            "**Behoben:** Ein Quick Look hat Preset 1 "
            "\u00fcberschrieben (und damit App-Profile und den Hotkey "
            "Strg+Umschalt+1) — er hat jetzt ein eigenes "
            "**R\u00fcckg\u00e4ngig** · beim Wechsel zwischen Quick "
            "Looks blieben Einstellungen des vorigen h\u00e4ngen · "
            "\"SignalRGB sendet nichts\" blinkte im Sekundentakt und "
            "erschien, w\u00e4hrend ein Spiel im Hintergrund lief · ein "
            "Klick auf das Hintergrundbild leerte den Konfigurator · "
            "die Sparkline des Hardware-Sensors wurde nie gezeichnet.\n\n"
            "**Wallpaper-Bundles neu importieren.** In Lively das "
            "Wallpaper entfernen und die neue Zip importieren; in "
            "Wallpaper Engine aktualisiert sich der Workshop-Eintrag "
            "von selbst.\n"
        ),
    },
    "2.6.0-beta.3": {
        "title_en": "What\'s new in v2.6.0-beta.3",
        "title_de": "Was ist neu in v2.6.0-beta.3",
        "body_en": (
            "**Fixed: with a Ring, Bar or Graph widget on screen, all "
            "other widgets disappeared.**\n\n"
            "New widgets were always built with the classic layout, "
            "whatever look they had. The look then could not find its "
            "parts, and that error stopped every widget after it from "
            "being created — the Hardware Monitor Quick Look "
            "showed only CPU and a dash.\n\n"
            "One broken widget can no longer take the others down with "
            "it.\n\n"
            "**Re-import the wallpaper bundles.**\n"
        ),
        "body_de": (
            "**Behoben: Mit einem Ring-, Balken- oder Graph-Widget "
            "verschwanden alle anderen Widgets.**\n\n"
            "Neue Widgets wurden immer im klassischen Layout gebaut, egal "
            "welchen Look sie hatten. Der Look fand dann seine Teile "
            "nicht, und dieser Fehler hat jedes weitere Widget am "
            "Entstehen gehindert — der Quick Look Hardware-Monitor "
            "zeigte nur CPU und einen Strich.\n\n"
            "Ein defektes Widget kann die anderen nicht mehr mitrei\u00dfen.\n\n"
            "**Wallpaper-Bundles neu importieren.**\n"
        ),
    },
    "2.6.0-beta.2": {
        "title_en": "What\'s new in v2.6.0-beta.2",
        "title_de": "Was ist neu in v2.6.0-beta.2",
        "body_en": (
            "**Fixed: a Quick Look overwrote Preset 1.**\n\n"
            "Every Quick Look saved the previous state into Preset slot "
            "1, replacing whatever you had saved there — and app "
            "profiles or the Ctrl+Shift+1 hotkey then loaded that "
            "instead of your preset. The previous state now has its own "
            "place: **Undo** on the confirmation, or **Undo last Quick "
            "Look** in the Quick Looks card. Presets are only ever "
            "written by you.\n\n"
            "**New Quick Look: Hardware Monitor.** CPU and GPU load as "
            "rings, GPU temperature as a bar, CPU temperature as a graph, "
            "plus clock and calendar. The sensors are found "
            "automatically on your PC; if none are available, it says "
            "why.\n\n"
            "**New: automatic sensor.** A Hardware sensor widget can "
            "follow a role (CPU temperature, GPU load, pump ...) instead "
            "of a fixed sensor.\n\n"
            "**Re-import the wallpaper bundles.**\n"
        ),
        "body_de": (
            "**Behoben: Ein Quick Look hat Preset 1 \u00fcberschrieben.**\n\n"
            "Jeder Quick Look hat den vorherigen Zustand in Preset-Slot 1 "
            "gesichert und damit ersetzt, was du dort gespeichert hattest — "
            "App-Profile und der Hotkey Strg+Umschalt+1 haben danach "
            "diesen Stand statt deines Presets geladen. Der vorherige "
            "Zustand hat jetzt einen eigenen Platz: **R\u00fcckg\u00e4ngig** "
            "direkt in der Best\u00e4tigung oder **Letzten Quick Look "
            "r\u00fcckg\u00e4ngig** in der Quick-Looks-Karte. Presets "
            "schreibst nur noch du.\n\n"
            "**Neuer Quick Look: Hardware-Monitor.** CPU- und GPU-Last "
            "als Ringe, GPU-Temperatur als Balken, CPU-Temperatur als "
            "Graph, dazu Uhr und Kalender. Die Sensoren werden auf deinem "
            "PC automatisch gefunden; gibt es keine, steht dabei, "
            "warum.\n\n"
            "**Neu: automatischer Sensor.** Ein Hardware-Sensor-Widget "
            "kann einer Rolle folgen (CPU-Temperatur, GPU-Last, Pumpe "
            "...) statt einem festen Sensor.\n\n"
            "**Wallpaper-Bundles neu importieren.**\n"
        ),
    },
    "2.6.0-beta.1": {
        "title_en": "What\'s new in v2.6.0-beta.1",
        "title_de": "Was ist neu in v2.6.0-beta.1",
        "body_en": (
            "**New: Ring, Bar and Graph looks for the sensor widgets.**\n\n"
            "CPU, RAM and Hardware sensor can now show a donut gauge "
            "with the value in the middle, a segmented bar, or a "
            "graph of the last minute. Pick one under the widget\'s "
            "gear \u2192 **Look**. Colours follow your widget theme "
            "or the glow colour. The classic look stays the default.\n\n"
            "**New: hardware sensors straight from SignalRGB.**\n\n"
            "Recent SignalRGB versions measure temperatures, loads, "
            "clocks, fans and pumps themselves. The Hardware sensor "
            "widget now lists those directly — no "
            "LibreHardwareMonitor needed.\n\n"
            "Older SignalRGB versions do not have this. **System \u2192 "
            "Sensors** shows which case you are in (update SignalRGB, "
            "switch on Monitoring, or start SignalRGB), and **Check** "
            "tests it immediately.\n\n"
            "**Fixed:** the Hardware sensor\'s sparkline was never "
            "drawn. It is now.\n\n"
            "**Re-import the wallpaper bundles.**\n"
        ),
        "body_de": (
            "**Neu: Ring, Balken und Graph f\u00fcr die Sensor-Widgets.**\n\n"
            "CPU, RAM und Hardware-Sensor k\u00f6nnen jetzt einen Ring mit "
            "dem Wert in der Mitte zeigen, einen Segment-Balken oder "
            "einen Graphen der letzten Minute. Auswahl \u00fcber das "
            "Zahnrad des Widgets \u2192 **Look**. Die Farben folgen dem "
            "Widget-Theme oder der Glow-Farbe. Der klassische Look "
            "bleibt Standard.\n\n"
            "**Neu: Hardware-Sensoren direkt aus SignalRGB.**\n\n"
            "Aktuelle SignalRGB-Versionen messen Temperaturen, Last, "
            "Takt, L\u00fcfter und Pumpen selbst. Das Hardware-Sensor-"
            "Widget listet diese jetzt direkt — ohne "
            "LibreHardwareMonitor.\n\n"
            "\u00c4ltere SignalRGB-Versionen k\u00f6nnen das nicht. **System "
            "\u2192 Sensoren** zeigt, was zu tun ist (SignalRGB "
            "aktualisieren, Monitoring einschalten oder SignalRGB "
            "starten), **Pr\u00fcfen** testet es sofort.\n\n"
            "**Behoben:** Die Sparkline des Hardware-Sensors wurde nie "
            "gezeichnet. Jetzt schon.\n\n"
            "**Wallpaper-Bundles neu importieren.**\n"
        ),
    },
    "2.5.2-beta.5": {
        "title_en": "What\'s new in v2.5.2-beta.5",
        "title_de": "Was ist neu in v2.5.2-beta.5",
        "body_en": (
            "**New: a Brightness slider for the glow.**\n\n"
            "The wallpaper never had one. *Spread* looks like it "
            "should dim the glow, but it scales the blur radius — "
            "turning it down sharpens the glow instead of "
            "dimming it.\n\n"
            "Brightness sits directly under Spread, in "
            "**Appearance → Glow**, and goes down to 10 %.\n\n"
            "Suggested for ambilight screens: a monitor used as a "
            "light source beside the one you are watching wants far "
            "less output at night than the same screen does under "
            "music. The **Ambilight** quick look now sets 70 %.\n\n"
            "**Re-import the wallpaper bundles.**\n"
        ),
        "body_de": (
            "**Neu: ein Helligkeitsregler f\u00fcr das Glow.**\n\n"
            "Den gab es bisher nicht. *Ausbreitung* sieht aus, als "
            "w\u00fcrde sie das Glow dunkler machen, sie skaliert aber "
            "den Weichzeichner-Radius — kleiner gedreht wird das "
            "Glow sch\u00e4rfer, nicht dunkler.\n\n"
            "Die Helligkeit steht direkt darunter, unter "
            "**Aussehen → Glow**, und geht bis auf 10 % "
            "herunter.\n\n"
            "Vorgeschlagen f\u00fcr Ambilight-Bildschirme: Ein Monitor, "
            "der neben dem eigentlichen Bild als Lichtquelle dient, "
            "braucht nachts deutlich weniger Leuchtkraft als "
            "derselbe Bildschirm bei Musik. Der Quick Look "
            "**Ambilight** setzt jetzt 70 %.\n\n"
            "**Wallpaper-Bundles neu importieren.**\n"
        ),
    },
    "2.5.2-beta.4": {
        "title_en": "What\'s new in v2.5.2-beta.4",
        "title_de": "Was ist neu in v2.5.2-beta.4",
        "body_en": (
            "**Fixed: clicking the background thumbnail emptied "
            "the whole Configurator.**\n\n"
            "It asked for the *Library* tab, which stopped "
            "existing when six tabs became four in v2.5.0. Cards "
            "are only shown for a tab the page knows, so an "
            "unknown one hid every card at once — with no error "
            "message to explain it.\n\n"
            "The thumbnail opens Appearance again, and an "
            "unrecognised tab now falls back instead of blanking "
            "the page.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: Ein Klick auf das Hintergrundbild hat den "
            "kompletten Konfigurator geleert.**\n\n"
            "Er wollte den Tab *Bibliothek* \u00f6ffnen — den gibt es "
            "nicht mehr, seit in v2.5.0 aus sechs Tabs vier "
            "wurden. Karten werden nur f\u00fcr bekannte Tabs "
            "eingeblendet, ein unbekannter hat also alle auf "
            "einmal versteckt. Ohne Fehlermeldung.\n\n"
            "Das Vorschaubild \u00f6ffnet wieder *Aussehen*, und ein "
            "unbekannter Tab f\u00e4llt jetzt auf die Startseite "
            "zur\u00fcck, statt die Seite leer zu lassen.\n\n"
            "**Kein Neuimport n\u00f6tig.**\n"
        ),
    },
    "2.5.2-beta.3": {
        "title_en": "What\'s new in v2.5.2-beta.3",
        "title_de": "Was ist neu in v2.5.2-beta.3",
        "body_en": (
            "**Fixed: the \"SignalRGB isn\'t sending anything\" "
            "card flashed once a second.**\n\n"
            "When the card was up, any message from the bridge "
            "cleared it — including the system-stats update sent "
            "every second whether or not SignalRGB is feeding it. "
            "Half a second later the card came back. It now stays "
            "put until real colour data arrives.\n\n"
            "**Ambilight mode looks like the switch it is.** It was "
            "a plain checkbox in a row of checkboxes, which said "
            "nothing about the fact that it turns off everything "
            "below it. It now has its own panel, an icon and a "
            "proper switch.\n\n"
            "**Re-import the wallpaper bundles.**\n"
        ),
        "body_de": (
            "**Behoben: Die Karte \"SignalRGB sendet nichts\" "
            "blinkte im Sekundentakt.**\n\n"
            "Solange die Karte zu sehen war, hat jede Nachricht der "
            "Bridge sie ausgeblendet — auch die "
            "System-Statistik, die jede Sekunde gesendet wird, ganz "
            "egal ob SignalRGB liefert. Eine halbe Sekunde sp\u00e4ter "
            "war sie wieder da. Jetzt bleibt sie stehen, bis "
            "wirklich Farbdaten ankommen.\n\n"
            "**Der Ambilight-Modus sieht jetzt aus wie der Schalter, "
            "der er ist.** Vorher war es ein schlichtes H\u00e4kchen "
            "zwischen anderen H\u00e4kchen — das hat nicht "
            "verraten, dass er alles darunter abschaltet. Jetzt mit "
            "eigenem Feld, Symbol und richtigem Schalter.\n\n"
            "**Wallpaper-Bundles neu importieren.**\n"
        ),
    },
    "2.5.2-beta.2": {
        "title_en": "What\'s new in v2.5.2-beta.2",
        "title_de": "Was ist neu in v2.5.2-beta.2",
        "body_en": (
            "**Fixed: switching away from the Ambilight look left "
            "the background black.**\n\n"
            "A Quick Look only sent the settings it names, so "
            "anything the previous look had set and the new one did "
            "not simply stayed. Only Ambilight mentions the black "
            "background, so nothing ever switched it back off.\n\n"
            "Two more settings had the same problem for the same "
            "reason: the heavy blur and the pixel effects stayed as "
            "Ambilight left them.\n\n"
            "A look now defines the complete visual state, so the "
            "result no longer depends on which look you had "
            "before. Your wallpaper, presets and performance "
            "settings are untouched, as always.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: Beim Wechsel weg vom Ambilight-Look blieb "
            "der Hintergrund schwarz.**\n\n"
            "Ein Quick Look hat nur die Einstellungen gesendet, die "
            "er selbst nennt — alles, was der vorherige Look "
            "gesetzt hatte und der neue nicht, blieb einfach "
            "stehen. Nur Ambilight nennt den schwarzen Hintergrund, "
            "also hat ihn nie wieder etwas abgeschaltet.\n\n"
            "Zwei weitere Einstellungen hatten aus demselben Grund "
            "dasselbe Problem: die starke Weichzeichnung und die "
            "Pixel-Effekte blieben so, wie Ambilight sie "
            "hinterlassen hat.\n\n"
            "Ein Look legt jetzt den vollst\u00e4ndigen visuellen "
            "Zustand fest, das Ergebnis h\u00e4ngt also nicht mehr "
            "davon ab, welcher Look vorher aktiv war. Dein "
            "Hintergrundbild, deine Voreinstellungen und die "
            "Leistungs-Einstellungen bleiben wie immer "
            "unber\u00fchrt.\n\n"
            "**Kein Neuimport n\u00f6tig.**\n"
        ),
    },
    "2.5.2-beta.1": {
        "title_en": "What\'s new in v2.5.2-beta.1",
        "title_de": "Was ist neu in v2.5.2-beta.1",
        "body_en": (
            "**New: Ambilight mode.**\n\n"
            "Turns a screen into a light source instead of a "
            "wallpaper — pure black behind the glow, no image, "
            "nothing drawn on top. Built for the side monitors of a "
            "multi-screen setup while you watch something on the "
            "main one.\n\n"
            "Find it as the first option under **Background**, or "
            "pick the new **Ambilight** quick look, which also sets "
            "a heavy blur and switches the effects off.\n\n"
            "**Grid blur now goes up to 400 px** (was 120). On a "
            "wide panel the old ceiling left the grid cells "
            "visible at their edges.\n\n"
            "Thanks to the user who described running his extra "
            "monitors as ambilights — he had been faking this "
            "with a 1\u00d71 transparent PNG.\n\n"
            "**Re-import the wallpaper bundles.**\n"
        ),
        "body_de": (
            "**Neu: Ambilight-Modus.**\n\n"
            "Macht aus einem Bildschirm eine Lichtquelle statt eines "
            "Wallpapers — reines Schwarz hinter dem Glow, kein "
            "Bild, nichts dar\u00fcber. Gedacht f\u00fcr die Nebenmonitore "
            "eines Mehrschirm-Aufbaus, w\u00e4hrend auf dem Hauptschirm "
            "etwas l\u00e4uft.\n\n"
            "Zu finden als erste Option unter **Hintergrund**, oder "
            "\u00fcber den neuen Quick Look **Ambilight**, der "
            "zus\u00e4tzlich eine starke Weichzeichnung setzt und die "
            "Effekte abschaltet.\n\n"
            "**Die Raster-Weichzeichnung geht jetzt bis 400 px** "
            "(vorher 120). Auf einem breiten Bildschirm blieben mit "
            "der alten Grenze die Kanten der Rasterzellen "
            "sichtbar.\n\n"
            "Danke an den Nutzer, der beschrieben hat, wie er seine "
            "Nebenmonitore als Ambilight nutzt — er hatte sich "
            "bisher mit einem 1\u00d71 transparenten PNG "
            "beholfen.\n\n"
            "**Wallpaper-Bundles neu importieren.**\n"
        ),
    },
    "2.5.1": {
        "title_en": "What\'s new in v2.5.1",
        "title_de": "Was ist neu in v2.5.1",
        "body_en": (
            "**Fixed: \"SignalRGB isn\'t sending anything\" appeared "
            "while a game was running.**\n\n"
            "The wallpaper says so when the bridge is connected but "
            "no colours arrive for 15 seconds — normally that means "
            "the *Desktop Wallpaper* device is not on SignalRGB\'s "
            "canvas.\n\n"
            "A fullscreen app that is **not** in the foreground "
            "produced the same silence for a completely different "
            "reason, and the card blamed a correct setup — on the "
            "desktop, where there is no close button.\n\n"
            "The bridge now tells the wallpaper when a fullscreen "
            "app is running on any monitor, and the card stays "
            "quiet. **Nothing about pausing changed:** the wallpaper "
            "keeps rendering exactly as before.\n"
        ),
        "body_de": (
            "**Behoben: \"SignalRGB sendet nichts\" erschien, "
            "w\u00e4hrend ein Spiel lief.**\n\n"
            "Das Wallpaper meldet das, wenn die Bridge verbunden ist, "
            "aber 15 Sekunden lang keine Farben ankommen — "
            "normalerweise hei\u00dft das, dass das Ger\u00e4t *Desktop "
            "Wallpaper* nicht auf der SignalRGB-Canvas liegt.\n\n"
            "Eine Vollbild-Anwendung, die **nicht** im Vordergrund "
            "ist, erzeugte dieselbe Stille aus einem ganz anderen "
            "Grund — und die Karte beschuldigte eine korrekte "
            "Einrichtung. Auf dem Desktop, wo es keinen "
            "Schlie\u00dfen-Knopf gibt.\n\n"
            "Die Bridge meldet dem Wallpaper jetzt, wenn auf "
            "irgendeinem Monitor eine Vollbild-Anwendung l\u00e4uft, und "
            "die Karte bleibt still. **Am Pausieren \u00e4ndert sich "
            "nichts:** das Wallpaper l\u00e4uft genau wie bisher weiter.\n"
        ),
    },
    "2.5.0": {
        "title_en": "What\'s new in v2.5.0",
        "title_de": "Was ist neu in v2.5.0",
        "body_en": (
            "**The Configurator has been reorganised.**\n\n"
            "Six tabs became four, named after what you want to do: "
            "**Appearance**, **Content**, **Connections**, "
            "**System**. The settings most people never touch now "
            "sit behind *More settings* — 16 controls at a glance "
            "instead of 32.\n\n"
            "**Nothing was removed.** Your presets, profiles and "
            "Quick Looks are unchanged.\n\n"
            "**New:**\n"
            "- A **first-run setup** that walks you through picking "
            "a look and a background\n"
            "- **Language picker** (Automatic / English / Deutsch), "
            "applied immediately\n"
            "- **Reset all screen settings**, with a backup saved "
            "first\n"
            "- A **status banner** naming the setup step that is "
            "still missing\n"
            "- Sliders for **pill height and width**, previously "
            "tray-only\n\n"
            "**Water ripple and Liquid Distortion** run on a new "
            "render path — they now work in Wallpaper Engine too.\n\n"
            "**Fixed, among others:** Aurora and Plasma were "
            "effectively invisible \u00b7 Waves stopped partway across "
            "the desktop \u00b7 tinted gradients lost their colour \u00b7 "
            "the glow grid only responded on one of two monitors \u00b7 "
            "the update check ranked beta 9 above beta 10.\n\n"
            "**Re-import the wallpaper bundles** — the wallpaper "
            "itself changed. In Lively, remove the wallpaper and "
            "import the new zip; in Wallpaper Engine, re-subscribe "
            "or re-import.\n"
        ),
        "body_de": (
            "**Der Konfigurator wurde neu geordnet.**\n\n"
            "Aus sechs Tabs sind vier geworden, benannt nach dem, "
            "was du vorhast: **Aussehen**, **Inhalte**, "
            "**Verbindungen**, **System**. Die Einstellungen, die "
            "die meisten nie anfassen, liegen jetzt hinter *Mehr "
            "Einstellungen* — 16 Regler auf den ersten Blick statt "
            "32.\n\n"
            "**Es wurde nichts entfernt.** Deine Voreinstellungen, "
            "Profile und Quick Looks bleiben unver\u00e4ndert.\n\n"
            "**Neu dabei:**\n"
            "- Eine **Ersteinrichtung**, die durch Look und "
            "Hintergrund f\u00fchrt\n"
            "- **Sprachauswahl** (Automatisch / English / Deutsch), "
            "wirkt sofort\n"
            "- **Alle Bildschirm-Einstellungen zur\u00fccksetzen**, mit "
            "automatischer Sicherung vorher\n"
            "- Ein **Status-Banner**, das den fehlenden "
            "Einrichtungsschritt benennt\n"
            "- Regler f\u00fcr **Pillen-H\u00f6he und -Breite**, vorher nur "
            "im Tray\n\n"
            "**Wasserwelle und Fl\u00fcssige Verzerrung** laufen \u00fcber "
            "einen neuen Renderpfad — sie funktionieren damit auch "
            "in Wallpaper Engine.\n\n"
            "**Behoben, unter anderem:** Aurora und Plasma waren "
            "praktisch unsichtbar \u00b7 Wellen liefen nicht \u00fcber den "
            "ganzen Desktop \u00b7 get\u00f6nte Verl\u00e4ufe verloren ihre Farbe "
            "\u00b7 das Glow-Raster reagierte nur auf einem von zwei "
            "Monitoren \u00b7 die Update-Pr\u00fcfung hielt Beta 9 f\u00fcr neuer "
            "als Beta 10.\n\n"
            "**Wallpaper-Bundles neu importieren** — das Wallpaper "
            "selbst hat sich ge\u00e4ndert. In Lively das Wallpaper "
            "entfernen und die neue Zip importieren; in Wallpaper "
            "Engine neu abonnieren bzw. neu importieren.\n"
        ),
    },
    "2.4.4-beta.36": {
        "title_en": "What\'s new in v2.4.4-beta.36",
        "title_de": "Was ist neu in v2.4.4-beta.36",
        "body_en": (
            "**The versions row now reads as a status.**\n\n"
            "A green check when everything is current, an amber dot "
            "with a short note when the running wallpaper is behind, "
            "and a grey dash when no wallpaper is connected.\n\n"
            "Before it was two version numbers in the same grey, "
            "leaving you to compare them yourself to find out "
            "whether anything needed doing.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Die Versionszeile ist jetzt eine Statusanzeige.**\n\n"
            "Grüner Haken, wenn alles aktuell ist. Gelber Punkt mit "
            "kurzem Hinweis, wenn das laufende Wallpaper älter ist. "
            "Grauer Strich, wenn gerade kein Wallpaper verbunden "
            "ist.\n\n"
            "Vorher standen dort zwei Versionsnummern in derselben "
            "grauen Farbe — du musstest selbst vergleichen, um zu "
            "sehen, ob etwas zu tun ist.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.35": {
        "title_en": "What\'s new in v2.4.4-beta.35",
        "title_de": "Was ist neu in v2.4.4-beta.35",
        "body_en": (
            "**Fixed: the version line stated something it had not "
            "checked.**\n\n"
            "It printed the bundle version this bridge *ships*, not "
            "the one actually running on your desktop. On a machine "
            "where the bundle was never re-imported those are "
            "different, and the line showed the wrong one.\n\n"
            "It now reports what the running wallpaper reports, or "
            "says plainly that no wallpaper is connected. It also "
            "sits in the card properly instead of floating between "
            "the description and the first setting.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: Die Versionszeile behauptete etwas, das sie "
            "nicht geprüft hatte.**\n\n"
            "Angezeigt wurde die Bundle-Version, die diese Bridge "
            "*mitbringt* — nicht die, die tatsächlich auf deinem "
            "Desktop läuft. Wenn das Bundle nie neu importiert wurde, "
            "sind das zwei verschiedene Dinge, und die Zeile zeigte "
            "das falsche.\n\n"
            "Jetzt steht dort, was das laufende Wallpaper meldet — "
            "oder im Klartext, dass gerade keins verbunden ist. "
            "Außerdem sitzt die Zeile jetzt sauber in der Karte, "
            "statt zwischen Beschreibung und erster Einstellung zu "
            "hängen.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.34": {
        "title_en": "What\'s new in v2.4.4-beta.34",
        "title_de": "Was ist neu in v2.4.4-beta.34",
        "body_en": (
            "**The System tab now shows both versions.**\n\n"
            "Bridge and wallpaper bundle, on one line, always — not "
            "only when they disagree. Since the two are allowed to "
            "differ on purpose, \"which am I actually running?\" "
            "needed an answer that is not the tray's About "
            "dialog.\n\n"
            "If a running wallpaper is behind the bundle the bridge "
            "ships, a second line says so — in amber, not red: it "
            "keeps working.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Der System-Tab zeigt jetzt beide Versionen.**\n\n"
            "Bridge und Wallpaper-Bundle in einer Zeile, dauerhaft — "
            "nicht nur bei Abweichung. Da beide bewusst "
            "auseinanderlaufen dürfen, brauchte \"was läuft bei mir "
            "eigentlich?\" eine Antwort, die nicht der Über-Dialog "
            "im Tray ist.\n\n"
            "Ist ein laufendes Wallpaper älter als das Bundle der "
            "Bridge, steht das in einer zweiten Zeile — in Gelb, "
            "nicht Rot: es funktioniert weiter.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.33": {
        "title_en": "What\'s new in v2.4.4-beta.33",
        "title_de": "Was ist neu in v2.4.4-beta.33",
        "body_en": (
            "**An older wallpaper keeps working, without a banner on "
            "your desktop.**\n\n"
            "Until now every wallpaper update put an \"out of date\" "
            "notice on the wallpaper itself — even when the "
            "installed one worked perfectly and only lacked a new "
            "effect. There is no way to close a notice on your "
            "desktop.\n\n"
            "Now it only appears when the installed wallpaper is "
            "genuinely too old to work. Otherwise you get a line in "
            "the System tab telling you a newer bundle exists, and "
            "the desktop stays clean.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Ein älteres Wallpaper läuft weiter — ohne Hinweis "
            "auf dem Desktop.**\n\n"
            "Bisher setzte jede Wallpaper-Aktualisierung einen "
            "\"veraltet\"-Hinweis auf das Wallpaper selbst — auch "
            "dann, wenn das installierte einwandfrei lief und nur "
            "einen neuen Effekt nicht kannte. Einen Hinweis auf dem "
            "Desktop kann man nicht wegklicken.\n\n"
            "Jetzt erscheint er nur noch, wenn das installierte "
            "Wallpaper wirklich zu alt zum Funktionieren ist. "
            "Ansonsten steht im System-Tab eine Zeile, dass ein "
            "neueres Bundle vorliegt — der Desktop bleibt sauber.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.32": {
        "title_en": "What\'s new in v2.4.4-beta.32",
        "title_de": "Was ist neu in v2.4.4-beta.32",
        "body_en": (
            "**Fixed: card headings slid over the navigation while "
            "scrolling.**\n\n"
            "The previous release fixed half of this — the section "
            "list on the left was see-through. The other half was the "
            "card headings themselves, which were drawn above both "
            "the screen tabs and the top bar.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: Karten-Überschriften schoben sich beim "
            "Scrollen über die Navigation.**\n\n"
            "Die vorige Version hat davon nur die Hälfte behoben — "
            "die durchsichtige Bereichsliste links. Die andere Hälfte "
            "waren die Karten-Überschriften selbst, die über den "
            "Bildschirm-Tabs und der Kopfzeile gezeichnet wurden.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.31": {
        "title_en": "What\'s new in v2.4.4-beta.31",
        "title_de": "Was ist neu in v2.4.4-beta.31",
        "body_en": (
            "**Connections is sorted by direction now.**\n\n"
            "*Colour source per screen* decides what the wallpaper "
            "follows, but it sat third of seven collapsed blocks, "
            "between two OpenRGB sections — an input in the middle "
            "of the outputs, with nothing saying so.\n\n"
            "The tab now has three headings: **where the colour comes "
            "from**, **where the colour goes**, and **other**. The "
            "source is the first thing on the tab; nothing was "
            "removed or renamed.\n\n"
            "**Also fixed: card headings scrolled over the "
            "navigation.** The section list on the left was "
            "see-through, so cards slid across it ' + D + ' and across the "
            "screen tabs and the top bar ' + D + ' while scrolling.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Verbindungen ist jetzt nach Richtung sortiert.**\n\n"
            "*Farbquelle pro Bildschirm* entscheidet, wonach sich das "
            "Wallpaper richtet — stand aber als dritter von sieben "
            "Abschnitten zwischen zwei OpenRGB-Blöcken. Ein Eingang "
            "mitten unter den Ausgängen, ohne dass etwas darauf "
            "hinwies.\n\n"
            "Der Tab hat jetzt drei Überschriften: **Woher die Farbe "
            "kommt**, **Wohin die Farbe geht** und **Sonstiges**. Die "
            "Quelle steht ganz oben; entfernt oder umbenannt wurde "
            "nichts.\n\n"
            "**Außerdem behoben: Karten-Überschriften schoben sich "
            "beim Scrollen über die Navigation.** Die Bereichsliste "
            "links war durchsichtig, dadurch wanderten Karten darüber "
            "hinweg ' + D + ' und ebenso über die Bildschirm-Tabs und die "
            "Kopfzeile.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.30": {
        "title_en": "What\'s new in v2.4.4-beta.30",
        "title_de": "Was ist neu in v2.4.4-beta.30",
        "body_en": (
            "**Fixed: water ripple and Liquid Distortion made the "
            "background brighter while animating.**\n\n"
            "Only visible with a background that has transparent or "
            "soft-edged areas — those parts were drawn at up to twice "
            "their real brightness for as long as the effect ran. A "
            "fully opaque photo never showed it, which is why it took "
            "a while to pin down.\n\n"
            "The overlay was mixing transparency into the picture "
            "twice over. It now composites the same way the rest of "
            "the page does.\n\n"
            "**Re-import needed** — the wallpaper itself changed.\n"
        ),
        "body_de": (
            "**Behoben: Wasserwelle und Flüssige Verzerrung machten "
            "den Hintergrund während der Animation heller.**\n\n"
            "Sichtbar nur bei Hintergründen mit transparenten oder "
            "weich auslaufenden Bereichen — diese Stellen wurden bis "
            "zu doppelt so hell gezeichnet, solange der Effekt lief. "
            "Bei einem vollständig deckenden Foto trat es nie auf, "
            "deshalb hat es gedauert, es einzugrenzen.\n\n"
            "Die Overlay-Ebene hat die Transparenz doppelt "
            "eingerechnet. Sie mischt sich jetzt genauso wie der Rest "
            "der Seite.\n\n"
            "**Neuimport nötig** — das Wallpaper selbst hat sich "
            "geändert.\n"
        ),
    },
    "2.4.4-beta.29": {
        "title_en": "What\'s new in v2.4.4-beta.29",
        "title_de": "Was ist neu in v2.4.4-beta.29",
        "body_en": (
            "**Diagnostics for the water-ripple brightness "
            "difference.**\n\n"
            "On a two-screen setup one screen can end up drawing "
            "water and Liquid Distortion through the older fallback "
            "path, which looks brighter during the animation. The log "
            "showed that it happens but not why: the background "
            "texture never loaded, and three different failures look "
            "identical from outside the browser.\n\n"
            "They are now counted separately, so the next log says "
            "which one it is instead of leaving it to guesswork.\n\n"
            "**Re-import needed** — the wallpaper itself changed. In "
            "Lively, remove the wallpaper and import the new zip; in "
            "Wallpaper Engine, re-subscribe or re-import.\n"
        ),
        "body_de": (
            "**Diagnose für den Helligkeitsunterschied bei der "
            "Wasserwelle.**\n\n"
            "Bei zwei Bildschirmen kann einer die Wasserwelle und die "
            "Flüssige Verzerrung über den älteren Ersatzpfad "
            "zeichnen — der sieht während der Animation heller aus. "
            "Das Log zeigte bisher nur, dass es passiert, nicht warum: "
            "Die Hintergrund-Textur wurde nicht geladen, und drei "
            "verschiedene Ursachen sehen von außen gleich aus.\n\n"
            "Sie werden jetzt getrennt gezählt. Das nächste Log sagt "
            "also, welche es ist, statt Raten zu erfordern.\n\n"
            "**Neuimport nötig** — das Wallpaper selbst hat sich "
            "geändert. In Lively das Wallpaper entfernen und die neue "
            "Zip importieren; in Wallpaper Engine neu abonnieren bzw. "
            "neu importieren.\n"
        ),
    },
    "2.4.4-beta.28": {
        "title_en": "What\'s new in v2.4.4-beta.28",
        "title_de": "Was ist neu in v2.4.4-beta.28",
        "body_en": (
            "**Fixed: the fullscreen check missed by one pixel.**\n\n"
            "beta.27 started looking for a fullscreen app on every "
            "monitor, but required the window to match the screen "
            "exactly. A fullscreen browser video is 2560x1439 on a "
            "2560x1440 monitor, so it was never recognised and the "
            "setup banner still appeared.\n\n"
            "A few pixels of slack are allowed now. Two things that "
            "are always full-screen — the NVIDIA overlay and a "
            "Windows input surface — are filtered out, so the check "
            "does not simply stay on forever.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: Die Vollbild-Erkennung scheiterte an einem "
            "Pixel.**\n\n"
            "Beta 27 sucht auf jedem Monitor nach einer "
            "Vollbild-Anwendung, verlangte aber exakte Überdeckung "
            "des Bildschirms. Ein Vollbild-Video im Browser ist auf "
            "einem 2560x1440-Monitor 2560x1439 groß — es wurde "
            "also nie erkannt, und das Setup-Banner erschien "
            "weiterhin.\n\n"
            "Jetzt sind ein paar Pixel Toleranz erlaubt. Zwei Fenster, "
            "die dauerhaft bildschirmfüllend sind — das "
            "NVIDIA-Overlay und eine Windows-Eingabefläche — werden "
            "ausgefiltert, damit die Erkennung nicht einfach "
            "dauerhaft anschlägt.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.27": {
        "title_en": "What\'s new in v2.4.4-beta.27",
        "title_de": "Was ist neu in v2.4.4-beta.27",
        "body_en": (
            "**Fixed: the setup banner appeared while a game ran on "
            "the other monitor.**\n\n"
            "Lively closes the wallpaper on whichever screen a "
            "fullscreen app covers. If you then click over to a "
            "window on your other monitor, that screen still has no "
            "wallpaper page — and the banner announced it as a "
            "setup problem.\n\n"
            "The bridge now notices a fullscreen app on any monitor, "
            "not only the focused one, and holds the banner back "
            "while one is open. A missing plugin or a closed "
            "SignalRGB is still reported.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: Das Setup-Banner erschien, während auf dem "
            "anderen Monitor ein Spiel lief.**\n\n"
            "Lively schließt das Wallpaper auf dem Bildschirm, den "
            "eine Vollbild-Anwendung bedeckt. Klickst du dann auf ein "
            "Fenster auf deinem anderen Monitor, hat dieser Bildschirm "
            "weiterhin keine Wallpaper-Seite — und das Banner meldete "
            "das als Einrichtungsproblem.\n\n"
            "Die Bridge erkennt eine Vollbild-Anwendung jetzt auf "
            "jedem Monitor, nicht nur auf dem gerade aktiven, und "
            "hält das Banner so lange zurück. Ein fehlendes Plugin "
            "oder ein geschlossenes SignalRGB wird weiterhin "
            "gemeldet.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.26": {
        "title_en": "What\'s new in v2.4.4-beta.26",
        "title_de": "Was ist neu in v2.4.4-beta.26",
        "body_en": (
            "**Fixed: the setup banner still appeared on a working "
            "install.**\n\n"
            "The check for \"is a wallpaper running on every "
            "screen?\" counted every open connection, and the "
            "Configurator itself is one of them. With the "
            "Configurator on one monitor, the other looked short of a "
            "page until its wallpaper had connected — which is why "
            "the banner appeared and then cleared itself a minute "
            "later.\n\n"
            "It now counts wallpaper pages only. A screen that really "
            "has no wallpaper is still reported.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: Das Setup-Banner erschien weiterhin bei "
            "funktionierender Einrichtung.**\n\n"
            "Die Prüfung \"Läuft auf jedem Bildschirm ein "
            "Wallpaper?\" zählte jede offene Verbindung mit — und der "
            "Konfigurator ist selbst eine davon. Mit dem Konfigurator "
            "auf einem Monitor fehlte dem anderen scheinbar eine "
            "Seite, bis dessen Wallpaper verbunden war. Genau deshalb "
            "erschien das Banner und verschwand eine Minute später "
            "von selbst.\n\n"
            "Gezählt werden jetzt nur noch Wallpaper-Seiten. Ein "
            "Bildschirm, auf dem wirklich keins läuft, wird "
            "weiterhin gemeldet.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.25": {
        "title_en": "What\'s new in v2.4.4-beta.25",
        "title_de": "Was ist neu in v2.4.4-beta.25",
        "body_en": (
            "**Fixed: the setup banner flashed on every "
            "Configurator start.**\n\n"
            "The first check ran before the wallpaper pages had "
            "finished connecting, so for a moment it looked like no "
            "wallpaper was running — and the red banner appeared "
            "briefly even on a perfectly working setup.\n\n"
            "A problem now has to still be there on the following "
            "check before anything is shown. Real problems still "
            "appear within a couple of seconds, and a fixed setup "
            "clears the banner immediately.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: Das Setup-Banner blitzte bei jedem Start "
            "des Konfigurators kurz auf.**\n\n"
            "Die erste Pr\u00fcfung lief, bevor die Wallpaper-Seiten "
            "ihre Verbindung aufgebaut hatten. Einen Moment lang sah "
            "es deshalb so aus, als liefe kein Wallpaper — und das "
            "rote Banner erschien kurz, auch wenn alles korrekt "
            "eingerichtet war.\n\n"
            "Ein Problem muss jetzt bei der n\u00e4chsten Pr\u00fcfung noch "
            "bestehen, bevor etwas angezeigt wird. Echte Probleme "
            "erscheinen weiterhin innerhalb von ein paar Sekunden, "
            "und sobald die Einrichtung stimmt, verschwindet das "
            "Banner sofort.\n\n"
            "**Kein Neuimport n\u00f6tig.**\n"
        ),
    },
    "2.4.4-beta.24": {
        "title_en": "What\'s new in v2.4.4-beta.24",
        "title_de": "Was ist neu in v2.4.4-beta.24",
        "body_en": (
            "**Fixed: a false \"Setup isn\\\'t finished yet\" while a "
            "game was running.**\n\n"
            "Lively closes the wallpaper page when a fullscreen app "
            "takes over — that is the auto-pause working. The setup "
            "banner read the missing page as \"no wallpaper is "
            "running on at least one screen\" and turned red on a "
            "perfectly configured install, for as long as the game "
            "was open.\n\n"
            "The two checks that depend on a live page are now "
            "suspended while the wallpaper is paused. A missing "
            "plugin or a closed SignalRGB is still reported, "
            "because a pause says nothing about either.\n\n"
            "**Also: the screen tabs stay visible when you "
            "scroll.** They lost that when they moved into the page "
            "in the previous release.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: fälschliches \"Einrichtung noch nicht "
            "abgeschlossen\" während ein Spiel lief.**\n\n"
            "Lively schließt die Wallpaper-Seite, sobald eine "
            "Vollbild-Anwendung übernimmt — genau so soll die "
            "Auto-Pause funktionieren. Das Setup-Banner deutete die "
            "fehlende Seite als \"Auf mindestens einem Bildschirm "
            "läuft kein Wallpaper\" und wurde bei einer völlig "
            "korrekten Installation rot, solange das Spiel offen "
            "war.\n\n"
            "Die beiden Prüfungen, die eine laufende Seite "
            "voraussetzen, ruhen jetzt während der Pause. Ein "
            "fehlendes Plugin oder ein geschlossenes SignalRGB wird "
            "weiterhin gemeldet — darüber sagt eine Pause nichts "
            "aus.\n\n"
            "**Außerdem: Die Bildschirm-Tabs bleiben beim Scrollen "
            "sichtbar.** Das ging beim Umzug in die Seite in der "
            "vorigen Version verloren.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.23": {
        "title_en": "What\'s new in v2.4.4-beta.23",
        "title_de": "Was ist neu in v2.4.4-beta.23",
        "body_en": (
            "**The screen picker moved.**\n\n"
            "It now sits inside the page, under the section list "
            "and above the cards it applies to — so you pick a "
            "section first, then a screen.\n\n"
            "The previous release hid the screen tabs on System and "
            "Connections, because neither is per-screen. That "
            "papered over the problem: a row that appears and "
            "disappears looks broken. With the picker where it "
            "belongs, those two sections simply do not have one.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Die Bildschirm-Auswahl ist umgezogen.**\n\n"
            "Sie steht jetzt innerhalb der Seite, unter der "
            "Bereichsliste und über den Karten, für die sie gilt — "
            "du wählst also erst den Bereich, dann den Bildschirm.\n\n"
            "Die vorige Version hat die Bildschirm-Leiste bei "
            "System und Verbindungen nur ausgeblendet, weil beide "
            "nicht bildschirmabhängig sind. Das hat das Problem "
            "übertüncht: Eine Leiste, die mal da ist und mal nicht, "
            "wirkt kaputt. An der richtigen Stelle haben diese "
            "beiden Bereiche schlicht keine.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.22": {
        "title_en": "What\'s new in v2.4.4-beta.22",
        "title_de": "Was ist neu in v2.4.4-beta.22",
        "body_en": (
            "**Fixed: System and Connections sat under a screen "
            "picker they have nothing to do with.**\n\n"
            "Both tabs are app-wide to the last control — the "
            "language, update checks, OpenRGB, sACN, MQTT and the "
            "API token are one setting each for the whole "
            "program. Showing *Screen 1 / Screen 2* above them "
            "implied screen 2 had its own, and that picking the "
            "right screen first mattered.\n\n"
            "The screen tabs are now hidden on those two, replaced "
            "by a line saying the settings are app-wide.\n\n"
            "**Also fixed: the widget layout preview** was never "
            "re-rendered when switching to the Content tab, so it "
            "could stay blank until something else nudged it. "
            "Left over from the tab rename in beta.16.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: System und Verbindungen standen unter einer "
            "Bildschirm-Auswahl, mit der sie nichts zu tun "
            "haben.**\n\n"
            "Beide Tabs gelten bis zum letzten Regler für die ganze "
            "Anwendung — Sprache, Update-Prüfung, OpenRGB, sACN, "
            "MQTT und der API-Token sind jeweils eine einzige "
            "Einstellung. Die Anzeige *Bildschirm 1 / Bildschirm 2* "
            "darüber suggerierte, Bildschirm 2 hätte eigene Werte "
            "und man müsse vorher den richtigen auswählen.\n\n"
            "Die Bildschirm-Leiste wird dort jetzt ausgeblendet und "
            "durch einen Hinweis ersetzt.\n\n"
            "**Außerdem behoben: die Widget-Layout-Vorschau** wurde "
            "beim Wechsel auf den Inhalte-Tab nie neu gezeichnet und "
            "konnte leer bleiben. Ein Überbleibsel der "
            "Tab-Umbenennung aus Beta 16.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.21": {
        "title_en": "What\'s new in v2.4.4-beta.21",
        "title_de": "Was ist neu in v2.4.4-beta.21",
        "body_en": (
            "**New: Reset all screen settings.**\n\n"
            "System tab, at the bottom. Puts background, glow, "
            "effects and widgets back to defaults on every screen "
            "at once — the way out when a setup has been fiddled "
            "with beyond repair.\n\n"
            "**It keeps the things that are laborious to "
            "recreate:** your preset slots, per-app profiles, the "
            "image library, and every option in the System tab "
            "itself (language, updates, OpenRGB, sACN, MQTT).\n\n"
            "A copy of your configuration is saved next to it "
            "first, named config.before-reset-<date>.json, so a "
            "misclick is recoverable.\n\n"
            "Resetting a single screen is still available from that "
            "screen's own card.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Neu: Alle Bildschirm-Einstellungen zurücksetzen.**\n\n"
            "Im System-Tab ganz unten. Setzt Hintergrund, Glow, "
            "Effekte und Widgets auf allen Bildschirmen auf einmal "
            "zurück — der Ausweg, wenn eine Konfiguration "
            "verbastelt ist.\n\n"
            "**Erhalten bleibt, was mühsam wiederherzustellen "
            "wäre:** deine Voreinstellungs-Slots, App-Profile, die "
            "Bildbibliothek und alle Optionen im System-Tab selbst "
            "(Sprache, Updates, OpenRGB, sACN, MQTT).\n\n"
            "Vorher wird eine Kopie deiner Konfiguration daneben "
            "abgelegt, benannt config.before-reset-<Datum>.json — "
            "ein Fehlklick lässt sich also rückgängig machen.\n\n"
            "Einen einzelnen Bildschirm zurückzusetzen geht "
            "weiterhin über dessen eigene Karte.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.20": {
        "title_en": "What\'s new in v2.4.4-beta.20",
        "title_de": "Was ist neu in v2.4.4-beta.20",
        "body_en": (
            "**Fixed: per-screen lists only ever showed one "
            "screen.**\n\n"
            "With two or more screens, *Colour source per screen*, "
            "the sACN universe list and the OpenRGB source picker "
            "each showed a single row — so the second screen could "
            "not be configured at all.\n\n"
            "All four read the screen count from the wrong place "
            "and quietly fell back to 1. Nothing errored, which is "
            "why it lasted several releases: one row looks like a "
            "deliberate default rather than a wrong answer.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: Pro-Bildschirm-Listen zeigten immer nur "
            "einen Bildschirm.**\n\n"
            "Bei zwei oder mehr Bildschirmen zeigten *Farbquelle pro "
            "Bildschirm*, die sACN-Universen und die "
            "OpenRGB-Quellenauswahl jeweils nur eine Zeile — der "
            "zweite Bildschirm ließ sich dort also gar nicht "
            "einstellen.\n\n"
            "Alle vier lasen die Bildschirmanzahl an der falschen "
            "Stelle und fielen still auf 1 zurück. Es gab keinen "
            "Fehler — deshalb blieb es über mehrere Versionen "
            "unbemerkt: Eine Zeile sieht wie eine gewollte "
            "Voreinstellung aus, nicht wie ein falsches Ergebnis.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.19": {
        "title_en": "What\'s new in v2.4.4-beta.19",
        "title_de": "Was ist neu in v2.4.4-beta.19",
        "body_en": (
            "**New: you can pick the language.**\n\n"
            "System tab, right at the top: *Automatic*, English or "
            "Deutsch. Automatic follows your Windows language, "
            "which is what happened before — there was simply no "
            "way to override it.\n\n"
            "The change applies immediately. No restart.\n\n"
            "Everything else was already in place: the setting has "
            "been in the config file for many versions and both "
            "translations were complete. The only missing piece was "
            "a control to write it, so choosing a language meant "
            "editing config.json by hand.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Neu: Du kannst die Sprache auswählen.**\n\n"
            "Im System-Tab ganz oben: *Automatisch*, English oder "
            "Deutsch. Automatisch richtet sich nach deiner "
            "Windows-Sprache — genau das passierte auch vorher "
            "schon, nur ließ es sich nicht ändern.\n\n"
            "Die Änderung wirkt sofort. Kein Neustart nötig.\n\n"
            "Alles Übrige war längst vorhanden: Die Einstellung "
            "steht seit vielen Versionen in der Konfigurationsdatei, "
            "und beide Übersetzungen sind vollständig. Es fehlte nur "
            "die Bedienmöglichkeit — die Sprache zu wechseln hieß "
            "bisher, config.json von Hand zu bearbeiten.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.18": {
        "title_en": "What\'s new in v2.4.4-beta.18",
        "title_de": "Was ist neu in v2.4.4-beta.18",
        "body_en": (
            "**Fixed: the four tab names stayed English.**\n\n"
            "On a German UI the navigation still read Appearance, "
            "Content, Connections, System while everything around "
            "it was translated.\n\n"
            "The tab labels were written once when the navigation "
            "was built, before the language was known, and were "
            "never refreshed afterwards. The bug is older than the "
            "redesign — it simply could not be seen while the tabs "
            "were called Look, Widgets and System, which are spelled "
            "the same in German.\n\n"
            "**Also: two German texts that were half-translated** "
            "have been rewritten — the Quick Looks description and "
            "the screen-layout hint.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: Die vier Tab-Namen blieben englisch.**\n\n"
            "Bei deutscher Oberfläche stand in der Navigation "
            "weiterhin Appearance, Content, Connections, System, "
            "während drumherum alles übersetzt war.\n\n"
            "Die Beschriftungen wurden einmalig beim Aufbau der "
            "Navigation gesetzt — bevor die Sprache feststand — und "
            "danach nie wieder aktualisiert. Der Fehler ist älter als "
            "der Umbau: Solange die Tabs Look, Widgets und System "
            "hießen, fiel er nicht auf, weil sich diese Wörter im "
            "Deutschen nicht unterscheiden.\n\n"
            "**Außerdem: zwei halb übersetzte deutsche Texte** wurden "
            "neu formuliert — die Beschreibung der Quick Looks und "
            "der Hinweis zum Bildschirm-Layout.\n\n"
            "**Kein Neuimport nötig.**\n"
        ),
    },
    "2.4.4-beta.17": {
        "title_en": "What\'s new in v2.4.4-beta.17",
        "title_de": "Was ist neu in v2.4.4-beta.17",
        "body_en": (
            "**Fixed: an empty box under the System card.**\n\n"
            "Reorganising the Configurator in beta.16 cut through "
            "the middle of a collapsible section, which left the "
            "browser rendering an empty expandable strip with "
            "nothing in it.\n\n"
            "The OpenRGB block it belonged to is back where it "
            "should be, under Connections.\n\n"
            "**No re-import needed.**\n"
        ),
        "body_de": (
            "**Behoben: ein leerer Kasten unter der System-Karte.**\n\n"
            "Beim Umbau des Konfigurators in Beta 16 verlief der "
            "Schnitt mitten durch einen aufklappbaren Abschnitt. "
            "\u00dcbrig blieb ein leerer Aufklapp-Streifen ohne Inhalt.\n\n"
            "Der zugeh\u00f6rige OpenRGB-Block steht wieder dort, wo er "
            "hingeh\u00f6rt: unter Verbindungen.\n\n"
            "**Kein Neuimport n\u00f6tig.**\n"
        ),
    },
    "2.4.4-beta.16": {
        "title_en": "What\'s new in v2.4.4-beta.16",
        "title_de": "Was ist neu in v2.4.4-beta.16",
        "body_en": (
            "**The Configurator has been reorganised.**\n\n"
            "Six tabs named after the machinery — Look, Library, "
            "Effects, Widgets, Integrations, System — have become "
            "four named after what you want to do: **Appearance**, "
            "**Content**, **Connections**, **System**.\n\n"
            "**Nothing was removed.** Every setting is still there "
            "and your saved presets, profiles and Quick Looks are "
            "unchanged. Settings most people never touch now sit "
            "behind a *More settings* link inside each card, which "
            "stays open once you open it.\n\n"
            "**New: a first-run setup.** On a fresh install the "
            "Configurator now walks you through picking a look and a "
            "background, so you end up with a working wallpaper "
            "instead of an explained blank screen. The old tour is "
            "still there — the *Tour* button in the header.\n\n"
            "**Fixed: pill height and width were missing.** Both "
            "have worked for a long time and were adjustable from "
            "the tray, but the Configurator never had sliders for "
            "them. They are in the Glow card under *More settings*.\n\n"
            "**Fixed: a dead step in the tour**, which pointed at a "
            "card in a tab that never showed it.\n\n"
            "**No re-import needed** — the wallpaper itself is "
            "unchanged since beta.15.\n"
        ),
        "body_de": (
            "**Der Konfigurator wurde neu geordnet.**\n\n"
            "Aus sechs Tabs, die nach der Technik benannt waren — "
            "Look, Bibliothek, Effekte, Widgets, Integrationen, "
            "System — sind vier geworden, die danach benannt sind, "
            "was du vorhast: **Aussehen**, **Inhalte**, "
            "**Verbindungen**, **System**.\n\n"
            "**Es wurde nichts entfernt.** Alle Einstellungen sind "
            "weiterhin da, und deine gespeicherten Voreinstellungen, "
            "Profile und Quick Looks bleiben unver\u00e4ndert. Was die "
            "meisten nie anfassen, liegt jetzt hinter einem Link "
            "*Mehr Einstellungen* in der jeweiligen Karte — einmal "
            "ge\u00f6ffnet, bleibt er offen.\n\n"
            "**Neu: eine Ersteinrichtung.** Bei einer frischen "
            "Installation f\u00fchrt dich der Konfigurator jetzt durch die "
            "Wahl eines Looks und eines Hintergrunds. Am Ende hast du "
            "ein fertiges Wallpaper statt eines erkl\u00e4rten schwarzen "
            "Bildschirms. Die alte Tour gibt es weiterhin — \u00fcber den "
            "*Tour*-Knopf oben.\n\n"
            "**Behoben: Pillen-H\u00f6he und -Breite fehlten.** Beide "
            "funktionieren seit Langem und waren \u00fcber das Tray "
            "einstellbar, aber im Konfigurator gab es keine Regler "
            "daf\u00fcr. Sie stehen jetzt in der Glow-Karte unter *Mehr "
            "Einstellungen*.\n\n"
            "**Behoben: ein toter Schritt in der Tour**, der auf eine "
            "Karte zeigte, die der gew\u00e4hlte Tab nie anzeigt.\n\n"
            "**Kein Neuimport n\u00f6tig** — das Wallpaper selbst ist "
            "seit Beta 15 unver\u00e4ndert.\n"
        ),
    },
    "2.4.4-beta.15": {
        "title_en": "What\'s new in v2.4.4-beta.15",
        "title_de": "Was ist neu in v2.4.4-beta.15",
        "body_en": (
            "**Fixed: Liquid Distortion made the glow look blocky.**\n\n"
            "Switching Liquid Distortion on stripped the glow layer of "
            "its blur, so the individual squares of the glow grid "
            "showed as hard blocks. Switching it off brought the blur "
            "back.\n\n"
            "A CSS quirk: the distortion and the glow blur are the "
            "same property, so the distortion *replaced* the blur "
            "instead of adding to it. Both are now applied together.\n\n"
            "This only ever affected the fallback rendering path. If "
            "your graphics driver supports the faster path, you never "
            "saw it.\n\n"
            "**Re-import needed** — the wallpaper itself changed. In "
            "Lively, remove the wallpaper and import the new zip; in "
            "Wallpaper Engine, re-subscribe or re-import the bundle.\n"
        ),
        "body_de": (
            "**Behoben: Die Fl\u00fcssige Verzerrung lie\u00df den Glow "
            "kl\u00f6tzig aussehen.**\n\n"
            "Beim Aktivieren der Fl\u00fcssigen Verzerrung verlor die "
            "Glow-Schicht ihre Weichzeichnung, sodass die einzelnen "
            "K\u00e4stchen des Glow-Rasters als harte Bl\u00f6cke sichtbar "
            "wurden. Beim Deaktivieren war die Weichzeichnung wieder da.\n\n"
            "Eine CSS-Eigenheit: Verzerrung und Glow-Weichzeichnung sind "
            "dieselbe Eigenschaft, daher hat die Verzerrung die "
            "Weichzeichnung *ersetzt* statt sie zu erg\u00e4nzen. Jetzt "
            "werden beide gemeinsam angewendet.\n\n"
            "Betroffen war nur der Ersatz-Renderpfad. Wenn deine "
            "Grafikkarte den schnelleren Pfad unterst\u00fctzt, ist dir das "
            "nie begegnet.\n\n"
            "**Neuimport n\u00f6tig** — das Wallpaper selbst hat sich "
            "ge\u00e4ndert. In Lively das Wallpaper entfernen und die neue "
            "Zip importieren; in Wallpaper Engine neu abonnieren bzw. "
            "das Bundle neu importieren.\n"
        ),
    },
    "2.4.4-beta.14": {
        "title_en": "What's new in v2.4.4-beta.14",
        "title_de": "Was ist neu in v2.4.4-beta.14",
        "body_en": (
            "**Fixed: changing the glow grid size did nothing on one "
            "monitor.**\n\n"
            "With two monitors, changing *Glow Grid Base Size* or "
            "*Aspect Ratio* in SignalRGB only took effect on one of "
            "them. The other silently kept its old grid — and which one "
            "got stuck was down to chance, so the setting looked "
            "randomly broken.\n\n"
            "The plugin remembered \"something changed, rebuild the "
            "grid\" once for all monitors instead of once per monitor. "
            "Whichever screen redrew first used up that note, and the "
            "second never saw it. Now each monitor keeps its own.\n\n"
            "If a monitor's glow looks blocky, this is also worth "
            "checking in SignalRGB → Devices → Desktop Wallpaper:\n"
            "- **Aspect Ratio** should be *Auto* — a value left over "
            "from a previous monitor arrangement makes the glow squares "
            "stretched instead of square.\n"
            "- **Glow Grid Base Size** controls how fine the glow is. "
            "64 gives noticeably smaller squares than 36.\n\n"
            "The glow slider formerly called *Strength* is now "
            "**Spread**, because that is all it ever did: it scales "
            "the blur, not the brightness. Turning it down makes the "
            "glow grid\'s squares stop overlapping, so their edges "
            "become visible. Preset slot 1 stores 50 % and slot 4 "
            "stores 100 %, which is why those two slots looked so "
            "different. Nothing about how your saved slots render "
            "has changed — only the label and an added hint.\n\n"
            "**Fixed: the update check offered an older beta.**\n\n"
            "Version numbers were compared as text, so \"beta.9\" "
            "counted as newer than \"beta.10\" — nine is bigger than "
            "one, character by character. From beta.10 onwards the tray "
            "kept offering beta.9 and never saw anything newer.\n\n"
            "Note this fix can only work from the next update onwards: "
            "the version you are upgrading *from* still has the old "
            "comparison.\n\n"
            "**No re-import needed** — the wallpaper itself is unchanged "
            "since beta.12.\n"
        ),
        "body_de": (
            "**Behoben: Die Glow-Rastergröße zu ändern bewirkte auf "
            "einem Monitor nichts.**\n\n"
            "Mit zwei Monitoren wirkte eine Änderung an *Glow Grid Base "
            "Size* oder *Aspect Ratio* in SignalRGB nur auf einem von "
            "beiden. Der andere behielt still sein altes Raster — und "
            "welcher hängenblieb, war Zufall. Die Einstellung wirkte "
            "dadurch willkürlich kaputt.\n\n"
            "Das Plugin merkte sich „etwas hat sich geändert, Raster neu "
            "berechnen\" einmal für alle Monitore statt einmal pro "
            "Monitor. Welcher Bildschirm zuerst neu zeichnete, "
            "verbrauchte diese Notiz, der zweite sah sie nie. Jetzt hat "
            "jeder Monitor seine eigene.\n\n"
            "Falls der Glow auf einem Monitor klotzig aussieht, lohnt "
            "sich zusätzlich ein Blick in SignalRGB → Geräte → Desktop "
            "Wallpaper:\n"
            "- **Aspect Ratio** sollte auf *Auto* stehen — ein Wert aus "
            "einer früheren Monitoranordnung macht die Glow-Kästchen "
            "verzerrt statt quadratisch.\n"
            "- **Glow Grid Base Size** bestimmt, wie fein der Glow ist. "
            "64 ergibt spürbar kleinere Kästchen als 36.\n\n"
            "Der Glow-Regler, der bisher *Stärke* hieß, heißt jetzt "
            "**Ausbreitung** — denn mehr hat er nie getan: Er "
            "skaliert die Weichzeichnung, nicht die Helligkeit. "
            "Dreht man ihn herunter, überlappen sich die Kästchen "
            "des Glow-Rasters nicht mehr und ihre Kanten werden "
            "sichtbar. Voreinstellung Slot 1 speichert 50 %, Slot 4 "
            "dagegen 100 % — daher sahen diese beiden Slots so "
            "unterschiedlich aus. An der Darstellung gespeicherter "
            "Slots ändert sich nichts, nur die Beschriftung.\n\n"
            "**Behoben: Die Update-Prüfung bot eine ältere Beta an.**\n\n"
            "Versionsnummern wurden als Text verglichen, dadurch galt "
            "„beta.9\" als neuer als „beta.10\" — Zeichen für Zeichen "
            "ist die Neun größer als die Eins. Ab beta.10 bot der Tray "
            "immer wieder beta.9 an und sah nichts Neueres mehr.\n\n"
            "Dieser Fix kann erst ab dem nächsten Update greifen: Die "
            "Version, von der aus du aktualisierst, hat noch den alten "
            "Vergleich.\n\n"
            "**Kein Re-Import nötig** — das Wallpaper selbst ist seit "
            "beta.12 unverändert.\n"
        ),
    },
    "2.4.4-beta.12": {
        "title_en": "What's new in v2.4.4-beta.12",
        "title_de": "Was ist neu in v2.4.4-beta.12",
        "body_en": (
            "**Fixed: Liquid Distortion made the background dark and "
            "wrongly coloured until you moved the mouse.**\n\n"
            "Switching the effect on applied its distortion to the "
            "wallpaper before the distortion map existed. With nothing "
            "to bend the image by, the filter tore the colours apart "
            "instead — so the background looked dark and off, then "
            "visibly jumped the moment the first mouse movement filled "
            "the map in.\n\n"
            "Turning the effect off and on again appeared to fix it, "
            "because by then the map had content. That was a "
            "workaround, not a different setting.\n\n"
            "The water effect never had this problem — it prepares the "
            "map before the filter can touch the image, and keeps the "
            "strength at zero until then. Liquid Distortion now does "
            "the same.\n\n"
            "So: if the background looks darker to you after this "
            "update than it did before, that darker version is the "
            "correct one. What you saw earlier was the broken filter.\n\n"
            "**Requires re-importing the wallpaper bundle.**\n"
        ),
        "body_de": (
            "**Behoben: Die flüssige Verzerrung machte den Hintergrund "
            "dunkel und farblich falsch, bis man die Maus bewegte.**\n\n"
            "Beim Einschalten wurde die Verzerrung auf das Wallpaper "
            "angewendet, bevor die Verzerrungskarte überhaupt "
            "existierte. Ohne etwas, womit sich das Bild biegen ließe, "
            "zerriss der Filter stattdessen die Farben — der Hintergrund "
            "wirkte dunkel und daneben und sprang sichtbar um, sobald "
            "die erste Mausbewegung die Karte füllte.\n\n"
            "Den Effekt aus- und wieder einzuschalten schien zu helfen, "
            "weil die Karte dann bereits Inhalt hatte. Das war ein "
            "Umweg, keine andere Einstellung.\n\n"
            "Der Wassereffekt hatte das Problem nie — er bereitet die "
            "Karte vor, bevor der Filter das Bild anfassen kann, und "
            "hält die Stärke bis dahin auf null. Die flüssige "
            "Verzerrung macht das jetzt genauso.\n\n"
            "Das heißt: Wenn dir der Hintergrund nach diesem Update "
            "dunkler vorkommt als vorher — diese dunklere Fassung ist "
            "die richtige. Was du vorher gesehen hast, war der kaputte "
            "Filter.\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles.**\n"
        ),
    },
    "2.4.4-beta.11": {
        "title_en": "What's new in v2.4.4-beta.11",
        "title_de": "Was ist neu in v2.4.4-beta.11",
        "body_en": (
            "**The wallpaper now tells you why it's black.**\n\n"
            "Getting this running takes six steps, and two of them are "
            "easy to miss: dragging the *Desktop Wallpaper* device onto "
            "the SignalRGB canvas, and assigning the wallpaper to a "
            "monitor. Miss the first and everything looks fine — the "
            "bridge is running, the Configurator says \"connected\" — "
            "while the screen stays black and nothing anywhere says "
            "why.\n\n"
            "- The Configurator now shows a banner naming the next step "
            "whenever the chain is broken, with a button to jump "
            "straight there. It stays out of the way when everything "
            "works.\n"
            "- The wallpaper's own \"bridge offline\" card learned a "
            "second message for the case above: connected, but nothing "
            "is being sent.\n"
            "- Both are now shown in your language. The card was the "
            "last English-only corner of the app — and it appears "
            "exactly when you least want to be puzzling over "
            "English.\n\n"
            "**Also: help wanted with the memory question.**\n"
            "Memory climbs over a long session and does not fully come "
            "back. There is a prime suspect — a fallback drawing path "
            "that leaves an image in the browser's cache on every frame "
            "— but no proof, and two earlier fix attempts made things "
            "worse because they were built on a theory instead of a "
            "measurement.\n\n"
            "So this build only counts. It records once a minute which "
            "drawing path is actually running, into the log you already "
            "have. Use the wallpaper normally for a day; the log will "
            "settle the question either way.\n\n"
            "**Requires re-importing the wallpaper bundle.**\n"
        ),
        "body_de": (
            "**Das Wallpaper sagt jetzt, warum es schwarz ist.**\n\n"
            "Bis alles läuft, sind sechs Schritte nötig, und zwei davon "
            "übersieht man leicht: das Gerät *Desktop Wallpaper* auf die "
            "SignalRGB-Fläche zu ziehen und das Wallpaper einem Monitor "
            "zuzuweisen. Fehlt der erste, sieht alles in Ordnung aus — "
            "die Bridge läuft, der Configurator meldet „verbunden“ — "
            "während der Bildschirm schwarz bleibt und nirgends steht, "
            "warum.\n\n"
            "- Der Configurator zeigt jetzt einen Hinweis mit dem "
            "nächsten Schritt, sobald etwas in der Kette fehlt, samt "
            "Knopf, der direkt dorthin führt. Läuft alles, hält er sich "
            "raus.\n"
            "- Die „Bridge offline“-Karte auf dem Wallpaper hat einen "
            "zweiten Text für genau den Fall oben bekommen: verbunden, "
            "aber es wird nichts gesendet.\n"
            "- Beides erscheint jetzt auf Deutsch. Die Karte war die "
            "letzte rein englische Ecke der App — und sie taucht genau "
            "dann auf, wenn man am wenigsten Lust auf Englisch hat.\n\n"
            "**Außerdem: Mithilfe bei der Speicherfrage.**\n"
            "Der Speicherverbrauch steigt über eine lange Sitzung und "
            "geht nicht vollständig zurück. Es gibt einen "
            "Hauptverdächtigen — ein Ersatz-Zeichenweg, der pro Bild "
            "eine Grafik im Browser-Cache zurücklässt — aber keinen "
            "Beweis. Zwei frühere Reparaturversuche haben es "
            "verschlimmert, weil sie auf einer Theorie statt einer "
            "Messung beruhten.\n\n"
            "Dieser Build zählt deshalb nur. Er schreibt einmal pro "
            "Minute mit, welcher Zeichenweg tatsächlich läuft — in das "
            "Log, das du ohnehin hast. Nutze das Wallpaper einen Tag "
            "normal; das Log klärt die Frage in beide Richtungen.\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles.**\n"
        ),
    },
    "2.4.4-beta.10": {
        "title_en": "What's new in v2.4.4-beta.10",
        "title_de": "Was ist neu in v2.4.4-beta.10",
        "body_en": (
            "**Fixed: water and mouse distortion could die permanently "
            "on one screen.**\n\n"
            "Both effects run on the graphics card, and the browser "
            "sometimes drops that connection — a driver update, waking "
            "from sleep, or the host suspending the wallpaper. Recovery "
            "was broken: the background image was never handed back to "
            "the graphics card afterwards, and the wallpaper still "
            "believed everything was fine, so it never fell back to the "
            "slower-but-working path either.\n\n"
            "The result was exactly what one user described: water and "
            "mouse distortion completely dead on one screen while the "
            "glow and widgets carried on. Only reloading the wallpaper "
            "brought them back.\n\n"
            "Now the image is re-uploaded when the connection returns, "
            "and while it is gone the effects switch to the fallback "
            "path instead of silently doing nothing.\n\n"
            "**Still open:** memory climbing over a long session. "
            "Measured and confirmed — roughly 80 MB stays behind after "
            "each burst of clicking and mouse movement — but the cause "
            "is not yet found. This release may help if the graphics "
            "connection was dropping repeatedly; that is a hypothesis, "
            "not a fix.\n\n"
            "**Requires re-importing the wallpaper bundle.**\n"
        ),
        "body_de": (
            "**Behoben: Wasserwelle und Mausverzerrung konnten auf "
            "einem Bildschirm dauerhaft ausfallen.**\n\n"
            "Beide Effekte laufen über die Grafikkarte, und der Browser "
            "verliert diese Verbindung gelegentlich — bei einem "
            "Treiber-Update, beim Aufwachen aus dem Ruhezustand oder "
            "wenn der Host das Wallpaper aussetzt. Die "
            "Wiederherstellung war kaputt: Das Hintergrundbild wurde "
            "danach nie wieder an die Grafikkarte übergeben, und das "
            "Wallpaper hielt trotzdem alles für in Ordnung — also fiel "
            "es auch nicht auf den langsameren, aber funktionierenden "
            "Weg zurück.\n\n"
            "Das Ergebnis war genau das gemeldete Bild: Wasserwelle und "
            "Mausverzerrung auf einem Bildschirm komplett tot, während "
            "Glow und Widgets weiterliefen. Nur ein Neuladen des "
            "Wallpapers half.\n\n"
            "Jetzt wird das Bild neu übergeben, sobald die Verbindung "
            "zurück ist — und solange sie fehlt, schalten die Effekte "
            "auf den Ersatzweg um, statt stillschweigend nichts zu "
            "tun.\n\n"
            "**Weiterhin offen:** Der Speicherverbrauch steigt über "
            "eine lange Sitzung. Gemessen und bestätigt — nach jeder "
            "Phase mit Klicken und Mausbewegung bleiben rund 80 MB "
            "zurück — die Ursache ist aber noch nicht gefunden. Diese "
            "Version könnte helfen, falls die Grafikverbindung wiederholt "
            "abriss; das ist eine Vermutung, keine Lösung.\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles.**\n"
        ),
    },
    "2.4.4-beta.9": {
        "title_en": "What's new in v2.4.4-beta.9",
        "title_de": "Was ist neu in v2.4.4-beta.9",
        "body_en": (
            "**Fixed: applying a second image to a spanned screen "
            "erased the first.**\n\n"
            "On a spanned setup you can send a library image to just "
            "the left or right half. Applying to one half and then the "
            "other wiped whichever you did first — on both Lively and "
            "Wallpaper Engine.\n\n"
            "The second apply builds a new image by copying the half "
            "you already set and drawing the new picture beside it. It "
            "was reading the existing background from a cache that "
            "refreshes every five seconds, so if you clicked the second "
            "half sooner than that, it copied the state from before the "
            "first one — and your first image went with it. Waiting a "
            "few seconds between clicks happened to work, which is "
            "why this was easy to miss.\n\n"
            "It now reads the live value, so the halves survive no "
            "matter how quickly you work.\n\n"
            "**No re-import needed** for this one — the wallpaper "
            "itself is unchanged since beta.8.\n"
        ),
        "body_de": (
            "**Behoben: Ein zweites Bild auf einem gespannten "
            "Bildschirm löschte das erste.**\n\n"
            "Auf einem gespannten Setup kann man ein Bild aus der "
            "Bibliothek nur auf die linke oder rechte Hälfte legen. "
            "Erst die eine, dann die andere Hälfte zu belegen löschte "
            "jeweils die zuerst gesetzte — unter Lively wie unter "
            "Wallpaper Engine.\n\n"
            "Der zweite Vorgang baut ein neues Bild, indem er die "
            "bereits gesetzte Hälfte übernimmt und das neue Bild "
            "daneben zeichnet. Dabei las er den vorhandenen Hintergrund "
            "aus einem Zwischenspeicher, der nur alle fünf Sekunden "
            "aktualisiert wird — wer schneller klickte, übernahm den "
            "Stand von vor der ersten Hälfte, und das erste Bild war "
            "weg. Ein paar Sekunden Pause zwischen den Klicks "
            "funktionierte zufällig, weshalb das leicht zu übersehen "
            "war.\n\n"
            "Jetzt wird der Live-Wert gelesen; beide Hälften bleiben "
            "erhalten, egal wie schnell man arbeitet.\n\n"
            "**Kein Re-Import nötig** — das Wallpaper selbst ist seit "
            "beta.8 unverändert.\n"
        ),
    },
    "2.4.4-beta.8": {
        "title_en": "What's new in v2.4.4-beta.8",
        "title_de": "Was ist neu in v2.4.4-beta.8",
        "body_en": (
            "**Hotfix — beta.7 was broken.**\n\n"
            "If you installed beta.7 you got a black wallpaper with a "
            "\"bridge offline\" card, whatever the bridge was actually "
            "doing. A variable declaration was deleted along with the "
            "code block that had grown around it, and the page stopped "
            "starting up at all. Sorry about that.\n\n"
            "Everything beta.7 was meant to deliver is intact — the "
            "Fireflies and Sparks speed-up, the quality-aware glow "
            "sizes, the \"apply to all screens\" fix. This is beta.7 "
            "with the page working.\n\n"
            "The test suite now runs the wallpaper's start-up code "
            "instead of only checking that it parses. That was the gap "
            "that let this through: the file was perfectly valid "
            "JavaScript, it just died on the first line that mattered.\n\n"
            "**Requires re-importing the wallpaper bundle** — as with "
            "the earlier betas.\n"
        ),
        "body_de": (
            "**Hotfix — beta.7 war kaputt.**\n\n"
            "Wer beta.7 installiert hat, bekam ein schwarzes Wallpaper "
            "mit „Bridge offline“-Karte — unabhängig davon, was die "
            "Bridge tatsächlich tat. Eine Variablen-Deklaration wurde "
            "zusammen mit dem Codeblock gelöscht, der um sie herum "
            "gewachsen war, und die Seite startete gar nicht mehr. "
            "Sorry dafür.\n\n"
            "Alles, was beta.7 bringen sollte, ist intakt — die "
            "Beschleunigung von Glühwürmchen und Funken, die "
            "qualitätsabhängigen Leuchtgrößen, der Fix für „Auf alle "
            "Bildschirme anwenden“. Das hier ist beta.7 mit "
            "funktionierender Seite.\n\n"
            "Die Testsuite führt den Startcode des Wallpapers jetzt "
            "wirklich aus, statt nur zu prüfen, ob er sich parsen "
            "lässt. Genau diese Lücke hat den Fehler durchgelassen: "
            "Die Datei war einwandfreies JavaScript — sie starb nur "
            "an der ersten Zeile, auf die es ankam.\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles** — wie "
            "bei den vorherigen Betas.\n"
        ),
    },
    "2.4.4-beta.7": {
        "title_en": "What's new in v2.4.4-beta.7",
        "title_de": "Was ist neu in v2.4.4-beta.7",
        "body_en": (
            "This one should be noticeably lighter on the graphics "
            "card, and it starts with an admission: a change in "
            "beta.5 made things worse, not better.\n\n"
            "**Fireflies and Sparks are back to how they used to draw**\n"
            "- beta.5 switched them to a pre-drawn glow image, on the "
            "theory that rebuilding the glow for each particle every "
            "frame was wasteful. Measured properly, the pre-drawn "
            "version was about four times slower — the browser has a "
            "much faster route for the original approach.\n"
            "- On a 5120×1440 desktop, Fireflies alone was using two "
            "thirds of the wallpaper's graphics load. That should now "
            "be roughly a quarter of what it was.\n\n"
            "**The quality setting reaches the big soft effects**\n"
            "- Aurora, Plasma and similar presets draw glows far "
            "larger than the particle behind them. Those now shrink "
            "with the effect-quality setting: about 18 % less work on "
            "Balanced, 32 % on Performance. Quality is untouched.\n\n"
            "**Removed: the \"cheaper blur\" option from beta.6**\n"
            "- It made no measurable difference and has been taken out "
            "again. If you selected it, you will be back on plain "
            "Canvas automatically. The glow grid turned out not to "
            "cost anything worth optimising in the first place.\n\n"
            "**Fixed:** \"Apply to all screens\" in the Configurator "
            "never worked — the request failed silently. It does now.\n\n"
            "**Requires re-importing the wallpaper bundle** — as with "
            "the earlier betas.\n"
        ),
        "body_de": (
            "Diese Version sollte die Grafikkarte spürbar entlasten — "
            "und sie beginnt mit einem Eingeständnis: Eine Änderung in "
            "beta.5 hat es verschlechtert statt verbessert.\n\n"
            "**Glühwürmchen und Funken zeichnen wieder wie früher**\n"
            "- beta.5 stellte sie auf ein vorgezeichnetes Leuchtbild "
            "um, in der Annahme, das Neuaufbauen pro Partikel und Bild "
            "sei verschwenderisch. Richtig gemessen war die "
            "vorgezeichnete Variante rund viermal langsamer — der "
            "Browser hat für den ursprünglichen Weg eine deutlich "
            "schnellere Route.\n"
            "- Auf einem 5120×1440-Desktop verbrauchten allein die "
            "Glühwürmchen zwei Drittel der Grafiklast des Wallpapers. "
            "Das sollte jetzt etwa ein Viertel davon sein.\n\n"
            "**Die Qualitätsstufe erreicht die großen weichen Effekte**\n"
            "- Aurora, Plasma und ähnliche Presets zeichnen ein "
            "Leuchten, das weit größer ist als das Partikel dahinter. "
            "Das schrumpft jetzt mit der Qualitätsstufe: rund 18 % "
            "weniger Aufwand bei Ausgewogen, 32 % bei Performance. "
            "Qualität bleibt unverändert.\n\n"
            "**Entfernt: die Option „günstigerer Blur“ aus beta.6**\n"
            "- Sie brachte keinen messbaren Unterschied und ist wieder "
            "raus. Falls du sie ausgewählt hattest, landest du "
            "automatisch wieder bei normalem Canvas. Das Glow-Raster "
            "kostet ohnehin nichts, was sich zu optimieren lohnt.\n\n"
            "**Behoben:** „Auf alle Bildschirme anwenden“ im "
            "Configurator hat nie funktioniert — die Anfrage schlug "
            "stillschweigend fehl. Jetzt geht es.\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles** — wie "
            "bei den vorherigen Betas.\n"
        ),
    },
    "2.4.4-beta.6": {
        "title_en": "What's new in v2.4.4-beta.6",
        "title_de": "Was ist neu in v2.4.4-beta.6",
        "body_en": (
            "One new option to try, aimed at wide and spanned "
            "desktops.\n\n"
            "**Glow → Grid renderer → \"Canvas — cheaper blur\"**\n"
            "- The glow grid is a small image that gets stretched "
            "across your whole desktop and then blurred. On a wide or "
            "spanned setup that blur runs over several million pixels "
            "every frame, and it is roughly a third of what the "
            "wallpaper costs your graphics card.\n"
            "- The new option draws the same picture a different way: "
            "a larger intermediate image with a proportionally smaller "
            "blur. It should look identical — if you can see any "
            "difference between it and plain Canvas, that's a bug "
            "worth reporting.\n"
            "- Measured at about 23 % less blur work in isolation. "
            "Whether that shows up on your machine is exactly what "
            "this option is for, so it is a choice rather than the new "
            "default.\n\n"
            "**Requires re-importing the wallpaper bundle** — as with "
            "the earlier betas.\n"
        ),
        "body_de": (
            "Eine neue Option zum Ausprobieren, gedacht für breite und "
            "gespannte Desktops.\n\n"
            "**Glow → Grid-Renderer → „Canvas — günstigerer Blur“**\n"
            "- Das Glow-Raster ist ein kleines Bild, das über den "
            "ganzen Desktop gezogen und dann weichgezeichnet wird. Auf "
            "einem breiten oder gespannten Setup läuft dieser Blur in "
            "jedem Bild über mehrere Millionen Pixel und macht etwa "
            "ein Drittel dessen aus, was das Wallpaper deine Grafikkarte "
            "kostet.\n"
            "- Die neue Option zeichnet dasselbe Bild auf anderem Weg: "
            "ein größeres Zwischenbild mit entsprechend kleinerem Blur. "
            "Es sollte identisch aussehen — falls du einen Unterschied "
            "zum normalen Canvas siehst, ist das ein meldenswerter "
            "Fehler.\n"
            "- Isoliert gemessen rund 23 % weniger Blur-Aufwand. Ob "
            "sich das auf deiner Maschine zeigt, ist genau die Frage, "
            "für die es diese Option gibt — deshalb eine Wahl und nicht "
            "der neue Standard.\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles** — wie "
            "bei den vorherigen Betas.\n"
        ),
    },
    "2.4.4-beta.5": {
        "title_en": "What's new in v2.4.4-beta.5",
        "title_de": "Was ist neu in v2.4.4-beta.5",
        "body_en": (
            "More efficiency work, and again nothing should look "
            "different. If Fireflies, Sparks or Wormhole changed "
            "appearance for you, that's a bug worth reporting.\n\n"
            "**Fireflies and Sparks got much cheaper to draw**\n"
            "- Both rebuilt every particle's glow from scratch on every "
            "single frame — around ten thousand throwaway gradients a "
            "second on a 1440p desktop. The glow is now drawn once and "
            "reused, which removes that work entirely.\n"
            "- Sparks also stopped painting a square around its round "
            "glow, the same fix Aurora and Plasma got in the last beta.\n\n"
            "**The quality setting now reaches the effect that needed "
            "it most**\n"
            "- Wormhole's glow is the single most expensive thing the "
            "wallpaper draws — measured at roughly a quarter of the "
            "frame budget on a 1440p desktop. It ignored the effect-"
            "quality setting completely, so choosing Performance did "
            "nothing for it.\n"
            "- Balanced and Performance now trade some glow radius for "
            "frame time (about 20 % and 39 % less work). Quality is "
            "unchanged — if you liked how it looked, leave it there.\n\n"
            "**Under the hood**\n"
            "- The bridge's request handling was split into separate "
            "routes. No behaviour change; it is simply no longer one "
            "1,600-line function.\n"
            "- Groundwork for a future Linux version: the bridge now "
            "starts without a Windows-only GUI stack.\n\n"
            "**Requires re-importing the wallpaper bundle** — as with "
            "the earlier betas.\n"
        ),
        "body_de": (
            "Weitere Effizienzarbeit, und auch hier sollte sich optisch "
            "nichts ändern. Falls Glühwürmchen, Funken oder Wurmloch bei "
            "dir anders aussehen, ist das ein meldenswerter Fehler.\n\n"
            "**Glühwürmchen und Funken sind deutlich günstiger geworden**\n"
            "- Beide haben das Leuchten jedes Partikels in jedem "
            "einzelnen Bild neu aufgebaut — rund zehntausend "
            "Wegwerf-Verläufe pro Sekunde auf einem 1440p-Desktop. Das "
            "Leuchten wird jetzt einmal gezeichnet und wiederverwendet.\n"
            "- Funken malt außerdem kein Quadrat mehr um sein rundes "
            "Leuchten — derselbe Fix, den Aurora und Plasma in der "
            "letzten Beta bekommen haben.\n\n"
            "**Die Qualitätsstufe erreicht jetzt den Effekt, der sie am "
            "nötigsten hatte**\n"
            "- Das Leuchten von Wurmloch ist das mit Abstand teuerste, "
            "was das Wallpaper zeichnet — gemessen etwa ein Viertel des "
            "Bildbudgets auf 1440p. Die Qualitätsstufe wurde dabei "
            "komplett ignoriert, „Performance“ brachte also nichts.\n"
            "- Ausgewogen und Performance tauschen jetzt etwas "
            "Leuchtradius gegen Bildzeit (rund 20 % bzw. 39 % weniger "
            "Aufwand). Qualität bleibt unverändert.\n\n"
            "**Unter der Haube**\n"
            "- Die Anfrageverarbeitung der Bridge wurde in einzelne "
            "Routen aufgeteilt. Kein Verhaltensunterschied — es ist "
            "einfach keine 1.600-Zeilen-Funktion mehr.\n"
            "- Vorarbeit für eine künftige Linux-Version: Die Bridge "
            "startet jetzt auch ohne den Windows-GUI-Unterbau.\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles** — wie "
            "bei den vorherigen Betas.\n"
        ),
    },
    "2.4.4-beta.4": {
        "title_en": "What's new in v2.4.4-beta.4",
        "title_de": "Was ist neu in v2.4.4-beta.4",
        "body_en": (
            "Efficiency work on the soft-glow effects. Nothing should "
            "look different — if Aurora, Plasma or Fireflies changed "
            "appearance for you, that's a bug worth reporting.\n\n"
            "**Less GPU work for the same picture**\n"
            "- Aurora, Plasma and Fireflies each painted a square around "
            "a round glow. The corners were fully transparent but the "
            "graphics card still had to blend them, and they made up a "
            "fifth of everything these effects drew. They now paint the "
            "circle itself.\n"
            "- This matters most on wide desktops, where the previous "
            "beta made these blobs considerably larger: Plasma alone was "
            "filling more than a full screen's worth of pixels every "
            "frame on an ultrawide.\n\n"
            "**Effect previews can no longer flatter the real thing**\n"
            "- The small animated previews in the effect picker are a "
            "separate piece of code from the effects themselves, and the "
            "two had drifted apart. Aurora's preview was nearly three "
            "times as strong as the effect it advertised — which is part "
            "of why the effect being invisible went unnoticed for so "
            "long.\n"
            "- A check now flags it when a preview promises noticeably "
            "more than the effect delivers.\n\n"
            "**Requires re-importing the wallpaper bundle** — as with "
            "the earlier betas.\n"
        ),
        "body_de": (
            "Effizienzarbeit an den weichen Leuchteffekten. Es sollte "
            "sich nichts sichtbar ändern — falls Aurora, Plasma oder "
            "Glühwürmchen bei dir anders aussehen, ist das ein Fehler "
            "und einen Hinweis wert.\n\n"
            "**Weniger GPU-Arbeit für dasselbe Bild**\n"
            "- Aurora, Plasma und Glühwürmchen zeichneten jeweils ein "
            "Quadrat um einen runden Lichtschein. Die Ecken waren zwar "
            "vollständig durchsichtig, mussten von der Grafikkarte aber "
            "trotzdem verrechnet werden — und machten ein Fünftel von "
            "allem aus, was diese Effekte zeichnen. Jetzt wird der Kreis "
            "selbst gezeichnet.\n"
            "- Das zählt vor allem auf breiten Desktops, wo die "
            "vorherige Beta diese Flecken deutlich vergrößert hat: "
            "Allein Plasma füllte auf einem Ultrawide pro Bild mehr als "
            "eine komplette Bildschirmfläche.\n\n"
            "**Effekt-Vorschauen können nicht mehr schöner sein als das "
            "Original**\n"
            "- Die kleinen animierten Vorschauen im Effekt-Picker sind "
            "eigener Code, getrennt von den Effekten selbst — und beide "
            "waren auseinandergelaufen. Auroras Vorschau war fast "
            "dreimal so kräftig wie der beworbene Effekt. Auch deshalb "
            "blieb lange unbemerkt, dass der Effekt unsichtbar war.\n"
            "- Eine Prüfung meldet jetzt, wenn eine Vorschau spürbar "
            "mehr verspricht, als der Effekt liefert.\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles** — wie "
            "bei den vorherigen Betas.\n"
        ),
    },
    "2.4.4-beta.3": {
        "title_en": "What's new in v2.4.4-beta.3",
        "title_de": "Was ist neu in v2.4.4-beta.3",
        "body_en": (
            "**Aurora and Plasma are actually visible now**\n\n"
            "Both looked no different from having the effect switched "
            "off, on either host. They were drawing the whole time — just "
            "far too faintly to notice.\n\n"
            "Two things were wrong, and both only showed up on larger "
            "screens:\n"
            "- The soft colour blobs had a fixed size in pixels, chosen "
            "for a 1920×1080 desktop. On a wider screen each one covers "
            "a much smaller share of it, and the number of blobs never "
            "grew either. Both now scale with your screen.\n"
            "- They were also drawn far too transparently. Measured "
            "against a real wallpaper rather than a black screen, the "
            "colour barely shifted at all. Every other ambient effect "
            "uses roughly twice to six times as much. Aurora and Plasma "
            "are now about twice as strong and keep their shape further "
            "out from the centre.\n\n"
            "Nothing changes on a 1920×1080 screen — the scaling only "
            "ever adds, so the original look is preserved there.\n\n"
            "**Requires re-importing the wallpaper bundle** — as with "
            "the earlier betas. Configurator → System → *Re-import "
            "wallpaper bundles…*, then re-apply the wallpaper in "
            "Wallpaper Engine.\n"
        ),
        "body_de": (
            "**Aurora und Plasma sind jetzt wirklich sichtbar**\n\n"
            "Beide sahen auf beiden Hosts aus, als wäre der Effekt "
            "ausgeschaltet. Gezeichnet wurde die ganze Zeit — nur viel "
            "zu schwach, um es zu bemerken.\n\n"
            "Zwei Dinge waren falsch, und beide fielen erst auf großen "
            "Bildschirmen auf:\n"
            "- Die weichen Farbflecken hatten eine feste Größe in Pixeln, "
            "ausgelegt für einen 1920×1080-Desktop. Auf einem breiteren "
            "Bildschirm deckt jeder davon einen viel kleineren Teil ab, "
            "und die Anzahl wuchs ebenfalls nicht mit. Beides skaliert "
            "jetzt mit deinem Bildschirm.\n"
            "- Außerdem wurden sie viel zu durchsichtig gezeichnet. "
            "Gegen ein echtes Wallpaper gemessen statt gegen einen "
            "schwarzen Bildschirm verschob sich die Farbe kaum. Alle "
            "anderen Ambient-Effekte nutzen etwa das Doppelte bis "
            "Sechsfache. Aurora und Plasma sind jetzt rund doppelt so "
            "kräftig und behalten ihre Form weiter nach außen.\n\n"
            "Auf einem 1920×1080-Bildschirm ändert sich nichts — die "
            "Skalierung legt nur zu, das ursprüngliche Aussehen bleibt "
            "dort erhalten.\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles** — wie "
            "bei den vorherigen Betas. Configurator → System → "
            "*Wallpaper-Bundles neu importieren…*, danach das Wallpaper "
            "in Wallpaper Engine erneut zuweisen.\n"
        ),
    },
    "2.4.4-beta.2": {
        "title_en": "What's new in v2.4.4-beta.2",
        "title_de": "Was ist neu in v2.4.4-beta.2",
        "body_en": (
            "Two fixes on top of beta.1, both reported from real use.\n\n"
            "**The Waves effect stopped partway across the desktop**\n"
            "- The lines were drawn across only half or three quarters of "
            "the screen and cut off mid-monitor, depending on the Effect "
            "quality setting. On a wide multi-monitor desktop this was "
            "hard to miss.\n"
            "- Waves was the only effect that worked out its own drawing "
            "width, and it did so from the wrong number. It now reads the "
            "value actually in use, so it spans the full desktop in every "
            "quality bucket.\n\n"
            "**Widgets could sit at “loading” forever**\n"
            "- A widget that fetches data — weather most visibly — only "
            "did so from the shared once-a-second update. Wallpaper "
            "Engine suspends that update while a wallpaper is paused, so "
            "a widget created in that window never loaded and stayed "
            "blank until it was re-saved.\n"
            "- New widgets now get their first update immediately, "
            "through a path the host does not suspend.\n\n"
            "**Requires re-importing the wallpaper bundle** — as with "
            "beta.1. Configurator → System → *Re-import wallpaper "
            "bundles…*, then re-apply the wallpaper in Wallpaper "
            "Engine.\n"
        ),
        "body_de": (
            "Zwei Korrekturen auf beta.1 auf, beide aus dem echten "
            "Einsatz gemeldet.\n\n"
            "**Der Wellen-Effekt hörte mitten auf dem Desktop auf**\n"
            "- Die Linien wurden je nach Effekt-Qualität nur über die "
            "Hälfte oder drei Viertel des Bildschirms gezeichnet und "
            "brachen mitten auf einem Monitor ab. Auf einem breiten "
            "Multi-Monitor-Desktop fiel das deutlich auf.\n"
            "- Wellen war der einzige Effekt, der seine Zeichenbreite "
            "selbst ermittelte — und dabei den falschen Wert nahm. Er "
            "liest jetzt den tatsächlich verwendeten Wert und läuft in "
            "jeder Qualitätsstufe über den gesamten Desktop.\n\n"
            "**Widgets konnten dauerhaft auf „loading\" stehen bleiben**\n"
            "- Ein Widget, das Daten lädt — am sichtbarsten das Wetter — "
            "tat das ausschließlich über die gemeinsame Sekunden-"
            "Aktualisierung. Wallpaper Engine hält diese an, solange ein "
            "Wallpaper pausiert ist; ein in diesem Moment erzeugtes "
            "Widget lud daher nie und blieb leer, bis man es erneut "
            "gespeichert hat.\n"
            "- Neue Widgets holen ihre Daten jetzt sofort, über einen "
            "Weg, den der Host nicht anhält.\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles** — wie "
            "schon bei beta.1. Configurator → System → *Wallpaper-"
            "Bundles neu importieren…*, danach das Wallpaper in "
            "Wallpaper Engine erneut zuweisen.\n"
        ),
    },
    "2.4.4-beta.1": {
        "title_en": "What's new in v2.4.4-beta.1",
        "title_de": "Was ist neu in v2.4.4-beta.1",
        "body_en": (
            "**Fixed: tinted effects rendered as flat, solid colour.**\n\n"
            "Hover-Glow appeared as a hard blue disc instead of a soft "
            "glow, and it was not alone — every effect that takes its "
            "colour from the glow feed was affected the same way. The "
            "helper that fades a colour to transparent only understood "
            "one of the two colour formats in use, and silently returned "
            "the other unchanged. Every step of a gradient then came out "
            "the same fully-opaque colour.\n\n"
            "It showed up whenever the bridge had not yet sent a colour: "
            "at startup, after a restart, or with the bridge not running. "
            "Under Lively the connection is usually up before you first "
            "hover, which is why it looked like a Wallpaper Engine "
            "problem and why Hover-Glow carried a “Lively only” badge. "
            "That badge is gone — the effect works on both hosts.\n\n"
            "**Water-Ripple and Liquid Distortion now work in Wallpaper "
            "Engine.**\n"
            "- Both built their distortion from an image that WE's "
            "bundled browser silently refuses to load. Nothing arrived, "
            "so instead of a travelling wave you got a one-off shift on "
            "click — exactly what users described.\n"
            "- Earlier releases blamed a colour-space mismatch and "
            "shipped a correction for it in v2.3.0, which was removed "
            "again in v2.4.0 because it made no difference. It couldn't "
            "have: the image never arrived, so its colours were "
            "irrelevant.\n"
            "- Both effects now draw on the graphics card instead. Same "
            "look, and noticeably lighter on the CPU — the old path "
            "re-encoded a PNG about thirty times a second.\n"
            "- Still marked “Lively only” in the picker while this beta "
            "gets tested on more setups. Lively is unaffected either "
            "way; where the graphics path isn't available the previous "
            "rendering is used automatically.\n"
            "- Video backgrounds keep the old behaviour: these two "
            "effects stay off.\n\n"
            "**Pausing behaves properly now**\n"
            "- Pausing from Wallpaper Engine's own tray menu left the "
            "glow running and showed no PAUSED marker. WE pauses a "
            "wallpaper in a way that also silenced the check meant to "
            "notice it; the glow kept going because it arrives over a "
            "different channel. Both are handled.\n"
            "- In Lively, the pause used to hang on for a second or two "
            "after resuming, and the PAUSED marker appeared when you "
            "*un*-paused rather than when you paused. Fixed.\n"
            "- While a game is in the foreground the wallpaper now costs "
            "far less: the Desktop Window Manager was still being woken "
            "several times a second even though everything was paused "
            "(measured ~2 % CPU, now ~0.3 %).\n\n"
            "**Requires re-importing the wallpaper bundle** — the change "
            "is in the wallpaper page. Configurator → System → "
            "*Re-import wallpaper bundles…*, then re-apply the wallpaper "
            "in Wallpaper Engine. Steam Workshop subscribers get it "
            "automatically once the item is updated.\n"
        ),
        "body_de": (
            "**Behoben: getönte Effekte wurden als flache Farbfläche "
            "gezeichnet.**\n\n"
            "Hover-Glow erschien als harte blaue Scheibe statt als "
            "weiches Leuchten — und war damit nicht allein: Jeder "
            "Effekt, der seine Farbe aus dem Glow-Feed bezieht, war "
            "genauso betroffen. Die Hilfsfunktion, die eine Farbe nach "
            "transparent ausblendet, verstand nur eines der beiden "
            "verwendeten Farbformate und gab das andere unverändert "
            "zurück. Jede Stufe eines Verlaufs kam dadurch als dieselbe "
            "voll deckende Farbe heraus.\n\n"
            "Sichtbar wurde das immer dann, wenn die Bridge noch keine "
            "Farbe geliefert hatte: beim Start, nach einem Neustart oder "
            "wenn die Bridge nicht lief. Unter Lively steht die "
            "Verbindung meist schon, bevor man das erste Mal über den "
            "Desktop fährt — deshalb sah es nach einem Wallpaper-Engine-"
            "Problem aus, und deshalb trug Hover-Glow ein „Nur Lively\"-"
            "Badge. Das ist weg, der Effekt funktioniert auf beiden "
            "Hosts.\n\n"
            "**Wasserwelle und Flüssige Verzerrung funktionieren jetzt "
            "in Wallpaper Engine.**\n"
            "- Beide bauten ihre Verzerrung aus einem Bild, das der "
            "mitgelieferte Browser von Wallpaper Engine stillschweigend "
            "nicht lädt. Es kam nichts an, deshalb gab es statt einer "
            "laufenden Welle nur einen einmaligen Versatz beim Klick — "
            "genau das, was Nutzer beschrieben haben.\n"
            "- Frühere Releases hatten einen Farbraum-Fehler vermutet "
            "und in v2.3.0 eine Korrektur dafür ausgeliefert, die in "
            "v2.4.0 wieder entfernt wurde, weil sie nichts änderte. Sie "
            "konnte auch nichts ändern: Wenn das Bild nie ankommt, sind "
            "seine Farben egal.\n"
            "- Beide Effekte zeichnen jetzt über die Grafikkarte. "
            "Gleiches Aussehen, spürbar weniger CPU-Last — der alte Weg "
            "kodierte rund dreißig Mal pro Sekunde ein PNG neu.\n"
            "- Im Picker bleibt vorerst das „Nur Lively\"-Badge stehen, "
            "solange diese Beta auf mehr Systemen getestet wird. Lively "
            "ist davon unberührt; wo der Grafikpfad nicht verfügbar ist, "
            "wird automatisch die bisherige Darstellung genutzt.\n"
            "- Bei Video-Hintergründen bleibt es beim alten Verhalten: "
            "Diese beiden Effekte bleiben dort aus.\n\n"
            "**Pausieren funktioniert jetzt sauber**\n"
            "- Über das Tray-Menü von Wallpaper Engine zu pausieren ließ "
            "den Glow weiterlaufen, und es erschien kein PAUSED-Hinweis. "
            "WE pausiert auf eine Art, die zugleich die Erkennung dafür "
            "stilllegte; der Glow lief weiter, weil er über einen "
            "anderen Kanal kommt. Beides ist behoben.\n"
            "- In Lively hing die Pause nach dem Fortsetzen noch ein bis "
            "zwei Sekunden nach, und der PAUSED-Hinweis erschien beim "
            "*Ent*pausieren statt beim Pausieren. Behoben.\n"
            "- Während ein Spiel im Vordergrund läuft, kostet das "
            "Wallpaper jetzt deutlich weniger: Der Desktopfenster-"
            "Manager wurde mehrmals pro Sekunde geweckt, obwohl alles "
            "pausiert war (gemessen ~2 % CPU, jetzt ~0,3 %).\n\n"
            "**Erfordert einen Re-Import des Wallpaper-Bundles** — die "
            "Änderung steckt in der Wallpaper-Seite. Configurator → "
            "System → *Wallpaper-Bundles neu importieren…*, danach das "
            "Wallpaper in Wallpaper Engine erneut zuweisen. Steam-"
            "Workshop-Abonnenten bekommen es automatisch, sobald der "
            "Eintrag aktualisiert ist.\n"
        ),
    },
    "2.4.3-beta.1": {
        "title_en": "What's new in v2.4.3-beta.1",
        "title_de": "Was ist neu in v2.4.3-beta.1",
        "body_en": (
            "Maintenance beta. No new features — this one is about making "
            "the next bug easier to find and report.\n\n"
            "**Re-import now tells the truth about Workshop copies**\n"
            "- If your wallpaper came from a Steam Workshop subscription, "
            "*Re-import wallpaper bundles* could never update it — that "
            "copy is managed by Steam. It reported success anyway, which "
            "is how the v2.4.2 fix failed to reach the person who "
            "reported the bug it fixed. It now detects the subscription "
            "and tells you what actually works: Steam delivers the "
            "update, then re-apply the wallpaper in Wallpaper Engine.\n\n"
            "**Readable logs**\n"
            "- Every log line now carries a timestamp. Previously there "
            "were none at all, so a diagnostics bundle showed what "
            "happened but not when.\n"
            "- The UDP frame-counter line was firing every few seconds "
            "and had crowded roughly everything else out of the log. It "
            "now appears about once every ten minutes.\n"
            "- The bridge notes when the machine wakes from sleep, so "
            "sleep-related reports are readable at a glance.\n\n"
            "**Under the hood**\n"
            "- Added a regression test-suite (77 checks) covering the "
            "connection lifecycle and the “bridge offline” card, wired "
            "into CI. The v2.4.1/v2.4.2 episode — a bug that took two "
            "releases and one wrong fix — is the reason.\n"
        ),
        "body_de": (
            "Wartungs-Beta. Keine neuen Funktionen — es geht darum, den "
            "nächsten Fehler leichter auffindbar zu machen.\n\n"
            "**Re-Import sagt die Wahrheit über Workshop-Kopien**\n"
            "- Wenn dein Wallpaper aus einem Steam-Workshop-Abo stammt, "
            "konnte *Wallpaper-Bundles neu importieren* es nie "
            "aktualisieren — diese Kopie verwaltet Steam. Trotzdem wurde "
            "Erfolg gemeldet; genau so erreichte der v2.4.2-Fix die "
            "Person nicht, die den behobenen Bug gemeldet hatte. Jetzt "
            "wird das Abo erkannt und der Weg genannt, der wirklich "
            "funktioniert: Steam liefert das Update, danach das "
            "Wallpaper in Wallpaper Engine erneut zuweisen.\n\n"
            "**Lesbare Logs**\n"
            "- Jede Log-Zeile hat jetzt einen Zeitstempel. Vorher gab es "
            "gar keine — ein Diagnose-Paket zeigte, was passiert ist, "
            "aber nicht wann.\n"
            "- Die UDP-Frame-Zählzeile feuerte alle paar Sekunden und "
            "hatte praktisch alles andere aus dem Log verdrängt. Sie "
            "erscheint jetzt etwa alle zehn Minuten.\n"
            "- Die Bridge vermerkt, wenn der Rechner aus dem "
            "Ruhezustand aufwacht — Sleep-Meldungen sind damit auf "
            "einen Blick lesbar.\n\n"
            "**Unter der Haube**\n"
            "- Neue Regressions-Testsuite (77 Checks) für den "
            "Verbindungs-Lebenszyklus und die „Bridge offline\"-Karte, "
            "in die CI eingebunden. Anlass ist die v2.4.1/v2.4.2-"
            "Episode: ein Bug, der zwei Releases und einen falschen Fix "
            "gekostet hat.\n"
        ),
    },
    "2.4.2": {
        "title_en": "What's new in v2.4.2",
        "title_de": "Was ist neu in v2.4.2",
        "body_en": (
            "Fixes the “bridge offline” notification that could stay on "
            "screen after waking the PC from sleep, reported in issue "
            "#2 and tracked down from a user's bridge log.\n\n"
            "**Wallpaper Engine users need one extra step.** The fix is "
            "in the wallpaper page itself, which WE keeps cached. Open "
            "the Configurator, go to **System**, and click **Re-import "
            "wallpaper bundles…**, then re-apply the wallpaper to your "
            "monitor in WE. Lively users are updated automatically by "
            "the same button.\n\n"
            "**What was wrong**\n"
            "- The connection was never broken. Wallpaper Engine "
            "re-delivers the `screenIndex` property when the PC wakes, "
            "which closes and reopens the connection. Each reconnect left "
            "the previous connection's close-handler armed — and when one "
            "of those fired *after* the new connection was already "
            "healthy, it raised the standby card over a working link. "
            "Nothing ever cleared it again, so the card stayed up "
            "indefinitely while frames kept arriving and the canvas kept "
            "rendering.\n"
            "- Stale handlers are now detached on every reconnect, and "
            "late events from superseded connections are ignored.\n"
            "- The card is no longer driven purely by connect/disconnect "
            "events. A reconciler compares it against the real connection "
            "state twice a second, so any missed or out-of-order event "
            "now self-corrects within about half a second instead of "
            "needing a bridge restart.\n"
            "- Added a sleep/resume detector: on wake the reconnect delay "
            "resets to its minimum instead of sitting at the 30-second "
            "ceiling it had backed off to while suspended.\n\n"
            "**Also in this release**\n"
            "- The bridge now pings each connected wallpaper page every "
            "20 s and closes connections that stop answering. This was "
            "first shipped as v2.4.1-beta.1 against a different theory "
            "of issue #2; it turned out not to be the cause, but it "
            "stays in — leaving half-open sockets undetected was wrong "
            "regardless.\n"
        ),
        "body_de": (
            "Behebt die „Bridge offline\"-Benachrichtigung, die nach dem "
            "Aufwachen aus dem Ruhezustand stehen bleiben konnte — "
            "gemeldet in Issue #2 und über das Bridge-Log eines Nutzers "
            "gefunden.\n\n"
            "**Wallpaper-Engine-Nutzer brauchen einen Extra-Schritt.** "
            "Der Fix steckt in der Wallpaper-Seite selbst, die WE "
            "zwischenspeichert. Im Configurator unter **System** auf "
            "**Wallpaper-Bundles neu importieren…** klicken und danach "
            "das Wallpaper in WE erneut zuweisen. Bei Lively erledigt "
            "derselbe Button alles automatisch.\n\n"
            "**Was kaputt war**\n"
            "- Die Verbindung war nie unterbrochen. Wallpaper Engine "
            "liefert beim Aufwachen die `screenIndex`-Property erneut "
            "aus, was die Verbindung schließt und neu öffnet. Jeder "
            "Reconnect ließ den Close-Handler der vorherigen Verbindung "
            "scharf — und wenn einer davon *nach* dem erfolgreichen "
            "Neuaufbau feuerte, blendete er die Standby-Karte über eine "
            "funktionierende Verbindung ein. Etwas, das sie wieder "
            "ausblendet, gab es nicht: Die Karte blieb dauerhaft stehen, "
            "während weiter Frames ankamen und die Canvas lief.\n"
            "- Alte Handler werden jetzt bei jedem Reconnect abgehängt, "
            "und späte Events überholter Verbindungen ignoriert.\n"
            "- Die Karte hängt nicht mehr allein an Connect/Disconnect-"
            "Events: Ein Abgleich prüft zweimal pro Sekunde den echten "
            "Verbindungszustand. Verpasste oder vertauschte Events "
            "korrigieren sich damit in etwa einer halben Sekunde selbst, "
            "statt einen Bridge-Neustart zu brauchen.\n"
            "- Neu: eine Sleep/Resume-Erkennung. Nach dem Aufwachen "
            "springt die Reconnect-Wartezeit auf den Minimalwert zurück, "
            "statt auf den 30 Sekunden zu verharren, auf die sie im "
            "Ruhezustand hochgelaufen war.\n\n"
            "**Ebenfalls in diesem Release**\n"
            "- Die Bridge pingt jetzt alle 20 s jede verbundene "
            "Wallpaper-Seite und schließt Verbindungen, die nicht mehr "
            "antworten. Das kam zuerst als v2.4.1-beta.1 unter einer "
            "anderen Annahme zu Issue #2; sie war nicht die Ursache, "
            "bleibt aber drin — halb offene Sockets unerkannt zu lassen "
            "war ohnehin falsch.\n"
        ),
    },
    "2.4.1-beta.1": {
        "title_en": "What's new in v2.4.1-beta.1",
        "title_de": "Was ist neu in v2.4.1-beta.1",
        "body_en": (
            "Beta build with a fix for the “bridge offline” notification "
            "that stuck around after waking the PC from sleep.\n\n"
            "**Sleep / resume**\n"
            "- After a Windows sleep/resume the local connection between "
            "the bridge and each wallpaper page could come back "
            "half-open: the bridge kept writing frames into a socket "
            "nobody was reading, and neither side ever noticed the other "
            "was gone. The result was a permanent “bridge offline” card "
            "until you restarted the bridge manually.\n"
            "- The bridge now pings every connected wallpaper page every "
            "20 seconds and closes connections that stop answering. A "
            "proper close is what the wallpaper page needs to trigger its "
            "own reconnect, so the notification should now clear on its "
            "own within roughly a minute of waking up.\n"
            "- Also fixed: a client connected to several screens was only "
            "removed from one of them on disconnect, and sockets already "
            "in the process of closing are no longer written to.\n\n"
            "**Testing this**\n"
            "- Please report back if the notification still sticks after "
            "a resume — and roughly how long you waited. The bridge log "
            "(`%LOCALAPPDATA%\\SignalRGBWallpaper\\logs`) now records "
            "`[ws] client idle …` / `keepalive ping failed` lines when it "
            "reaps a dead connection, which tells us whether the new code "
            "fired at all.\n"
        ),
        "body_de": (
            "Beta-Build mit einem Fix für die „Bridge offline\"-"
            "Benachrichtigung, die nach dem Aufwachen aus dem "
            "Ruhezustand hängen blieb.\n\n"
            "**Ruhezustand / Aufwachen**\n"
            "- Nach einem Windows-Sleep/Resume konnte die lokale "
            "Verbindung zwischen Bridge und Wallpaper-Seite halb offen "
            "zurückkommen: Die Bridge schrieb weiter Frames in einen "
            "Socket, den niemand mehr las, und keine Seite bemerkte, "
            "dass die andere weg war. Ergebnis war eine dauerhafte "
            "„Bridge offline\"-Karte, bis man die Bridge manuell neu "
            "startete.\n"
            "- Die Bridge pingt jetzt alle 20 Sekunden jede verbundene "
            "Wallpaper-Seite und schließt Verbindungen, die nicht mehr "
            "antworten. Genau dieses saubere Schließen braucht die "
            "Wallpaper-Seite, um ihren eigenen Reconnect auszulösen — "
            "die Benachrichtigung sollte also innerhalb von etwa einer "
            "Minute nach dem Aufwachen von selbst verschwinden.\n"
            "- Außerdem behoben: Ein Client, der auf mehreren Screens "
            "verbunden war, wurde beim Trennen nur von einem entfernt; "
            "und Sockets, die bereits geschlossen werden, werden nicht "
            "mehr beschrieben.\n\n"
            "**Zum Testen**\n"
            "- Bitte meldet zurück, ob die Benachrichtigung nach einem "
            "Resume weiterhin hängen bleibt — und wie lange ihr ungefähr "
            "gewartet habt. Das Bridge-Log "
            "(`%LOCALAPPDATA%\\SignalRGBWallpaper\\logs`) schreibt jetzt "
            "`[ws] client idle …` / `keepalive ping failed`, wenn eine "
            "tote Verbindung abgeräumt wird — daran sehen wir, ob der "
            "neue Code überhaupt gegriffen hat.\n"
        ),
    },
    "2.4.0": {
        "title_en": "What's new in v2.4.0",
        "title_de": "Was ist neu in v2.4.0",
        "body_en": (
            "Smooth ambient effects on high-refresh monitors, plus clearer "
            "host-compatibility hints in the Configurator.\n\n"
            "**Effects**\n"
            "- The glow grid (Pixel Grid layout) now lands on its own GPU "
            "compositing layer, so the per-frame blur recompute doesn't "
            "block the ambient / pixelfx rAF chains on 144 Hz / 240 Hz "
            "monitors anymore. Same isolation applied to the ambient and "
            "pixelfx canvases.\n"
            "- The Configurator's Grid renderer dropdown now recommends "
            "**Canvas** by default and explains the trade-off: Canvas is "
            "one putImageData call per frame and frees the main thread, "
            "while DOM does up to 1024 style writes per frame and can "
            "stutter on high-refresh setups.\n\n"
            "**Wallpaper Engine compatibility**\n"
            "- Three pixelfx / mousefx effects now carry a “Lively only” "
            "badge in the picker: Hover-Glow, Water-Ripple, and Liquid "
            "Distortion. Wallpaper Engine's bundled CEF doesn't render "
            "the underlying SVG filters and canvas gradients the way "
            "modern Chromium / Lively does, so these stay marked clearly "
            "instead of silently misbehaving in WE.\n\n"
            "**Configurator polish**\n"
            "- This “What's new” modal pops once after each bridge "
            "update; re-open any time via the header button next to "
            "“Tour”.\n"
        ),
        "body_de": (
            "Smoothere Ambient-Effekte auf High-Refresh-Monitoren, plus "
            "klarere Host-Kompatibilitätshinweise im Configurator.\n\n"
            "**Effekte**\n"
            "- Das Glow-Raster (Pixel-Grid-Layout) landet jetzt auf einem "
            "eigenen GPU-Compositing-Layer, damit der per-Frame Blur-"
            "Recompute nicht mehr die Ambient/Pixelfx-rAF-Chains auf "
            "144-Hz/240-Hz-Monitoren blockiert. Selbe Isolation auf den "
            "Ambient- und Pixelfx-Canvases.\n"
            "- Das Grid-Renderer-Dropdown im Configurator empfiehlt jetzt "
            "**Canvas** als Default und erklärt den Trade-off: Canvas "
            "macht ein putImageData pro Frame und entlastet den Main-"
            "Thread, während DOM bis zu 1024 style-writes pro Frame "
            "macht und auf High-Refresh-Setups ruckeln kann.\n\n"
            "**Wallpaper-Engine-Kompatibilität**\n"
            "- Drei Pixelfx/Mousefx-Effekte tragen jetzt ein „Nur "
            "Lively\"-Badge im Picker: Hover-Glow, Wasserwelle und "
            "Flüssige Verzerrung. Die mitgelieferte CEF-Version von "
            "Wallpaper Engine rendert die zugrundeliegenden SVG-Filter "
            "und Canvas-Gradients nicht so wie modernes Chromium / "
            "Lively, deshalb sind diese Effekte jetzt klar markiert "
            "statt in WE still kaputtzugehen.\n\n"
            "**Configurator-Politur**\n"
            "- Dieses „Was ist neu\"-Modal erscheint einmal nach jedem "
            "Bridge-Update; jederzeit wieder öffnen über den Header-"
            "Button neben „Tour\".\n"
        ),
    },
}


def _release_notes_for(version: str) -> dict:
    """Return the {title_*, body_*} dict for the given version, or a
    generic stub if we don't have hand-written notes for it yet.
    Keeps the Configurator code path uniform — it always renders
    something, never nothing."""
    notes = RELEASE_NOTES.get(version)
    if notes:
        return dict(notes, version=version)
    return {
        "version": version,
        "title_en": f"What's new in v{version}",
        "title_de": f"Was ist neu in v{version}",
        "body_en": (
            f"Bridge updated to **v{version}**. Detailed per-commit "
            "release notes are in the full changelog on GitHub — use "
            "the *Open full changelog* button below."
        ),
        "body_de": (
            f"Bridge auf **v{version}** aktualisiert. Detaillierte "
            "Per-Commit-Release-Notes findest du im vollständigen "
            "Changelog auf GitHub — Button *Open full changelog* unten."
        ),
    }
