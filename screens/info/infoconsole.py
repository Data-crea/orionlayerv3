"""The Info screen under Astra's steel frame — ASTRA EXTENSION, 20 Dez 2026.

Astra's target (`astra_tools/pilot/inforahmen/ziel/`, its `beschreibung.md`
is the specification) lays one painted frame over all five pages
(`frames/info.png`, `core.frameslot`) and leaves two windows open: the left
plate (stardate, tabs, budget chart) and the content plate. This module
draws what shows through, only while the frame is drawn
(`frameslot.active("info")`): the plates' steel, the stardate plate, the
budget chart's glass, the tabs and page buttons, the fields' glass, the
slanted RETURN and, over the frame, the page's title. Contents are the
game's own. Sizes are Astra's at 3840 x 2160, scaled by k = window width /
3840.
"""
import pygame

from core import frameslot, mouse
from screens.fleets import fltconsole
from screens.planets import plnconsole as pc
from screens.races import racesconsole as rc

STEEL = (36, 48, 63)


def active():
    return frameslot.active("info")


def k(surface):
    return surface.get_width() / 3840.0


def panels(surface, screen):
    for name in ("left_panel", "content_panel"):
        r = screen.box_screen_rect(name)
        if r is not None:
            # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
            surface.fill(STEEL, r)


def field(surface, r):
    kk = k(surface)
    pc._grad(surface, r, (20, 41, 66), (3, 11, 26))
    rc._bevel(surface, r, kk, (83, 107, 131), (52, 73, 97), rim=(3, 9, 19))


def tab(surface, r, word, state, size=None):
    kk = k(surface)
    on = state == "active"
    fltconsole.filter_button(surface, r, on, "", show=False)
    hover = state != "active" and r.collidepoint(mouse.pos())
    ink = (215, 246, 255) if on else ((225, 244, 255) if hover else (160, 175, 196))
    px = size if size else 46 * kk
    s = pc._text(word, px, ink, 3 * kk, r.w - int(24 * kk))
    pc._put(surface, s, r.centerx, r.centery - int(3 * kk))


def exit_(surface, r, word, fill=True):
    pc.slant(surface, r, word.upper(), "normal", amber=True, fill=fill,
             dims=(533, 148, (87, 125, 360, 7)), mul=1.0)


def stardate(surface, screen, text):
    left = screen.box_screen_rect("left_panel")
    if left is None:
        return
    kk = k(surface)
    plate = pygame.Rect(left.x + int(27 * kk), left.y + int(16 * kk), int(838 * kk), int(140 * kk))
    half = pygame.Rect(plate.x, plate.y, int(425 * kk), plate.h)
    pc._grad(surface, half, (52, 72, 97), (16, 28, 44))
    glass = pygame.Rect(plate.x + int(425 * kk), plate.y + int(8 * kk), int(405 * kk), int(124 * kk))
    pc._grad(surface, glass, (4, 16, 32), (16, 43, 68))
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surface, (3, 9, 19), plate, max(1, int(3 * kk)))
    pc._put(surface, pc._text("STAR DATE", 43 * kk, (225, 236, 250), 3 * kk, int(380 * kk)),
            plate.x + int(208 * kk), plate.y + int(70 * kk))
    pc._put(surface, pc._text(text, 64 * kk, (165, 234, 255), 0, int(380 * kk)),
            plate.x + int(627 * kk), plate.y + int(70 * kk))


def chart_glass(surface, screen):
    left = screen.box_screen_rect("left_panel")
    if left is None:
        return
    kk = k(surface)
    r = pygame.Rect(left.x + int(27 * kk), left.y + int(748 * kk), int(838 * kk), int(1164 * kk))
    field(surface, r)
    head = pygame.Rect(r.x + int(7 * kk), r.y + int(7 * kk), int(824 * kk), int(76 * kk))
    pc._grad(surface, head, (48, 68, 90), (18, 34, 58))
    base = r.y + int(550 * kk)
    pygame.draw.line(surface, (135, 167, 190), (r.x + int(42 * kk), base),
                     (r.x + int(785 * kk), base), max(1, int(3 * kk)))
    for i in range(5):
        y = r.y + int((112 + 109 * i) * kk)
        pygame.draw.line(surface, (33, 57, 82), (r.x + int(42 * kk), y),
                         (r.x + int(785 * kk), y), max(1, int(2 * kk)))


def title(surface, word):
    if not word:
        return
    kk = k(surface)
    ink = (232, 240, 252)
    cx, cy = surface.get_width() // 2, int(82 * kk)
    s = pc._text(word.upper(), 84 * kk, ink, 12 * kk, int(2300 * kk))
    sh = pc._text(word.upper(), 84 * kk, (0, 0, 0), 12 * kk, int(2300 * kk))
    surface.blit(sh, (cx - s.get_width() // 2, cy - s.get_height() // 2 + int(5 * kk)))
    surface.blit(s, (cx - s.get_width() // 2, cy - s.get_height() // 2))