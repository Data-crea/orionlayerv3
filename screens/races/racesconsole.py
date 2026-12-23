"""The Races screen under Astra's steel frame — ASTRA EXTENSION, 20 Dez 2026.

Astra's target (`astra_tools/pilot/racesrahmen/ziel/`, its
`beschreibung.md` is the specification) lays a painted frame over the
screen (`frames/races.png`, `core.frameslot`) and leaves nine windows
open: the seven race slots, the bonus box and the buttons' area. This
module draws what shows through, only while the frame is drawn
(`frameslot.active("races")`): the slots' base plates, treaty and spy
glass, empty portrait glass, the relation bar and its slider, the mission
keys, NO CONTACT, the bonus plates, the action caps and the slanted RETURN.
The portraits, treaty emblems, spies and words are the game's own. Sizes
are Astra's at 3840 x 2160, scaled by k = a slot's width / 1860.
"""
import pygame

from core import astragfx, frameslot, mouse
from core import nativedraw as nd
from screens.combat import cbconsole
from screens.fleets import fltconsole
from screens.planets import plnconsole as pc

_bars = {}


def active():
    return frameslot.active("races")


def _k(screen):
    from . import racesgeom as geom
    return nd.rect(screen.layout, geom.slot_box(0)).w / 1860.0


_bevel = astragfx.bevel


def plate(surface, r, k):
    pc._grad(surface, r, (33, 53, 74), (12, 22, 37))
    _bevel(surface, r, k, (89, 113, 137), (48, 71, 96))


def treaty_glass(surface, r, k):
    pc._grad(surface, r, (22, 43, 68), (4, 10, 22))
    _bevel(surface, r, k, (3, 8, 20), (3, 8, 20), rim=(3, 8, 20), bev=0)
    i = r.inflate(-8 * int(k), -8 * int(k))
    w = max(1, int(2 * k))
    pygame.draw.line(surface, (48, 71, 97), i.topleft, (i.right - 1, i.top), w)
    pygame.draw.line(surface, (101, 128, 156), (i.left, i.bottom - 1), (i.right - 1, i.bottom - 1), w)


def spy_glass(surface, r, k):
    pc._grad(surface, r, (5, 13, 28), (13, 30, 51))
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surface, (3, 8, 20), r, max(1, int(4 * k)))


def portrait_glass(surface, r):
    fltconsole.empty_slot(surface, r)


def frame(surface, screen):
    """The panels under the openings: slots, bonus box, buttons' area."""
    from . import racesgeom as geom
    k = _k(screen)
    for i in range(geom.SLOTS):
        plate(surface, nd.rect(screen.layout, geom.slot_box(i)), k)
    bonus = nd.rect(screen.layout, geom.BONUS_BOX)
    plate(surface, bonus, k)
    # buttons' area: dark steel
    areas = [nd.rect(screen.layout, geom.button_rect(n)) for n in geom.BUTTONS]
    area = areas[0].unionall(areas[1:]) if len(areas) > 1 else areas[0]
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    surface.fill((36, 48, 63), area.inflate(int(24 * k), int(24 * k)))
    spy_glass(surface, nd.rect(screen.layout, geom.AGENT_BOX), k)
    # the three bonus plates (BONUSES / SPY / AGENT)
    for (dx, w, top, bottom) in ((25, 492, (55, 75, 97), (22, 34, 53)),
                                 (525, 631, (20, 39, 60), (6, 12, 25)),
                                 (1164, 639, (20, 39, 60), (6, 12, 25))):
        cell = pygame.Rect(bonus.x + int(dx * k), bonus.y + int(14 * k),
                           int(w * k), int(88 * k))
        pc._grad(surface, cell, top, bottom)
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surface, (4, 9, 19), cell, max(1, int(2 * k)))
    cell = pygame.Rect(bonus.x + int(25 * k), bonus.y + int(14 * k), int(492 * k), int(88 * k))
    pc._put(surface, pc._text(screen_word(screen, "bonuses"), 46 * k, (223, 233, 246), 4 * k,
                              cell.w - int(20 * k)), cell.centerx, cell.centery)


def screen_word(screen, key):
    from . import racesdraw
    return racesdraw.WORDS[key].upper()


def bonus_text(surface, screen, which, text):
    from . import racesgeom as geom
    k = _k(screen)
    bonus = nd.rect(screen.layout, geom.BONUS_BOX)
    dx, w = ((525, 631) if which == "spy" else (1164, 639))
    cell = pygame.Rect(bonus.x + int(dx * k), bonus.y + int(14 * k), int(w * k), int(88 * k))
    pc._put(surface, pc._text(text, 45 * k, (185, 205, 224), 2 * k, cell.w - int(20 * k)),
            cell.centerx, cell.centery)


