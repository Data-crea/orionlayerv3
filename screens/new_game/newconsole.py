"""New Game under Astra's steel frame - ASTRA EXTENSION, 20 Dez 2026.

Astra's target (`astra_tools/pilot/newgamerahmen/ziel/`, its `beschreibung.md`
is the specification) lays a painted frame over the screen
(`frames/new_game.png`, `core.frameslot`) and leaves the six cards open.
This module draws what shows through, only while the frame is drawn
(`active()`): each card's head band, picture trough and value field, the
switches' glass; the title and the two caps are drawn over the frame.
Sizes are Astra's at 3840 x 2160, scaled by k = the card's width / 1226.
"""
import pygame

from core import frameslot, popupkit
from screens.planets import plnconsole as pc


def active():
    return frameslot.active("new_game")


def k(card):
    return card.w / 1226.0


def _grad(surface, rect, top, bottom):
    pc._grad(surface, rect, top, bottom)


def card_back(surface, rect):
    """A card's base: the picture's dark ground over the whole opening."""
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    surface.fill((4, 10, 20), rect)


def head(surface, card, title):
    """The head band (100 x k high) with the title."""
    kk = k(card)
    band = pygame.Rect(card.x + int(12 * kk), card.y + int(12 * kk),
                       card.w - int(24 * kk), int(100 * kk))
    if not popupkit.head_strip(surface, band):
        _grad(surface, band, (68, 88, 112), (36, 51, 71))
    if title:
        ink = (230, 241, 255)
        s = pc._text(title.upper(), 54 * kk, ink, 5 * kk, band.w - int(160 * kk))
        sh = pc._text(title.upper(), 54 * kk, (0, 0, 0), 5 * kk, band.w - int(160 * kk))
        cx, cy = band.centerx, band.y + int(49 * kk) - int(12 * kk) + int(12 * kk)
        surface.blit(sh, (cx - sh.get_width() // 2, cy - sh.get_height() // 2 + int(4 * kk)))
        surface.blit(s, (cx - s.get_width() // 2, cy - s.get_height() // 2))
    return band


def trough(surface, rect, kk):
    """The picture's sunk edge, just outside `rect`."""
    r = rect.inflate(int(8 * kk), int(8 * kk))
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surface, (131, 149, 167), r, max(1, int(2 * kk)))
    pygame.draw.rect(surface, (4, 10, 20), r.inflate(-int(4 * kk), -int(4 * kk)), max(1, int(2 * kk)))


def value(surface, card, rect, word):
    """The value field (glass, the word in cyan-green, cap height centred)."""
    kk = k(card)
    if not popupkit.glass(surface, rect):
        _grad(surface, rect, (20, 41, 66), (3, 11, 26))
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surface, (91, 112, 134), rect, max(1, int(3 * kk)))
    s = pc._text(word, 58 * kk, (132, 246, 229), 2 * kk, rect.w - int(40 * kk))
    pc._put(surface, s, rect.centerx, rect.centery)
    for sx in (-1, 1):
        cx = rect.centerx + sx * (rect.w // 2 + int(30 * kk))
        pygame.draw.polygon(surface, (150, 190, 215), [
            (cx, rect.centery - int(7 * kk)), (cx + int(7 * kk), rect.centery),
            (cx, rect.centery + int(7 * kk)), (cx - int(7 * kk), rect.centery)])
        y = rect.centery
        x0, x1 = (cx + int(14 * kk), cx + int(120 * kk)) if sx > 0 else (cx - int(120 * kk), cx - int(14 * kk))
        pygame.draw.line(surface, (80, 104, 128), (x0, y), (x1, y), max(1, int(2 * kk)))


def toggles_glass(surface, rect):
    """The switches' glass when no toggle art is drawn."""
    kk = k(rect)
    _grad(surface, rect, (20, 41, 66), (3, 11, 26))
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surface, (82, 104, 126), rect, max(1, int(2 * kk)))
