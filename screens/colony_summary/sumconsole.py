"""The Colonies list under Astra's steel frame — ASTRA EXTENSION, 20 Dez 2026.

Astra's target (`astra_tools/pilot/summaryrahmen/ziel/`, its `beschreibung.md`
is the specification) lays a painted frame over the screen
(`frames/colony_summary.png`, `core.frameslot`) and leaves five windows
open: the table, the planet's field, the colony panel, the galaxy inset and
the button row. This module draws what shows through, only while the frame
is drawn (`frameslot.active("colony_summary")`): the windows' glass, the
heading plates, the rows' glass and edges, the scroll bar, the sort keys and
the slanted RETURN. Contents are the game's own. Sizes are Astra's at
3840 x 2160, scaled by k = window width / 3840.
"""
import pygame

from core import frameslot, mouse
from screens.fleets import fltconsole
from screens.planets import plnconsole as pc
from screens.races import racesconsole as rc


def active():
    return frameslot.active("colony_summary")


def k(surface):
    return surface.get_width() / 3840.0


def fill(screen, surface):
    """The glass under the five openings."""
    kk = k(surface)
    for name in ("table", "planet_info", "colony_panel", "galaxy_inset", "button_area"):
        box = screen.box_rect(name) if name != "button_area" else None
        if name == "button_area":
            rects = [screen.box_rect(n) for n in ("sort_name", "return")]
            if not all(rects):
                continue
            r = pygame.Rect(*screen.layout.rect(rects[0])).union(
                pygame.Rect(*screen.layout.rect(rects[1])))
            # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
            surface.fill((36, 48, 63), r.inflate(int(40 * kk), int(40 * kk)))
            continue
        if not box:
            continue
        r = pygame.Rect(*screen.layout.rect(box))
        if name == "table":
            surface.fill((3, 9, 20), r)
        elif name == "galaxy_inset":
            pc._grad(surface, r, (4, 9, 22), (2, 5, 14))
            # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
            pygame.draw.rect(surface, (9, 15, 25), r, max(1, int(4 * kk)))
            pc._corners(surface, r.inflate(-int(32 * kk), -int(32 * kk)), int(28 * kk),
                        max(1, int(2 * kk)), 0, (115, 149, 178))
        else:
            pc._grad(surface, r, (20, 41, 66), (3, 11, 26))
            rc._bevel(surface, r, kk, (83, 107, 131), (52, 73, 97), rim=(3, 9, 19))


def header(surface, plates, labels):
    """The five heading plates: [(key, rect)] and {key: word}."""
    kk = k(surface)
    for key, r in plates:
        pc._grad(surface, r, (50, 67, 88), (16, 27, 44))
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surface, (6, 10, 16), r, max(1, int(3 * kk)))
        i = r.inflate(-int(8 * kk), -int(8 * kk))
        w = max(1, int(2 * kk))
        pygame.draw.line(surface, (130, 150, 169), i.topleft, (i.right - 1, i.top), w)
        pygame.draw.line(surface, (130, 150, 169), i.topleft, (i.left, i.bottom - 1), w)
        pygame.draw.line(surface, (71, 89, 114), (i.left, i.bottom - 1), (i.right - 1, i.bottom - 1), w)
        pygame.draw.line(surface, (71, 89, 114), (i.right - 1, i.top), (i.right - 1, i.bottom - 1), w)
        word = labels.get(key)
        if word:
            sh = pc._text(word.upper(), 40 * kk, (2, 7, 12), 4 * kk, r.w - int(24 * kk))
            tx = pc._text(word.upper(), 40 * kk, (224, 233, 244), 4 * kk, r.w - int(24 * kk))
            pc._put(surface, sh, r.centerx, r.centery + int(3 * kk))
            pc._put(surface, tx, r.centerx, r.centery)


_A = ((11, 28, 49), (2, 9, 24))
_B = ((16, 35, 59), (5, 15, 32))
_SEL = ((51, 79, 107), (27, 44, 68))
_HOV = ((18, 53, 83), (8, 27, 48))
_EMPTY = ((10, 24, 40), (4, 12, 24))


