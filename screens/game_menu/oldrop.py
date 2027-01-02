"""Drop-down lists in the OrionLayer settings window — work order 251.

Data's answer of 13 October 2026: a row with a set of values is a real
drop-down list — a click on the field opens every value, a click on one
picks it, a click anywhere else or ESC closes the list unchanged. Until
then a click stepped to the next value (`gmorion._cycle`).

`CHOICES` is the one table: each row's setting, its values and the words
they are shown in. Picking does what stepping did, value by value: a player-colour preset
applies at once (`palette.apply_preset`, work order 312), the mod
folder switched on starts the extraction (`core.modsetup`), a language
starts reading its game files (`core.langsetup`), the glass switch goes
through `gmfill.set_glass`. Nothing is sent.

The list is drawn with the HUD's own blocks (a panel, a field per value,
the chosen one "selected", decision 92), so it follows the global colour
control as every window does.
"""
import os

import pygame

from core import (effects, framerate, fxcache, graphicsmods, lang, langsetup,
                  modsetup, paintdetail, playercolors, usersettings)
from core import mouse as mouse_input
from core.hud import blocks as hud
from core.hud import fill
from screens.galaxy_map import mapstyle

#: row -> (settings key, words key in layout.json `words.orionlayer`).
CHOICES = {
    "colours": ("player_colors", "presets"),
    "glass": ("hud_glass_on", "glass_steps"),
    "floor": ("floor_lift", "floor_steps"),
    "map_black": ("map_black_floor", "map_black_steps"),
    "map_style": ("map_style", "map_style_steps"),
    "monsters": ("monster_values", "monster_steps"),
    "ship_look": ("map_ship_look", "ship_look_steps"),
    # HD EXTENSION `battle_effects`, `colony_life` (`core/effects`)
    "battle_fx": ("battle_effects", "switch_steps"),
    "colony_life": ("colony_life", "switch_steps"),
    "frame_rate": ("frame_rate", "frame_rate_steps"),
    "idle_rate": ("idle_frame_rate", "idle_rate_steps"),
    "painted": ("painted_detail", "painted_steps"),
    "mods": ("user_mod", "mod_steps"),
    # HD EXTENSION `graphics_mods`: the library's mods (`core.graphicsmods`)
    "mod_choice": ("user_mod_name", "mod_choice_steps"),
    "language": ("language", "language_steps"),
}


def values(screen, name):
    """The row's values, in the order the list shows them."""
    from . import gmorion
    return {
        "colours": lambda: tuple(playercolors.names(screen.app.colors)),
        "glass": lambda: ("on", "off"),
        "floor": lambda: gmorion.FLOOR_STEPS,
        # Data's black map background (work order 326; the map reads it
        # in `galaxy_map/floorlift`), off by default
        "map_black": lambda: ("off", "on"),
        "map_style": lambda: mapstyle.choices(),
        "monsters": lambda: gmorion.MONSTER_STEPS,
        "ship_look": lambda: gmorion.SHIP_LOOK_STEPS,
        "battle_fx": lambda: ("on", "off"),
        "colony_life": lambda: ("on", "off"),
        "frame_rate": lambda: tuple(framerate.STEPS),
        "idle_rate": lambda: tuple(framerate.IDLE_STEPS),
        "painted": lambda: tuple(paintdetail.STEPS),
        "mods": lambda: gmorion.MOD_STEPS,
        "mod_choice": lambda: tuple(graphicsmods.choices()),
        "language": lambda: tuple(lang.LANGUAGES),
    }[name]()


def current(screen, name):
    """The value the row stands at — the shown one when the stored value
    is unknown, as the rows always showed it."""
    from . import gmorion
    if name == "glass":
        return "on" if fill.glass_on() else "off"
    if name == "language":
        return gmorion.selected(screen, "language") or lang.current()
    if name == "mod_choice":
        return graphicsmods.current(gmorion._settings(screen)
                                    or usersettings.UserSettings(path=os.devnull))
    steps = values(screen, name)
    now = gmorion.selected(screen, CHOICES[name][0])
    if now in steps:
        return now
    return {"colours": playercolors.ORIGINAL, "frame_rate": framerate.DEFAULT,
            "idle_rate": framerate.IDLE_DEFAULT,
            "painted": paintdetail.DEFAULT}.get(name, steps[0])


def word(screen, name, value, surface_w=None):
    """`value` in the row's words; the monitor's rate and Auto's factor
    filled in as the rows did."""
    words = screen.words.get("words", {}).get("orionlayer", {})
    out = words.get(CHOICES[name][1], {}).get(value, value)
    if name == "mod_choice":
        # a mod's name is the modder's, never translated (olwin.notes)
        return graphicsmods.label(value) or out
    if name == "frame_rate" and value == "monitor":
        out = out.format(hz=getattr(screen.app, "_hz", None)
                         or framerate.monitor_hz())
    elif name == "painted" and value == "auto":
        w = surface_w or screen.app.win_w
        out = out.format(k=paintdetail.cap(value, w / paintdetail.OPENING_PX))
    return out


