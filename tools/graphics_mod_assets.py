#!/usr/bin/env python3
"""Write doc/graphics_mod_assets.md: every name a graphics mod can fill.

    python tools/graphics_mod_assets.py            # write the document
    python tools/graphics_mod_assets.py --check    # exit 1 when it is stale
    python tools/graphics_mod_assets.py --stdout   # print, write nothing

The list is made from the code, never typed: `core.modlayout` (the folder
names), `core.modart` (`GAME_ART`, `NOT_LISTED`), `core.usermod` (`SLOTS`,
`READ_BY_THE_SCREEN`), `core.hud.art.PIECES` and the screens of the tree.
Only the "drawn by" column is prose (`DRAWN_BY`); a name with no entry
there stops the tool, so a new picture cannot be listed without one. The
output depends on the code and nothing on the disk, so a smoke check can
reproduce the committed file byte for byte (decision 40).
"""
import fnmatch
import os
import re
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import modart, modlayout, usermod  # noqa: E402
from core.hud import art  # noqa: E402

OUT = os.path.join(ROOT, "doc", "graphics_mod_assets.md")

#: mod folder -> (the screens whose code draws it, "shared" when several
#: screens or the shells in core/ do). The screens are those whose source
#: asks the loader for the picture (grep of the loaders' callers).
DRAWN_BY = {
    "": ("every screen that has no `backgrounds/<screen>.png`", True),
    "backgrounds": ("the one screen named (beats `background.png`)", False),
    "hud": ("the HUD bar and buttons (`core/hud`): galaxy_map, build_queue,"
            " ship_design, select_race, the settings window", True),
    "frames": ("the one screen named, laid over it", False),
    "shared/hud": ("the galaxy map's HUD frame, the settings window's "
                   "preview ground", True),
    "shared/figures": ("population figures: colony, colony_summary, score, "
                       "ground_combat, galaxy_map (invasion popup)", True),
    "shared": ("help popup, fallback note (cockpit background), mouse cursor "
               "(`core/`, every screen)", True),
    "planets/maps": ("every turning planet: galaxy_map, combat, "
                     "colony_summary", True),
    "planets/pictures": ("every place that draws a planet but the battle: "
                         "colony_summary, colony, galaxy_map, leaders, "
                         "info", True),
    "landscapes/colony": ("colony", False),
    "landscapes/colonies_list": ("colony_summary", False),
    "ships/map": ("the galaxy map and every list that shows a ship: "
                  "galaxy_map, fleets, colony, leaders, build_queue, "
                  "ship_design, refit, combat, the livery preview", True),
    "ships/masters": ("galaxy_map, fleets (cut into the icons)", True),
    "ships/icons": ("galaxy_map, fleets", True),
    "ships/battle": ("combat", False),
    "stars": ("galaxy_map, fleets, leaders, colony, build_queue, planets, "
              "audience", True),
    "buildings": ("colony, build_queue", True),
    "research": ("research_select, research_change", True),
    "popups": ("turn popups and the build / design scenes: galaxy_map, "
               "colony, build_queue, ship_design, game_menu, custom_race",
               True),
    "leaders/colony": ("leaders, the turn popups, the combat scan", True),
    "leaders/officers": ("leaders, the turn popups, the combat scan", True),
    "leaders/skill_icons": ("leaders", False),
    "leaders/screen": ("leaders", False),
    "races/leaders": ("races, race_report", True),
    "races/no_contact": ("races", False),
    "races/treaty": ("races", False),
    "races": ("races", False),
    "fleets": ("fleets", False),
}
#: A screen's own pictures (`<screen>/...`): the screen itself.
OWN = ("the screen of that name", False)
#: The extracted artwork's painted-PNG slot, per screen (the template's
#: list, `tools/mod_template.py`): `<screen>/gamedata/<group>/<entry>_<frame>.png`.
GAMEDATA_SCREENS = ("fleets", "leaders", "races", "ship_design", "audience",
                    "info")


