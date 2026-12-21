"""The single-colony screen under Astra's steel frame — ASTRA EXTENSION, 20 Dez 2026.

Astra's target (`astra_tools/pilot/colonyrahmen/ziel/`, its `beschreibung.md`
is the specification) lays a painted frame over the screen
(`frames/colony.png`, `core.frameslot`) and leaves five windows open: the
band's four (system, production, population, build) and the surface. This
module draws what shows through, only while the frame is drawn
(`frameslot.active("colony")`): the windows' glass, the ruled cells, the
build bar, CHANGE / BUY, the building list's and the units' glass and
LEADERS / RETURN; the title line's words are drawn over the frame
(`title`, `ColonyScreen.render_over_frame`). Contents are the game's own.
Sizes are Astra's at 3840 x 2160, scaled by k = a window's width / its
3840 width.
"""
import pygame

from core import frameslot
from core import nativedraw as nd
from screens.combat import cbconsole
from screens.planets import plnconsole as pc
from screens.races import racesconsole as rc


def active():
    return frameslot.active("colony")


def k(screen):
    r = screen.box_screen_rect("col_surface")
    return (r.w / 3760.0) if r is not None else screen.layout.scale / 2.0


def _alpha_grad(rect, top, bottom):
    s = pygame.Surface(rect.size, pygame.SRCALPHA)
    h = max(1, rect.h - 1)
    for y in range(rect.h):
        t = y / float(h)
        pygame.draw.line(s, tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)),
                         (0, y), (rect.w, y))
    return s


def panels(surface, screen):
    """The four band windows' base glass (the surface stays open)."""
    kk = k(screen)
    from . import colgeom as geom
    for name in ("col_system", "col_production", "col_population", "col_build"):
        r = screen.box_screen_rect(name)
        if r is None:
            continue
        if name == "col_system":
            pc._grad(surface, r, (23, 45, 71), (5, 12, 25))
            rc._bevel(surface, r, kk, (89, 113, 137), (48, 71, 96))
            for i in range(1, 5):
                row = nd.rect(screen.layout, geom.sys_row_rect(i))
                y = row.y
                pygame.draw.line(surface, (6, 10, 16), (r.x + int(22 * kk), y),
                                 (r.right - int(22 * kk), y), max(1, int(2 * kk)))
                pygame.draw.line(surface, (70, 97, 122), (r.x + int(22 * kk), y + int(2 * kk)),
                                 (r.right - int(22 * kk), y + int(2 * kk)), max(1, int(2 * kk)))
        else:
            rc.plate(surface, r, kk)
            if name in ("col_production", "col_population"):
                for y in (r.y + int(14 * kk), r.bottom - int(31 * kk)):
                    nut = pygame.Rect(r.x + int(14 * kk), y, r.w - int(28 * kk), int(17 * kk))
                    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
                    surface.fill((12, 24, 38), nut)
                    pygame.draw.rect(surface, (53, 72, 89), nut, max(1, int(2 * kk)))
        if name == "col_build":
            room = nd.rect(screen.layout, _room_native())
            pc._grad(surface, room, (32, 63, 99), (3, 12, 29))
            pc._corners(surface, room, int(26 * kk), max(1, int(3 * kk)), int(20 * kk),
                        (116, 159, 193))


def _room_native():
    from . import colroom
    return colroom.PLACES["colony"]["window"]


def cell(surface, r, kk):
    pc._grad(surface, r, (20, 41, 66), (4, 11, 25))
    pygame.draw.line(surface, (34, 55, 83), (r.x + int(8 * kk), r.bottom - int(15 * kk)),
                     (r.right - int(8 * kk), r.bottom - int(15 * kk)), max(1, int(2 * kk)))
    rc._bevel(surface, r, kk, (48, 71, 97), (101, 128, 156), rim=(2, 7, 20), rim_w=5)


def cells(surface, screen):
    from . import colgeom as geom
    kk = k(screen)
    rows = list(geom.PROD_ROWS.values())
    for native in rows + [geom.MORALE] + list(geom.JOB_CELLS):
        r = nd.rect(screen.layout, native)
        if native in geom.JOB_CELLS:
            r.h = int(round(r.h * 128.0 / 132.0))
        cell(surface, r, kk)
        if native in rows:
            s = r.w / 1024.0
            nf = pygame.Rect(r.x + int(888 * s), r.y + int(6 * s), int(130 * s), r.h - int(12 * s))
            # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
            surface.fill((19, 39, 66), nf)
            pygame.draw.rect(surface, (66, 87, 115), nf, max(1, int(2 * s)))


