"""Drawing the Races screen — every piece at the HD image of its native
rectangle (`racesgeom`, through `core/nativeview`, the helpers the
Leaders screen already uses: `core/nativedraw`).

WHAT IS TRANSCRIPTION AND WHAT IS OURS — each marked where it happens:

  TRANSCRIPTION   every position, every string, which portrait, the frame
                  colours (`_banner_color_high/low` by the player's colour,
                  racescrn.cpp:50-52, :270-279), the slider's height, the
                  spy icons' spacing, the relation word on hover, the
                  relation bar's picture (RACES.LBX 3, :240-243) and the
                  greyed mission words of a slot without missions
                  (work order 223)
  OMISSION        `outer_frame` — RACES.LBX 0 (the background with the
                  panels, bars and buttons painted in) is not drawn: decision
                  71's HUD style draws the panels, the striped fields (the
                  shared field, work order 223), the sliders and the
                  buttons in code (DEVIATION `hud_parts`)
  DEVIATION       `button_words` — the buttons, the mission row, the title
                  and the BONUSES label are words the original has baked into
                  its art; HD writes them (OrionLayer's words)
  DEVIATION       `hd_font` — the bitmap fonts become the HD font at the
                  native line height, shrunk to the original's width
  HD EXTENSION    `sprite_scale` — portraits and spy icons at an integer
                  magnification, centred on their native cell
  HD EXTENSION    `hd_leaders` — Data's painted race leaders in the
                  portrait cell, the original's portrait only without one
                  (`racesleaders`, work order 315 B)
  HD EXTENSION    `name_band` — the name, IGNORED and the relation word
                  on a band of the HUD's glass, where the original prints
                  them in an outlined font (`racesband`, work order 316 C)
  DEVIATION       `relation_word_on_knob` — the relation word and its
                  band fitted inside the slider's knob and centred on
                  it, where the original prints it at the bar's x + 4,
                  one row under the slider's top (:572-574) (work order
                  326 D, `relation_word`)
  HD EXTENSION    `eliminated_painted` — a painted eliminated mark (a
                  mod's `gamedata/eliminated_0.png`) fitted to the
                  original banner's width, centred where the original's
                  stamp stands (:259-264); the original's own 76 x 88
                  stamp keeps `sprite_scale` (work order 326 D,
                  `eliminated_mark`)
  OMISSION        `their_spies` — the original prints that race's spies
                  in the player's empire over its portrait when there are
                  any (`BILL::Get_Their_Spy_Number`, ROW_RACE_SPIES,
                  racescrn.cpp:548-557); HD does not draw the number
                  (found unlabelled by work order 316 C)
"""
import pygame

from core.hud import blocks as hud
from core.hud import hover
from core.hud import text as hudtext
from core import groupfit
from core import lang
from core import nativedraw as nd

from . import racesband
from . import racesconsole
from . import racesgeom as geom
from . import racesleaders
from core import placeholder
from core.hud import system
from . import racesnocontact
from . import racesrows
from . import racesstyle
from . import racestreaty

#: `_race_normal_color` / `_race_high_color` body indices (racescrn.cpp:
#: 48-49) and what they are in RACES.LBX 0's palette when it is absent.
TEXT_INDEX = {"normal": 185, "high": 191}
TEXT_FALLBACK = {"normal": (150, 170, 190), "high": (230, 236, 240)}
BANNER_HIGH = (67, 139, 147, 38, 61, 95, 106, 47)
BANNER_LOW = (70, 138, 149, 35, 59, 96, 110, 49)
#: The palette-cycled highlight (colour 0xFF, :590) — HD draws one tone.
HIGHLIGHT = 0xFF
HIGHLIGHT_FALLBACK = (240, 220, 120)

#: DEVIATION `button_words`: OrionLayer's words where the art has them.
WORDS = {"exit": "RETURN", "ignore": "IGNORE", "report": "REPORT",
         "audience": "AUDIENCE", "war": "DECLARE WAR",
         "missions": ("ESPIONAGE", "SABOTAGE", "HIDE"),
         "title": "RACE RELATIONS", "bonuses": "BONUSES"}


def ink(art, key):
    rgb = art.palette_rgb(TEXT_INDEX[key]) if art is not None else None
    return tuple(rgb) if rgb else TEXT_FALLBACK[key]


def _pal(art, index, fallback):
    rgb = art.palette_rgb(index) if art is not None else None
    return tuple(rgb) if rgb else fallback


