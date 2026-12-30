"""The launcher's own words, English and German — work order 457; French,
Spanish and Italian in `texts_more` (459).

HD EXTENSION launcher. Kept here and not in `assets/shared/lang`: the window
changes its language on the spot, before the game's tables are loaded.
"""

from launcher.texts_more import ES, FR, IT

EN = {
    "display": "DISPLAY", "game": "GAME", "updates": "UPDATES",
    "size": "Window size", "mode": "Mode", "window": "Window",
    "fullscreen": "Fullscreen",
    "display_note": "F7 and F11 in the game change these too.",
    "language": "Language", "graphics": "Graphics mod",
    "default": "OrionLayer default", "own": "Own mod folder",
    "rules": "Game rules (engine mod)", "rules_own": "As in orion2re.cfg",
    "rules_note": "Experimental with the HD screens. A save keeps the rules "
                  "it was made with.",
    "german_missing": "German game texts are missing. Choose the folder of a "
                      "German Master of Orion 2; it is only read.",
    "german_make": "The German texts are made when you press PLAY.",
    "german_folder": "German game folder...",
    "installed": "Installed", "check_now": "Check now",
    "checking": "Checking...", "current": "You are up to date.",
    "no_check": "Not checked yet.",
    "no_answer": "No answer from the update server.",
    "no_updates": "This copy cannot be updated from here.",
    "available": "Update {version} is available ({size}).",
    "behind": "{n} new change(s) are available.",
    "dirty": "This copy has local changes. Update it with git yourself.",
    "new_installer": "Version {version} needs a new installer from the "
                     "download page.",
    "engine_auto": "The engine is updated and built too (a few minutes).",
    "engine_manual": "The engine is out of date. See README, Updating.",
    "skipped": "Version {version} is skipped.",
    "update": "Update now", "skip": "Skip this version",
    "check_at_start": "Check at start",
    "films": "Ambassador films...", "setup": "Set up / uninstall",
    "play": "PLAY", "quit": "Quit", "close": "Close", "load": "Load",
    "all": "All", "have": "installed",
    "no_launcher": "Start without this window",
    "no_launcher_note": "Bring it back with: play.py --launcher",
    "no_launcher_win32": "Back with: Start menu, OrionLayer launcher",
    "no_launcher_linux": "Back with: right-click OrionLayer, Launcher",
    "working": "Working...", "done": "Done.", "failed": "Not done.",
    "films_title": "AMBASSADOR FILMS (optional)",
    "problems": "The game cannot start yet",
    "game_folder": "Game folder...", "engine_file": "Engine...",
    "no_dialog": "No folder dialog here; use: play.py --game DIR --engine "
                 "PATH",
}

DE = {
    "display": "ANZEIGE", "game": "SPIEL", "updates": "UPDATES",
    "size": "Fenstergröße", "mode": "Modus", "window": "Fenster",
    "fullscreen": "Vollbild",
    "display_note": "F7 und F11 im Spiel ändern das ebenfalls.",
    "language": "Sprache", "graphics": "Grafik-Mod",
    "default": "OrionLayer-Standard", "own": "Eigener Mod-Ordner",
    "rules": "Spielregeln (Engine-Mod)", "rules_own": "Wie in orion2re.cfg",
    "rules_note": "Mit den HD-Screens experimentell. Ein Spielstand behält "
                  "seine Regeln.",
    "german_missing": "Die deutschen Spieltexte fehlen. Wähle den Ordner "
                      "eines deutschen Master of Orion 2; er wird nur "
                      "gelesen.",
    "german_make": "Die deutschen Texte entstehen beim Klick auf SPIELEN.",
    "german_folder": "Deutscher Spielordner...",
    "installed": "Installiert", "check_now": "Jetzt suchen",
    "checking": "Suche...", "current": "Alles ist aktuell.",
    "no_check": "Noch nicht gesucht.",
    "no_answer": "Keine Antwort vom Update-Server.",
    "no_updates": "Diese Kopie lässt sich hier nicht aktualisieren.",
    "available": "Update {version} ist da ({size}).",
    "behind": "{n} neue Änderung(en) sind da.",
    "dirty": "Diese Kopie hat eigene Änderungen. Bitte selbst mit git "
             "aktualisieren.",
    "new_installer": "Version {version} braucht einen neuen Installer von "
                     "der Download-Seite.",
    "engine_auto": "Die Engine wird mit aktualisiert und gebaut (einige "
                   "Minuten).",
    "engine_manual": "Die Engine ist veraltet. Siehe README, Updating.",
    "skipped": "Version {version} wird übersprungen.",
    "update": "Jetzt updaten", "skip": "Version überspringen",
    "check_at_start": "Beim Start suchen",
    "films": "Botschafter-Filme...", "setup": "Einrichten / entfernen",
    "play": "SPIELEN", "quit": "Beenden", "close": "Schließen",
    "load": "Laden", "all": "Alle", "have": "vorhanden",
    "no_launcher": "Ohne dieses Fenster starten",
    "no_launcher_note": "Zurück mit: play.py --launcher",
    "no_launcher_win32": "Zurück über: Startmenü, OrionLayer launcher",
    "no_launcher_linux": "Zurück über: Rechtsklick auf OrionLayer, Launcher",
    "working": "Läuft...", "done": "Fertig.", "failed": "Nicht erledigt.",
    "films_title": "BOTSCHAFTER-FILME (optional)",
    "problems": "Das Spiel kann noch nicht starten",
    "game_folder": "Spielordner...", "engine_file": "Engine...",
    "no_dialog": "Hier gibt es keinen Ordnerdialog; nutze: play.py --game "
                 "ORDNER --engine PFAD",
}

TABLES = {"en": EN, "de": DE, "fr": FR, "es": ES, "it": IT}
#: Each language in its own words, as the selector names them.
NAMES = {"en": "English", "de": "Deutsch", "fr": "Français",
         "es": "Español", "it": "Italiano"}


def text(language, key, **values):
    out = TABLES.get(language, EN).get(key) or EN[key]
    return out.format(**values) if values else out