def no_contact(surface, rect, word, k):
    pc._put(surface, pc._text(word.upper(), 45 * k, (150, 174, 197), 2 * k, rect.w - int(400 * k)),
            rect.centerx, rect.centery)
    for sgn in (-1, 1):
        pc._diamond(surface, (rect.centerx + sgn * int(330 * k), rect.centery), int(8 * k), (100, 135, 170))
        a = rect.centerx + sgn * int(360 * k)
        b = rect.centerx + sgn * (rect.w // 2 - int(60 * k))
        pygame.draw.line(surface, (64, 94, 125), (a, rect.centery), (b, rect.centery), max(1, int(2 * k)))


def treaty_edge(surface, r, colour, treaty, k):
    col = tuple(int(c * (0.55 if treaty == 0 else 1.0)) for c in colour[:3])
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    # DEVIATION `war_edge_even`: at war (4 and up) no thick bar on the left,
    # the war outline alone, equally thin all round
    if treaty < 4:
        pygame.draw.rect(surface, col, (r.x, r.y, max(3, int(8 * k)), r.h))
    if treaty >= 4:
        pygame.draw.rect(surface, col, r, max(1, int(2 * k)))


def bar(surface, screen, i, relation, track, knob):
    k = _k(screen)
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surface, (3, 8, 20), track, max(1, int(3 * k)))
    inner = pygame.Rect(track.x + int(track.w * 7 / 50), track.y + int(6 * k),
                        int(track.w * 36 / 50), track.h - int(12 * k))
    if relation is not None:
        key = (inner.w, inner.h)
        surf = _bars.get(key)
        if surf is None:
            stops = ((10, (28, 204, 119)), (100, (161, 236, 84)), (205, (255, 226, 71)),
                     (295, (255, 140, 44)), (399, (239, 53, 65)))
            surf = pygame.Surface(inner.size)
            for y in range(inner.h):
                t = y * 408.0 / inner.h
                c = stops[-1][1]
                for (y0, c0), (y1, c1) in zip(stops, stops[1:]):
                    if t <= y1:
                        f = max(0.0, (t - y0) / float(y1 - y0)) if t > y0 else 0.0
                        c = tuple(int(a + (b - a) * f) for a, b in zip(c0, c1))
                        break
                pygame.draw.line(surf, c, (0, y), (inner.w, y))
            step = max(3, int(12 * k))
            for y in range(step, inner.h, step):
                pygame.draw.line(surf, (20, 40, 40), (0, y), (inner.w, y))
            _bars[key] = surf
        surface.blit(surf, inner)
    else:
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        surface.fill((4, 10, 22), inner)
    state = "normal" if relation is not None else "disabled"
    surface.blit(cbconsole._cap(knob.w, knob.h, state, False), knob)
    pygame.draw.line(surface, (188, 239, 254) if relation is not None else (90, 110, 120),
                     (knob.x + knob.w // 4, knob.centery), (knob.right - knob.w // 4, knob.centery),
                     max(2, int(3 * k)))


def mission(surface, screen, r, word, state):
    k = _k(screen)
    hover = state == "normal" and r.collidepoint(mouse.pos())
    if state == "active":
        top, bottom, ink, line = (0, 6, 17), (0, 31, 59), (215, 246, 255), (76, 219, 229)
    elif state == "disabled":
        top, bottom, ink, line = (6, 10, 14), (12, 15, 19), (119, 134, 152), (48, 51, 55)
    else:
        top, bottom, ink, line = (4, 5, 8), (14, 20, 25), (233, 250, 255) if hover else (211, 223, 237), (77, 122, 124)
    pc._grad(surface, r, top, bottom)
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surface, (4, 9, 19), r, max(1, int(3 * k)))
    ly = r.y + int(r.h * 51 / 60)
    pygame.draw.line(surface, line, (r.x + int(10 * k), ly), (r.right - int(10 * k), ly),
                     max(1, int((3 if state == "active" else 2) * k)))
    if hover:
        pygame.draw.rect(surface, (128, 218, 255), r.inflate(-int(6 * k), -int(6 * k)), max(1, int(2 * k)))
    pc._put(surface, pc._text(word.upper(), 34 * k, ink, 2 * k, r.w - int(16 * k)), r.centerx, r.centery - int(3 * k))


def action(surface, screen, r, word, state):
    cbconsole.draw_cap(surface, r, state, word.upper(), None, mul=1.24)


def exit_(surface, screen, r, word, state):
    pc.slant(surface, r, word.upper(), state, amber=True, dims=(470, 176, (73, 149, 325, 9)), mul=0.86)