def draw_frame(surface, screen):
    """The panels: seven slots, the agents' strip with the bonuses, the
    buttons' box — glass HUD panels (174's blocks)."""
    if racesconsole.active():           # ASTRA EXTENSION: Astra's frame
        racesconsole.frame(surface, screen)
        return
    for i in range(geom.SLOTS):
        nd.draw_box(surface, screen, geom.slot_box(i))
    nd.draw_box(surface, screen, geom.BONUS_BOX)
    nd.draw_box(surface, screen, geom.BUTTON_BOX)
    layout = screen.layout
    # The agents' strip: where the pool's spies stand and are dropped
    # back — a field, as RACES.LBX 0 paints it (work order 223).
    racesstyle.info_field(surface, nd.rect(layout, geom.AGENT_BOX),
                          layout.scale)
    # HD EXTENSION `races_polish`: the BONUSES header band over the box's
    # top rows (the title and SPY / AGENT stand on it)
    bx0, _by0, bx1, _by1 = geom.BONUS_BOX
    racesstyle.header(surface, nd.rect(layout, (bx0 + 5, 367, bx1 - 5, 384)),
                      layout.scale)
    # The title stands on the shell's plate (work order 225; the words
    # are baked into RACES.LBX 0 in the original — `button_words`).
    x, y = nd.point(layout, geom.BONUS_BOX[0] + 8, geom.BONUS_BOX[1] + 3)
    nd.blit_text(surface, screen.style, WORDS["bonuses"], x, y,
                 nd.rect(layout, (0, 0, 80, 0)).w, nd.font_px(layout, "note"),
                 hudtext.colour("button"))


def draw_fields(surface, screen, i):
    """The slot's striped fields as the original paints them into
    RACES.LBX 0: the treaty field, the spy strip — where spies are
    dropped — and the portrait cell, each the shared field (work order
    223: "I cannot even see where to place the spies")."""
    layout = screen.layout
    if racesconsole.active():           # ASTRA EXTENSION: Astra's frame
        k = racesconsole._k(screen)
        racesconsole.treaty_glass(surface, nd.rect(layout, geom.treaty_box(i)), k)
        racesconsole.portrait_glass(surface, nd.rect(layout, geom.portrait_box(i)))
        racesconsole.spy_glass(surface, nd.rect(layout, geom.spy_box(i)), k)
        return
    for box in (geom.treaty_box(i), geom.portrait_box(i)):
        hud.field(surface, nd.rect(layout, box), layout.scale)
    # HD EXTENSION `races_polish` (`racesstyle`): the spy strip as a quiet
    # information field
    racesstyle.info_field(surface, nd.rect(layout, geom.spy_box(i)),
                          layout.scale)


