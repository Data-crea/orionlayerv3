#!/usr/bin/env python3
"""Rebuild everything a fresh clone is missing, then prove it worked.

The repository does not carry generated artwork: git stores images as
whole blobs rather than diffs, so every regeneration of an icon set
would leave a full extra copy in the history forever — and those are
exactly the sets that get regenerated. `.gitignore` says which, and
why each exception is an exception.

This script runs the generators in order and finishes with the smoke
test, so "did the clone come out complete?" has one answer instead of
a checklist. The smoke test and the git gate are the developer's: since
work order 189 they live in the developer store and are linked into a
developer's tree, so a player's clone has neither, and setup says so and
stops after the artwork. Everything it does is idempotent, and that is not a
figure of speech: every step here was checked byte-for-byte against
the committed file it replaces. `stars/` is deliberately absent —
`make_star_icons.py` no longer reproduces the trimmed sprites in the
tree, so those are committed rather than generated. A generator that
does not reproduce its own output has no business being in a setup
script.

    python tools/setup.py              # rebuild + verify
    python tools/setup.py --check      # report only, change nothing

What it does NOT do is touch anything derived from your Master of
Orion 2 installation. The context-help texts come from your own
HELP.LBX and the nebula sprites from your own STARBG.LBX; those are
separate, deliberate steps:

    python tools/help_extract.py                    # help texts
    python tools/nebula_extract.py /path/to/starbg.lbx
    python tools/techname_extract.py                # building names
    python tools/estrings_extract.py                # option strings
    python tools/raceicon_extract.py                # population figures
    python tools/maintext_extract.py                # system specials

Missing help texts are not an error — the popup says so and names the
command. The script reports their state and moves on.
"""
import argparse
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from core import basepack  # noqa: E402
from core.buildnames import name_file as build_name_file
from core.maintext import text_file as maintext_file  # noqa: E402
from core.shipparts import name_file as shipparts_file  # noqa: E402
from core.estrings import string_file as estrings_file  # noqa: E402
from core.hestrings import string_file as hestrings_file  # noqa: E402
from core.technames import name_file as technames_file  # noqa: E402
from core.billtext import message_file as billtext_file  # noqa: E402
from core.kentext import string_file as kentext_file  # noqa: E402
from screens.fleets.fltart import GAMEDATA as _fltart_gamedata  # noqa: E402
from screens.leaders.ldrart import GAMEDATA as _ldrart_gamedata  # noqa: E402
from screens.races.racesart import GAMEDATA as _racesart_gamedata  # noqa: E402
from screens.ship_design.sdart import GAMEDATA as _sdart_gamedata  # noqa: E402
from screens.audience.auart import GAMEDATA as _auart_gamedata  # noqa: E402
from screens.colony.colart import GAMEDATA as _colart_gamedata  # noqa: E402
from screens.ground_combat.gcart import GAMEDATA as _gcart_gamedata  # noqa: E402
from screens.info.infoart import REL as _infoart_rel  # noqa: E402
from core.skildesc import string_file as skildesc_file  # noqa: E402
from core.racestuf import string_file as racestuf_file  # noqa: E402
from core.techdesc import string_file as techdesc_file  # noqa: E402
from core.infotext import text_file as infotext_file  # noqa: E402
from screens.colony_summary.colonyfigures import (  # noqa: E402
    FIGURE_DIR, all_names)
from core.config import load_settings      # noqa: E402
from core.helptext import help_file        # noqa: E402

#: Where git looks for this project's hooks. A clone does not inherit git
#: config, so setup switches it on; the smoke test holds this line to the
#: directory. ONE SETTING SWITCHES BOTH HOOKS ON, which is why there is
#: nothing per-hook to install here.
#:
#:   pre-commit  the FAST tier — refuses the commit on any exit but 0
#:               (work order 126 part B, decision 31)
#:   pre-push    the FULL suite — refuses the push on any exit but 0, and
#:               on a PASSED line that says FAST TIER (work order 158)
#:
#: The pair is the point: the commit gate got cheaper in work order 158
#: and the checks it stopped running did not become optional, they moved
#: one step later. A clone with only one of the two is a clone with a
#: hole in it, so `--check` reports them separately.
HOOKS_PATH = "tools/githooks"

#: Hooks that must exist in HOOKS_PATH and be executable. Named rather
#: than globbed: a hook that silently disappeared is the failure this
#: list exists to make loud.
HOOKS = ("pre-commit", "pre-push")

