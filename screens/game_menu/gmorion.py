"""The OrionLayer rows — an HD EXTENSION (fundament 63, 64).

OrionLayer's own settings: the map floor lift and the player-colour
preset (63), the monster values (64), the HUD frame colour and tone (work
orders 170, 171, `core/hud/tint.py`), the panel glass (174), the mod
folder (decision 72), the language (HD EXTENSION `language_switch`, 200
C), the frame rate (HD EXTENSION `frame_rate`, decision 79), the painted
detail (HD EXTENSION `painted_detail`, `core/paintdetail.py`, 219), the
livery window (HD EXTENSION `livery`, 220), the box fill (HD EXTENSION,
decision 94, `gmfill`), the map's ship pictures (HD EXTENSION
`strongest_ship_icon`, 311, `galaxy_map/shippics`). MOO2 has none of them; the game knows nothing
about them.

**WHERE THEY ARE (work order 251, Data).** Until then rows below the
thirteen engine rows of Game Settings; since then the rows of the OrionLayer
settings window (`olwin`), grouped into Data's four tabs. This module keeps
what they DO — their values, their controls, their drawing — and the
window gives them their places (`olwin.geometry`, which calls
`swatch_geometry` and `colour_geometry` here). A row with a set of values
is a drop-down list (`oldrop`); the colour rows keep their bars.

**TWO STATE SOURCES, NEVER MERGED.** The thirteen engine checkboxes
keep their local copy seeded from `s_settings` (`screen.flags`). These
rows read and write `app.user_settings` (`core.usersettings`) and
nothing else. They have no field, and a click on them sends nothing.

**ONE GEOMETRY FOR DRAWING AND CLICKING** (decision 5): `bands` is the
window's geometry, the only place the rows' rects are computed.

**VALUES APPLY AT ONCE, THE FILE IS WRITTEN LATER.** The floor step
shows on the map behind the popup on the next frame (`floorlift` reads
it at draw time), and the monster switch on the next map frame. The
player-colour preset too since work order 312 (`palette.apply_preset`,
HD EXTENSION `preset_at_once`); the mod folder and the language need a
restart, and the note that says so is shown only while a saved choice
differs from the one in force. The file is written by
`save`, which closing the window, ACCEPT and the overlay's exit call and
which writes nothing when nothing changed.
"""
import pygame

from core import (fontscale, graphicsmods, groupfit, lang, modsetup,
                  playercolors, usermod, usersettings)
from core import mouse as mouse_input
from core.hud import blocks as hud
from core.hud import glass
from core.hud import style as hudstyle
from core.hud import system
from core.hud import tint

from . import gmfill, gmlang

#: Every row, in Data's order of the tabs (`olwin.TABS`): what the right-
#: click help regions name (help.json `orionlayer_band`).
BANDS = ("colours", "frame", "tone", "glass", "fill", "fill_tone",
         "text_size", "map_style", "floor",
         "map_black", "monsters", "ship_look", "frame_rate", "idle_rate",
         "painted", "livery", "battle_fx", "colony_life", "mod_choice", "mod_info", "mod_files",
         "mod_open", "hotkeys", "language")

#: the heading colour of the rows until work order 251, the livery
#: window's labels since 220
# HD EXTENSION `ui_r3` (Data, 28 Nov 2026): the window's words wear the
# design system's roles, not the orange of the old palette (gold is for
# accents, never for row labels). Functions, not constants, so a mod's
# style.json reaches them after the import.
def col_heading():
    return system.colour("text_primary")


def col_option():
    """Row labels and values."""
    return system.colour("text_primary")


def col_state():
    """A state note (restart, counts, a changed value's percent)."""
    return system.colour("text_secondary")