def draw_slot(surface, screen, slot, art, lit=False, carried=0,
              mission=None):
    """One race: portrait and frame, name, treaty lines or NO CONTACT, the
    IGNORED mark, and — for an active race — the bar, the slider, the spies
    and the mission row."""
    layout, style = screen.layout, screen.style
    i = slot.index
    if not slot.contact and _cover_box(surface, screen, i):
        return
    draw_fields(surface, screen, i)
    px, py = geom.PICTURE[i]
    cell = nd.rect(layout, (px, py, px + geom.PORTRAIT[0] - 1,
                            py + geom.PORTRAIT[1] - 1))
    # HD EXTENSION `hd_leaders` (work order 315 B): Data's painting of the
    # race's leader from the mod folder, one rule for every race
    # (`racesleaders.cover`); without one, the original's portrait.
    hd = racesleaders.picture(slot.race, cell.size)
    pic = art.portrait(slot.race) if hd is None and art is not None \
        else None
    if hd is not None:
        surface.blit(hd, cell.topleft)
    elif pic is not None:
        big = nd.magnified(pic, layout)
        surface.blit(big, big.get_rect(center=cell.center))
    else:
        style.draw_plate(surface, cell.inflate(-4, -4), layout.scale,
                         nd.BOX_OUTLINE)
    if slot.eliminated and art is not None and art.eliminated() is not None:
        # over the portrait, before the frame, at the cell's place
        # (`Draw_Race_Photos`, racescrn.cpp:259-264)
        over = eliminated_mark(art.eliminated(), layout, cell)
        surface.blit(over, over.get_rect(center=cell.center))
    width = banner_frame(surface, layout, cell, slot.colour, art)
    if lit:
        # LOOK EXCEPTION transcription: the WHO box in the cycling 0xFF (:555)
        # The original boxes the portrait in the cycling 0xFF (:555); HD
        # also lights the whole panel's edge — the popup's lit edge, so
        # the race a click will pick is unmistakable (HD EXTENSION
        # `who_lit`).
        pygame.draw.rect(surface, _pal(art, HIGHLIGHT, HIGHLIGHT_FALLBACK),
                         cell.inflate(4 * width, 4 * width), width)
        hud.panel(surface, nd.rect(layout, geom.slot_box(i)), layout.scale,
                  lit=True, filled=False)
    # HD EXTENSION `name_band` (work order 316 C): the name and IGNORED
    # stand on one band of the HUD's glass across the cell's foot — the
    # original keeps them readable with an outlined font HD does not draw
    # (`racesband`), on every cell, painted or not.
    ignored = reach = None
    if slot.ignored:
        at = nd.point(layout, px + geom.IGNORED_DX, py + geom.IGNORED_DY)
        # fitted to the band's width, as the name is (`racesband.in_cell`)
        ignored = (screen.words_ignored, at[0], at[1],
                   racesband.inner(layout, cell).w,
                   nd.font_px(layout, "note"))
        with lang.verbatim():           # the engine's word (WO 408)
            reach = racesband.line_rect(style, *ignored, "center")
    name_at = nd.point(layout, px + geom.NAME_W // 2, py + geom.NAME_DY)
    # the player's name and the engine's IGNORED word are the game's own
    # text: verbatim, so a name equal to an HD word stays as it is (WO 408)
    with lang.verbatim():
        racesband.in_cell(surface, layout, style, cell, slot.name, name_at[0],
                          name_at[1],
                          nd.rect(layout, (0, 0, geom.NAME_W - 1, 0)).w,
                          nd.font_px(layout, "status"), ink(art, "high"),
                          "center", reach=reach)
        if ignored is not None:
            nd.blit_text(surface, style, *ignored, ink(art, "high"),
                         "center")
    _draw_text(surface, screen, slot, art)
    _draw_bar(surface, screen, i, slot.relation if slot.active else None,
              art)
    if slot.active and not slot.eliminated:
        # The spies in hand have left the group (`Move_Spies_Group_`,
        # racescrn.cpp:411-414): it shows what stays (work order 226 E).
        draw_icons(surface, screen, geom.SPY_GROUP[i], slot.spies - carried,
                   screen.my_race, art)
        _draw_missions(surface, screen, i,
                       slot.mission if mission is None else mission)
    else:
        _draw_missions(surface, screen, i, None)


#: The original's red banner inside its 76 x 88 overlay (RACES.LBX 0x1F,
#: the extracted `eliminated.bin` decoded): opaque x 2..73, y 35..52 — 72
#: of the cell's 76 px wide, centred both ways on the cell.
ELIMINATED_NATIVE = (76, 88)
ELIMINATED_BANNER_W = 72
_fitted_marks = {}


def eliminated_mark(picture, layout, cell):
    """The eliminated overlay as drawn over `cell`.

    The original's sprite is the whole cell (76 x 88, transparent but for
    the banner) and keeps `sprite_scale`'s integer magnification. A
    picture of any other size is a PAINTED one (a mod's
    `gamedata/eliminated_0.png`, Data's of work order 326): only the
    banner, at its own proportion, so it is FITTED — scaled smoothly to
    the original banner's share of the cell's width, never higher than
    the cell, centred where the original's banner is centred.
    HD EXTENSION `eliminated_painted` (work order 326 D): integer
    magnification of a 2000-px painting would cover the screen."""
    if picture.get_size() == ELIMINATED_NATIVE:
        return nd.magnified(picture, layout)
    pw, ph = picture.get_size()
    w = max(1, round(cell.w * ELIMINATED_BANNER_W / ELIMINATED_NATIVE[0]))
    h = max(1, round(w * ph / max(1, pw)))
    if h > cell.h:
        w, h = max(1, round(cell.h * pw / max(1, ph))), cell.h
    key = (id(picture), w, h)
    hit = _fitted_marks.get(key)
    if hit is None:
        if len(_fitted_marks) > 16:
            _fitted_marks.clear()
        hit = _fitted_marks[key] = pygame.transform.smoothscale(
            picture, (w, h))
    return hit


def banner_frame(surface, layout, cell, colour, art):
    """The portrait's frame in the player's banner colours — high round
    it, low on it (`Draw_Race_Photos_`, racescrn.cpp:270-279; the race
    report's racerprt.cpp:105-107). Returns the line width."""
    width = max(1, int(nd.native_scale(layout)))
    c = colour if 0 <= colour < 8 else 0
    # LOOK EXCEPTION transcription: the banner frame's colours (racescrn.cpp:50-52, :270-279)
    pygame.draw.rect(surface, _pal(art, BANNER_HIGH[c], (180, 180, 180)),
                     cell.inflate(2 * width, 2 * width), width)
    pygame.draw.rect(surface, _pal(art, BANNER_LOW[c], (110, 110, 110)),
                     cell, width)
    return width


def draw_empty(surface, screen, i, art):
    """An unused slot: its fields, NO CONTACT, the empty bar track with
    the slider parked (:121-125, :247) and the mission words greyed — the
    words RACES.LBX 0 has baked in where no mission button is drawn."""
    if _cover_box(surface, screen, i):
        return
    draw_fields(surface, screen, i)
    _no_contact(surface, screen, i, art)
    _draw_bar(surface, screen, i, None, art)
    _draw_missions(surface, screen, i, None)


def _cover_box(surface, screen, i):
    """HD EXTENSION `no_contact_panel` (`racesnocontact`): Data's panel over
    the WHOLE slot box while no leader is known — NO CONTACT to the mission
    row. False where he has no picture: the slot is drawn as before."""
    if racesconsole.active():           # Astra draws the empty slot herself
        return False
    rect = nd.rect(screen.layout, geom.slot_box(i))
    if i >= 4:
        # the right column's rows stand where the left column's do: the
        # panel map gives its slots other heights, the pictures must match
        # the left frames (Data, 22 Nov 2026)
        left = nd.rect(screen.layout, geom.slot_box(i - 4))
        rect = pygame.Rect(rect.x, left.y, rect.w, left.h)
    return racesnocontact.draw(surface, screen, rect)


def _no_contact(surface, screen, i, art):
    # HD EXTENSION ui_polish: NO CONTACT is the quietest state — dim text in
    # a dashed empty outline, so it can never be mistaken for a treaty
    # (WAR / NO TREATY carry a coloured edge and brighter text).
    if racesconsole.active():           # ASTRA EXTENSION: Astra's frame
        racesconsole.no_contact(surface, nd.rect(screen.layout, geom.treaty_box(i)),
                                screen.words_no_contact, racesconsole._k(screen))
        return
    with lang.verbatim():               # the engine's word (WO 408)
        # HD EXTENSION ui_system: the global placeholder, quietest colour
        placeholder.draw(surface, nd.rect(screen.layout, geom.treaty_box(i)),
                         screen.words_no_contact, screen.layout,
                         screen.style, quiet=True)


def _draw_text(surface, screen, slot, art):
    if not slot.contact:
        _no_contact(surface, screen, slot.index, art)
        return
    if not slot.lines:
        return
    tx, ty = geom.TEXT[slot.index]
    box = nd.rect(screen.layout, (tx, ty, tx + geom.TEXT_BOX[0] - 1,
                                  ty + geom.TEXT_BOX[1] - 1))
    # HD EXTENSION ui_polish: the treaty field's edge carries the state too
    if racesconsole.active():           # ASTRA EXTENSION: Astra's frame
        racesconsole.treaty_edge(
            surface, nd.rect(screen.layout, geom.treaty_box(slot.index)),
            racestreaty.COLOURS[slot.treaty], slot.treaty, racesconsole._k(screen))
    else:
        racesstyle.treaty_edge(
            surface, nd.rect(screen.layout, geom.treaty_box(slot.index)),
            racestreaty.COLOURS[slot.treaty], slot.treaty, screen.layout.scale)
    if _draw_treaty(surface, screen, slot, box, art):
        return
    size = nd.font_px(screen.layout, "skill")
    step = box.h // max(3, len(slot.lines))
    size = min(size, max(nd.MIN_FONT, int(step * 0.85)))
    y = box.y + (box.h - step * len(slot.lines)) // 2
    for n, line in enumerate(slot.lines):
        colour, px = ink(art, "normal"), size
        if n == 0 and line == slot.title:
            # HD EXTENSION ui_polish: the treaty's label is the state the
            # player scans for — larger, in the treaty's semantic colour
            colour = racestreaty.COLOURS[slot.treaty]
            px = min(int(size * 1.35), max(nd.MIN_FONT, int(step * 0.95)))
        with lang.verbatim():           # the engine's treaty line (WO 408)
            nd.blit_text(surface, screen.style, line, box.centerx, y, box.w,
                         px, colour, "center")
        y += step


def _draw_treaty(surface, screen, slot, box, art):
    """HD EXTENSION `treaty_emblems` (`racestreaty`): in the treaty's field
    the emblem at the left, the label in its colour, our sentence under it
    and the agreements as chips with a round icon, the block centred in the
    field both ways. False without Data's emblem: the paragraph is drawn
    as text."""
    layout, style = screen.layout, screen.style
    field = nd.rect(layout, geom.treaty_box(slot.index))
    pad = max(2, int(round(2 * nd.native_scale(layout))))
    inner = field.inflate(-2 * pad, -2 * pad)
    pic = racestreaty.emblem(slot.treaty, (int(inner.h * 1.5), inner.h))
    if pic is None:
        return False
    surface.blit(pic, pic.get_rect(midleft=(inner.x, inner.centery)))
    x0 = inner.x + pic.get_width() + 2 * pad
    width = inner.right - x0
    colour = racestreaty.COLOURS[slot.treaty]
    big = nd.font_px(layout, "name")
    small = nd.font_px(layout, "note")
    # sizes fitted to the field's height (3 rows with chips, else 2)
    rows = 3 if slot.extras else 2
    cap = int(inner.h / (rows * 1.25))
    big, small = min(big, cap), min(small, cap)
    with lang.verbatim():               # the engine's treaty label (WO 408)
        title = style.render_text(slot.title, nd.fit(
            style, slot.title, width, big), colour)
    sub = style.render_text(racestreaty.SUBTITLE[slot.treaty], nd.fit(
        style, racestreaty.SUBTITLE[slot.treaty], width, small),
        ink(art, "normal"))
    gap = max(1, pad // 2)
    chip_h = max(small, int(inner.h * 0.3)) if slot.extras else 0
    block = title.get_height() + gap + sub.get_height() + \
        ((gap + chip_h) if slot.extras else 0)
    y = inner.centery - block // 2
    surface.blit(title, (x0, y))
    y += title.get_height() + gap
    surface.blit(sub, (x0, y))
    y += sub.get_height() + gap
    if slot.extras:
        cell = width // len(slot.extras)
        for n, (kind, text) in enumerate(slot.extras):
            cx = x0 + n * cell
            icon = racestreaty.icon(kind, (chip_h, chip_h))
            used = 0
            if icon is not None:
                surface.blit(icon, (cx, y))
                used = icon.get_width() + gap * 2
            with lang.verbatim():       # the engine's agreement text
                nd.blit_text(surface, style, text, cx + used,
                             y + (chip_h - small) // 2, cell - used - gap,
                             small, ink(art, "normal"), "left")
    return True


def _draw_bar(surface, screen, i, relation, art):
    """The bar and the slider (2, 25 x 13, a HUD part). A race in contact
    has RACES.LBX 3 drawn — green at the top to red at the bottom, the
    colour IS what the bar says (`Draw_Relations_Sliders_`, :240-243);
    without the extracted picture it is a field. An unused slot draws no
    bar: the background's empty track shows, a field here, and the
    slider stands parked (:244-248)."""
    layout = screen.layout
    bx, by = geom.BAR[i]
    track = nd.rect(layout, geom.bar_box(i))
    if racesconsole.active():           # ASTRA EXTENSION: Astra's frame
        y = geom.slider_y(i, relation) if relation is not None else by + geom.SLIDER_PARKED
        sx = geom.SLIDER_X[i]
        racesconsole.bar(surface, screen, i, relation, track,
                         nd.rect(layout, (sx, y, sx + geom.SLIDER_SIZE[0] - 1,
                                          y + geom.SLIDER_SIZE[1] - 1)))
        return
    pic = art.bar() if (art is not None and relation is not None) else None
    if pic is not None:
        surface.blit(nd.stretched(pic, track), track.topleft)
    else:
        hud.field(surface, track, layout.scale)
    if relation is not None:
        y = geom.slider_y(i, relation)
    else:
        y = by + geom.SLIDER_PARKED
    sx = geom.SLIDER_X[i]
    knob = nd.rect(layout, (sx, y, sx + geom.SLIDER_SIZE[0] - 1,
                            y + geom.SLIDER_SIZE[1] - 1))
    hud.small_button(surface, knob, layout.scale,
                     "active" if relation is not None else "disabled")


def relation_word(surface, screen, slot, art):
    """On hover over the bar: the word at the slider (:572-574).

    The original prints it centred at the bar's x + 4, one row under the
    slider's top, in its outlined 2nd font — a line that fits the 25 x 13
    slider. HD's word on its band is a line of the HD font: placed at the
    original's anchor it stood wider than the knob and in the knob's upper
    half (work order 326 D, Data's stimmungsslider.png; 87 x 17 px over a
    78 x 30 knob at 1920 x 1080). DEVIATION `relation_word_on_knob` (work
    order 326 D): the word and its band are fitted INSIDE the knob — its
    width less the band's ends and the knob's edge, shrunk by the screen's
    one rule (`nd.fit`) — and centred on the knob both ways, the ink of
    the capitals on the knob's middle row. The knob's centre is one native
    pixel left of the original's anchor (x 108 against 109)."""
    i = slot.index
    layout, style = screen.layout, screen.style
    y = geom.slider_y(i, slot.relation)
    sx = geom.SLIDER_X[i]
    knob = nd.rect(layout, (sx, y, sx + geom.SLIDER_SIZE[0] - 1,
                            y + geom.SLIDER_SIZE[1] - 1))
    size = relation_size(screen, knob)
    text = slot.relation_word
    with lang.verbatim():               # the engine's word (WO 408)
        return _relation_word(surface, style, layout, knob, text, size, art)


_word_sizes = {}


def relation_size(screen, knob):
    """One size for every relation word on every knob: the largest at which
    the LONGEST of the seventeen words (BILLTEXT 0x21..0x31) fits the knob
    — not each word fitted alone, which showed them at different sizes
    (Data, 22 Nov 2026). Solved once per knob width and base size."""
    layout, style = screen.layout, screen.style
    base = nd.font_px(layout, "status")
    from core import fontscale
    key = (id(style), knob.w, base, id(screen._words), fontscale.factor())
    hit = _word_sizes.get(key)
    if hit is None:
        hit = base
        words = screen._words
        with lang.verbatim():
            for k in range(len(geom.RELATION_NAMES)):
                text = racesrows.clean(words.billtext(0x21 + k)) \
                    if words is not None else ""
                if text:
                    hit = min(hit, _word_fit(style, layout, knob, text,
                                             base)[0])
        if len(_word_sizes) > 16:
            _word_sizes.clear()
        _word_sizes[key] = hit
    return hit


def _word_fit(style, layout, knob, text, size):
    """(size, max_w) of `text` on `knob`: the width less the band's ends
    and the knob's edge, shrunk by the screen's one rule (`nd.fit`)."""
    first = racesband.line_rect(style, text, knob.centerx, knob.y, knob.w,
                                size, "center")
    if first is None:
        return size, 0
    edge = max(1, int(nd.native_scale(layout)))
    pad = max(1, round(first.h * racesband.SIDE))
    max_w = max(1, knob.w - 2 * (pad + edge))
    return nd.fit(style, text, max_w, size), max_w


def _relation_word(surface, style, layout, knob, text, size, art):
    size, max_w = _word_fit(style, layout, knob, text, size)
    if not max_w:
        return None
    ink_box = style.render_text(text, size, (255, 255, 255)) \
        .get_bounding_rect()
    top = knob.centery - ink_box.centery
    # HD EXTENSION `name_band` (work order 316 C): on a band of the HUD's
    # glass, in place of the original's outlined font (`racesband.free`).
    return racesband.free(surface, style, text, knob.centerx, top, max_w,
                          size, ink(art, "high"), "center")


#: HD EXTENSION `races_polish`: the agents' strip's sprites, larger by this
#: where the strip has the room.
AGENT_GROW = 1.25


def draw_icons(surface, screen, box, count, race, art, field=None,
               grow=AGENT_GROW):
    """`Draw_Icon_Group_` (:659-675): `count` spy icons from the box's left,
    `Calculate_Icon_Group_Data_`'s step apart. Without the art a count."""
    if count <= 0:
        return
    layout = screen.layout
    icon = art.spy(race) if art is not None else None
    if icon is None:
        at = nd.point(layout, box[0] + 3, box[1] + 3)
        nd.blit_text(surface, screen.style, f"{count}", at[0], at[1],
                     nd.rect(layout, (0, 0, 60, 0)).w,
                     nd.font_px(layout, "name"), ink(art, "normal"))
        return
    big = nd.magnified(icon, layout)
    # HD EXTENSION `races_polish`: the sprites stand CENTRED in the field
    # that holds them (a slot's spy strip, the agents' strip), a little in
    # from its left edge, never touching its border; a sprite taller than
    # the field's room is scaled down to it, the agents' ones are drawn
    # AGENT_GROW times larger where they fit. The icons' step stays the
    # original's (`Calculate_Icon_Group_Data_`).
    if field is not None:          # the caller's own room (race report)
        pass
    elif tuple(box) == geom.AGENT_GROUP:
        field, grow = geom.AGENT_BOX, AGENT_GROW
    else:
        field = next((geom.spy_box(i) for i, g in enumerate(geom.SPY_GROUP)
                      if tuple(box) == g), None)
        grow = 1.0
    pad = max(2, int(round(2 * nd.native_scale(layout))))
    rim = max(2, int(nd.native_scale(layout)))      # the field's border rows
    lift = 0
    icon_w = icon.get_width()
    if field is not None:
        fr = nd.rect(layout, field)
        # the room is the INK's: the sprite's own transparent rows (8 of 56
        # at 1920 x 1080) do not count, and the sprite STANDS on the field's
        # lower edge, one pixel above the border (Data, 22 Nov 2026)
        ink_h = big.get_bounding_rect().h
        room = fr.h - rim - 1 - pad
        h = min(round(big.get_height() * min(grow, room / max(1, ink_h))),
                round(big.get_height() * room / max(1, ink_h)))
        if h != big.get_height() and h > 0:
            k = h / big.get_height()
            big = pygame.transform.smoothscale(
                big, (max(1, round(big.get_width() * k)), h))
            icon_w = max(1, round(icon_w * k))
        lift = fr.bottom - rim - 1 - big.get_bounding_rect().bottom
    step = geom.icon_spacing(count, box, icon_w)
    for k in range(count):
        at = nd.point(layout, box[0] + k * step, box[1])
        surface.blit(big, (at[0] + pad, lift if field is not None
                           else at[1]))


def draw_spy_hand(surface, screen, hand, pointer, art=None):
    """The spies in hand on the pointer, as the original carries them
    (work order 226 E, Data's decision 4): `Redraw_Spy_Mouse_`
    (racescrn.cpp:608-622) puts the spy icon at (1, 1) of the mouse
    picture and, for more than one, the count at (8, 4); the picture is
    drawn at the pointer + (3, 2) (`Draw_Race_Screen_`, :584-588: :586). HD draws
    the same at its own pointer, every frame (`pointer`: window px).
    Drawing only — nothing is sent while the spies are carried."""
    if hand is None or pointer is None:
        return
    layout = screen.layout
    k = nd.native_scale(layout)
    x0, y0 = pointer[0] + round(3 * k), pointer[1] + round(2 * k)
    icon = art.spy(screen.my_race) if art is not None else None
    if icon is not None:
        surface.blit(nd.magnified(icon, layout),
                     (x0 + round(1 * k), y0 + round(1 * k)))
    if hand.count > 1 or icon is None:
        nd.blit_text(surface, screen.style, f"{hand.count}",
                     x0 + round(8 * k), y0 + round(4 * k),
                     nd.rect(layout, (0, 0, 40, 0)).w,
                     nd.font_px(layout, "name"), ink(art, "high"))


def _draw_missions(surface, screen, i, mission):
    """The mission row (RACES.LBX 10+i, 17+i, 24+i), the current one 'on'
    — a click sends the race's mission with open fix 64 (work order 197;
    `racesspies`). `mission` None: no buttons, the words greyed, as the
    background shows them under a slot with none (empty or eliminated)."""
    layout = screen.layout
    # SYSTEM EXCEPTION ui_system: mission buttons are 30 px high; the
    # table_header size (18) is the largest that fits the row
    size = system.font(layout, "table_header")
    # HD EXTENSION ui_fit: one size for the three words (German VERSTECKEN
    # was squeezed alone, smaller than SPIONAGE/SABOTAGE)
    size = groupfit.common_size(
        screen.style,
        [(w, nd.rect(layout, geom.mission_rect(i, k)).w - 6)
         for k, w in enumerate(WORDS["missions"])], size)
    for k, word in enumerate(WORDS["missions"]):
        r = nd.rect(layout, geom.mission_rect(i, k))
        state = ("disabled" if mission is None else
                 "active" if k == mission else "normal")
        if racesconsole.active():       # ASTRA EXTENSION: Astra's frame
            racesconsole.mission(surface, screen, r, word, state)
            continue
        hud.small_button(surface, r, layout.scale, state)
        colour = racesstyle.state_ink(state)
        nd.blit_text(surface, screen.style, word, r.centerx,
                     r.y + (r.h - size) // 2, r.w - 2, size, colour,
                     "center")


def draw_buttons(surface, screen, live, armed):
    layout = screen.layout
    from core.hud import shell
    # HD EXTENSION ui_fit: the four word buttons share ONE size, fitted to
    # the room right of their glyph (the glyph used to sit under the word:
    # German KRIEG ERKLAEREN ran into it).
    if racesconsole.active():           # ASTRA EXTENSION: Astra's frame
        for name in geom.BUTTONS:
            state = "disabled" if name not in live else \
                ("active" if name == armed else "normal")
            if name == "exit":
                racesconsole.exit_(surface, screen, screen.exit_rect(), WORDS[name], state)
            else:
                racesconsole.action(surface, screen, nd.rect(layout, geom.button_rect(name)),
                                    WORDS[name], state)
        return
    plain = [n for n in geom.BUTTONS if n != "exit"]
    base = system.font(layout, "button")
    cells = []
    for n in plain:
        r0 = nd.rect(layout, geom.button_rect(n))
        g0 = max(4, r0.h - 2 * max(2, r0.h // 5))
        cells.append((WORDS[n], r0.w - 2 * (max(3, r0.h // 3) + g0) - 4))
    bsize = groupfit.common_size(screen.style, cells, base)
    for name in geom.BUTTONS:
        if name == "exit" and hasattr(screen, "exit_rect"):
            # The closing action: slanted, in the panel's corner (225).
            er = screen.exit_rect()
            state = "disabled" if name not in live else "normal"
            # HD EXTENSION ui_fit: the closing button draws its arrow INSIDE
            # the slanted shape and its word in the room RIGHT of the arrow
            # (the shell centred the word over the arrow: they touched, and
            # the arrow stood on the slanted edge, outside the box)
            shell.draw_button(surface, er, screen.ref_layout, "",
                              screen.style, state)
            g = max(6, er.h // 3)
            inner_x = er.x + int(hud.slant_offset(er))
            ax = inner_x + max(4, er.h // 8)
            racesstyle.glyph(surface, "back",
                             (ax, er.centery - g // 2, g, g),
                             name not in live)
            room = pygame.Rect(ax + g + max(4, er.h // 10), er.y,
                               er.right - int(hud.slant_offset(er))
                               - (ax + g + max(4, er.h // 10)) - 4, er.h)
            wsize = groupfit.common_size(screen.style,
                                         [(WORDS[name], room.w)],
                                         system.font(layout, "button"))
            nd.blit_text(surface, screen.style, WORDS[name], room.centerx,
                         er.y + (er.h - wsize) // 2, room.w, wsize,
                         hudtext.colour("button"), "center")
            continue
        r = nd.rect(layout, geom.button_rect(name))
        state = hover.pointer_state(r, "disabled" if name not in live else
                                  "active" if name == armed else "normal")
        hud.small_button(surface, r, layout.scale, state)
        colour = racesstyle.state_ink(state)
        g = max(4, r.h - 2 * max(2, r.h // 5))
        gx = r.x + max(3, r.h // 3)
        # the word is centred in the room right of the glyph
        room = pygame.Rect(gx + g + 4, r.y, r.right - gx - g - 8, r.h)
        nd.blit_text(surface, screen.style, WORDS[name], room.centerx,
                     r.y + (r.h - bsize) // 2, room.w, bsize, colour,
                     "center")
        racesstyle.glyph(surface, name if name != "exit" else "back",
                         (r.x + max(3, r.h // 3), r.y + (r.h - g) // 2, g, g),
                         state == "disabled")


def draw_bonuses(surface, screen, bonuses, art):
    """SPY: n% and AGENT: n% (`Squeeze_Centered_Print_`, :222-229)."""
    if bonuses is None:
        return
    layout = screen.layout
    for (x, y), w, label, value in (
            (geom.SPY_BONUS_AT, geom.SPY_BONUS_W, screen.words_spy,
             bonuses[0]),
            (geom.AGENT_BONUS_AT, geom.AGENT_BONUS_W, screen.words_agent,
             bonuses[1])):
        if not label:
            continue
        if racesconsole.active():       # ASTRA EXTENSION: Astra's frame
            with lang.verbatim():
                racesconsole.bonus_text(
                    surface, screen, "spy" if label == screen.words_spy else "agent",
                    f"{label}{'+' if value >= 0 else ''}{value}")
            continue
        # `Squeeze_Centered_Print_(x, y, text, w)`: centred in [x, x + w].
        at = nd.point(layout, x + w // 2, y)
        with lang.verbatim():           # the engine's word (WO 408)
            nd.blit_text(surface, screen.style, f"{label}{'+' if value >= 0 else ''}{value}", at[0],
                         at[1], nd.rect(layout, (0, 0, w, 0)).w,
                         nd.font_px(layout, "status"), ink(art, "normal"),
                         "center")
