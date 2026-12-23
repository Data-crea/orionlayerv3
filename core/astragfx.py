"""Drawing helpers shared by the Astra consoles — ASTRA EXTENSION, 21 Dec 2026.

One home for what the per-screen `*console.py` modules each reached for
through another screen's module: the Aldrich font, the vertical gradient
(cached), and the letter-spaced word surface with its two blit helpers.
Pure moves of the former `cbconsole._font/_vgrad`, `fltconsole.gradient_fill`
and `plnconsole._text/_put/_put_left` bodies; no pixel changes.
"""
import os

import pygame

from core import lang

_FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "assets", "shared", "fonts", "Aldrich-Regular.ttf")
_fonts, _grads, _texts = {}, {}, {}


def font(px):
    f = _fonts.get(px)
    if f is None:
        f = _fonts[px] = pygame.font.Font(_FONT, px)
    return f


def vgrad(w, h, top, bottom):
    s = pygame.Surface((1, h))
    for y in range(h):
        f = y / max(1, h - 1)
        s.set_at((0, y), tuple(int(a + (b - a) * f) for a, b in zip(top, bottom)))
    return pygame.transform.scale(s, (w, h))


def gradient_fill(surface, rect, top, bottom):
    rect = pygame.Rect(rect)
    if rect.w > 0 and rect.h > 0:
        key = ("v", rect.w, rect.h, top, bottom)
        surf = _grads.get(key)
        if surf is None:
            surf = _grads[key] = vgrad(rect.w, rect.h, top, bottom)
        surface.blit(surf, rect)


def rise(glyph, fnt):
    """How far a glyph's surface stands above the font's line: a capital
    umlaut comes taller, with its baseline that much lower."""
    return max(0, glyph.get_height() - fnt.get_height())


def text(word, px, ink, track=0.0, maxw=None):
    """A word as one surface (Aldrich, letter-spaced), shrunk to `maxw`."""
    word = lang.tr(word)    # glyph by glyph, no later place could
    px = max(8, int(px))
    while True:
        key = (word, px, ink, round(track, 1))
        surf = _texts.get(key)
        if surf is None:
            fnt = font(px)
            glyphs = [fnt.render(c, True, ink) for c in word]
            width = int(sum(g.get_width() for g in glyphs)
                        + track * max(0, len(glyphs) - 1))
            up = max((rise(g, fnt) for g in glyphs), default=0)
            surf = pygame.Surface((max(1, width), fnt.get_height() + 2 * up),
                                  pygame.SRCALPHA)     # (centred as before)
            x = 0.0
            for g in glyphs:
                surf.blit(g, (int(x), up - rise(g, fnt)))
                x += g.get_width() + track
            if len(_texts) > 800:
                _texts.clear()
            _texts[key] = surf
        if maxw is None or surf.get_width() <= maxw or px <= 8:
            return surf
        px -= 1
        track *= 0.9


def put_left(surface, surf, x, cy):
    surface.blit(surf, (x, cy - surf.get_height() // 2))


def put(surface, surf, cx, cy):
    surface.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def load_piece(cache, key, rel, what, log):
    """One painted piece (RGBA) by resource path `rel`, or None; the result,
    even a miss, is kept in `cache[key]`. Shared by the popup kit's three
    piece sets and the menu caps, which each carried this body."""
    if key in cache:
        return cache[key]
    img = None
    try:
        from core import resources
        path = resources.res.resolve(rel)
        if path:
            img = pygame.image.load(path)
            if pygame.display.get_surface():
                img = img.convert_alpha()
    except (pygame.error, OSError, AttributeError) as err:
        log.warning("%s %s will not load (%s)", what, key, err)
        img = None
    cache[key] = img
    return img


def bevel(surface, r, k, top, bottom, rim=(3, 8, 20), rim_w=4, bev=2, gap=None):
    """A dark rim and a lit/shaded bevel inset by `gap` (default: the rim's
    width). The Races plate (gap = rim) and the Leaders box (own gap) shared
    this body under two names."""
    pygame.draw.rect(surface, rim, r, max(1, int(rim_w * k)))
    inset = int((rim_w if gap is None else gap) * k)
    i = r.inflate(-2 * inset, -2 * inset)
    w = max(1, int(bev * k))
    pygame.draw.line(surface, top, i.topleft, (i.right - 1, i.top), w)
    pygame.draw.line(surface, top, i.topleft, (i.left, i.bottom - 1), w)
    pygame.draw.line(surface, bottom, (i.left, i.bottom - 1), (i.right - 1, i.bottom - 1), w)
    pygame.draw.line(surface, bottom, (i.right - 1, i.top), (i.right - 1, i.bottom - 1), w)