def rows(surface, bands, cols, skip, first, nrows, is_selected):
    """Row glass, edges and column dividers across the plated columns."""
    kk = k(surface)
    plated = [(x, w) for key, (x, w) in cols.items() if key not in skip]
    if not plated:
        return
    x0 = min(x for x, _w in plated)
    x1 = max(x + w for x, w in plated)
    mx, my = mouse.pos()
    for band, (by, bh) in enumerate(bands):
        li = first + band
        r = pygame.Rect(x0, by, x1 - x0, bh)
        sel = is_selected(li)
        hover = r.collidepoint(mx, my) and li < nrows
        if li >= nrows:
            top, bot = _EMPTY
        elif sel:
            top, bot = _SEL
        elif hover:
            top, bot = _HOV
        else:
            top, bot = _A if li % 2 == 0 else _B
        pc._grad(surface, r, top, bot)
        pygame.draw.line(surface, (71, 98, 125), r.topleft, (r.right - 1, r.top),
                         max(1, int(2 * kk)))
        pygame.draw.line(surface, (1, 6, 18), (r.left, r.bottom - 1), (r.right - 1, r.bottom - 1),
                         max(1, int(4 * kk)))
        for (cx, _cw) in plated[1:]:
            pygame.draw.line(surface, (3, 12, 25), (cx - int(2 * kk), by + int(4 * kk)),
                             (cx - int(2 * kk), by + bh - int(5 * kk)), max(1, int(2 * kk)))
            pygame.draw.line(surface, (53, 77, 102), (cx, by + int(4 * kk)),
                             (cx, by + bh - int(5 * kk)), max(1, int(2 * kk)))
        if li < nrows and sel:
            # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
            pygame.draw.rect(surface, (216, 232, 255), r.inflate(-int(2 * kk), -int(2 * kk)),
                             max(2, int(5 * kk)))
        elif hover:
            pc._corners(surface, r.inflate(-int(10 * kk), -int(10 * kk)), int(45 * kk),
                        max(1, int(4 * kk)), 0, (110, 219, 255))


def scroll(surface, up, down, tr, thumb, can_up, can_down):
    """Scroll column: arrows, groove, slider."""
    kk = k(surface)
    for r, pointing_up, live in ((up, True, can_up), (down, False, can_down)):
        if r is None:
            continue
        pc._grad(surface, r, (24, 43, 65), (8, 15, 28))
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surface, (100, 118, 138), r, max(1, int(2 * kk)), border_radius=int(6 * kk))
        c = (215, 246, 255) if live else (121, 139, 157)
        cx, cy = r.centerx, r.centery
        a, b = int(17 * kk), int(14 * kk)
        pts = [(cx, cy - b), (cx + a, cy + b), (cx - a, cy + b)] if pointing_up else \
              [(cx, cy + b), (cx + a, cy - b), (cx - a, cy - b)]
        pygame.draw.polygon(surface, c, pts)
    if tr is not None:
        groove = pygame.Rect(0, tr.y, int(26 * kk), tr.h)
        groove.centerx = tr.centerx
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        surface.fill((2, 7, 24), groove)
        pygame.draw.rect(surface, (82, 103, 128), groove, max(1, int(2 * kk)))
    if thumb is not None:
        pc._grad(surface, thumb, (53, 123, 183), (30, 80, 130))
        pygame.draw.rect(surface, (128, 218, 255), thumb, max(1, int(2 * kk)))
        for dy in (-int(8 * kk), 0, int(8 * kk)):
            pygame.draw.line(surface, (170, 225, 250),
                             (thumb.centerx - int(8 * kk), thumb.centery + dy),
                             (thumb.centerx + int(8 * kk), thumb.centery + dy), max(1, int(3 * kk)))


def sort_key(surface, rect, word, state):
    kk = k(surface)
    on = state == "active"
    fltconsole.filter_button(surface, rect, on, "", show=False)
    ink = (215, 246, 255) if on else ((225, 244, 255) if state == "hover" else (160, 175, 196))
    s = pc._text(word, 40 * kk, ink, 1.8 * kk, rect.w - int(24 * kk))
    pc._put(surface, s, rect.centerx, rect.centery - int(3 * kk))


def ret(surface, rect, word):
    pc.slant(surface, rect, word.upper(), "normal", amber=True, fill=True, mul=1.0)
