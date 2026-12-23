"""The audience's menu and statement bar in Astra's steel pieces.

**HD EXTENSION `audience_steel_menu`.** Where the eight pieces of
`assets/menu/` are there, they stand in place of the gold menu (`audeco`)
over the film or the still: a steel panel with the title, one plate per
row, the statement bar with the race's emblem in a ring. Only the look
changes: the rows are the engine's fields, the words are the game's. One
piece missing and the gold menu is drawn instead, never half a look.
Design grid 3840x2160 over the visible part of the picture; geometry and
colours are Astra's `pilot/audiencemenu/beschreibung.md`."""
import logging

import pygame

from core import astragfx
from core.popupkit import _nine
from core.textfit import wrap_text

from . import audeco

log = logging.getLogger("audience")
DIR = "screens/audience/assets/menu"
NAMES = ("menue_fenster", "menue_titel", "trenner", "zeile_normal",
         "zeile_zeiger", "zeile_gesperrt", "leiste", "emblem_ring")
TITLE_INK, NORMAL_INK = (255, 218, 136), (237, 241, 245)
LIT_INK, OFF_INK = (255, 230, 171), (150, 156, 164)
RULE, RULE_GOLD = (121, 117, 110), (255, 207, 104)
_pieces, _cache = {}, {}


def _piece(name):
    return astragfx.load_piece(_pieces, name, f"{DIR}/{name}.png",
                               "audience menu piece", log)


def available():
    return all(_piece(n) is not None for n in NAMES)


def _turned(pic):
    """The gold pixels only, turned with the player's frame colour."""
    from core.hud import tint
    if tint.is_default():
        return pic
    import numpy as np
    out = pic.copy()
    px = pygame.surfarray.pixels3d(out)
    a = np.array(px)
    gold = (a[..., 0].astype(int) - a[..., 2].astype(int)) > 30
    turned = tint.transform_array(a, audeco._delta(), tint.sat(),
                                  tint.bright(), False, True)
    px[gold] = turned[gold]
    del px
    return out


def _ink(colour):
    from core.hud import tint
    return tint.transform(colour, d=audeco._delta())


def _made(name, w, h, build):
    from core.hud import tint
    key = (name, w, h, tint.hue(), tint.sat(), tint.bright())
    out = _cache.get(key)
    if out is None:
        if len(_cache) > 120:
            _cache.clear()
        out = _cache[key] = _turned(build(_piece(name), w, h))
    return out


def _scale(img, size):
    return pygame.transform.smoothscale(img, (max(1, size[0]),
                                              max(1, size[1])))


