"""The Planets screen under Astra's steel frame — ASTRA EXTENSION, 20 Dec 2026.

Astra's target (`astra_tools/pilot/planetenrahmen/ziel/`, its
`beschreibung.md` is the specification) lays a painted frame over the
screen (`frames/planets.png`, `core.frameslot`) and leaves 18 windows
open. This module draws what shows through, only while the frame is drawn
(`frameslot.active("planets")`): the header plates, the row glass and its
three states, the words, the scroll column, the map's sky, the status
glass, the headings, the filters and sort keys, the send caps and RETURN.
Sizes are Astra's at 3840 x 2160, scaled by k = the list window's width /
2870. The planets' pictures stay the HD ones.
"""
import pygame

from core import astragfx, frameslot, mouse
from screens.combat import cbconsole
from screens.fleets import fltconsole

AMBER = (255, 172, 69)
_ret = {}


def active():
    return frameslot.active("planets")


def _k(screen):
    rows = screen.box_rect("rows")
    return screen.layout.rect(rows)[2] / 2870.0 if rows else 0.5


def _win(screen, name):
    ref = screen.box_rect(name)
    return pygame.Rect(*screen.layout.rect(ref)) if ref else None


_grad = astragfx.gradient_fill
_text = astragfx.text
_put_left = astragfx.put_left
_put = astragfx.put


# ------------------------------------------------------------- the panels
def fill(screen, surface):
    """What lies under the openings: the glass of the list and the side."""
    for name in ("list_area", "side_panel"):
        r = _win(screen, name)
        if r:
            # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
            surface.fill((3, 9, 20), r)
    inset = _win(screen, "galaxy_inset")
    if inset:
        _grad(surface, inset, (5, 11, 26), (2, 5, 14))


# -------------------------------------------------------------- the table
def _sorted_key(screen):
    return getattr(screen._list, "sort_key", None)


def render_list(screen, surface, rows, cells, first, hover_index, selected, bands,
                cols, header, heads, discs_for):
    k = _k(screen)
    sort_key = _sorted_key(screen)
    # header plates
    for key, (x, w) in cols.items():
        plate = pygame.Rect(x + int(3 * k), header.y, w - int(6 * k), header.h)
        lit = key == sort_key
        top, bottom = ((35, 76, 113), (5, 31, 62)) if lit else \
            ((50, 67, 88), (16, 27, 44))
        _grad(surface, plate, top, bottom)
        pygame.draw.line(surface, (130, 150, 169), plate.topleft,
                         (plate.right - 1, plate.top), max(1, int(2 * k)))
        pygame.draw.line(surface, (71, 89, 114), (plate.x, plate.bottom - 1),
                         (plate.right - 1, plate.bottom - 1), max(1, int(2 * k)))
        if lit:
            # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
            pygame.draw.rect(surface, (82, 225, 255),
                             (plate.x + int(6 * k), plate.bottom - int(8 * k),
                              plate.w - int(12 * k), max(2, int(4 * k))))
            tx = plate.right - int(66 * k)
            tri = [(tx, plate.y + int(37 * k)), (tx + int(30 * k), plate.y + int(37 * k)),
                   (tx + int(15 * k), plate.y + int(54 * k))]
            pygame.draw.polygon(surface, (82, 225, 255), tri)
        word = heads.get(key)
        if word:
            ink = (215, 246, 255) if lit else (224, 233, 244)
            _put(surface, _text(word.upper(), 43 * k, ink, 4 * k, plate.w - 12),
                 plate.centerx, plate.centery - int(2 * k))
    span_x = min(x for x, _w in cols.values())
    span_r = max(x + w for x, w in cols.values())
    for band, (by, bh) in enumerate(bands):
        li = first + band
        if li >= len(rows):
            _grad(surface, pygame.Rect(span_x, by, span_r - span_x, bh),
                  (2, 9, 24), (2, 9, 24))
            continue
        row = rows[li]
        sel = row["index"] == selected
        hov = li == hover_index
        full = pygame.Rect(span_x, by, span_r - span_x, bh)
        if sel:
            top, bottom = (51, 79, 107), (27, 44, 68)
        elif hov:
            top, bottom = (18, 53, 83), (8, 27, 48)
        elif li % 2 == 0:
            top, bottom = (11, 28, 49), (2, 9, 24)
        else:
            top, bottom = (16, 35, 59), (5, 15, 32)
        _grad(surface, full, top, bottom)
        pygame.draw.line(surface, (71, 98, 125), (full.x, by), (full.right - 1, by),
                         max(1, int(2 * k)))
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surface, (1, 6, 18),
                         (full.x, by + bh - int(4 * k), full.w, max(2, int(4 * k))))
        for key, (x, w) in list(cols.items())[1:]:
            y0, y1 = by + int(4 * k), by + bh - int(4 * k)
            pygame.draw.rect(surface, (3, 12, 25), (x - int(2 * k), y0, max(1, int(2 * k)), y1 - y0))
            pygame.draw.rect(surface, (53, 77, 102), (x, y0, max(1, int(2 * k)), y1 - y0))
        if sel:
            pygame.draw.rect(surface, (216, 232, 255), full.inflate(-int(2 * k), -int(2 * k)),
                             max(2, int(5 * k)))
        elif hov:
            _corners(surface, full, int(46 * k), max(2, int(4 * k)), int(4 * k))
        discs_for(band, li, row, (by, bh), sel or hov, k)


