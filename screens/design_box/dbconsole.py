"""HD EXTENSION `picker_steel` (Data, 22 December 2026): the designer's
pickers in Astra's steel (astra_tools/pilot/designbox/beschreibung.md) — the
original draws its own box art. The pieces are read through the resources,
so a mod replaces them; without them nothing here draws and dbdraw keeps
the HUD blocks. Sizes are px of a 2160 high window, scaled by k."""
import logging

import pygame

from core import astragfx, popupkit

DIR = "screens/design_box/assets/astra/"
EDGE, CUT, TITLE_H = 48, 112, 120
#: piece -> (source cut x, y, target cut x, y at 2160)
NINE = {"kasten": (48, 48, 48, 48), "zeile_gewaehlt": (16, 10, 16, 10),
        "zeile_zeiger": (16, 10, 16, 10), "taste_normal": (60, 20, 60, 20),
        "taste_zeiger": (60, 20, 60, 20), "taste_gesperrt": (60, 20, 60, 20),
        "taste_hell": (60, 20, 60, 20)}
_img, _made, _kit = {}, {}, {}
log = logging.getLogger("ship_design")


PIECES = ("fenster", "kasten", "taste_gesperrt", "taste_hell", "taste_normal", "taste_zeiger", "titel", "trennlinie", "zeile_gewaehlt", "zeile_zeiger")


def _load(name):
    return astragfx.load_piece(_img, name, DIR + name + ".png",
                               "picker piece", log)


def available():
    """Every piece or none: a part set would leave buttons invisible and
    still clickable."""
    return all(_load(n) is not None for n in PIECES)


def k(surface):
    return surface.get_height() / 2160.0


def outer(surface, base):
    """What the window covers: the steel stands `EDGE` outside the box."""
    e = round(EDGE * k(surface))
    return pygame.Rect(base).inflate(2 * e, 2 * e)


def nine(surface, name, rect):
    img = _load(name)
    rect = pygame.Rect(rect)
    if img is None or rect.w < 2 or rect.h < 2:
        return
    key = (name, rect.size)
    got = _made.get(key)
    if got is None:
        cx, cy, ex, ey = NINE[name]
        kk = k(surface)
        got = _made[key] = popupkit._nine(img, rect.w, rect.h, cx, cy,
                                          max(1, round(ex * kk)),
                                          max(1, round(ey * kk)))
    surface.blit(got, rect.topleft)


def bar(surface, name, rect, end):
    """A piece stretched only lengthwise, its `end` source px kept."""
    img = _load(name)
    rect = pygame.Rect(rect)
    if img is None or rect.w < 2 or rect.h < 1:
        return
    key = (name, rect.size)
    got = _made.get(key)
    if got is None:
        got = _made[key] = popupkit._three(img, rect.w, rect.h, end)
    surface.blit(got, rect.topleft)


def rule(surface, x, y, w, height=12):
    kk = k(surface)
    bar(surface, "trennlinie", (x, y, w, max(2, round(height * kk))), 6)


def window(surface, base, title):
    kk = k(surface)
    box = outer(surface, base)
    shade = pygame.Surface((box.w // 8 + 16, box.h // 8 + 16),
                           pygame.SRCALPHA)
    pygame.draw.rect(shade, (0, 0, 0, 190), shade.get_rect().inflate(-10, -10),
                     border_radius=12)
    shade = pygame.transform.smoothscale(
        shade, (box.w + 128, box.h + 128))
    surface.blit(shade, (box.x - 64, box.y - 64 + round(18 * kk)))
    key = ("win", box.size)
    got = _made.get(key)
    if got is None:
        c = max(2, round(CUT * kk))
        got = _made[key] = popupkit._nine(_load("fenster"), box.w, box.h,
                                          CUT, CUT, c, c)
    surface.blit(got, box.topleft)
    head = pygame.Rect(base.x, base.y, base.w, round(TITLE_H * kk))
    bar(surface, "titel", head, 80)
    word = astragfx.text(title.upper(), round(50 * kk), (231, 245, 255), 0,
                         head.w - round(200 * kk))
    surface.blit(word, word.get_rect(center=head.center))


def head_strip(surface, rect):
    """The column heads' strip: the popup set's header inlay."""
    _img["feld_kopf"] = astragfx.load_piece(
        _kit, "feld_kopf",
        "assets/shared/popupinhalt_astra/feld_kopf.png",
        "popup content piece", log)
    bar(surface, "feld_kopf", rect, 40)


def button(surface, rect, word, state, primary):
    kk = k(surface)
    name = {"disabled": "taste_gesperrt", "normal": "taste_hell"
            if primary else "taste_normal"}.get(state, "taste_zeiger")
    nine(surface, name, rect)
    ink = (171, 183, 198) if state == "disabled" else (16, 21, 32)
    w = astragfx.text(word, round(39 * kk), ink, 0, rect.w - round(70 * kk))
    surface.blit(w, w.get_rect(center=rect.center))
