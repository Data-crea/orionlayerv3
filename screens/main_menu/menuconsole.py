"""The main menu under Astra's frame — ASTRA EXTENSION, 20 Dez 2026.

`frames/main_menu.png` (Astra's overlay: the logo's soft ground, the button
plate and the foot bar; everything else transparent) is drawn over the HD
picture AFTER the screen, so what must stand on it is drawn here, from
`render_over_frame`: the logo, the four-state button caps with the game's
words, the credit line and the version in the foot bar, the help popup.
Pieces: `assets/shared/menu_astra/menu_taste_{normal,zeiger,gedrueckt,
gesperrt}.png` (600 x 100, ends 60; `core.usermod.SLOTS`). Sizes at 3840 x
2160 scaled by k = window width / 3840.
"""
import logging

import pygame

from core import astragfx, frameslot
from core import popupkit
from screens.planets import plnconsole as pc

log = logging.getLogger("menuconsole")
DIR = "assets/shared/menu_astra/"
_pieces = {}
_cache = {}
INK = (5, 23, 28)
INK_PRESSED = (235, 255, 246)
INK_OFF = (171, 183, 198)


def active():
    return frameslot.active("main_menu")


def caps_on():
    """Astra's caps without any frame (the menu stays the HD picture)."""
    return _piece("normal") is not None


def k(surface):
    return surface.get_width() / 3840.0


def _piece(name):
    return astragfx.load_piece(_pieces, name, DIR + "menu_taste_" + name + ".png",
                               "menu cap", log)


def cap(surface, rect, word, state):
    """One button cap and its word. state: normal, hover, pressed, disabled."""
    name = {"hover": "zeiger", "pressed": "gedrueckt",
            "disabled": "gesperrt"}.get(state, "normal")
    img = _piece(name) or _piece("normal")
    if img is None or rect.w < 8 or rect.h < 8:
        return False
    key = (name, rect.w, rect.h)
    out = _cache.get(key)
    if out is None:
        out = popupkit._three(img, rect.w, rect.h, 60)
        if len(_cache) > 24:
            _cache.clear()
        _cache[key] = out
    surface.blit(out, rect.topleft)
    kk = k(surface)
    ink = {"pressed": INK_PRESSED, "disabled": INK_OFF}.get(state, INK)
    s = pc._text(word.upper(), 48 * kk, ink, 3 * kk, rect.w - int(150 * kk))
    dy = int(3 * kk) if state == "pressed" else 0
    pc._put(surface, s, rect.centerx, rect.centery + dy)
    return True


def seat(surface, rect):
    """The cap stands 600 x 100 on Astra's plate (x 3200..3800), the box's
    own rectangle (narrower at 4K) is inside it, so every click on the box
    is a click on the cap."""
    kk = k(surface)
    x0, x1 = min(rect.x, int(3200 * kk)), max(rect.right, int(3800 * kk))
    return pygame.Rect(x0, rect.y, x1 - x0, rect.h)
