"""The player's OrionLayer settings — values the game knows nothing about.

**ONE HOME.** `user_settings.json` in the player's OrionLayer folder —
`$XDG_CONFIG_HOME/orionlayer/` (`~/.config/orionlayer/`), the same base
as the mod folder (decision 72, `usermod.user_dir`) — and this module is
the only thing that reads or writes it (brief decision 7, 14 September
2026; the home moved out of the program folder in work order 179, so a
new checkout or a second copy of the program finds the player's
settings instead of the defaults).

**THE OLD HOME IS READ ONCE AND NEVER WRITTEN.** Until 179 the file lived
beside `settings.json` (`OLD_PATH`). At startup, if the new file is
missing and the old one exists, the old one is COPIED over — never moved,
never changed, so a build from before 179 on the same checkout still
finds its file. If both exist the new one wins and one log line says the
old one is ignored. Every write goes to the new home, and `save` creates
the folder. It is NOT `settings.json`, which is the application's own
configuration and is committed on purpose, and NOT
`core/structs/settings.py`, which is the engine's `s_settings`.

**USER DATA.** Ignored by git, never shipped, not in any `boxes.json`
and never on the F3 editor's save path (decision 19). What it holds is a
property of the player's display and eyes, not of the game.

**THREE STATES, AND ONLY ONE OF THEM IS LOUD.**
- absent: the defaults, silently — a fresh install has no file and that
  is not a fault;
- corrupt (unreadable, not JSON, not an object): ONE error line, the
  defaults, and the program carries on. The file is not overwritten on
  load; the first save moves it aside to `user_settings.json.corrupt`
  so the player's broken file is kept for them to look at;
- ok: the values, with any key this build does not know KEPT and written
  back on save, so an older build cannot eat a newer build's settings;
  a key this build retired (`RETIRED`) is dropped on load.

**ORDER AT STARTUP IS WRITTEN HERE, not left to happen.** The
player-colour preset is read when the palette is initialised
(`palette.init(preset=...)`), so `main.App` loads this file BEFORE
`palette.init`. Tools and the smoke test never read it: they call
`palette.init` without a preset and get the original.
"""
import json
import logging
import os
import shutil

from core import usermod
from core.config import BASE_DIR

log = logging.getLogger("usersettings")

NAME = "user_settings.json"
#: Where the file lived until work order 179 — read by the migration only.
OLD_PATH = os.path.join(BASE_DIR, NAME)


def default_path():
    """The file's home, resolved NOW: `XDG_CONFIG_HOME` (and the
    `ORIONLAYER_USER_DIR` override) are read at every call, not at
    import, so a test or a tool that sets them is honoured."""
    return os.path.join(usermod.user_dir(), NAME)


def migrate(new=None, old=OLD_PATH):
    """The one-time move from the program folder: copy `old` to `new` when
    only `old` exists; say so once when both do. Returns `new`. The old
    file is never deleted or modified."""
    new = new or default_path()
    if os.path.exists(new):
        if old and os.path.exists(old):
            log.info("user settings: %s is used; the old %s is ignored",
                     new, old)
        return new
    if old and os.path.exists(old):
        os.makedirs(os.path.dirname(new), exist_ok=True)
        shutil.copy2(old, new)
        log.info("user settings: copied %s to %s (the old file is left "
                 "as it was)", old, new)
    return new