def _public(text):
    """A reason without the project's internal references: a visitor's page
    names no work order and no decision."""
    text = re.sub(r"\s*\([^()]*(?:work order|decision) \d+[^()]*\)", "", text)
    return re.sub(r",? ?(?:work order|decision) \d+", "", text)


def screens():
    return {s for s in modlayout.screen_names(ROOT) if not s.startswith("_")}


def overlay(name):
    path = os.path.join(ROOT, "screens", name, "screen.py")
    with open(path, encoding="utf-8") as fh:
        return "IS_OVERLAY = True" in fh.read()


def is_unread(glob):
    """A NOT_LISTED picture no mod name reaches at run time."""
    why = modart.NOT_LISTED[glob]
    return "mods/ only" in why or "sheet" in why or "the source of" in why


def lookup(folder):
    """DRAWN_BY of a folder or its nearest parent, else None."""
    parts = folder.replace("/*", "").split("/")
    while parts:
        if "/".join(parts) in DRAWN_BY:
            return DRAWN_BY["/".join(parts)]
        parts.pop()
    return DRAWN_BY[""] if not folder else None


def entries():
    """{mod-folder name pattern: tree pattern} of every replaceable name."""
    scr = screens()
    found = {}
    for mod, tree in modlayout.FOLDERS:
        found[mod + "*"] = tree + "*"
    for mod, tree in modlayout.SINGLES:
        found[mod] = tree
    for glob in modart.GAME_ART + tuple(usermod.SLOTS) + tuple(
            g for g in modart.NOT_LISTED if g not in modart.SOURCES
            and not is_unread(g)):
        name = modlayout.from_tree(glob, scr)
        covered = any(glob.startswith(t) for _m, t in modlayout.FOLDERS)
        if name is not None and not covered and not name.startswith(
                "leaders/portraits/"):
            found.setdefault(name, glob)
    for piece in art.PIECES:
        found[f"hud/{piece}.png"] = f"assets/shared/hud/cut/{piece}.png"
    return found


def grouped(found):
    """{folder: [leaf, ...]}: a leaf a `*` leaf of its folder covers goes."""
    out = {}
    for name in sorted(found):
        folder, _, leaf = name.rpartition("/")
        out.setdefault(folder, []).append(leaf)
    for folder, leaves in out.items():
        wild = [x for x in leaves if x.startswith("*")]
        if "*" in wild:
            wild = ["*"]
        if wild:
            out[folder] = [x for x in leaves if x in wild or not any(
                fnmatch.fnmatchcase(x, w) for w in wild)]
    return out


def own_folder(folder):
    return folder.split("/")[0] in screens() and lookup(folder) is None


def leaf_text(leaves):
    return ", ".join(f"`{x}`" for x in leaves)


def table(found):
    groups = grouped(found)
    missing = [f for f in groups if lookup(f) is None and not own_folder(f)]
    if missing:
        raise SystemExit(f"DRAWN_BY has no entry for {missing}")
    rows = ["| Folder in the mod | Names | Tree path | Drawn by | Shared |",
            "|---|---|---|---|---|"]
    for folder in sorted(groups):
        if folder == "buildings":
            continue
        who, shared = lookup(folder) or OWN
        trees = sorted({os.path.dirname(found[f"{folder}/{x}".lstrip("/")])
                        for x in groups[folder]})
        if folder == "frames":
            trees = [modlayout.FRAME_TREE.format(screen="<screen>")[:-10]]
        rows.append(f"| `{folder or '(root)'}` | {leaf_text(groups[folder])}"
                    f" | {', '.join(f'`{t}`' for t in trees)} | {who} | "
                    f"{'**yes**' if shared else 'no'} |")
    return rows


def buildings(found):
    rows = ["| Number | Mod name | Tree path |", "|---|---|---|"]
    for name in sorted(n for n in found if n.startswith("buildings/")):
        rows.append(f"| {name[10:12]} | `{name}` | `{found[name]}` |")
    return rows