def _ends(left, right):
    """Three slices: the ends kept in proportion, the middle stretched."""
    def build(img, w, h):
        sw, sh = img.get_size()
        k = h / sh
        a = min(round(left * k), w // 2)
        b = min(round(right * k), w // 2)
        out = pygame.Surface((w, h), pygame.SRCALPHA)
        out.blit(_scale(img.subsurface((0, 0, left, sh)), (a, h)), (0, 0))
        out.blit(_scale(img.subsurface((sw - right, 0, right, sh)), (b, h)),
                 (w - b, 0))
        if w - a - b > 0:
            out.blit(_scale(img.subsurface((left, 0, sw - left - right, sh)),
                            (w - a - b, h)), (a, 0))
        return out
    return build


def _window(cx, cy, k):
    return lambda img, w, h: _nine(img, w, h, cx, cy, round(cx * k),
                                   round(cy * k))


def _divider(img, w, h):
    sw, sh = img.get_size()
    mid = max(1, round(80 * h / sh))
    arm = max(0, (w - mid) // 2)
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    side = (sw - 80) // 2
    out.blit(_scale(img.subsurface((0, 0, side, sh)), (arm, h)), (0, 0))
    out.blit(_scale(img.subsurface((side, 0, 80, sh)), (mid, h)), (arm, 0))
    out.blit(_scale(img.subsurface((sw - side, 0, side, sh)),
                    (w - arm - mid, h)), (arm + mid, 0))
    return out


def _words(surface, words, px, colour, x, cy, width, centre=False, bold=False):
    if not words:
        return
    pic = astragfx.text(words, px, colour, maxw=width)
    left = x - pic.get_width() // 2 if centre else x
    top = cy - pic.get_height() // 2
    surface.blit(pic, (left, top))
    if bold:
        surface.blit(pic, (left + 1, top))


class Layout:
    """Astra's design grid over the visible part of the picture `box`."""

    def __init__(self, window, box, n):
        vis = box.clip(window)
        self.k = min(vis.w / 3840.0, vis.h / 2160.0)
        self.x = vis.x
        self.y = vis.y + round((vis.h - 2160 * self.k) / 2)
        self.cx = vis.centerx
        self.bottom = self.y + 2160 * self.k
        shown = min(n, 10)
        height = 192 + 120 * shown
        self.top = min(360, 1600 - height)
        pitch = 120 if n <= 10 else 1200 / n
        self.panel = self.rect(100, self.top, 1080, height)
        self.rows = [self.rect(148, self.top + 156 + pitch * i, 984,
                               pitch * 0.9) for i in range(n)]

    def rect(self, x, y, w, h):
        k = self.k
        return pygame.Rect(self.x + round(x * k), self.y + round(y * k),
                           round(w * k), round(h * k))

    def px(self, v):
        return round(v * self.k)


def menu(surface, screen, view, lay, hovered):
    items = view.items()
    k = lay.k
    p = lay.panel
    surface.blit(_made("menue_fenster", p.w, p.h, _window(216, 116, k)),
                 p.topleft)
    t = lay.rect(148, lay.top + 42, 984, 92)
    surface.blit(_made("menue_titel", t.w, t.h, _ends(96, 96)), t.topleft)
    d = lay.rect(148, lay.top + 136, 984, 16)
    surface.blit(_made("trenner", d.w, d.h, _divider), d.topleft)
    title = (view.audience["title"] or "").strip()
    if len(items) == len(audeco.ICONS):
        title = audeco.MAIN_TITLE
    _words(surface, title.upper(), lay.px(56), _ink(TITLE_INK), t.centerx,
           t.centery, lay.px(790), True, True)
    for r, (item, _f) in zip(lay.rows, items):
        state = "gesperrt" if not item["enabled"] else \
            "zeiger" if hovered(r) else "normal"
        surface.blit(_made("zeile_" + state, r.w, r.h, _ends(96, 76)),
                     r.topleft)
        ink = OFF_INK if state == "gesperrt" else \
            _ink(LIT_INK) if state == "zeiger" else NORMAL_INK
        _words(surface, item["text"].strip(),
               min(lay.px(48), int(r.h * 0.6)), ink, r.x + lay.px(96),
               r.centery, lay.px(812), bold=True)


def bar(surface, screen, view, lay, header):
    """The statement bar at the foot, as tall as its words need."""
    size = lay.px(44)
    width = lay.px(2092)
    while True:
        fnt = astragfx.font(max(8, size))
        lines = wrap_text(_Measure(fnt), view.statement, size, width)
        if len(lines) <= 4 or size <= 10:
            break
        size -= 1
    m = max(1, len(lines))
    h = 232 + 56 * (m - 1)
    w = lay.px(2456)
    b = pygame.Rect(lay.cx - w // 2, lay.y + lay.px(2072 - h), w, lay.px(h))
    surface.blit(_made("leiste", b.w, b.h, _window(216, 114, lay.k)),
                 b.topleft)
    ring = lay.px(144 if m == 1 else 184)
    centre = (b.x + lay.px(142), b.centery)
    surface.blit(_made("emblem_ring", ring, ring,
                       lambda img, w, h: _scale(img, (w, h))),
                 (centre[0] - ring // 2, centre[1] - ring // 2))
    sym = audeco.emblem(view.race)
    if sym is not None:
        col = audeco.race_colour(view)
        pic = audeco.coloured(sym, view.race, col) if col \
            else audeco.gold(sym, view.race)
        pic = audeco.fitted(pic, int(ring * 0.62), int(ring * 0.62))
        surface.blit(pic, pic.get_rect(center=centre))
    x = b.x + lay.px(290)
    if header:
        _words(surface, header.upper(), lay.px(38), _ink(TITLE_INK), x,
               b.y + lay.px(70), lay.px(2080))
        y = b.y + lay.px(102)
        line = max(1, lay.px(2))
        # LOOK EXCEPTION picture: the header's steel rule, part of Astra's statement bar picture, not a HUD panel
        pygame.draw.rect(surface, RULE, (x, y, lay.px(2092), line))
        # LOOK EXCEPTION picture: the gold lead of that rule, turned with the frame colour like the pieces
        pygame.draw.rect(surface, _ink(RULE_GOLD),
                         (x, y - line // 2, lay.px(144), max(2, lay.px(4))))
        first = b.y + lay.px(144)
    else:
        first = b.centery - lay.px(56 * (m - 1)) // 2
    for i, words in enumerate(lines):
        _words(surface, words, size, NORMAL_INK, x, first + lay.px(56 * i),
               width)


class _Measure:
    """`wrap_text`'s style, measuring in Aldrich."""

    def __init__(self, fnt):
        self.fnt = fnt

    def text_width(self, text, size):
        return self.fnt.size(str(text))[0]