#: The original's look: no floor lift, the game's own player colours.
#: One exception, Data's decision: the monster window on the galaxy map
#: (fundament 64) is ON by default — they level a field newcomers
#: and veterans do not share, and a switch nobody finds does not.
DEFAULTS = {
    "floor_lift": "off",
    "player_colors": "original",
    "monster_values": "on",
    # HD EXTENSION `battle_effects` and `colony_life` (`core/effects`,
    # Data, 2 January 2027): on or off, applied at once. On by default.
    "battle_effects": "on",
    "colony_life": "on",
    # How a player's ship is drawn on the galaxy map (Data, 19 November 2026;
    # the marking is in `screens/galaxy_map/ships`): original, lighter, vivid
    # or distinct; applied at once. "lighter" is a step away from the
    # original's look, the one Data asked for when the grey ships sank into
    # the space picture.
    "map_ship_look": "lighter",
    # The galaxy map's background picture replaced by black (work order
    # 326, Data's decision; `screens/galaxy_map/floorlift`), on or off;
    # applied at once. Off: the picture, as decision 71 has it.
    "map_black_floor": "off",
    # The galaxy map's style (HD EXTENSION `map_style`,
    # `screens/galaxy_map/mapstyle`): "current" or "1".."5", an installed
    # style folder; applied at once.
    "map_style": "current",
    # The HUD frame colour, a hue in degrees; None is the measured blue
    # (work order 170, `core.hud.tint`).
    "hud_hue": None,
    # Its saturation and brightness factors (work order 171); None is
    # the measured value, so a file written by 170 with hud_hue alone
    # reads the same colour it always did.
    "hud_sat": None,
    "hud_bright": None,
    # The player's mod folder (decision 72): "off" uses the defaults and
    # leaves the folder as it is. Read at start, so a change needs a
    # restart (decision 18). OFF BY DEFAULT since work order 197 (Data;
    # 195's Q5 (a)): the file stores a key only once the player changed
    # it, so a player who switched the folder on keeps it on.
    "user_mod": "off",
    # The graphics-mod library (`core.graphicsmods`): the id (folder
    # name) of the library mod in use; "" = none (the default, or the
    # own folder while `user_mod` is on). An unknown id is the default.
    "user_mod_name": "",
    # The Panel glass slider (work order 174), 0 see-through .. 1 solid;
    # None is the default (the measured 0.5, or a mod's).
    "hud_glass": None,
    # The glass switch (work order 227, decision 94, `core/hud/fill`):
    # true or false; None is the default (style.json `chosen.fill.
    # glass_default`, OFF — parked for Data). The slider above keeps its
    # value while the glass is off.
    "hud_glass_on": None,
    # The fill colour of every box (work order 227, decision 94), [r, g, b];
    # None is the default (decision 93's panel, or a mod's).
    "hud_fill": None,
    # The language OrionLayer shows (work order 200 C, `core/lang`): None
    # is settings.json's ("en"). Read at start, so a change needs a restart.
    "language": None,
    # The folder of another install that holds the language's files (a
    # German MOO2 beside an English one, work order 200 C): the extractors
    # read it and the engine is told it (open fix 70). None: the game's own
    # folder. Set by `tools/language_files.py`.
    "language_dir": None,
    # The frame rate (work order 212, decision 79, `core/framerate`): 30, 60,
    # 120, the monitor's rate or unlimited; applied at once.
    # HD EXTENSION installer (work order 450): an installed OrionLayer asks at
    # its start whether to load an update; "off" stops the question
    "update_check": "on",
    # HD EXTENSION launcher (work order 457). The window `play.py` opens
    # ("1920x1080", "window" or "fullscreen"; None: settings.json's), the
    # engine's rule mod (`core/enginerules`; "" the game folder's own
    # config), "off" to start without the launcher, and the update build the
    # player does not want to hear of again.
    "window_size": None,
    "window_mode": None,
    "engine_rules": "",
    "launcher": "on",
    "update_skip": 0,
    "frame_rate": "monitor",
    # The idle frame rate (work order 263, `core/framerate.loop_cap`): 30
    # after a second without input, or off.
    "idle_frame_rate": "30",
    # How finely the battle holds a painted picture (work order 219,
    # `core/paintdetail`): auto, normal (4 x) or high (8 x); from the next
    # battle on.
    "painted_detail": "auto",
    # The livery of painted ships (work order 220, `core/livery`): the
    # pattern, the player's second colour ([r, g, b] or None) and the
    # strength; from the next battle on,
    # in the livery window's preview at once.
    "livery_pattern": "light",
    "livery_second": None,
    "livery_strength": 1.0,
    # The player's text size (work order 356, `core/fontscale`): a factor
    # on every font, 0.85 .. 1.20 in steps of 0.05; None is 1.0. Applied
    # at once.
    "font_scale": None,
    # The player's hotkeys (work order 364, `core/hotkeys`): {screen: {the
    # original's key: the player's key}}; None is the original's keys.
    "hotkey_map": None,
    # The galaxy map's territory view (Data's mockups of 4 November 2026,
    # `screens/galaxy_map/terrdraw`): the territories, their borders and the
    # nebulas on or off, and the opacity of the glass in percent; applied
    # at once, set in the map's own left panel.
    "territory_show": "on",
    "territory_borders": "on",
    "territory_nebulae": "on",
    "territory_opacity": 40,
    # One hard border between two empires, no blended zone (a viewer's
    # wish, 20 November 2026, `terrfield`): on or off; off is the blend.
    "territory_hard": "off",
    # Where the gas lies against the glass (`terrview.render_gas`): "off"
    # behind the territory's colour, "on" in front of it.
    "territory_nebula_front": "off",
    # The panel itself: shown or hidden (a key on the map), and where the
    # player dragged it, [x, y] in reference px; None is its box's place.
    "territory_panel_shown": "on",
    "territory_panel_pos": None,
    # The Turn Summary kinds switched OFF (work order 384, `screens/
    # game_menu/olmsg`, read by `core.turnsummary.hidden`): a list of kind
    # keys; None shows everything. Applied at once.
    "turn_summary_hidden": None,
}

