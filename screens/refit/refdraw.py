"""Drawing Refit's two lists in the HUD style — work order 223.

Everything at the HD image of its native rectangle (`refgeom`, through
`core/nativedraw`), every panel, field and button the shared look
(decision 71 as amended): no colour of this screen's own.

  TRANSCRIPTION  the ship list: the cells, each ship's picture in its
                 builder's colours under its holder's ramp (`Draw_Ship2_`,
                 colrefit.cpp:435-438; the Fleets art), the refusal words
                 in the cell (:440-462), the bar's thumb (:414-433), the
                 hovered ship's paragraph (`refwords`); the design list:
                 the title, the five rows — name, ":" and the hull, bright
                 where the size is the ship's (:485-526) — the last row,
                 the hovered design's paragraph or the last row's (:276-298)
  DEVIATION      `hud_parts`: REFITPUP.LBX 0 / 4 and the buttons 1-3 are
                 the HUD's panel, fields and buttons; the words baked into
                 the art (the ship list's title, Cancel) are OrionLayer's
                 words (`button_words`)
  DEVIATION      `alone`: the original draws its window over the build
                 popup; HD shows it alone over the background — the popup
                 is under it, unchanged, and comes back with Cancel
"""
import pygame

from core import colourstate
from core.hud import blocks as hud
from core.hud import style as hudstyle
from core.hud import hover as hud_hover
from core.hud import system
from core.hud import text as hudtext
from screens.colony.coldraw import font
from core import nativedraw as nd

from . import refgeom as geom


#: HD EXTENSION ui_polish: the page's body words 12 % over the native size
#: (as the Ship Designer's); `coldraw.text` caps a line at the key's size,
#: so this is the same line with the cap raised.
TEXT_BOOST = 1.12