#: Where the value column of OrionLayer's window starts, a share of the row
#: (HD EXTENSION, Data, 6 November 2026: 0.42, it was 0.36; `ui_r3` 0.47 and
#: a label room of 0.45 so the German labels keep the body size; a long label
#: such as "Black map background" keeps the size of the short ones), and the
#: room a label has before it. `olwin.ROW_RULE["value_x"]` is this value.
ROW_VALUE_X = 0.47
ROW_LABEL_W = 0.45

#: The labels of the Appearance rows that are drawn by their own functions.
EXTRA_LABELS = {"frame": ("frame", "Frame colour"),
                "tone": ("tone", "Frame tone"),
                "glass": ("glass", "Panel glass"),
                "fill": ("fill", "Box fill"),
                "fill_tone": ("fill_tone", "Box fill tone")}

#: Floor steps in the order a click cycles them (screens/galaxy_map/floorlift).
FLOOR_STEPS = ("off", "light", "haze")

#: The monster values switch (screens/galaxy_map/monsterbox), default on.
MONSTER_STEPS = ("on", "off")

#: How the map draws a player's ship (HD EXTENSION `ship_look`,
#: `galaxy_map/ships.LOOKS`), default lighter; the map reads it at every draw.
SHIP_LOOK_STEPS = ("original", "lighter", "vivid", "distinct")

#: The mod folder switch (work order 173, decision 72), default off since
#: work order 197 (`core.usersettings`). Switching it ON starts the
#: extraction and the kit in the background (`core.modsetup`).
MOD_STEPS = ("off", "on")


def _settings(screen):
    return getattr(screen.app, "user_settings", None)


def bands(screen):
    """{name: Rect} of the window's rows and controls (`olwin.geometry`);
    None while the window is closed. Drawing and hit-testing both use it."""
    from . import olwin
    return olwin.geometry(screen)


def swatch_geometry(out, rule):
    """The eight swatches right of the player-colour field."""
    row = out["colours"]
    x0 = row.x + int(row.w * rule.get("swatch_x", 0.70))
    gap = rule.get("swatch_gap", 0.2)
    side = max(2, int(min(row.h * 0.6, (row.right - x0) / (8 + 7 * gap))))
    y = row.y + (row.h - side) // 2
    out["swatches"] = [pygame.Rect(x0 + int(i * side * (1 + gap)), y, side,
                                   side) for i in range(8)]


