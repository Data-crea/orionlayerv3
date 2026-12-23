"""Which pictures of the tree the mod template lists — work order 199 D.

The player's folder replaces any picture through `files/<tree path>`
(`core.usermod`, decision 72); the template's `NAMES.txt` lists the ones a
screen asks for, by name only, because they are MOO2's (195 §11.1). Until
199 that list was hand-kept and unchecked, so a picture added to the tree
was replaceable but missing from it. Now every picture under `assets/` and
`screens/*/assets/` is held by the smoke suite to exactly one rule here:
listed (`GAME_ART`) or not, with the reason (`NOT_LISTED`).
"""
import fnmatch
import os

#: The groups of pictures `files/` replaces that the screens are KNOWN
#: to ask for through `Resources.resolve` or `Resources.roots` (a trace of
#: every screen's render, work order 173; the colony screens' groups and
#: the cursor and help backdrop added by work order 199 D). Globs relative
#: to the tree. Their pictures are MOO2's or derived from them — or of an
#: origin not on record, which is treated the same: the template lists the
#: names only.
GAME_ART = ("assets/shared/background_cockpit.png",
            "assets/shared/cursor.png",
            # the turning planets' maps, OrionLayer's own (work order 331)
            "assets/shared/planets/*_surface.png",
            "assets/shared/figures/*.png",
            "screens/colony_summary/assets/output/*.png",
            "screens/colony_summary/assets/planets/*.png",
            "screens/colony_summary/assets/surfaces/*.png",
            "screens/custom_race/assets/*.png",
            "screens/empire_identity/assets/*.png",
            "screens/galaxy_map/assets/black_hole.png",
            "screens/galaxy_map/assets/gas_giant.png",      # work order 236
            "screens/galaxy_map/assets/nebula/*.png",
            "screens/galaxy_map/assets/ships/*/*.png",
            # Data's map pictures of the colony, outpost and transport
            # ships, per colour (`<colour>_<45-48>.png`, `shippics`), in the
            # base pack since 22 Nov 2026
            "screens/galaxy_map/assets/ship_pictures/*.png",
            "screens/galaxy_map/assets/stars/*/*.png",
            "screens/main_menu/assets/logo.png",
            # Data's easter egg panel (work order 327, `easteregg.py`)
            "screens/main_menu/assets/easter_egg_panel.png",
            "screens/new_game/assets/*/*.png",
            # Data's cut-out leader portraits, redrawings of the game's
            # (work order 255, `core/leaderportraits.py`)
            "screens/leaders/assets/portraits/*/*.png",
            "screens/select_race/assets/portraits/*.*")

#: EVERY OTHER PICTURE IN THE TREE, and why `files/` does not list it
#: (work order 199 D, 195 §11.1: the list was hand-kept and unchecked, so a
#: picture added to the tree was replaceable but missing from it). A check
#: holds every picture under `assets/` and `screens/*/assets/` to exactly
#: one glob here or in `GAME_ART`; the extracted artwork's `gamedata/` is
#: the painted-PNG slot (`SLOTS`) and listed by the template on its own.
NOT_LISTED = {
    "assets/shared/backgrounds/*.png":
        "named by background.png and backgrounds/<screen>.png",
    "assets/shared/hud/cut/*.png": "named by hud/<piece>.png",
    "assets/shared/banner/*.png":
        "a whole directory, replaced through mods/ only (decision 17)",
    "assets/shared/hud/galaxy_hud.png":
        "the sheet the HUD pieces are cut from (tools/hud_cut.py)",
    "assets/shared/hud/galaxy_frame.png":
        "Data's own frame picture of the galaxy map (work order 420, "
        "decision 104) — OrionLayer's, not the game's",
    "assets/shared/hud/settings_icons.png":
        "the sheet the settings window's tab icons are cut from "
        "(tools/hud_cut.py, work order 251)",
    "assets/shared/hud/settings_preview.png":
        "Data's own picture, the OrionLayer settings window's preview "
        "ground (work order 251) — OrionLayer's, not the game's",
    # Data's trait and government icons (25 Oct 2026, `racepanel.py`):
    # OrionLayer's own art, not the game's, so no MOO2 name to list
    "screens/select_race/assets/banners/*.png":
        "Data's city views over each race's text (racepanel.py), "
        "OrionLayer's, not the game's",
    "screens/select_race/assets/custom_panel.png":
        "Data's own picture under the Custom Race's text (racepanel.py), "
        "OrionLayer's, not the game's",
    "screens/select_race/assets/icons/*/*.png":
        "Data's own trait and government icons (racepanel.py), "
        "OrionLayer's, not the game's",
    # 22 December 2026: interface pieces painted for OrionLayer (Astra),
    # not the game's; a mod replaces one at the same path under mods/
    "screens/colony/assets/grid/*.png":
        "the city's plate, house and rubble (colcity), OrionLayer's",
    "screens/audience/assets/menu/*.png":
        "the audience's steel menu (aumenu), OrionLayer's",
    "screens/design_box/assets/astra/*.png":
        "the weapon picker's steel window (dbconsole), OrionLayer's",
    "screens/ground_combat/assets/fields/*.png":
        "the painted battlefields (gcfield), OrionLayer's",
    "screens/galaxy_map/assets/_black_hole_src.png":
        "the source of black_hole.png (tools/make_black_hole_master.py)",
    # Work order 205 moved the pictures nothing loaded — the galaxy map's
    # old floor, Select Race's banners and planet, four larger portraits
    # — into the developer store (Data: kept for the Select Race
    # redesign); a player's tree no longer carries them, so they need no
    # rule here.
    "*/_src/*": "the sources an extractor or a tool works from",
    "*_ref/*": "an extraction's reference sheets, loaded by nothing",
}
#: Checked before the rest: a source is never a picture the game draws.
SOURCES = ("*/_src/*", "*_ref/*")


def art_class(rel):
    """For a picture's tree path: "game" (listed by name under `files/`),
    the reason it is not listed, or None when no rule names it — which the
    smoke suite refuses. Exactly one rule must match."""
    rel = rel.replace(os.sep, "/")
    for glob in SOURCES:
        if fnmatch.fnmatchcase(rel, glob):
            return NOT_LISTED[glob]
    hits = [g for g in GAME_ART if fnmatch.fnmatchcase(rel, g)] + \
        [g for g in NOT_LISTED if g not in SOURCES and
         fnmatch.fnmatchcase(rel, g)]
    if len(hits) != 1:
        return None
    return "game" if hits[0] in GAME_ART else NOT_LISTED[hits[0]]