def bar(surface, screen, rect, frac):
    kk = k(screen)
    pygame.draw.rect(surface, (3, 8, 20), rect.inflate(int(10 * kk), int(10 * kk)))
    pygame.draw.rect(surface, (143, 169, 193), rect, max(1, int(2 * kk)))
    inner = rect.inflate(-int(10 * kk), -int(10 * kk))
    pc._grad(surface, inner, (28, 43, 64), (9, 22, 38))
    h = int(inner.h * max(0.0, min(1.0, frac)))
    if h > 0:
        fill = pygame.Rect(inner.x, inner.bottom - h, inner.w, h)
        pc._grad(surface, fill, (166, 234, 255), (40, 135, 202))
        pygame.draw.line(surface, (220, 249, 255), fill.topleft, (fill.right - 1, fill.top),
                         max(1, int(2 * kk)))
    step = max(3, int(13 * kk))
    for y in range(inner.bottom - step, inner.y, -step):
        pygame.draw.line(surface, (11, 24, 42), (inner.x, y), (inner.right - 1, y),
                         max(1, int(2 * kk)))


def build_button(surface, screen, r, word, state):
    cbconsole.draw_cap(surface, r, state, word.upper(), None, mul=1.09)


def list_box(surface, screen, box, rows):
    kk = k(screen)
    surface.blit(_alpha_grad(box, (13, 31, 52, 237), (3, 11, 22, 217)), box.topleft)
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surface, (3, 8, 20), box, max(1, int(4 * kk)))
    pygame.draw.rect(surface, (138, 165, 189), box.inflate(-int(8 * kk), -int(8 * kk)),
                     max(1, int(2 * kk)))
    for row in rows[1:]:
        pygame.draw.line(surface, (60, 86, 111), (box.x + int(20 * kk), row.y - 1),
                         (box.right - int(20 * kk), row.y - 1), 1)


def unit_glass(surface, screen, plate):
    kk = k(screen)
    surface.blit(_alpha_grad(plate, (23, 47, 71, 235), (3, 11, 22, 238)), plate.topleft)
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surface, (3, 8, 20), plate, max(1, int(4 * kk)))
    pygame.draw.rect(surface, (70, 92, 116), plate.inflate(-int(8 * kk), -int(8 * kk)),
                     max(1, int(2 * kk)))


def leaders_return(surface, screen):
    for key in ("leaders", "return"):
        r = screen._stack_rect(screen.layout, key)
        state = "normal" if screen._shell_field(key) is not None else "disabled"
        pc.slant(surface, r, screen._shell_word(key).upper(), state, amber=True,
                 fill=False, mul=1.0)


def _shadowed(surface, word, px, ink, track, shadow, cx, cy, maxw, align="center"):
    s = pc._text(word, px, ink, track, maxw)
    sh = pc._text(word, px, (0, 0, 0), track, maxw)
    if align == "right":
        x0 = cx - s.get_width()
    elif align == "left":
        x0 = cx
    else:
        x0 = cx - s.get_width() // 2
    y0 = cy - s.get_height() // 2
    surface.blit(sh, (x0, y0 + shadow))
    surface.blit(s, (x0, y0))


def title(surface, screen, title_text, status, pop):
    """Drawn over the frame: the plate carries no words."""
    kk = surface.get_width() / 3840.0
    if title_text:
        _shadowed(surface, title_text.upper(), 61 * kk, (232, 240, 252), 9 * kk, int(5 * kk),
                  surface.get_width() // 2, int(111 * kk), int(2200 * kk))
    if pop:
        _shadowed(surface, pop, 43 * kk, (230, 244, 255), 1 * kk, int(3 * kk),
                  int(3748 * kk), int(116 * kk), int(618 * kk), "right")
    if status:
        _shadowed(surface, status.upper(), 43 * kk, (255, 150, 120), 2 * kk, int(3 * kk),
                  int(90 * kk), int(116 * kk), int(600 * kk), "left")