def selected_edge(surface, rect, scale):
    """HD EXTENSION `ui_r3`: the edge of a CHOSEN button or tab in the
    system's selected cyan, corners cut as the HUD's buttons' are; the
    generic "active" state's pale fill is not used for a choice."""
    r = pygame.Rect(rect)
    c = max(2, r.h // 8)
    pts = [(r.x + c, r.y), (r.right - 1 - c, r.y), (r.right - 1, r.y + c),
           (r.right - 1, r.bottom - 1 - c), (r.right - 1 - c, r.bottom - 1),
           (r.x + c, r.bottom - 1), (r.x, r.bottom - 1 - c), (r.x, r.y + c)]
    # LOOK EXCEPTION marking: the chosen button's edge, selected cyan
    pygame.draw.polygon(surface, tuple(system.colour("selected")), pts,
                        max(2, int(2 * scale)))


def reset_rect(row_part):
    """HD EXTENSION `ui_r3`: RESET is a quiet button, so its rect is the
    button's (a row's height less a margin), the one rect it is drawn in
    and hit in (decision 5)."""
    h = max(8, int(row_part.h * 0.78))
    return pygame.Rect(row_part.x, row_part.y + (row_part.h - h) // 2,
                       row_part.w, h)


def colour_geometry(out, rule):
    """The colour rows' bars and RESETs (work orders 170, 171, 174, 227),
    in the columns `rule` gives: a hue bar from the value column to
    `hue_end`, RESET right of it; the tone row's two bars in its span."""
    fr = out["frame"]
    bx = fr.x + int(fr.w * rule.get("value_x", 0.5))
    bw = int(fr.w * rule.get("hue_end", 0.84)) - (bx - fr.x)
    bh = max(4, int(fr.h * 0.42))
    out["hue_bar"] = pygame.Rect(bx, fr.y + (fr.h - bh) // 2, max(8, bw), bh)
    rx = out["hue_bar"].right + int(fr.w * 0.02)
    out["hue_reset"] = reset_rect(pygame.Rect(rx, fr.y, fr.right - rx, fr.h))
    to = out["tone"]
    hb = out["hue_bar"]
    gap = max(4, int(hb.w * 0.06))
    half = (hb.w - gap) // 2
    ty = to.y + (to.h - hb.h) // 2
    out["sat_bar"] = pygame.Rect(hb.x, ty, half, hb.h)
    out["bright_bar"] = pygame.Rect(hb.x + half + gap, ty, half, hb.h)
    gl = out["glass"]
    out["glass_bar"] = pygame.Rect(hb.x, gl.y + (gl.h - hb.h) // 2, hb.w,
                                   hb.h)
    rr = out["hue_reset"]
    out["glass_reset"] = reset_rect(pygame.Rect(rr.x, gl.y, rr.w, gl.h))
    # the glass switch is the row's drop-down field (`oldrop`), the bar
    # right of it; the fill colour in the frame colour's columns (`gmfill`)
    gmfill.geometry(out, rule)
    text_size_geometry(out)


def text_size_geometry(out):
    """The Text size row (work order 356, HD EXTENSION): a bar in the
    frame colour's columns, shortened by the room its percent needs, and
    RESET in the same column as the other rows'. Drawing and clicking both
    read these (decision 5)."""
    if "text_size" not in out:
        return
    hb, rr, ts = out["hue_bar"], out["hue_reset"], out["text_size"]
    bw = int(hb.w * 0.68)
    out["text_size_bar"] = pygame.Rect(hb.x, ts.y + (ts.h - hb.h) // 2, bw,
                                       hb.h)
    out["text_size_pct"] = pygame.Rect(out["text_size_bar"].right
                                       + max(6, int(hb.w * 0.05)), ts.y,
                                       hb.right - out["text_size_bar"].right
                                       - max(6, int(hb.w * 0.05)), ts.h)
    out["text_size_reset"] = reset_rect(pygame.Rect(rr.x, ts.y, rr.w, ts.h))


def text_size_at(bar, x):
    """The factor under window x on the bar: the position on the step
    grid, the one mapping for the click and (inverted) the thumb."""
    return fontscale.clamp(bar_value(bar, x, *fontscale.RANGE))


def set_text_size(screen, value):
    """The Text size row (work order 356, HD EXTENSION): applied at once
    through `core.fontscale`, stored as `font_scale` — None for 1.0, the
    default, so a file never carries the default."""
    fontscale.set_factor(value)
    settings = _settings(screen)
    if settings is not None:
        settings.set("font_scale", None if fontscale.user_factor() == 1.0
                     else fontscale.user_factor())


def row_font(screen):
    """The rows' font size: the design system's `body` role (HD EXTENSION
    `ui_r3`; it was 24 x the seated menu's factor)."""
    return system.font(screen.layout, "body")


def bar_value(bar, x, lo, hi):
    """The value under window x on a bar spanning lo..hi — the one
    mapping, for the click and for the thumb (decision 5)."""
    f = max(0.0, min(1.0, (x - bar.x) / max(1, bar.w)))
    return lo + f * (hi - lo)


def bar_x(bar, value, lo, hi):
    return bar.x + int((value - lo) / (hi - lo) * bar.w)


def hue_at(geo, x):
    """The hue in degrees under window x on the bar — the one mapping,
    for the click and for the thumb (decision 5)."""
    bar = geo["hue_bar"]
    return max(0.0, min(359.0, (x - bar.x) * 360.0 / max(1, bar.w)))


def thumb_x(geo, hue):
    bar = geo["hue_bar"]
    return bar.x + int(hue * bar.w / 360.0)


def set_tone(screen, hue=..., sat=..., bright=...):
    """Store the frame colour and apply it at once (no restart): the
    style's caches are rebuilt for the new colour on the next draw.
    An argument left out keeps its current value; None is the measured
    one. Stored as hud_hue / hud_sat / hud_bright (work orders 170, 171);
    a file with hud_hue alone reads the other two as measured.

    What is stored is the PLAYER'S value, not the colour in force: a
    None stays None, so the mod folder's colour.json (decision 72) keeps
    filling it — and switching the mod off does not leave its colour
    behind in the player's file."""
    settings = _settings(screen)
    now = ((settings.get("hud_hue"), settings.get("hud_sat"),
            settings.get("hud_bright")) if settings is not None
           else (tint.hue(), tint._sat, tint._bright))
    h = now[0] if hue is ... else hue
    s = now[1] if sat is ... else sat
    b = now[2] if bright is ... else bright
    hudstyle.set_tone(h, s, b)
    if settings is not None:
        h, s, b = tint.normalise(h, s, b)
        settings.set("hud_hue", None if h is None else int(round(h)))
        settings.set("hud_sat", None if s is None else round(s, 2))
        settings.set("hud_bright", None if b is None else round(b, 2))


def set_glass(screen, value):
    """The Panel glass slider (work order 174, HD EXTENSION): applied at
    once, stored as hud_glass — the PLAYER'S value, None for the
    default (the measured 0.5, or a mod's `chosen.glass.slider_default`)."""
    glass.set_value(value)
    settings = _settings(screen)
    if settings is not None:
        settings.set("hud_glass", None if value is None
                     else round(glass.value(), 2) if glass._value is not None
                     else None)


def set_hue(screen, value):
    """The hue alone (170)."""
    set_tone(screen, hue=value)


def selected(screen, key):
    settings = _settings(screen)
    return settings.get(key) if settings is not None else usersettings.DEFAULTS[key]


def restart_pending(screen):
    """The mod folder and the language are read at start: the note shows
    while a saved choice differs from the one in force. The colour preset
    is not among them: picking it applies it (`oldrop.pick`, work order
    312)."""
    chosen = selected(screen, "language")
    settings = _settings(screen)
    # the mod: the own folder's switch as before, and, HD EXTENSION
    # `graphics_mods`, the library's choice (`core.graphicsmods`)
    started = usermod.started_enabled()
    mod = ((started is not None and graphicsmods.base_look() is None
            and (selected(screen, "user_mod") != "off") != started
            and not selected(screen, "user_mod_name"))
           or (settings is not None and graphicsmods.pending(settings)))
    return mod or (chosen is not None and chosen != lang.current())


def handle_click(screen, x, y):
    """True if the point is on a row (which then acted). Sends nothing,
    ever. A drop-down field opens its list (`oldrop`)."""
    geo = bands(screen)
    if geo is None:
        return False
    names = [n for n in BANDS if n in geo]
    if not any(geo[n].collidepoint(x, y) for n in names):
        return False
    from . import oldrop
    for name in oldrop.CHOICES:
        field = geo.get(name + "_field")
        if field is not None and field.collidepoint(x, y):
            screen.orionlayer.drop = name
            return True
    if "mod_restart_button" in geo and \
            geo["mod_restart_button"].collidepoint(x, y):
        from . import olmod
        olmod.restart(screen)
        return True
    if "livery_button" in geo and geo["livery_button"].collidepoint(x, y):
        from . import gmlivery
        gmlivery.open_window(screen)
    elif "mod_open_button" in geo and \
            geo["mod_open_button"].collidepoint(x, y):
        open_mod_folder()
    elif "hotkeys_button" in geo and \
            geo["hotkeys_button"].collidepoint(x, y):
        from . import gmkeys
        gmkeys.open_window(screen)
    elif "frame" not in geo:
        pass                     # the colour rows are on APPEARANCE only
    elif gmfill.handle_click(screen, geo, x, y):
        pass
    elif "text_size" in geo and geo["text_size_reset"].collidepoint(x, y):
        set_text_size(screen, None)
    elif "text_size" in geo and geo["text_size"].collidepoint(x, y):
        bar = geo["text_size_bar"]
        if bar.left <= x <= bar.right:
            set_text_size(screen, text_size_at(bar, x))
    elif geo["glass_reset"].collidepoint(x, y):
        set_glass(screen, None)
    elif geo["glass"].collidepoint(x, y) and \
            geo["glass_bar"].left <= x <= geo["glass_bar"].right:
        set_glass(screen, bar_value(geo["glass_bar"], x, 0.0, 1.0))
    elif geo["hue_reset"].collidepoint(x, y):
        set_tone(screen, None, None, None)
    elif geo["sat_bar"].inflate(0, geo["tone"].h - geo["sat_bar"].h) \
            .collidepoint(x, y):
        set_tone(screen, sat=bar_value(geo["sat_bar"], x, *tint.SAT_RANGE))
    elif geo["bright_bar"].inflate(0, geo["tone"].h - geo["bright_bar"].h) \
            .collidepoint(x, y):
        set_tone(screen, bright=bar_value(geo["bright_bar"], x,
                                          *tint.BRIGHT_RANGE))
    elif geo["frame"].collidepoint(x, y) and \
            geo["hue_bar"].left <= x <= geo["hue_bar"].right:
        set_hue(screen, hue_at(geo, x))
    return True


def open_mod_folder():
    """Data's "Open mod folder" (252 P4, work order 254): the folder the
    resolver reads (`usermod.mod_dir`), whether the switch is on or not —
    a modder finds it before switching it on; created if missing."""
    from core import openfolder
    return openfolder.open_folder(usermod.mod_dir())


def save(screen):
    """Write the file if anything changed; idempotent."""
    settings = _settings(screen)
    return usersettings.try_save(settings) if settings is not None else False


def _text(screen, surface, text, size, color, x, rect, width=None,
          fit=False):
    img = screen.style.render_text(text, size, tuple(color[:3]))
    # the text-fit rule outside English (work order 200 C: "Zurücksetzen"
    # ran past the dialog); English is drawn exactly as before — but for a
    # row new with that order (`fit`), which fits in every language
    while width and img.get_width() > width and size > 8 and \
            (fit or lang.current() != lang.DEFAULT):
        size -= 1
        img = screen.style.render_text(text, size, tuple(color[:3]))
    surface.blit(img, (x, rect.y + (rect.h - img.get_height()) // 2))
    return img


def reset_button(screen, surface, rect, word, size, live):
    """HD EXTENSION `ui_r3` (Data, 28 Nov 2026: RESET was orange text): a
    QUIET button of the design system, its word secondary while there is a
    value to reset and `disabled` while the value is the default."""
    hud.small_button(surface, rect, screen.layout.scale,
                     "hover" if live and rect.collidepoint(mouse_input.pos())
                     else "normal")
    from core import popupkit
    col = popupkit.ink(system.colour("text_secondary" if live else "disabled"),
                       None if (live or popupkit.armed()) else "disabled")
    # ASTRA: on the steel cap every RESET word has the same dark ink
    size = groupfit.common_size(screen.style, [(word, int(rect.w * 0.9))],
                                size)
    img = screen.style.render_text(word, size, tuple(col[:3]))
    surface.blit(img, (rect.x + (rect.w - img.get_width()) // 2,
                       rect.y + (rect.h - img.get_height()) // 2))


def tab_size(screen, geo, words, labels):
    """HD EXTENSION `ui_r3` (Data, 28 Nov 2026: rows of one tab stood in
    different sizes): ONE size for every label, drop-down value and button
    of the tab — the body role, or the largest below it at which the
    longest of them fits its room (`groupfit`), never one size per row."""
    from . import oldrop
    cells = []
    for name, (key, default) in labels.items():
        if name in geo:
            cells.append((words.get(key, default),
                          int(geo[name].w * ROW_LABEL_W)))
    for name, (key, default) in EXTRA_LABELS.items():
        if name in geo:
            cells.append((words.get(key, default),
                          int(geo[name].w * ROW_LABEL_W)))
    for name in oldrop.CHOICES:
        r = geo.get(name + "_field")
        if r is not None:
            pad = max(4, r.h // 4)
            cells.append((oldrop.word(screen, name,
                                      oldrop.current(screen, name),
                                      screen.app.win_w),
                          r.w - pad * 2 - r.h // 2))
    for name, key, default in (("livery_button", "livery_open", "Open"),
                               ("mod_open_button", "mod_open_button",
                                "Open mod folder"),
                               ("hotkeys_button", "hotkeys_button",
                                "Show and change"),
                               ("mod_restart_button", "mod_restart",
                                "Restart now")):
        if name in geo:
            cells.append((words.get(key, default), int(geo[name].w * 0.9)))
    base = row_font(screen)
    return groupfit.common_size(screen.style, cells, base, int(base * 0.7))


def render(screen, surface):
    """The current tab's rows (`olwin.geometry` holds only those)."""
    geo = bands(screen)
    if geo is None:
        return
    from . import oldrop
    words = screen.words.get("words", {}).get("orionlayer", {})
    lx = geo["content"].x
    labels = {"colours": ("colours", "Player colours"),
              "map_style": ("map_style", "Map style"),
              "floor": ("floor", "Map floor"),
              "map_black": ("map_black", "Black map background"),
              "monsters": ("monsters", "Monster values"),
              "ship_look": ("ship_look", "Map ship look"),
              "frame_rate": ("frame_rate", "Frame rate"),
              "idle_rate": ("idle_rate", "When idle"),
              "painted": ("painted", "Painted detail"),
              "livery": ("livery", "Livery"),
              "battle_fx": ("battle_fx", "Battle effects"),
              "colony_life": ("colony_life", "Colony activity"),
              "mod_choice": ("mod_choice", "Graphics mod"),
              "mod_info": ("mod_info", "Mod details"),
              "mod_files": ("mod_files_label", "Mod files"),
              "mod_open": ("mod_open", "Location"),
              "hotkeys": ("hotkeys", "Hotkeys"),
              "language": ("language", "Language")}
    size = tab_size(screen, geo, words, labels)
    for name, (key, default) in labels.items():
        if name in geo:
            _text(screen, surface, words.get(key, default), size, col_option(),
                  lx, geo[name], geo[name].w * ROW_LABEL_W, fit=True)
    for name in oldrop.CHOICES:
        if name + "_field" in geo:
            oldrop.render_field(screen, surface, geo, name, size, col_option())
    if "colours" in geo:
        shown = oldrop.current(screen, "colours")
        for rect, rgb in zip(geo["swatches"],
                             playercolors.base(screen.app.colors, shown)):
            # LOOK EXCEPTION data: a colour swatch: the colour the setting stands for
            surface.fill(tuple(rgb[:3]), rect)
            screen.style.draw_plate(surface, rect, screen.layout.scale)
    if "frame" in geo:
        _render_frame_row(screen, surface, geo, words, size, lx)
        _render_glass_row(screen, surface, geo, words, size, lx)
        gmfill.render(screen, surface, geo, words, size, lx)
        _render_text_size_row(screen, surface, geo, words, size, lx)
    if "livery_button" in geo:
        _render_livery_button(screen, surface, geo, words, size)
    if "mod_info" in geo:
        from . import olmod
        olmod.render(screen, surface, geo, words, size)
    if "mod_files" in geo:
        _render_mod_files(screen, surface, geo, words, size)
    if "mod_open_button" in geo:
        _render_button(screen, surface, geo["mod_open_button"],
                       words.get("mod_open_button", "Open mod folder"), size)
    if "hotkeys_button" in geo:
        _render_button(screen, surface, geo["hotkeys_button"],
                       words.get("hotkeys_button", "Show and change"), size)
    if "language" in geo:
        gmlang.render_note(screen, surface, geo, words, size)


def _render_glass_row(screen, surface, geo, words, size, lx):
    """Panel glass: the switch (work order 227), then the bar showing what
    each position does — a light sample seen through the glass,
    see-through at the left, solid at the right — and the thumb, dimmed
    while the switch is off; RESET is lit while the value is the
    player's."""
    row, bar = geo["glass"], geo["glass_bar"]
    _text(screen, surface, words.get("glass", "Panel glass"), size,
          col_option(), lx, row)
    gmfill.render_glass_bar(screen, surface, bar)
    reset_button(screen, surface, geo["glass_reset"],
                 words.get("reset", "Reset"), size,
                 glass._value is not None and not gmfill.glass_dim())


def _render_text_size_row(screen, surface, geo, words, size, lx):
    """Text size: a grey bar, the thumb at the factor, its percent, RESET
    lit while the value is the player's."""
    row, bar = geo["text_size"], geo["text_size_bar"]
    _text(screen, surface, words.get("text_size", "Text size"), size,
          col_option(), lx, row, row.w * ROW_LABEL_W, fit=True)
    gmfill._bar(screen, surface, bar,
                lambda v: (tuple(int(60 + 150 * (v - fontscale.RANGE[0]) /
                                    (fontscale.RANGE[1] - fontscale.RANGE[0]))
                                 for _ in range(3))),
                fontscale.user_factor(), *fontscale.RANGE,
                key=("text_size", gmfill._look()))
    pct = geo["text_size_pct"]
    _text(screen, surface, "%d %%" % round(fontscale.user_factor() * 100), size,
          col_state() if fontscale.user_factor() != 1.0 else col_option(), pct.x,
          pct, pct.w, fit=True)
    reset_button(screen, surface, geo["text_size_reset"],
                 words.get("reset", "Reset"), size, fontscale.user_factor() != 1.0)


def _render_livery_button(screen, surface, geo, words, size):
    """The button that opens the livery window, where it is offered."""
    rect = geo.get("livery_button")
    if rect is None:
        return
    _render_button(screen, surface, rect, words.get("livery_open", "Open"),
                   size)


def _render_button(screen, surface, rect, word, size):
    """A row's button with its word: the tab's ONE size (`tab_size`
    already holds every button's word to 90 % of its width). HD EXTENSION
    `ui_r3`: the word is text_primary, never the old orange."""
    hud.small_button(surface, rect, screen.layout.scale,
                     "hover" if rect.collidepoint(mouse_input.pos())
                     else "normal")
    from core import popupkit
    img = screen.style.render_text(
        word, size, tuple(popupkit.ink(col_option())[:3]))
    surface.blit(img, (rect.x + (rect.w - img.get_width()) // 2,
                       rect.y + (rect.h - img.get_height()) // 2))


def _render_mod_files(screen, surface, geo, words, size):
    """How many of the folder's files are in use, so a player can see the
    folder was found — or the extraction's progress after switching it on
    (until work order 251 a note beside the switch)."""
    row = geo["mod_files"]
    x = row.x + int(row.w * ROW_VALUE_X)
    job = modsetup.state()
    if job["phase"] == "running":
        note = words.get("mod_wait", "Extracting — this can take a while "
                         "({i}/{n})").format(i=job["i"], n=job["n"])
    elif job["phase"] == "done" and job["failed"]:
        note = words.get("mod_failed", "{n} step(s) failed — see the log"
                         ).format(n=len(job["failed"]))
    elif job["phase"] == "done" and job["error"]:
        # a job that could not plan or stopped has no failed step and is
        # still no success (work order 326 H1)
        note = words.get("mod_error", "Failed — see the log")
    elif job["phase"] == "done":
        note = words.get("mod_done", "Ready — restart to use it")
    elif usermod.started_enabled() and (
            selected(screen, "user_mod") == "on"
            or graphicsmods.started_id()):
        note = (words.get("mod_files", "{n} files").format(n=usermod.in_use())
                if usermod.active() else words.get("mod_none", "no folder"))
    else:
        note = words.get("mod_off", "—")
    _text(screen, surface, note, size, col_state(), x, row, row.right - x,
          fit=True)


#: The colour bars' strips, built once per size and per everything their
#: colours depend on (work order 253: drawn column by column every frame
#: they cost the window 40 ms a frame at 1080p).
_STRIPS = {}


def strip(key, w, h, colour_at):
    """A w x h strip whose column i has `colour_at(i)`; `key` names every
    input its colours depend on."""
    k = (key, w, h)
    if k not in _STRIPS:
        if len(_STRIPS) > 48:
            _STRIPS.clear()
        surf = pygame.Surface((max(1, w), max(1, h)))
        for i in range(w):
            # LOOK EXCEPTION data: a colour bar: the colours the setting can take
            surf.fill(colour_at(i), (i, 0, 1, h))
        _STRIPS[k] = surf
    return _STRIPS[k]


def _render_frame_row(screen, surface, geo, words, size, lx):
    """The frame colour row: label, the hue bar, its thumb, RESET."""
    row = geo["frame"]
    _text(screen, surface, words.get("frame", "Frame colour"), size,
          col_option(), lx, row)
    bar = geo["hue_bar"]
    # The bar shows every hue the setting can take, at the measured
    # accent's lightness and saturation — the colour a panel edge would
    # have at that point.
    base = hudstyle.get().get("panel.edge")
    surface.blit(strip(("hue", tuple(base)), bar.w, bar.h,
                       lambda i: tint.rotate(base, i * 360.0 / bar.w
                                             - tint.REFERENCE)), bar.topleft)
    screen.style.draw_plate(surface, bar, screen.layout.scale)
    now = tint.hue()
    tx = thumb_x(geo, tint.REFERENCE if now is None else now)
    w = max(2, int(3 * screen.layout.scale))
    # LOOK EXCEPTION marking: the slider's position tick
    surface.fill((255, 255, 255), (tx - w // 2, bar.y - w, w, bar.h + 2 * w))
    reset_button(screen, surface, geo["hue_reset"],
                 words.get("reset", "Reset"), size, not tint.is_default())
    _render_tone_row(screen, surface, geo, words, size, lx, base)


def _render_tone_row(screen, surface, geo, words, size, lx, base):
    """Saturation (grey -> the chosen colour) and brightness (black ->
    silver), each bar drawn with the colours its positions give."""
    _text(screen, surface, words.get("tone", "Frame tone"), size,
          col_option(), lx, geo["tone"])
    w = max(2, int(3 * screen.layout.scale))
    d = tint.delta()
    for key, (lo, hi), now in (("sat_bar", tint.SAT_RANGE, tint.sat()),
                               ("bright_bar", tint.BRIGHT_RANGE,
                                tint.bright())):
        bar = geo[key]

        def at(i, bar=bar, key=key, lo=lo, hi=hi):
            v = bar_value(bar, bar.x + i, lo, hi)
            return (tint.transform(base, d=d, s_factor=v, b_factor=1.0)
                    if key == "sat_bar" else
                    tint.transform(base, d=d, s_factor=tint.sat(),
                                   b_factor=v, floors=False))
        surface.blit(strip((key, tuple(base), repr(d), round(tint.sat(), 4)),
                           bar.w, bar.h, at), bar.topleft)
        screen.style.draw_plate(surface, bar, screen.layout.scale)
        tx = bar_x(bar, now, lo, hi)
        # LOOK EXCEPTION marking: the slider's position tick
        surface.fill((255, 255, 255), (tx - w // 2, bar.y - w, w,
                                       bar.h + 2 * w))
