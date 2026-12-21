"""The Fleets screen under Astra's steel frame — ASTRA EXTENSION, 20 Dec 2026.

Astra's target (`astra_tools/pilot/flottenrahmen/ziel/`, its
`beschreibung.md` is the specification) lays a painted frame over the
screen (`frames/fleets.png`, `core.frameslot`) and leaves the windows
open. This module draws what shows through, only while the frame is drawn
(`frameslot.active("fleets")`): the silver caps of the buttons, the two
sunken filters, the empty slots' glass, the scroll column. Sizes are
Astra's at 3840 x 2160 (a slot 348 x 280, a button 134 high), scaled by the
rectangle drawn into.
"""
import pygame

from core import astragfx, frameslot, mouse
from screens.combat import cbconsole

_cache = {}


def active():
    return frameslot.active("fleets")


gradient_fill = astragfx.gradient_fill


# ---------------------------------------------------------------- buttons
def cap(surface, rect, state, word, key=None):
    """A silver cap with its word (the battle's, at the Fleets' size)."""
    cbconsole.draw_cap(surface, rect, state, word, None, mul=0.9)
    if key == "btn_return" and state == "normal":       # the lit edge
        f = rect.h / 134.0
        bar = pygame.Rect(rect.x + int(68 * f), rect.y + int(115 * f),
                          int(277 * f), max(2, int(6 * f)))
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surface, cbconsole.AMBER, bar, border_radius=bar.h // 2)
        pygame.draw.line(surface, (255, 230, 173), (bar.x + bar.h, bar.centery),
                         (bar.right - bar.h, bar.centery))


def arrow(surface, rect, state, side):
    cbconsole.draw_cap(surface, rect, state, "", None, arrow=side)


def filter_button(surface, rect, on, word, px=None, track=None, show=True):
    """Support / Combat: sunken glass, lit blue with a cyan line when on."""
    rect = pygame.Rect(rect)
    key = ("filter", rect.w, rect.h, on)
    surf = _cache.get(key)
    if surf is None:
        k = rect.h / 134.0
        surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        body = pygame.Surface(rect.size, pygame.SRCALPHA)
        top, bottom = ((1, 7, 18), (0, 35, 65)) if on else \
            ((20, 24, 30), (9, 11, 15))
        body.blit(astragfx.vgrad(rect.w, rect.h, top, bottom), (0, 0))
        cbconsole._round_mask(body, max(3, int(9 * k)))
        surf.blit(body, (0, 0))
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surf, (60, 74, 92) if on else (46, 52, 62),
                         surf.get_rect(), max(1, int(round(2 * k))),
                         border_radius=max(3, int(9 * k)))
        ly = int(113 * k)
        if on:
            pygame.draw.line(surf, (82, 225, 255), (int(16 * k), ly),
                             (rect.w - int(16 * k), ly), max(2, int(3 * k)))
        else:
            pygame.draw.line(surf, (84, 90, 98), (int(16 * k), ly),
                             (rect.w - int(16 * k), ly), max(1, int(2 * k)))
        _cache[key] = surf
    surface.blit(surf, rect)
    if not show:                # the caller sets the word (Planets screen)
        return
    k = rect.h / 134.0
    hover = rect.collidepoint(mouse.pos())
    ink = (215, 246, 255) if on else (160, 175, 196)
    if hover and not on:
        ink = (200, 222, 240)
    cbconsole.text_at(surface, rect, word, 46 * k, ink, 2 * k,
                      1 if on else 0, dy=-int(3 * k))


# ------------------------------------------------------------------ slots
def empty_slot(surface, rect):
    """The empty slot's glass: radial blue, four corner triangles, a small
    crosshair — Astra's numbers at 348 x 280."""
    rect = pygame.Rect(rect)
    key = ("slot", rect.w, rect.h)
    surf = _cache.get(key)
    if surf is None:
        k = rect.w / 348.0
        small = pygame.Surface((24, 20))
        cx, cy = 11.5, 9.5
        for y in range(20):
            for x in range(24):
                d = min(1.0, (((x - cx) / 12.0) ** 2 + ((y - cy) / 10.0) ** 2) ** 0.5)
                small.set_at((x, y), tuple(int(a + (b - a) * d)
                                           for a, b in zip((12, 35, 67), (2, 8, 24))))
        surf = pygame.transform.smoothscale(small, rect.size)
        leg = int(43 * k)
        for (x, y, sx, sy) in ((0, 0, 1, 1), (rect.w - 1, 0, -1, 1),
                               (0, rect.h - 1, 1, -1),
                               (rect.w - 1, rect.h - 1, -1, -1)):
            tri = [(x, y), (x + sx * leg, y), (x, y + sy * leg)]
            # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
            pygame.draw.polygon(surf, (18, 44, 85), tri)
            pygame.draw.line(surf, (80, 125, 163), (x + sx * leg, y),
                             (x, y + sy * leg), max(1, int(2 * k)))
        c, a = (rect.w // 2, rect.h // 2), int(14 * k)
        pygame.draw.line(surf, (33, 61, 94), (c[0] - a, c[1]), (c[0] + a, c[1]))
        pygame.draw.line(surf, (33, 61, 94), (c[0], c[1] - a), (c[0], c[1] + a))
        _cache[key] = surf
    surface.blit(surf, rect)


# ----------------------------------------------------------------- scroll
def scroll(surface, rects, thumb, live):
    """Track, thumb and the two arrow caps of the right column."""
    track = pygame.Rect(rects["track"])
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surface, (2, 7, 24), track, border_radius=10)
    pygame.draw.rect(surface, (100, 118, 138), track, max(1, track.w // 20),
                     border_radius=10)
    if thumb is not None:
        pygame.draw.rect(surface, (53, 123, 183), thumb, border_radius=10)
        pygame.draw.line(surface, (128, 218, 255),
                         (thumb.x + thumb.w // 3, thumb.y + 10),
                         (thumb.x + thumb.w // 3, thumb.bottom - 10), 2)
    for name, up in (("up", True), ("down", False)):
        r = pygame.Rect(rects[name])
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surface, (6, 20, 46), r, border_radius=9)
        pygame.draw.rect(surface, (60, 74, 92), r, 2, border_radius=9)
        ink = (215, 246, 255) if live else (121, 139, 157)
        cx, cy, w, h = r.centerx, r.centery, int(r.w * 0.44), int(r.h * 0.26)
        pts = [(cx - w // 2, cy + h // 2), (cx, cy - h // 2),
               (cx + w // 2, cy + h // 2)] if up else \
            [(cx - w // 2, cy - h // 2), (cx, cy + h // 2),
             (cx + w // 2, cy - h // 2)]
        pygame.draw.lines(surface, ink, False, pts, max(3, r.w // 14))
