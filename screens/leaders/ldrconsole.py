"""The Leaders screen under Astra's steel frame — ASTRA EXTENSION, 20 Dez 2026.

Astra's target (`astra_tools/pilot/leaderrahmen/ziel/`, its
`beschreibung.md` is the specification) lays a painted frame over the
screen (`frames/leaders.png`, `core.frameslot`) and leaves 17 windows
open. This module draws what shows through, only while the frame is drawn
(`frameslot.active("leaders")`): the tabs, the edges of the four rows
(seat, corner triangles, selected rim, hover angles), the glass of the view
box, strips and map, the ship grid's cells, the scroll column, the arrows,
the shell's slanted caps and the cover of hire mode's panel. The leaders'
pictures and words are the game's own, untouched. Sizes are Astra's at
3840 x 2160, scaled by k = the row's width / 2158.
"""
import pygame

from core import astragfx, frameslot, mouse, nativedraw
from screens.combat import cbconsole
from screens.fleets import fltconsole
from screens.planets import plnconsole as pc

_scr = None


def active():
    return frameslot.active("leaders")


def _k(rect):
    return rect.w / 2158.0


def _edge(surface, r, k, top, bottom, fuge=3, bevel=2, gap=4):
    astragfx.bevel(surface, r, k, top, bottom, rim=(6, 10, 16), rim_w=fuge,
                   bev=bevel, gap=gap)


def box(surface, screen, native, kind, rect=None):
    """A box's glass: view / galaxy / row (blue glass) or strip / hire
    (status glass). Replaces the HUD panel while the frame is drawn."""
    r = pygame.Rect(rect) if rect is not None else nativedraw.rect(screen.layout, native)
    k = r.w / (2158.0 if kind == "row" else 1498.0 if kind == "view" else
               1444.0 if kind == "galaxy" else 921.0)
    if kind in ("strip", "hire"):
        pc._grad(surface, r, (23, 45, 71), (3, 8, 19))
        _edge(surface, r, k, (105, 133, 162), (48, 71, 97))
    else:
        pc._grad(surface, r, (23, 42, 66), (7, 15, 32))
        if kind != "row":
            _edge(surface, r, k, (106, 129, 153), (50, 68, 92), fuge=4, gap=5)


def tab(surface, screen, rect, word, on):
    r = pygame.Rect(rect)
    k = r.h / 88.0
    hover = r.collidepoint(mouse.pos())
    if on:
        top, bottom, ink = (35, 76, 113), (5, 31, 62), (215, 246, 255)
    else:
        top, bottom, ink = (50, 67, 88), (16, 27, 44), (179, 195, 214)
    pc._grad(surface, r, top, bottom)
    pygame.draw.line(surface, (135, 188, 220) if on else (130, 150, 169), r.topleft,
                     (r.right - 1, r.top), max(1, int(2 * k)))
    pygame.draw.line(surface, (71, 89, 114), (r.x, r.bottom - 1), (r.right - 1, r.bottom - 1),
                     max(1, int(2 * k)))
    if on:
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surface, (82, 225, 255), (r.x + int(6 * k), r.y + int(80 * k),
                                                   r.w - int(12 * k), max(2, int(4 * k))))
    if hover:
        pygame.draw.rect(surface, (128, 218, 255), r.inflate(-int(8 * k), -int(8 * k)),
                         max(1, int(3 * k)))
    s = pc._text(word.upper(), 44 * k, ink, 4 * k, r.w - int(40 * k))
    pc._put(surface, s, r.centerx, r.centery - int(2 * k))