GM = os.path.join(ROOT, "screens", "galaxy_map", "assets")
CS = os.path.join(ROOT, "screens", "colony_summary", "assets")
#: IMPORTED, not spelled again — `fltart.GAMEDATA` is where the
#: loader looks and therefore the only place that may decide it.
FLEET_GAMEDATA = _fltart_gamedata
LEADER_GAMEDATA = _ldrart_gamedata
RACES_GAMEDATA = _racesart_gamedata
DESIGN_GAMEDATA = _sdart_gamedata
AUDIENCE_GAMEDATA = _auart_gamedata
COLONY_GAMEDATA = _colart_gamedata
INVASION_GAMEDATA = _gcart_gamedata

#: (tool, arguments, a path that must exist afterwards, what it is)
STEPS = [
    ("make_ship_icons.py", [],
     os.path.join(GM, "ships", "player"),
     "ship and monster steps, scaled from ships/_src/"),
    ("make_black_hole_master.py", [],
     os.path.join(GM, "black_hole.png"),
     "rotatable black hole master"),
    ("make_output_icons.py", [],
     os.path.join(CS, "output", "morale_low.png"),
     "6 output panel icons, cut from assets/_src/output/"),
    ("make_surface_tiles.py", [],
     os.path.join(CS, "surfaces", "gaia.png"),
     "10 planet surface pictures, cut from assets/_src/surfaces/"),
    ("hud_cut.py", [],
     os.path.join(ROOT, "assets", "shared", "hud", "cut",
                  "title_plate.png"),
     "12 HUD icons and the title plate, cut from assets/shared/hud/ "
     "(decision 71)"),
    # THE COLONY FRAME PLATES ARE GONE — Phase B, 12 September 2026,
    # decision 55. They were decision 49's derived files and needed a
    # step here; the colony screen wears one fixed image now and
    # `frame_build.py` is deleted with the rest of the plate
    # machinery. Nothing replaces the step. (The research panel's cut
    # from the Fleets artwork, `make_research_frame.py`, went with work
    # order 190: nothing drew it since decision 71.)
]

#: Inputs the steps cut from (tree path; since work order 241 every
#: picture among them is in the base pack, `basepack.source` finds it).
#: If one of these is missing the install is broken, not incomplete.
_GM = os.path.join("screens", "galaxy_map", "assets")
_CS = os.path.join("screens", "colony_summary", "assets")
REQUIRED_INPUTS = [
    (basepack.source(os.path.join(_GM, "ships", "_src"), ROOT),
     "HD ship masters"),
    # No frame.png is required any more: work orders 189 and 190 removed
    # them, since decision 71 draws no frame and the smoke test holds the
    # boxes to what the screens draw.
    (os.path.join(ROOT, "screens", "colony_summary",
                  "layout_reference.json"), "colony layout reference"),
    (basepack.source(os.path.join(_GM, "_black_hole_src.png"), ROOT),
     "black hole source"),
    (basepack.source(os.path.join(_CS, "_src", "output", "symbols.png"),
                     ROOT), "output icon sheet"),
    (basepack.source(os.path.join(_CS, "_src", "output", "normal_moral.png"),
                     ROOT), "normal morale mask sheet"),
    (basepack.source(os.path.join(_CS, "_src", "output", "low_moral.png"),
                     ROOT), "low morale mask sheet"),
    (basepack.source(os.path.join(_CS, "_src", "surfaces",
                                  "planet_surfaces.png"), ROOT),
     "planet surface sheet"),
    (basepack.source(os.path.join(_GM, "stars"), ROOT), "star sprites"),
]

def effective_language(settings):
    """The language the game runs in: the player's own switch in
    `user_settings.json` (the OrionLayer window), else settings.json's —
    `main.py` reads them in that order, and a player who switched to German
    in the window was told here about the English files (WO 427). Read-only:
    nothing is migrated or written."""
    lang = (settings or {}).get("language", "en")
    try:
        import json
        from core import usersettings
        with open(usersettings.default_path(), encoding="utf-8-sig") as fh:
            own = json.load(fh).get("language")
        if isinstance(own, str) and own:
            lang = own
    except (OSError, ValueError, AttributeError, ImportError):
        pass
    return lang