def pick(screen, name, value):
    """Set the row to `value`, with what the old step did on the way."""
    from . import gmfill, gmorion
    settings = gmorion._settings(screen)
    if name == "glass":
        gmfill.set_glass(screen, value == "on")
        return
    if settings is None:
        return
    if name == "mod_choice":
        # the stored value is checked against the list (HD EXTENSION
        # `graphics_mods`); the own folder is the old switch, so it starts
        # the extraction as switching "on" always did
        if graphicsmods.pick(settings, value) and value == graphicsmods.OWN:
            modsetup.start()
        elif value and value != graphicsmods.OWN:
            # the mod's grey pictures are made now, in another process, so
            # the restart has no pause (HD EXTENSION `graphics_mods`)
            graphicsmods.prewarm(value, graphicsmods.own_on(settings))
        # HD EXTENSION `soft_reload`: the choice takes effect at once, in
        # place (core.softreload); the loop ends after this frame, when the
        # pictures are ready
        if graphicsmods.pending(settings):
            from . import gmorion as _gm
            _gm.save(screen)
            from core import softreload
            softreload.request(screen.app)
        return
    settings.set(CHOICES[name][0], value)
    if name in ("battle_fx", "colony_life"):
        effects.configure(settings)             # at once
        if effects.battle():
            fxcache.start()                     # nothing if they are there
    if name == "colours":
        # HD EXTENSION `preset_at_once` (work order 312, decision 99): the
        # preset applies at once, every screen's player colours with it
        from core import palette
        palette.apply_preset(value, settings.get("player_color_base"))
        # the colour-blind palette also takes the pattern that separates
        # the owners best (Data, 13 Nov 2026: tied to the palette): Light
        # plates instead of Full, once, when it is picked
        from core import livery, playercolors
        if playercolors.colour_blind(value) and \
                settings.get(livery.KEYS["pattern"]) == "full":
            settings.set(livery.KEYS["pattern"], livery.DEFAULT_PATTERN)
    elif name == "mods" and value == "on":
        # Data, 30 September 2026: switching it on says it can take a while
        # and starts the extraction (the Mod files row shows the progress)
        modsetup.start()
    elif name == "language":
        langsetup.start(value, folder=settings.get("language_dir"))


def options(geo, name, n):
    """The list's rects under the field — above it where the window ends
    first."""
    field = geo[name + "_field"]
    w = max(field.w, int(geo[name].w * 0.36))
    down = field.bottom + n * field.h <= geo["window"].bottom
    y0 = field.bottom if down else field.y - n * field.h
    return [pygame.Rect(field.x, y0 + i * field.h, w, field.h)
            for i in range(n)]


def handle_click(screen, geo, x, y):
    """A click while a list is open: a value picks it, anything else
    closes the list. Always consumed."""
    w = screen.orionlayer
    name = w.drop
    w.drop = None
    vals = values(screen, name)
    for value, rect in zip(vals, options(geo, name, len(vals))):
        if rect.collidepoint(x, y):
            pick(screen, name, value)
            return


def render_field(screen, surface, geo, name, size, colour):
    """The closed field: the value and the arrow."""
    rect = geo[name + "_field"]
    hud.field(surface, rect, screen.layout.scale,
              on=screen.orionlayer.drop == name)
    pad = max(4, rect.h // 4)
    _centred(screen, surface, rect, word(screen, name, current(screen, name),
                                         surface.get_width()),
             size, colour, rect.w - pad * 2 - rect.h)
    _arrow(surface, rect, colour)


def _centred(screen, surface, rect, text, size, colour, room):
    """ASTRA EXTENSION (Data, 20 Dec 2026): the value stands in the MIDDLE
    of the field (the arrow's strip is left out), squeezed to the room."""
    img = screen.style.render_text(text, size, tuple(colour[:3]))
    while room > 0 and img.get_width() > room and size > 8:
        size -= 1
        img = screen.style.render_text(text, size, tuple(colour[:3]))
    mid = rect.x + (rect.w - rect.h // 2) // 2
    surface.blit(img, (mid - img.get_width() // 2,
                       rect.y + (rect.h - img.get_height()) // 2))


def _arrow(surface, rect, colour):
    s = max(3, rect.h // 5)
    cx, cy = rect.right - rect.h // 2, rect.centery
    # LOOK EXCEPTION marking: the drop-down's arrow, in its word's colour
    pygame.draw.polygon(surface, tuple(colour[:3]),
                        [(cx - s, cy - s // 2), (cx + s, cy - s // 2),
                         (cx, cy + s // 2 + 1)])


def render_list(screen, surface, geo):
    """The open list, over everything else in the window."""
    from . import gmorion
    w = screen.orionlayer
    if w.drop is None or w.drop + "_field" not in geo:
        return
    vals = values(screen, w.drop)
    rects = options(geo, w.drop, len(vals))
    hud.panel(surface, rects[0].union(rects[-1]).inflate(4, 4),
              screen.layout.scale, dense=True)
    now = current(screen, w.drop)
    size = gmorion.row_font(screen)
    for value, rect in zip(vals, rects):
        hud.field(surface, rect, screen.layout.scale, on=value == now)
        if rect.collidepoint(mouse_input.pos()) and value != now:
            hud.outline(surface, rect, screen.layout.scale, lit=True)
        img = screen.style.render_text(
            word(screen, w.drop, value, surface.get_width()), size,
            tuple(gmorion.col_option()[:3]))
        surface.blit(img, (rect.centerx - img.get_width() // 2,
                           rect.y + (rect.h - img.get_height()) // 2))