def row_edges(surface, screen, selected, hover):
    """The four rows' edges over their pictures: seat, corner triangles,
    the closed rim of the selected row, the open angles under the pointer."""
    from screens.leaders import ldrdraw, ldrgeom as geom
    for i in range(geom.ROWS):
        r = nativedraw.rect(screen.layout, ldrdraw.row_box(i))
        k = _k(r)
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surface, (3, 9, 20), r, max(2, int(7 * k)))
        i5 = r.inflate(-2 * int(5 * k), -2 * int(5 * k))
        w = max(1, int(2 * k))
        pygame.draw.line(surface, (114, 137, 162), i5.topleft, (i5.right - 1, i5.top), w)
        pygame.draw.line(surface, (114, 137, 162), i5.topleft, (i5.left, i5.bottom - 1), w)
        pygame.draw.line(surface, (56, 76, 100), (i5.left, i5.bottom - 1), (i5.right - 1, i5.bottom - 1), w)
        pygame.draw.line(surface, (56, 76, 100), (i5.right - 1, i5.top), (i5.right - 1, i5.bottom - 1), w)
        leg = int(27 * k)
        i6 = r.inflate(-2 * int(6 * k), -2 * int(6 * k))
        for sx, x in ((1, i6.left), (-1, i6.right - 1)):
            for sy, y in ((1, i6.top), (-1, i6.bottom - 1)):
                tri = [(x, y), (x + sx * leg, y), (x, y + sy * leg)]
                # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
                pygame.draw.polygon(surface, (22, 43, 68), tri)
                pygame.draw.line(surface, (150, 174, 200), (x + sx * leg, y), (x, y + sy * leg),
                                 max(1, int(3 * k)))
        if i in selected:
            pygame.draw.rect(surface, (216, 232, 255), r.inflate(-int(2 * k), -int(2 * k)),
                             max(2, int(5 * k)))
        if i in hover:
            gap = int((10 if i in selected else 5) * k)
            pc._corners(surface, r, int(73 * k), max(2, int(5 * k)), gap)


def corners(surface, screen, native):
    r = nativedraw.rect(screen.layout, native)
    k = r.w / 1444.0
    pc._corners(surface, r, int(40 * k), max(1, int(3 * k)), int(17 * k))
    # (the colour of the map's brackets is the planets' cool blue)


def grid_cells(surface, screen):
    from screens.leaders import ldrgeom as geom
    for slot in range(geom.GRID_COLUMNS * geom.GRID_ROWS):
        fltconsole.empty_slot(surface, nativedraw.rect(screen.layout, geom.grid_cell(slot)))


def scroll(surface, screen, first, visible, total):
    from screens.leaders import ldrgeom as geom
    up = nativedraw.rect(screen.layout, geom.button_rect("scroll_up"))
    dn = nativedraw.rect(screen.layout, geom.button_rect("scroll_down"))
    track = nativedraw.rect(screen.layout, geom.SCROLL_TRACK)
    w = max(up.w, dn.w)
    up, dn = pygame.Rect(track.centerx - w // 2, up.y, w, up.h), pygame.Rect(track.centerx - w // 2, dn.y, w, dn.h)
    tr = pygame.Rect(track.x, up.bottom + 4, track.w, dn.y - up.bottom - 8)
    thumb = None
    live = total > visible
    if live:
        th = max(12, tr.h * visible // total)
        thumb = pygame.Rect(tr.x, tr.y + (tr.h - th) * first // max(1, total - visible), tr.w, th)
    fltconsole.scroll(surface, {"track": tr, "up": up, "down": dn}, thumb, live)


def arrow(surface, screen, name):
    from screens.leaders import ldrgeom as geom
    r = nativedraw.rect(screen.layout, geom.button_rect(name))
    cbconsole.draw_cap(surface, r, "normal", "", None, arrow="left" if name == "prev" else "right")


def shell(surface, screen, skip=("cancel",)):
    """The shell's row as slanted caps (CANCEL is drawn over the frame)."""
    from core.hud import shell as hs
    sh = screen.shell
    for key, label, slot in sh.shown():
        if key in skip:
            continue
        rect = hs.button_rect(screen.app.layout, slot)
        word = label() if callable(label) else label
        pc.slant(surface, rect, word.upper(), sh.state(key), amber=(key == "return"))


def over_frame(surface, screen):
    from core.hud import shell as hs
    sh = screen.shell
    for key, label, slot in sh.shown():
        if key == "cancel":
            rect = hs.button_rect(screen.app.layout, slot)
            word = label() if callable(label) else label
            pc.slant(surface, rect, word.upper(), sh.state(key))


def cover(surface, screen):
    """Hire mode's panel, shut: dark steel with three grooves."""
    from screens.leaders import ldrgeom as geom
    x, y = geom.HIRE_PANEL_AT
    w, h = geom.HIRE_PANEL_SIZE
    r = nativedraw.rect(screen.layout, (x, y, x + w - 1, y + h - 1))
    k = r.w / 1180.0
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    surface.fill((36, 48, 63), r)
    pts = [(41, 105), (104, 17), (1139, 17), (1076, 105)]
    pygame.draw.polygon(surface, (50, 64, 84), [(r.x + int(a * k), r.y + int(b * k)) for a, b in pts])
    for gy in (33, 56, 79):
        pygame.draw.rect(surface, (17, 28, 44), (r.x + int((41 + (105 - gy) * 0.35) * k) + int(70 * k),
                                                 r.y + int(gy * k), int(900 * k), max(2, int(10 * k))))