def text(surface, screen, words, native_x, native_y, native_w, key, role,
         align="left"):
    if not words:
        return None
    px, py = nd.point(screen.layout, native_x, native_y)
    x0 = native_x - (native_w if align == "right" else
                     native_w // 2 if align == "center" else 0)
    wpx = nd.rect(screen.layout, (x0, native_y, x0 + native_w - 1,
                                  native_y)).w
    return nd.blit_text(surface, screen.style, words, px, py, wpx,
                        int(round(font(screen.layout, key) * TEXT_BOOST)),
                        hudtext.colour(role), align=align)


def _dashed(surface, r, scale):
    """HD EXTENSION ui_polish: an empty cell's dashed outline, so a slot
    with no ship reads as an empty slot and not as a missing picture."""
    col = hudstyle.get().colour("panel.edge_dim")
    box = r.inflate(-max(6, int(8 * scale)), -max(6, int(8 * scale)))
    dash, gap = max(4, int(6 * scale)), max(3, int(5 * scale))
    for x in range(box.x, box.right, dash + gap):
        x2 = min(x + dash, box.right)
        pygame.draw.line(surface, col, (x, box.y), (x2, box.y))
        pygame.draw.line(surface, col, (x, box.bottom - 1),
                         (x2, box.bottom - 1))
    for y in range(box.y, box.bottom, dash + gap):
        y2 = min(y + dash, box.bottom)
        pygame.draw.line(surface, col, (box.x, y), (box.x, y2))
        pygame.draw.line(surface, col, (box.right - 1, y),
                         (box.right - 1, y2))


def _empty(surface, screen, native, words):
    """INVENTION ui_polish: a panel with nothing in it says what is missing
    (`words`, layout.json): the shared dashed outline, and the words at the
    page's own body size (`hud_empty.empty_state` sets its text smaller than
    these panels' words)."""
    # HD EXTENSION ui_system: the shared placeholder (caption role)
    from core import placeholder
    placeholder.draw(surface, nd.rect(screen.layout, native), words,
                     screen.layout, screen.style)


def draw_info_empty(surface, screen, words):
    _empty(surface, screen, geom.INFO_BOX, words)


def draw_frame(surface, screen, title):
    """The stage: the shell's panel (work order 225) — the title stands on
    the shell's plate, so `title` is not drawn here. The original's popup
    and title rects (`geom.POPUP`, `geom.TITLE`) stay as its record."""
    hud.panel(surface, screen.box_screen_rect("stage"), screen.layout.scale)


def _painted(screen, view, sprite, at, step):
    """HD EXTENSION `painted_lists` (Data, 4 November 2026: the Refit list
    was parked since work order 239): the ship's painted picture in its
    owner's colours, fitted into the drawn pixels of the sprite the cell
    shows, as the Fleets grid does (`core.shippicture`); None where the
    mod folder paints none and the sprite stands."""
    from core import shippicture
    from screens.fleets import fltrows
    state = getattr(screen, "_state", None)
    colour = fltrows.player_colour(state, view.owner)
    if colour is None:
        return None
    return shippicture.fitted(
        getattr(screen, "app", None), colour, int(view.picture_num),
        shippicture.footprint(sprite, at, step), state=state,
        size=getattr(view, "size", None))


#: HD EXTENSION `graphics_mods`: the colour scope of the ship list. The
#: paragraph in the info box follows the HOVERED cell, so the hovered ship
#: is the selection here (the original's own semantics: one `hover` value
#: drives both, colrefit.cpp:435-462); the other cells are grey.
SCOPE = "refit"


def ship_key(i):
    return "ship:%d" % i


def tone(pic, i):
    """`pic` (a stable surface: the art's cached sprite or the painted
    picture) at the colour degree of cell `i`; `pic` itself when the mod's
    selective colour is off."""
    return colourstate.mix(pic, SCOPE, ship_key(i))


def draw_ships(surface, screen, cells, hover, first, total):
    """`cells`: [(index in cell order, ship view or None, picture,
    refusal word)] for the cells on show."""
    layout = screen.layout
    hud.field(surface, nd.rect(layout, geom.GRID), layout.scale)
    # the hovered ship is the choice; no pointer on a ship, none is
    colourstate.select(SCOPE, ship_key(hover) if hover is not None and
                       0 <= hover < geom.CELLS and
                       cells[hover][1] is not None else None)
    for i in range(geom.CELLS):
        r = nd.rect(layout, geom.cell(i))
        hud.field(surface, r, layout.scale, on=(i == hover and
                                                 cells[i][1] is not None))
        _k, view, pic, refusal = cells[i]
        if view is None:
            _dashed(surface, r, layout.scale)
            continue
        if pic is not None:
            big = nd.magnified(tone(pic, i), layout)
            at = big.get_rect(center=r.center)
            hd = _painted(screen, view, pic, at.topleft,
                          big.get_width() // max(1, pic.get_width()))
            if hd is not None:
                surface.blit(tone(hd[0], i), hd[1])
            else:
                surface.blit(big, at)
        if refusal:
            text(surface, screen, refusal, (geom.cell(i)[0] + geom.cell(i)[2]) // 2,
                 geom.cell(i)[1] + 22, 55, "line", "negative", align="center")
    hud.field(surface, nd.rect(layout, geom.INFO_BOX), layout.scale)
    if total == 0:
        # INVENTION ui_polish: no ship at all to refit
        _empty(surface, screen, geom.GRID, screen.word("no_ships"))
    track = nd.rect(layout, geom.TRACK)
    if total >= geom.CELLS:
        # `Draw_Bar_Indicator_` (:414-433): rows of five, three on show.
        rows = (total + 5) // 5
        hud.scrollbar(surface, track, layout.scale, first // 5, 3, rows)
    else:
        hud.field(surface, track, layout.scale)


def draw_designs(surface, screen, rows, hover):
    """`rows`: [(row index, name, hull, matches)] for the six slots that
    hold a design, then the last row's word as (6, word, "", True)."""
    layout = screen.layout
    hud.field(surface, nd.rect(layout, geom.DESIGN_BOX), layout.scale)
    for k, name, hull, matches in rows:
        r = nd.rect(layout, geom.design_row(k))
        if k == hover:
            hud.field(surface, r, layout.scale, on=True)
            # HD EXTENSION ui_polish: the chosen design's row also wears a
            # lit left bar, as a selected table row does elsewhere
            bar = max(3, int(4 * layout.scale))
            pygame.draw.rect(surface, hudstyle.get().colour("field.on_edge"),
                             (r.x, r.y, bar, r.h))
        role = "value" if matches else "sub"
        y = geom.design_row(k)[1] + 2
        if k == geom.GOTO_ROW:
            text(surface, screen, name, 320, y, 300, "value", role,
                 align="center")
            continue
        text(surface, screen, name, geom.DESIGN_NAME_X, y, 130, "value", role)
        text(surface, screen, ":", geom.DESIGN_COLON_X, y, 10, "value", role,
             align="center")
        text(surface, screen, hull, geom.DESIGN_HULL_RIGHT, y, 130, "value",
             role, align="right")
    hud.field(surface, nd.rect(layout, geom.INFO_BOX), layout.scale)


def draw_paragraph(surface, screen, lines, box):
    """The hovered ship's or design's lines in the info box: a heading, a
    label and its value, or two items side by side."""
    if not lines:
        return
    layout = screen.layout
    x, y, w, h = box
    # HD EXTENSION ui_system: `description` size; heading gold (header
    # accent), labels text_secondary, values text_primary
    size = system.font(layout, "description")
    step = max(1, int(size * 1.2))
    r = nd.rect(layout, (x, y, x + w - 1, y + h - 1))
    ty = r.y
    for row in lines:
        if ty + step > r.bottom:
            break
        if len(row) == 1:
            nd.blit_text(surface, screen.style, row[0], r.x, ty, r.w, size,
                         system.colour("gold"))
        elif row[0] == "":
            nd.blit_text(surface, screen.style, row[1], r.x, ty, r.w, size,
                         system.colour("text_primary"))
        else:
            a, b = row
            nd.blit_text(surface, screen.style, a, r.x, ty, r.w // 2 - 4,
                         size, system.colour("text_secondary"))
            nd.blit_text(surface, screen.style, b, r.x + r.w // 2, ty,
                         r.w // 2, size, system.colour("text_primary"))
        ty += step


def draw_buttons(surface, screen, kind):
    layout = screen.layout
    names = (("cancel", geom.CANCEL),) if kind == "designs" else (
        ("up", geom.UP), ("down", geom.DOWN), ("cancel", geom.CANCEL))
    # Cancel is the shell's closing action (work order 225).
    names = tuple(n for n in names if n[0] != "cancel")
    for key, rect in names:
        r = nd.rect(layout, rect)
        hud.small_button(surface, r, layout.scale,
                         hud_hover.pointer_state(r), screen.word(key),
                         style_renderer=screen.style)
