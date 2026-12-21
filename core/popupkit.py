"""Astra's popup kit — ASTRA EXTENSION, 20 Dez 2026.

Astra painted ONE popup window (`astra_tools/pilot/popuprahmen/ziel/`, its
`beschreibung.md` is the specification): a steel frame as a nine-slice
(960 x 640 at 3840 x 2160, corners 112), a title bar, six button caps
(420 x 120, ends 60) and a rule. Every popup of the game wears the one block
`hud.popup`, so the kit is applied THERE: the window, `popupbuttons.draw` for the
caps and `title_bar` for the title. Without the pieces (`resolve` answers
None) nothing here draws and the HUD block is as it was.

The pieces are mod files at `assets/shared/popups_astra/<name>.png`
(`core.usermod.SLOTS`). All sizes scale by k = window height / 2160.
"""
import logging

import pygame

from core import astragfx, mouse

log = logging.getLogger("popupkit")

DIR = "assets/shared/popups_astra/"
NAMES = ("fenster", "titel", "trenner", "taste_normal", "taste_zeiger",
         "taste_gedrueckt", "taste_gesperrt", "taste_hell", "taste_gedaempft")
WINDOW_CUT, WINDOW_EDGE = 112, 48
TITLE_END, TITLE_H = 80, 120
CAP_END = 60
INK_DARK, INK_LIGHT = (16, 21, 32), (239, 250, 255)

_pieces = {}
_cache = {}


def _load(name):
    return astragfx.load_piece(_pieces, name, DIR + "popup_" + name + ".png",
                               "popup kit piece", log)


def active():
    """The window piece is the kit: with it the other pieces are tried
    one by one."""
    return _load("fenster") is not None


def k_of(surface):
    return surface.get_height() / 2160.0


def _smooth(img, size):
    return pygame.transform.smoothscale(img, (max(1, size[0]), max(1, size[1])))