def colour_files():
    import json
    base = os.path.join(ROOT, "assets", "shared")
    with open(os.path.join(base, "skins", "default", "colors.json"),
              encoding="utf-8") as fh:
        colors = json.load(fh)
    with open(os.path.join(base, "hud", "style.json"), encoding="utf-8") as fh:
        style = json.load(fh)
    from core import planetspin
    out = ["### colors.json: sections and keys", ""]
    for sec, keys in colors.items():
        if not isinstance(keys, dict):
            out.append(f"- `{sec}`: one list of {len(keys)} numbers")
            continue
        out.append(f"- `{sec}`: " + ", ".join(f"`{k}`" for k in keys if not str(k).startswith("_")))
    out += ["", "### style.json: groups", "",
            "- `measured`: " + ", ".join(f"`{k}`" for k in style["measured"]),
            "- `chosen`: " + ", ".join(
                f"`{k}`" for k in style["chosen"] if not k.startswith("_")),
            "", "### colour.json: keys (range)", ""]
    out += [f"- `{k}` ({lo:g} to {hi:g})"
            for k, (lo, hi) in usermod.COLOUR_KEYS.items()]
    out += ["", "### planets.json: keys", "",
            ", ".join(f"`{k}`" for k in planetspin.DEFAULT)]
    return out


def build():
    found = entries()
    scr = sorted(s for s in screens() if not overlay(s))
    frames = sorted(
        s for s in screens() if os.path.isfile(
            os.path.join(ROOT, "screens", s, "boxes.json")))
    out = ["# Graphics mod assets", "",
           "Generated by `python tools/graphics_mod_assets.py` from "
           "`core/modlayout.py`, `core/modart.py`, `core/usermod.py` and "
           "`core/hud/art.py`. Do not edit; how a mod uses these names is in "
           "`GRAPHICS_MODS.md`. A name is a path inside the mod folder; "
           "`*` stands for any file name.", "",
           "## Backgrounds and frames", "",
           "- `background.png`: the universal background.",
           "- `backgrounds/<screen>.png` for a screen drawn on a background: "
           + ", ".join(f"`{s}`" for s in scr) + ".",
           "- `frames/<screen>.png` (a screen with `boxes.json`): "
           + ", ".join(f"`{s}`" for s in frames) + ".",
           "- `<screen>/gamedata/<group>/<entry>_<frame>.png`, a painted "
           "replacement of an extracted picture, for: "
           + ", ".join(f"`{s}`" for s in GAMEDATA_SCREENS)
           + "; the battle's are `ships/battle/` and "
           "`combat/gamedata/<file>/<entry>_<frame>.png`.", "",
           "## Every folder", ""]
    out += table(found) + ["", "## The HUD pieces (`hud/<piece>.png`)", "",
                           ", ".join(f"`{p}`" for p in art.PIECES), "",
                           "## The buildings (`buildings/<nn>_<anything>.png`)",
                           "", "The number decides; the rest of the name is "
                           "yours.", ""]
    out += buildings(found)
    out += ["", "## Not replaceable by a graphics mod", ""]
    out += ["- " + line for line in not_replaceable()]
    out += ["", "## Values: the names in the JSON files", ""] + colour_files()
    return "\n".join(out) + "\n"


def not_replaceable():
    lines = [f"`{g}`: {_public(why)}" for g, why in modart.NOT_LISTED.items()
             if g in modart.SOURCES or is_unread(g)]
    lines += [f"`{p}`: not scanned; the screen reads it from the player's "
              "own mod folder first, then from the mod or look in use"
              for p in usermod.READ_BY_THE_SCREEN]
    return lines


def main(argv):
    text = build()
    if "--stdout" in argv:
        sys.stdout.write(text)
        return 0
    old = open(OUT, encoding="utf-8").read() if os.path.isfile(OUT) else None
    if "--check" in argv:
        return 0 if old == text else 1
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(f"wrote {OUT} ({len(text)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