def _corners(surface, r, leg, width, gap, col=(110, 219, 255)):
    r = r.inflate(-2 * gap, -2 * gap)
    for sx, x in ((1, r.left), (-1, r.right - 1)):
        for sy, y in ((1, r.top), (-1, r.bottom - 1)):
            pygame.draw.line(surface, col, (x, y), (x + sx * leg, y), width)
            pygame.draw.line(surface, col, (x, y), (x, y + sy * leg), width)


def planet_cell(screen, surface, col, by, bh, words, row, colour, disc, size,
                lit, neutral, k):
    x, w = col
    if disc is not None:
        surface.blit(disc, (x + int(28 * k), by + (bh - size) // 2))
    tx = x + int(219 * k)
    width = x + w - tx - int(16 * k)
    main = (243, 251, 255) if lit else (225, 235, 248)
    ink = main if neutral else colour
    special, owner = words.get("special"), words.get("owner")
    mid = by + bh // 2
    name_dy = int(26 * k) if special else (-int(18 * k) if owner else 0)
    _put_left(surface, _text(words["name"], 54 * k, ink, 2 * k, width), tx,
              mid + name_dy)
    if special:
        _put_left(surface, _text(special, 34 * k, (231, 179, 103), 1 * k, width),
                  tx, mid - int(39 * k))
    if owner:
        sub = (188, 217, 238) if lit else (157, 185, 211)
        _put_left(surface, _text(owner, 34 * k, sub if neutral else colour, 1 * k, width),
                  tx, mid + (int(30 * k) if not special else int(66 * k)))


def pair_cell(screen, surface, col, by, bh, pair, colour, lit, neutral, k):
    x, w = col
    top, bottom = pair
    main = (243, 251, 255) if lit else (225, 235, 248)
    sub = (188, 217, 238) if lit else (157, 185, 211)
    cx, cy = x + w // 2, by + bh // 2
    deduct = bottom is not None and str(bottom).lstrip().startswith("-")
    if top and not bottom:
        _put(surface, _text(top, 48 * k, main if neutral else colour, 1 * k, w - 16), cx, cy)
        return
    if top:
        _put(surface, _text(top, 48 * k, main if neutral else colour, 1 * k, w - 16),
             cx, cy - int(25 * k))
    if bottom:
        ink = (237, 185, 120) if deduct else (sub if neutral else colour)
        _put(surface, _text(bottom, 35 * k, ink, 1 * k, w - 16), cx, cy + int(35 * k))


# ----------------------------------------------------------------- scroll
def scroll(screen, surface, total, first, visible):
    rect = _win(screen, "scroll")
    if not rect:
        return
    k = _k(screen)
    arrow = rect.width
    track = pygame.Rect(rect.x + int(18 * k), rect.y + int(72 * k),
                        int(36 * k), rect.h - 2 * arrow)
    thumb = None
    live = total > visible
    if live:
        th = max(int(40 * k), track.h * visible // total)
        pos = (track.h - th) * first // max(1, total - visible)
        thumb = pygame.Rect(track.x, track.y + pos, track.w, th)
    rects = {"track": track,
             "up": (rect.x, rect.y, arrow, arrow),
             "down": (rect.x, rect.bottom - arrow, arrow, arrow)}
    _grad(surface, rect, (19, 30, 46), (19, 30, 46))
    fltconsole.scroll(surface, rects, thumb, live)


# -------------------------------------------------------- inset and status
def inset_corners(screen, surface):
    r = _win(screen, "galaxy_inset")
    if not r:
        return
    k = _k(screen)
    gap, leg = int(16 * k), int(28 * k)
    _corners(surface, r.inflate(2 * gap - 2 * gap, 0), leg, max(1, int(2 * k)), gap)


def status(screen, surface, text, colour):
    r = _win(screen, "status_line")
    if not r:
        return
    k = _k(screen)
    _grad(surface, r, (23, 45, 71), (3, 8, 19))
    ink = (220, 234, 250)
    if text:
        s = _text(text, 44 * k, colour if colour else ink, 4 * k, r.w - int(40 * k))
        _put(surface, s, r.centerx, r.centery)
        if s.get_width() < r.w - int(380 * k):
            for dx in (224, 482):
                _diamond(surface, (r.x + int(dx * k), r.centery), int(8 * k), (82, 225, 255))
            for x0 in (62, 520):
                pygame.draw.line(surface, (64, 100, 140),
                                 (r.x + int(x0 * k), r.centery),
                                 (r.x + int((x0 + 124) * k), r.centery), max(1, int(2 * k)))


def _diamond(surface, c, r, col):
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.polygon(surface, col, [(c[0], c[1] - r), (c[0] + r, c[1]),
                                       (c[0], c[1] + r), (c[0] - r, c[1])])


def heading(screen, surface, name, word):
    r = _win(screen, name)
    if not r or not word:
        return
    k = _k(screen)
    _grad(surface, r, (40, 60, 82), (10, 17, 29))
    pygame.draw.line(surface, (130, 150, 169), r.topleft, (r.right - 1, r.top),
                     max(1, int(2 * k)))
    s = _text(word.upper(), 37 * k, (224, 233, 244), 4 * k, r.w - int(100 * k))
    _put(surface, s, r.centerx, r.centery)
    for x in (r.x + int(20 * k), r.right - int(20 * k)):
        _diamond(surface, (x, r.centery), int(8 * k), (82, 225, 255))


# ---------------------------------------------------------------- buttons
def toggle(screen, surface, rect, word, on, filt):
    """A sort key (84 high) or a filter (112 high): the fleets' sunken glass."""
    k = _k(screen)
    px = (41 if filt else 34) * k
    fltconsole.filter_button(surface, rect, on, "", show=False)
    hover = rect.collidepoint(mouse.pos())
    ink = (215, 246, 255) if on else ((200, 222, 240) if hover else (160, 175, 196))
    s = _text(word, px, ink, (1.8 if filt else 1.0) * k, rect.w - int(24 * k))
    _put(surface, s, rect.centerx, rect.centery - int(3 * k))


def send(screen, surface, rect, word, state):
    cbconsole.draw_cap(surface, rect, state, word, None, mul=1.0)


def slant(surface, rect, word, state="normal", amber=False, fill=True,
          dims=(412, 124, (67, 105, 278, 6)), mul=1.0):
    """A slanted silver cap (the original's slanted button): the cap sheared,
    its word upright. `state` normal / hover / pressed / active / disabled;
    the pointer lifts "normal" to hover or pressed."""
    rect = pygame.Rect(rect)
    h = rect.h
    k = h / float(dims[1])
    w = int(dims[0] * k)
    skew = max(0, rect.w - w)
    if fill:
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        surface.fill((36, 48, 63), rect)
    if state == "normal" and rect.collidepoint(mouse.pos()):
        state = "pressed" if pygame.mouse.get_pressed()[0] else "hover"
    key = (w, h, skew, state, amber, dims)
    surf = _ret.get(key)
    if surf is None:
        base = cbconsole._cap(w, h, state, False).copy()
        bx, by, bw, bh = dims[2]
        bar = pygame.Rect(int(bx * k), int(by * k), int(bw * k), max(2, int(bh * k)))
        if amber and state in ("normal", "hover"):
            pygame.draw.rect(base, AMBER, bar, border_radius=bar.h // 2)
            pygame.draw.line(base, (255, 230, 173), (bar.x + bar.h, bar.centery),
                             (bar.right - bar.h, bar.centery))
        surf = pygame.Surface((w + skew, h), pygame.SRCALPHA)
        for y in range(h):
            dx = int(skew * (1 - y / max(1, h - 1)))
            surf.blit(base, (dx, y), (0, y, w, 1))
        if len(_ret) > 24:
            _ret.clear()
        _ret[key] = surf
    surface.blit(surf, (rect.x, rect.y))
    text = cbconsole._label(word, state, h / cbconsole.NATIVE_H, mul)
    cx = rect.x + skew // 2 + w // 2
    surface.blit(text, text.get_rect(center=(cx, rect.centery - int(k)
                                              + (int(3 * k) if state == "pressed" else 0))))


def ret(screen, surface, rect, word):
    """RETURN: the slanted cap with its lit edge."""
    slant(surface, rect, word, "normal", amber=True)