def _nine(img, w, h, cut_x, cut_y, ex, ey):
    """A nine-slice of `img` at w x h: corners cut_x x cut_y of the source
    drawn at ex x ey, edges and centre stretched."""
    sw, sh = img.get_size()
    ex, ey = min(ex, w // 2), min(ey, h // 2)
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    xs = ((0, cut_x, 0, ex), (cut_x, sw - 2 * cut_x, ex, w - 2 * ex),
          (sw - cut_x, cut_x, w - ex, ex))
    ys = ((0, cut_y, 0, ey), (cut_y, sh - 2 * cut_y, ey, h - 2 * ey),
          (sh - cut_y, cut_y, h - ey, ey))
    for sx, swd, dx, dw in xs:
        for sy, sht, dy, dh in ys:
            if dw <= 0 or dh <= 0 or swd <= 0 or sht <= 0:
                continue
            part = img.subsurface((sx, sy, swd, sht))
            if (swd, sht) != (dw, dh):
                part = _smooth(part, (dw, dh))
            out.blit(part, (dx, dy))
    return out


def _three(img, w, h, cut):
    """`img` scaled to height h, its ends `cut` source px wide kept in
    proportion, the middle stretched to fill w."""
    sw, sh = img.get_size()
    kh = h / sh
    end = max(1, min(round(cut * kh), w // 2))
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    out.blit(_smooth(img.subsurface((0, 0, cut, sh)), (end, h)), (0, 0))
    out.blit(_smooth(img.subsurface((sw - cut, 0, cut, sh)), (end, h)),
             (w - end, 0))
    if w - 2 * end > 0:
        out.blit(_smooth(img.subsurface((cut, 0, sw - 2 * cut, sh)),
                         (w - 2 * end, h)), (end, 0))
    return out


def window(surface, rect, scale=None):
    """The steel window over `rect`; False without the kit."""
    img = _load("fenster")
    if img is None or rect.w < 8 or rect.h < 8:
        return False
    out, e = _window_surface(surface, img, rect, False)
    clip = surface.get_clip()          # the steel stands OUTSIDE the rect: a
    surface.set_clip(clip.union(pygame.Rect(    # clip made for the rect (a map
        rect.x - e, rect.y - e, rect.w + 2 * e, rect.h + 2 * e)))  # box) must not cut it
    surface.blit(out, (rect.x - e, rect.y - e))
    surface.set_clip(clip)
    global ARMED
    ARMED = True
    return True


def _window_surface(surface, img, rect, hollow):
    """The window drawn OUTSIDE `rect`: the callers laid their content out
    to the edge of the rect, so the steel stands round it (`edge` wide) and
    nothing of theirs runs under it. `hollow`: the inside cleared, for a
    frame laid over a panel's finished content."""
    kk = k_of(surface)
    e = round(WINDOW_EDGE * kk)
    w, h = rect.w + 2 * e, rect.h + 2 * e
    key = ("h" if hollow else "w", w, h, round(kk, 4))
    out = _cache.get(key)
    if out is None:
        c = max(2, round(WINDOW_CUT * kk))
        out = _nine(img, w, h, WINDOW_CUT, WINDOW_CUT, c, c)
        if hollow:
            out.fill((0, 0, 0, 0), (e, e, rect.w, rect.h))
        else:
            out = _with_glass(out, w, h, e, kk)
        _remember(key, out)
    return out, e


def _with_glass(steel, w, h, e, kk):
    """The window is opaque: dark glass (20,41,66 -> 3,11,26) under the
    steel, which is see-through inside its rim (ASTRA EXTENSION)."""
    inset = max(1, e // 2)
    gw, gh = w - 2 * inset, h - 2 * inset
    grad = pygame.Surface((1, 2), pygame.SRCALPHA)
    grad.set_at((0, 0), (20, 41, 66, 255))
    grad.set_at((0, 1), (3, 11, 26, 255))
    grad = pygame.transform.smoothscale(grad, (gw, gh))
    mask = pygame.Surface((gw, gh), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, gw, gh),
                     border_radius=max(2, round(40 * kk)))
    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    base = pygame.Surface((w, h), pygame.SRCALPHA)
    base.blit(grad, (inset, inset))
    base.blit(steel, (0, 0))
    return base


def frame(surface, rect):
    """Only the steel round `rect` (a panel whose content is already drawn);
    False without the kit."""
    img = _load("fenster")
    if img is None or rect.w < 8 or rect.h < 8:
        return False
    out, e = _window_surface(surface, img, pygame.Rect(rect), True)
    surface.blit(out, (rect.x - e, rect.y - e))
    return True


def _remember(key, out):
    if len(_cache) > 40:
        _cache.clear()
    _cache[key] = out


def title_bar(surface, panel, title_rect):
    """The title bar behind a title already laid out at `title_rect`
    (device px): across the window's inside, a little taller than the
    title. False without the kit."""
    img = _load("titel")
    if img is None or not _load("fenster"):
        return False
    kk = k_of(surface)
    inset = round(10 * kk)
    x, w = panel.x + inset, panel.w - 2 * inset
    h = min(round(TITLE_H * kk), max(8, int(title_rect.h * 1.5)))
    h = max(h, title_rect.h + 6)
    y = max(panel.y, title_rect.centery - h // 2)
    if w < 8 or y + h > panel.bottom:
        return False
    key = ("t", w, h, round(kk, 4))
    out = _cache.get(key)
    if out is None:
        out = _three(img, w, h, TITLE_END)
        _remember(key, out)
    surface.blit(out, (x, y))
    return True


def rule(surface, x0, x1, y):
    img = _load("trenner")
    if img is None:
        return False
    out = _smooth(img, (max(1, x1 - x0), max(2, round(img.get_height() * k_of(surface)))))
    surface.blit(out, (x0, y - out.get_height() // 2))
    return True


def cap(surface, rect, state="normal", primary=False, row=1):
    """A button cap over `rect`. Returns the word's ink colour, or None
    without the kit. `row` is the number of buttons in the row: one is
    the silver `normal`; two or more are `hell` (the primary one) and
    `gedaempft`."""
    if state == "disabled":
        name = "taste_gesperrt"
    elif state in ("pressed", "active"):
        name = "taste_gedrueckt"
    elif rect.collidepoint(mouse.pos()):
        name = "taste_zeiger"
    elif row >= 2:
        name = "taste_hell" if primary else "taste_gedaempft"
    else:
        name = "taste_normal"
    img = _load(name)
    if img is None or rect.w < 8 or rect.h < 8:
        return None
    key = ("c", name, rect.w, rect.h)
    out = _cache.get(key)
    if out is None:
        out = _three(img, rect.w, rect.h, CAP_END)
        _remember(key, out)
    surface.blit(out, rect.topleft)
    if name in ("taste_gedrueckt", "taste_gedaempft", "taste_gesperrt"):
        return (171, 183, 198) if name == "taste_gesperrt" else INK_LIGHT
    return INK_DARK

# ── Contents (Astra's second set: fields, cells, scroll bar, small caps) ──
#: True from the moment a popup's window is drawn to the end of that frame
#: (`Dispatcher.render` clears it): the HUD's field, panel, scroll bar and
#: small button then wear Astra's steel instead of the cyan outline.
ARMED = False
DIR2 = "assets/shared/popupinhalt_astra/"
_p2 = {}


def armed():
    return ARMED and active()


def ink(col, state=None):
    """A word's colour on a small cap: Astra's caps are silver, so while the
    kit is armed the word is dark ink (light on the pressed, dark cap);
    otherwise `col` as given."""
    if not armed():
        return col
    if state == "pressed":
        return INK_LIGHT
    if state == "disabled":
        return (111, 123, 138)
    return INK_DARK


def _load2(name):
    return astragfx.load_piece(_p2, name, DIR2 + name + ".png",
                               "popup content piece", log)


def _vthree(img, w, h, cut):
    """`img` scaled to width w, its top and bottom `cut` source px kept in
    proportion, the middle stretched to fill h."""
    sw, sh = img.get_size()
    kw = w / sw
    end = max(1, min(round(cut * kw), h // 2))
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    out.blit(_smooth(img.subsurface((0, 0, sw, cut)), (w, end)), (0, 0))
    out.blit(_smooth(img.subsurface((0, sh - cut, sw, cut)), (w, end)),
             (0, h - end))
    if h - 2 * end > 0:
        out.blit(_smooth(img.subsurface((0, cut, sw, sh - 2 * cut)),
                         (w, h - 2 * end)), (0, end))
    return out


def _nine_to(name, rect, cut, size_scale):
    img = _load2(name)
    if img is None or rect.w < 4 or rect.h < 4:
        return None
    key = ("n", name, rect.w, rect.h, round(size_scale, 4))
    out = _cache.get(key)
    if out is None:
        c = max(2, round(cut * size_scale))
        out = _nine(img, rect.w, rect.h, cut, cut, c, c)
        _remember(key, out)
    return out


def glass(surface, rect):
    """A sunk glass field (`feld`); False without the piece."""
    out = _nine_to("feld", pygame.Rect(rect), 48, k_of(surface))
    if out is None:
        return False
    surface.blit(out, pygame.Rect(rect).topleft)
    return True


def cell(surface, rect, on=False, hover=None):
    """A picture cell: normal / pointer / chosen."""
    rect = pygame.Rect(rect)
    if hover is None:
        hover = rect.collidepoint(mouse.pos())
    name = "zelle_gewaehlt" if on else ("zelle_zeiger" if hover else "zelle_normal")
    out = _nine_to(name, rect, 40, k_of(surface))
    if out is None:
        return False
    surface.blit(out, rect.topleft)
    return True


def head_strip(surface, rect):
    """A box's title strip (`feld_kopf`) across `rect`."""
    img = _load2("feld_kopf")
    rect = pygame.Rect(rect)
    if img is None or rect.w < 8 or rect.h < 4:
        return False
    key = ("hs", rect.w, rect.h)
    out = _cache.get(key)
    if out is None:
        out = _three(img, rect.w, rect.h, 40)
        _remember(key, out)
    surface.blit(out, rect.topleft)
    return True


def scrollbar(surface, rect, first, visible, rows):
    """Track and thumb (`scroll_spur`, `scroll_schieber`)."""
    spur, thumb = _load2("scroll_spur"), _load2("scroll_schieber")
    rect = pygame.Rect(rect)
    if spur is None or thumb is None or rect.w < 4 or rect.h < 8:
        return False
    key = ("sp", rect.w, rect.h)
    out = _cache.get(key)
    if out is None:
        out = _vthree(spur, rect.w, rect.h, 24)
        _remember(key, out)
    surface.blit(out, rect.topleft)
    rows = max(1, rows)
    th = max(rect.w * 2, int(rect.h * min(1.0, visible / rows)))
    ty = rect.y + int((rect.h - th) * (first / max(1, rows - visible))) \
        if rows > visible else rect.y
    tkey = ("th", rect.w, th)
    t = _cache.get(tkey)
    if t is None:
        t = _vthree(thumb, rect.w, th, 24)
        _remember(tkey, t)
    surface.blit(t, (rect.x, ty))
    return True


def arrow(surface, rect, up):
    name = "scroll_oben" if up else "scroll_unten"
    if rect.collidepoint(mouse.pos()):
        name += "_zeiger"
    img = _load2(name)
    if img is None:
        return False
    surface.blit(_smooth(img, (rect.w, rect.h)), rect.topleft)
    return True


def small_cap(surface, rect, state, word, icon):
    """A small cap with a symbol on the left and the word on the right.
    Returns False without the kit."""
    rect = pygame.Rect(rect)
    if state == "disabled":
        name = "klein_taste_gesperrt"
    elif state in ("pressed", "active"):
        name = "klein_taste_gedrueckt"
    elif rect.collidepoint(mouse.pos()):
        name = "klein_taste_zeiger"
    else:
        name = "klein_taste_normal"
    img = _load2(name)
    if img is None or rect.w < 12 or rect.h < 8:
        return False
    key = ("sc", name, rect.w, rect.h)
    out = _cache.get(key)
    if out is None:
        out = _three(img, rect.w, rect.h, 48)
        _remember(key, out)
    surface.blit(out, rect.topleft)
    ink = INK_LIGHT if name in ("klein_taste_gedrueckt",) else (
        (171, 183, 198) if name == "klein_taste_gesperrt" else INK_DARK)
    kh = rect.h / 96.0
    sym = _load2("symbole_" + icon) if icon in ("close", "all", "cancel") else None
    text_left = rect.x + rect.w // 2 if sym is not None else rect.x
    if sym is not None:
        d = round(46 * kh)
        cx, cy = rect.x + round(77 * kh), rect.centery
        r = round(32 * kh)
        pygame.draw.circle(surface, (19, 32, 53), (cx, cy), r)
        pygame.draw.circle(surface, (201, 213, 224), (cx, cy), r, max(1, round(2 * kh)))
        surface.blit(_smooth(sym, (d, d)), (cx - d // 2, cy - d // 2))
    if word:
        s = astragfx.text(word.upper(), 38 * kh, ink, kh, max(8, rect.right - text_left - round(20 * kh)))
        if sym is not None:     # centred in the room right of the symbol
            text_left = rect.x + round((77 + 32 + 10) * kh)
        astragfx.put(surface, s, (text_left + rect.right) // 2 if sym is not None else rect.centerx, rect.centery)
    return True

# ── The battle log's pieces (Astra, 20 Dez 2026; screens/combat/cblog.py) ──
DIR3 = "assets/shared/logfenster_astra/"
_p3 = {}


def log_piece(name):
    """One of Astra's battle log pieces (RGBA), or None."""
    return astragfx.load_piece(_p3, name, DIR3 + name + ".png",
                               "battle log piece", log)


def log_strip(surface, name, rect, cut):
    """`name` over `rect`: scaled to the rect's height, its ends `cut`
    source px wide kept in proportion, the middle stretched. False without
    the piece."""
    rect = pygame.Rect(rect)
    img = log_piece(name)
    if img is None or rect.w < 8 or rect.h < 4:
        return False
    key = ("ls", name, rect.w, rect.h)
    out = _cache.get(key)
    if out is None:
        out = _three(img, rect.w, rect.h, cut)
        _remember(key, out)
    surface.blit(out, rect.topleft)
    return True


def log_kit():
    """True when the log's pieces (and the steel window) are all there."""
    return active() and all(log_piece(n) is not None for n in (
        "abschnitt_kopf", "spalten_kopf", "zeile_a", "zeile_b", "zeile_verlust",
        "zeile_zeiger", "filter_leiste", "filter_aus", "filter_an"))