#: Keys a build retired, by the work order that did: read and dropped, so
#: the next save leaves them out. Not "a key this build does not know"
#: (those are kept for a newer build): an older build reading the file
#: without one takes its own default, which is what the key said.
RETIRED = {
    # the galaxy map's stacks as ship pictures on or off (work order 311),
    # removed on 19 November 2026: the pictures are always drawn
    "map_ship_pictures": 0,
    # the scan's Normal / Detailed switch (work order 290), gone with
    # Normal in work order 298; its default was "detailed", the one view
    "scan_view": 298,
    # the scan's transparency slider (work order 292), removed by Data in
    # work order 315; its default 0 was the window opaque, as it is now
    "scan_transparency": 315,
    # (0 = no work order: Data asked for both in chat, 13 Nov 2026)
    # the livery's core variants Strong / Light / Muted (work order 220,
    # decision 4), retired by Data on 13 Nov 2026: the owner's colour is
    # always laid as it is (`core/livery`); the stored value was one of the
    # three, "strong" the default
    "livery_core": 0,
    # the galaxy map's "vivid" / "muted" ship colours (work order 358),
    # retired with it: the map's pictures are always in the owner's colour
    # at full strength over the plating (`screens/galaxy_map/shippics`)
    "map_ship_colours": 0,
}


class UserSettings:
    """What was read, what was changed, and where it goes."""

    def __init__(self, data=None, state="absent", path=None):
        self.data = dict(data or {})
        self.state = state
        self.path = path or default_path()

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        """In memory at once; the file is written by `save`."""
        self.data[key] = value


def load(path=None):
    """The player's settings. Without `path` the file's own home, after
    the one-time migration; with one, exactly that file (tests, tools)."""
    if path is None:
        path = migrate()
    if not os.path.exists(path):
        return UserSettings(path=path)
    try:
        with open(path, encoding="utf-8-sig") as handle:     # BOM: WO 426
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError(f"top level is {type(data).__name__}, not an object")
    except (OSError, ValueError, RecursionError) as err:
        log.error("user settings: %s is unreadable (%s) — using the "
                  "defaults; the file is kept and moved aside on the "
                  "next save", path, err)
        return UserSettings(state="corrupt", path=path)
    for key in RETIRED:
        data.pop(key, None)
    return UserSettings(data, "ok", path)


def save(settings):
    """Write the file if its content would change. True if written.

    Idempotent, so ACCEPT and the overlay's exit can both call it: the
    second call finds the file already saying the same thing.
    """
    if not settings.data and not os.path.exists(settings.path):
        return False
    text = json.dumps(settings.data, indent=2, sort_keys=True) + "\n"
    if settings.state == "corrupt" and os.path.exists(settings.path):
        os.replace(settings.path, settings.path + ".corrupt")
        log.warning("user settings: the unreadable file was moved to %s",
                    settings.path + ".corrupt")
        settings.state = "ok"
    try:
        with open(settings.path, encoding="utf-8") as handle:
            if handle.read() == text:
                return False
    except OSError:
        pass
    os.makedirs(os.path.dirname(settings.path) or ".", exist_ok=True)
    tmp = settings.path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(tmp, settings.path)
    return True


def try_save(settings):
    """`save`, but a refused write (a read-only or full settings folder) is
    said once and answered False, never raised: the value stays applied in
    memory and the screen is not suspended by the frame guard (WO 427)."""
    try:
        return save(settings)
    except (OSError, ValueError, TypeError) as err:
        log.warning("user settings: not saved (%s)", err)
        return False


def save_at_exit(settings):
    """Write the player's settings at the end of the run, normal or not
    (work order 387). Most rows save at a click or when their window
    closes; this is the net under them: the X on the program's own window
    and a crash in the loop. Idempotent; a refused write is said, never
    raised, because the program is already ending. An unreadable file that
    nothing was set over is left where it is: `save` would move it aside,
    and that is for the first real change."""
    if settings.state == "corrupt" and not settings.data:
        return
    try:
        save(settings)
    except (OSError, ValueError, TypeError) as err:
        log.warning("user settings: not saved at exit (%s)", err)