def from_game(settings=None):
    """Files derived from the user's own MOO2 — reported, never run.

    [(path, what, command)]. The help entry is built from the
    language in settings.json rather than from a fixed
    `help_en.json`, because that is the file `HelpText` reads: a
    German install extracted `help_de.json` correctly and was still
    told here that the texts were absent, while an English file with
    `"language": "de"` set was reported ok and showed placeholders in
    game. Both directions were wrong, and neither is visible from
    the report alone.
    """
    # settings passed in are taken as they are (a check, a tool); the
    # default case reads what the player runs with
    lang = (settings.get("language", "en") if settings is not None
            else effective_language(load_settings()))
    cmd = "python tools/help_extract.py"
    if lang != "en":
        cmd += f" --lang {lang}"
    return [
        (os.path.join(ROOT, *help_file(lang).split("/")),
         f"context-help texts ({lang}) — without them every right "
         f"click shows a placeholder, not the game's text",
         cmd),
        (os.path.join(GM, "nebula_ref"),
         "nebula reference (unlocks 2 smoke assertions)",
         "python tools/nebula_extract.py /path/to/starbg.lbx"),
        (os.path.join(ROOT, *build_name_file(lang).split("/")),
         f"building names ({lang}) — without them the colony summary's "
         f"BUILDING column says so instead of naming what is being "
         f"built",
         "python tools/techname_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        # THE SAME EXTRACTION WRITES A SECOND FILE (fundament 64): the
        # ship part names for the Planets panel's monster values.
        (os.path.join(ROOT, *shipparts_file(lang).split("/")),
         f"ship part names ({lang}) — without them the Planets panel "
         f"shows weapon, shield, special and hull numbers instead of "
         f"names",
         "python tools/techname_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        # AND A THIRD FILE OUT OF THE SAME BLOCK (work order 130 D):
        # the research field and application names, which are the first
        # two tables TECHNAME's walk passes on its way to the buildings.
        (os.path.join(ROOT, *technames_file(lang).split("/")),
         f"research names ({lang}) — without them the research select "
         f"screen cannot name a field or a choice, and hands over to "
         f"the fallback view rather than drawing numbers",
         "python tools/techname_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        # BILLTEXT.LBX: the research panel's own wording. A message per
        # six LBX entries, one per language — not a block like the rest
        # (jim.cpp:336-359).
        (os.path.join(ROOT, *billtext_file(lang).split("/")),
         f"research panel wording ({lang}) — without them the panel "
         f"has no 'Pure research' row label, no 'Research cost: ' and "
         f"no category names, and falls back",
         "python tools/billtext_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        # FONTS.LBX: the six font styles' pixel heights, measured by the
        # original's own table (fonts.cpp:135-154). Nothing draws from it
        # yet — it turns the sizes measured off screenshots into
        # transcriptions (state `core.fonts`); 
        (os.path.join(ROOT, "assets", "shared", "fonts", "font_styles.json"),
         "font style heights (not drawn from yet; the sizes the layout "
         "measured off screenshots become transcriptions)",
         "python tools/font_extract.py"),
        # MAINTEXT.LBX: the system-special descriptions. Nothing draws
        # them yet — the galaxy map's popups are their own brief.
        (os.path.join(ROOT, *maintext_file(lang).split("/")),
         f"system special descriptions ({lang}) — not drawn yet; the "
         f"galaxy map's popups will read them",
         "python tools/maintext_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        # TWO FILES FOR ONE COLUMN, and the second is the one that
        # matters more often. `COLBLDG::Selection_Name_` sends a
        # BUILDING id to techname.lbx and an OPTION id to
        # estrings.lbx, and Trade Goods — what an idle colony
        # produces, and what every row of the reference save produces
        # — is an option. Extracting only the names above leaves the
        # column blank on exactly the saves a player is most likely
        # to open, which is how it stayed blank until 7 September
        # 2026.
        (os.path.join(ROOT, *estrings_file(lang).split("/")),
         f"option strings ({lang}) — without them the BUILDING column "
         f"is blank for Trade Goods, Housing and every other "
         f"non-building the game can produce",
         "python tools/estrings_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        # HAROLD'S MESSAGE STRINGS (brief 101): the Planets list's
        # "-25% prod", "%d prod/worker", "%d max pop" and its status
        # line come from HESTRNGS.LBX, decision 38's pattern.
        (os.path.join(ROOT, *hestrings_file(lang).split("/")),
         f"message strings ({lang}) — without them the Planets list "
         f"shows its values without the original's wording",
         "python tools/hestrings_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        # THE POPULATION FIGURES (decision 50). Checked by the FIRST
        # file of the set rather than by the directory: an interrupted
        # extraction leaves a directory that exists and is short, and
        # a check on the directory would call that done. The loader
        # reports "partial" for the same reason.
        (os.path.join(ROOT, FIGURE_DIR, all_names()[0]),
         f"population figures ({len(all_names())} sprites) — without "
         f"them the colony summary draws coloured cells instead of "
         f"the game's own colonists",
         "python tools/raceicon_extract.py"),
        # TECHDESC.LBX (work order 185): the Ship Designer's special
        # descriptions and weapon notes.
        (os.path.join(ROOT, *techdesc_file(lang).split("/")),
         f"ship design descriptions ({lang}) — without them the Ship "
         f"Designer shows its specials and weapons without the game's "
         f"one-line descriptions",
         "python tools/techdesc_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        # KENTEXT.LBX: the weapon firing-arc words. **REGISTERED
        # 20 September 2026 — it had been missing since the extractor
        # was written**, so a clone was never told to run it and this
        # report never said the file was absent. Found by the check
        # below, which is the whole reason the check exists.
        (os.path.join(ROOT, *kentext_file(lang).split("/")),
         f"weapon firing-arc words ({lang}) — without them the Fleets "
         f"ship panel lists a weapon with no arc after its name",
         "python tools/kentext_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        # THE FLEETS SCREEN'S OWN ARTWORK (work order 142 D1), the
        # second one that was missing here. Checked by `manifest.json`
        # rather than by the directory, for the reason the population
        # figures give: an interrupted extraction leaves a directory
        # that exists and is short.
        (os.path.join(FLEET_GAMEDATA, "manifest.json"),
         "Fleets ship pictures — without them a grid cell shows the "
         "builder's colour and the ship's name instead of the "
         "original's own picture",
         "python tools/fleet_art_extract.py"),
        # THE LEADERS SCREEN (work order 167): its own artwork — the
        # portraits, the skill icons, the buttons, the galaxy box's
        # stars, the hire popup — and the skill help texts. Checked by
        # the manifest for the same reason as the Fleets art.
        (os.path.join(LEADER_GAMEDATA, "manifest.json"),
         "Leaders screen artwork — without it a row shows no portrait "
         "and no skill icons, and the buttons are drawn as words",
         "python tools/officer_art_extract.py"),
        # THE RACES SCREEN (work order 175 C): the race portraits, the
        # eliminated overlay and the spy icons out of RACES.LBX.
        (os.path.join(RACES_GAMEDATA, "manifest.json"),
         "Races screen artwork — without it a race's panel shows a plate "
         "instead of its portrait and its spies as a number",
         "python tools/races_art_extract.py"),
        # THE COLONY SCREEN (work order 223): the sky, the climates'
        # grounds, the system display's planets and the screen's palette.
        (os.path.join(COLONY_GAMEDATA, "manifest.json"),
         "colony screen pictures — without them the colony's world is "
         "decision 58's painting and the system display shows climate "
         "discs instead of the game's planets",
         "python tools/colony_art_extract.py"),
        # THE INVASION (work order 232 C): the ground combat's troops, its
        # frame and explosions, the colony combat popup's icons, planets,
        # colonists and troops, the popup's palette and the glass table.
        (os.path.join(INVASION_GAMEDATA, "manifest.json"),
         "invasion pictures — without them the invasion popup shows its "
         "words and buttons without pictures, and the ground combat its "
         "boxes and the colony's ground without the troops",
         "python tools/invasion_art_extract.py"),
        # THE SHIP DESIGNER (work order 185): its arc pictures and palette.
        (os.path.join(DESIGN_GAMEDATA, "manifest.json"),
         "Ship Designer artwork — without it the weapon picker shows no arc "
         "picture and the ship picture is not drawn",
         "python tools/design_art_extract.py"),
        # THE AUDIENCE (work order 185): the rooms, ambassadors and palettes.
        (os.path.join(AUDIENCE_GAMEDATA, "manifest.json"),
         "audience artwork — without it the audience shows its panels on "
         "black, without the room and the ambassador",
         "python tools/audience_art_extract.py"),
        # THE INFO SCREEN'S TECH REVIEW PICTURES (work order 196 F).
        (os.path.join(ROOT, *_infoart_rel.split("/"), "manifest.json"),
         "Tech Review pictures — without them the Info screen's Tech Review "
         "shows an empty picture box",
         "python tools/info_art_extract.py"),
        # THE STAR SYSTEM WINDOW'S FLEET PICTURES (work order 326 C). Checked
        # by the first picture, as the population figures are: a .json here
        # would also have to be on check 062's absent-allowed list.
        (os.path.join(GM, "gamedata", "sysship_273.bin"),
         "star system window fleet pictures — without them the window's "
         "fleet bar shows the map's ship icon instead of the original's",
         "python tools/sysship_art_extract.py"),
        # THE TURN POPUPS' PICTURES (work order 402): the GNN news pictures
        # and the Antaran room. Checked by the first picture, as the fleet
        # pictures are (a .json here would also have to be on check 062's
        # absent-allowed list).
        (os.path.join(ROOT, "assets", "shared", "turnpopup", "gamedata",
                      "event_0.bin"),
         "turn popup pictures — without them the GNN popup draws the studio "
         "for every event and the Antaran room draws its text panel",
         "python tools/popup_art_extract.py"),
        # THE SCORE SCREEN'S PORTRAITS (work order 406): checked by the first
        # picture, as the popups' are.
        (os.path.join(ROOT, "assets", "shared", "score", "gamedata",
                      "score_2.bin"),
         "score screen portraits — without them the eliminated players are "
         "named on their lines and no portrait is drawn",
         "python tools/score_art_extract.py"),
        # THE TACTICAL BATTLE (work order 197 C): ships, planets, ordnance,
        # effects and the battle palette.
        (os.path.join(ROOT, "screens", "combat", "assets", "gamedata",
                      "manifest.json"),
         "battle artwork — without it the HD battle draws its units as rings "
         "on black",
         "python tools/combat_art_extract.py"),
        # THE INFO SCREEN (work order 175 D): the Reference topic lists,
        # the trait names and the Tech Review's group names.
        (os.path.join(ROOT, *infotext_file(lang).split("/")),
         f"Info screen texts ({lang}) — without them the Reference lists "
         f"no topics and Race Statistics names no traits",
         "python tools/infotext_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        (os.path.join(ROOT, *skildesc_file(lang).split("/")),
         f"officer skill help texts ({lang}) — without them a right "
         f"click on a leader's skill opens a box that says the text is "
         f"not extracted",
         "python tools/skildesc_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
        # SELECT RACE'S TRAITS (work order 209 A2): the stock races'
        # records and the trait names, every language in one file.
        (os.path.join(ROOT, *racestuf_file(lang).split("/")),
         f"race traits ({lang}) — without them Select Race lists no "
         f"traits, only the command that extracts them",
         "python tools/racestuf_extract.py"
         + (f" --lang {lang}" if lang != "en" else "")),
    ]


def run(tool, extra):
    """Run a generator. Returns True on success."""
    path = os.path.join(ROOT, "tools", tool)
    proc = subprocess.run([sys.executable, path] + extra,
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        print(f"    FAILED: {tool}")
        for line in (proc.stderr or proc.stdout).strip().splitlines()[-6:]:
            print(f"      {line}")
        return False
    return True


def engine_report(tree=None):
    """The orion2re build this tree needs, as lines — work order 181: a
    fresh clone on another machine is told WHICH open fixes, not only
    that `version_check` exists. The list's one home is
    `version_check.LOCAL_PATCHES`; smoke check 090r holds these lines,
    the patch table (dev:doc/engine_patches.md) and the fundament's line
    to it. Every README section a line names is a heading there (090zzzf,
    work order 249)."""
    import version_check
    out = ["\n  The orion2re build it needs (README, tools/version_check.py):",
           "    the fork Data-crea/orion2re, branch orionlayer (v2.0.3 or later), "
           "-DORION2RE_EXT=ON, with every engine change OrionLayer needs; "
           "checked by their markers: open fixes "
           + ", ".join(str(n) for n in version_check.required_fixes())]
    tree, missing = version_check.tree_report(tree)
    if tree is None:
        # Work order 230 F: what a STRANGER can do. Since work order 243
        # the engine is public, and OrionLayer's README builds it.
        # Work order 282: say WHERE it looks — the engine's SOURCE is what
        # is checked, not the program, and a stranger whose clone sat
        # elsewhere was only told "not found"
        out.append("    no orion2re source found here: setup looks beside "
                   "this folder (../orion2re), then in ~/orion2re.")
        out.append("    The engine's clone belongs beside this folder (README, "
                   "\"Getting started\": steps 1 and 2 in the same folder).")
        out.append("    Without it OrionLayer still starts: python main.py "
                   "shows the screens, with no game.")
        # Data, work order 282: a player never switches to the fork's page
        out.append("    To play you need that engine (github.com/Data-crea/"
                   "orion2re, branch orionlayer) built as README, \"Getting "
                   "started\", says: tools/install.sh, or step 1.")
        out.append("    Once you have the program: python play.py --engine "
                   "PATH --game DIR (README, \"Where your game and engine "
                   "are\").")
    elif missing:
        out.append(f"    {tree}: MISSING {', '.join(missing)} — "
                   f"python tools/version_check.py names the patch command")
    else:
        out.append(f"    {tree}: every one of them applied")
    return out


def extract(cmd):
    """Run one extractor of `from_game()` (work order 243, `--extract`).
    The nebula extractor is told the game's own STARBG.LBX."""
    from core import paths
    args = cmd.split()[1:]
    if "/path/to/starbg.lbx" in args:
        lbx = next((os.path.join(d, f) for d in paths.game_dirs()
                    if os.path.isdir(d) for f in os.listdir(d)
                    if f.upper() == "STARBG.LBX"), None)
        if lbx is None:
            return False
        args[args.index("/path/to/starbg.lbx")] = lbx
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    return subprocess.run([sys.executable, *args], cwd=ROOT, env=env,
                          capture_output=True).returncode == 0


def main():
    ap = argparse.ArgumentParser(
        description="Rebuild generated assets after a clone.")
    ap.add_argument("--check", action="store_true",
                    help="report what is missing, change nothing")
    ap.add_argument("--engine", metavar="PATH",
                    help="the orion2re program; saved in your OrionLayer "
                    "settings, as play.py --engine does")
    ap.add_argument("--game", metavar="DIR",
                    help="your Master of Orion 2 folder; saved in your "
                    "OrionLayer settings, as play.py --game does")
    ap.add_argument("--extract", action="store_true",
                    help="also run every extractor below that has not run: "
                    "the texts and pictures that come from your own Master "
                    "of Orion 2 (work order 243)")
    ap.add_argument("--astra", action="store_true",
                    help="also download and install the Astra look (a graphics "
                    "mod, about 420 MB; work order 447). The standard look "
                    "stays the default until you switch the mod on")
    ap.add_argument("--skip-smoke", action="store_true",
                    help="do not run the smoke test at the end")
    args = ap.parse_args()

    print("OrionLayer v3 setup\n")
    if (args.engine or args.game) and not args.check:
        from core import paths
        paths.remember(args.engine, args.game)
        print(f"  Saved: engine {paths.engine()}, game {paths.game_dir()}\n")

    # THE PICTURES ARE NOT IN THE REPOSITORY (work order 241): without the
    # base pack nothing below can be cut and no screen can be drawn, so
    # setup says where it looked and how to install it, and stops.
    pack = basepack.problems()
    if pack and not args.check:
        # Work order 243: a player gets the pack from this tree's release
        # (basepack.release_url), checked file by file as it is installed.
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import basepack as basepack_tool
        if basepack_tool.fetch(basepack.base_dir(),
                               log=lambda m: print("  " + m)) == 0:
            pack = basepack.problems()
    if pack:
        for line in pack:
            print("  " + line)
        return 1
    print(f"  Base pack: ok — {len(basepack.manifest()['files'])} pictures "
          f"in {basepack.base_dir()}\n")

    if args.astra:
        # HD EXTENSION (work order 447): the Astra pack is opt-in and never
        # part of the default install; `--check` only reports it.
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import astrapack
        rc = astrapack.check(log=lambda m: print("  " + m)) if args.check \
            else astrapack.check(log=lambda m: None)
        if rc and not args.check:
            rc = astrapack.fetch(log=lambda m: print("  " + m))
        print("  Astra pack: " + ("ok\n" if rc == 0 else "NOT installed\n"))

    missing_inputs = [(p, what) for p, what in REQUIRED_INPUTS
                      if not os.path.exists(p)]
    if missing_inputs:
        print("  These are committed files or base-pack pictures and should "
              "be here. An install missing them is broken, not incomplete:")
        for path, what in missing_inputs:
            print(f"    MISSING  {what} — {path}")
        return 1

    # A PLAYER'S CLONE HAS NO GATE AND NO SUITE (work order 189): both
    # live in the developer store, which a developer's tree links in at
    # their old paths (`dev:devlink.py`). Without them
    # there is nothing to switch on and nothing to verify, and that is
    # not a failure — the clone is complete for playing and modding.
    developer = os.path.isdir(os.path.join(ROOT, HOOKS_PATH))
    # ONLY WHERE THERE ARE HOOKS TO ASK ABOUT, and only if git exists: a
    # player's ZIP download has neither, and `subprocess.run` of a program
    # that is not there raises FileNotFoundError — which stopped the whole
    # install at this line, before it said anything about the pictures.
    hooks = None
    if developer and shutil.which("git"):
        hooks = subprocess.run(["git", "config", "--get", "core.hooksPath"],
                               cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    _missing = [h for h in HOOKS if developer
                if not os.access(os.path.join(ROOT, HOOKS_PATH, h), os.X_OK)]
    if _missing:
        print(f"  Git hooks: MISSING OR NOT EXECUTABLE — {', '.join(_missing)}")
    if not developer:
        print("  Git hooks: none — the developer's gate is not shipped\n")
    elif hooks is None:
        print("  Git hooks: git is not installed, nothing to switch on\n")
    elif hooks.stdout.strip() == HOOKS_PATH:
        print(f"  Git hooks: ok ({HOOKS_PATH}) — pre-commit runs the fast "
              f"tier, pre-push the full suite\n")
    elif args.check:
        print(f"  Git hooks: OFF — setup sets core.hooksPath to {HOOKS_PATH}\n")
    elif os.path.isdir(os.path.join(ROOT, ".git")):
        subprocess.run(["git", "config", "core.hooksPath", HOOKS_PATH],
                       cwd=ROOT, check=True)
        print(f"  Git hooks: switched on ({HOOKS_PATH}) — pre-commit runs "
              f"the fast tier, pre-push the full suite\n")
    else:
        print("  Git hooks: not a git clone, nothing to switch on\n")

    print("  Generated artwork:")
    failed = []
    for tool, extra, produced, what in STEPS:
        present = os.path.exists(produced)
        if args.check:
            print(f"    {'ok      ' if present else 'MISSING '} {what}")
            continue
        print(f"    {what} ...", end=" ", flush=True)
        if run(tool, extra):
            print("ok")
        else:
            failed.append(tool)

    print("\n  Derived from your Master of Orion 2 installation:")
    ran = {}
    for path, what, cmd in from_game():
        if not os.path.exists(path) and args.extract and not args.check:
            if cmd not in ran:
                print(f"    extracting: {cmd} ...", end=" ", flush=True)
                ran[cmd] = extract(cmd)
                print("ok" if ran[cmd] else "FAILED")
        if os.path.exists(path):
            print(f"    ok       {what}")
        else:
            # Not a failure: the app explains this itself and names
            # the command. Setup only has to make it visible.
            print(f"    absent   {what} — run: {cmd}")

    for line in engine_report():
        print(line)

    if failed:
        print(f"\n{len(failed)} generator(s) failed: {', '.join(failed)}")
        return 1
    if args.check:
        print("\nCheck only, nothing was rebuilt.")
        return 0

    if args.skip_smoke or not developer:
        print("\nRebuilt. " + ("Smoke test skipped." if developer else
              "Ready: python play.py (python main.py without the game)."))
        return 0

    print("\n  Verifying:")
    env = dict(os.environ, SDL_VIDEODRIVER="dummy",
               SDL_AUDIODRIVER="dummy")
    proc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "smoke_test.py"),
         "--quiet"],
        cwd=ROOT, capture_output=True, text=True, env=env)
    tail = (proc.stdout or "").strip().splitlines()
    # --quiet prints the summary and the peak-memory line on a pass.
    for line in tail[-2:]:
        print(f"    {line}")
    if proc.returncode != 0:
        for line in tail[-12:]:
            print(f"    {line}")
        print("\nThe tree is not complete. See above.")
        return 1

    print("\nReady. Start with:  python main.py")
    return 0


if __name__ == "__main__":
    from core import winhost
    winhost.narrow_console_survives()
    sys.exit(main())
