"""The battle console's buttons — ASTRA EXTENSION, 20 Dec 2026.

Astra painted the target (`astra_tools/pilot/gefechtsrahmen/ziel/`, its
`beschreibung.md` is the specification): a brushed-steel console laid over the
battle as the player's `frames/combat.png` (`core.frameslot`, a code-laid
screen since this change), with the eight button openings cut out. This
module draws what sits in those openings: a domed silver cap in four
states, as the description gives them. It runs only while the frame is
drawn (`frameslot.active("combat")`); without a frame the panel keeps its
HUD buttons. Rect, hotkey and hit test are the panel's, unchanged.

Numbers are Astra's for a 511 x 86 opening at 3840 x 2160, scaled by the
opening's height / 86.
"""

import pygame

from core import astragfx, lang, mouse


NATIVE_H = 86.0

#: the dome's colours top to bottom, as (local y of 86, RGB)
NORMAL = ((0, (150, 152, 164)), (10, (175, 175, 186)), (20, (250, 248, 255)),
          (30, (190, 190, 203)), (43, (144, 148, 162)), (55, (119, 127, 144)),
          (67, (94, 109, 129)), (75, (89, 113, 137)), (86, (60, 74, 96)))
INK = {"normal": (16, 21, 32), "hover": (16, 21, 32),
       "pressed": (239, 250, 255), "active": (239, 250, 255),
       "disabled": (160, 169, 181)}
AMBER = (255, 172, 69)
HOVER_RIM = (128, 218, 255)
PRESSED_EDGE = (81, 149, 177)

_caps = {}


def _stops(state):
    if state == "hover":
        return tuple((y, tuple(min(255, c + d) for c, d in zip(rgb, (0, 10, 18))))
                     for y, rgb in NORMAL)
    if state in ("pressed", "active"):
        return tuple((y, tuple(int(c * 0.52) for c in rgb)) for y, rgb in NORMAL)
    if state == "disabled":
        return tuple((y, (lum, lum, lum + 2)) for y, lum in (
            (0, 30), (10, 44), (20, 50), (30, 44), (43, 38), (55, 34),
            (67, 30), (75, 28), (86, 22)))
    return NORMAL


def _gradient(w, h, stops):
    """A w x h surface, the stops interpolated down the height."""
    col = pygame.Surface((1, h))
    for y in range(h):
        t = y * NATIVE_H / h
        for (y0, c0), (y1, c1) in zip(stops, stops[1:]):
            if t <= y1:
                f = 0.0 if y1 == y0 else (t - y0) / (y1 - y0)
                col.set_at((0, y), tuple(int(a + (b - a) * f)
                                         for a, b in zip(c0, c1)))
                break
        else:
            col.set_at((0, y), stops[-1][1])
    seed = 12345                     # brushed steel: a fixed grain per row
    for y in range(h):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        d = (seed >> 16) % 9 - 4
        r, g, b, _a = col.get_at((0, y))
        col.set_at((0, y), (max(0, min(255, r + d)), max(0, min(255, g + d)),
                            max(0, min(255, b + d))))
    return pygame.transform.scale(col, (w, h))


def _round_mask(surf, radius):
    mask = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(),
                     border_radius=radius)
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)


def _grip(surf, x, y, w, h, k):
    """A ribbed handle: vertical grooves on a dark ground."""
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surf, (118, 126, 140), (x, y, w, h),
                     border_radius=max(1, int(3 * k)))
    step = max(2, int(round(3 * k)))
    for gx in range(x + step, x + w - 1, step):
        pygame.draw.line(surf, (200, 208, 220), (gx, y + 3), (gx, y + h - 4))
        pygame.draw.line(surf, (60, 68, 82), (gx + 1, y + 3), (gx + 1, y + h - 4))
    pygame.draw.rect(surf, (28, 33, 44), (x, y, w, h),
                     max(1, int(k)), border_radius=max(1, int(3 * k)))


def _cap(w, h, state, done_lit):
    key = (w, h, state, done_lit)
    if key in _caps:
        return _caps[key]
    k = h / NATIVE_H
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    rim = max(1, int(round(1.5 * k)))
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.rect(surf, (16, 20, 28), surf.get_rect(),
                     border_radius=int(7 * k) + 1)
    pygame.draw.rect(surf, (95, 108, 125), surf.get_rect(), rim,
                     border_radius=int(7 * k) + 1)
    inset = max(2, int(round(3 * k)))
    cap = pygame.Rect(inset, inset, w - 2 * inset, h - 2 * inset)
    dome = pygame.Surface(cap.size, pygame.SRCALPHA)
    dome.blit(_gradient(cap.w, cap.h, _stops(state)), (0, 0))
    _round_mask(dome, int(9 * k))
    surf.blit(dome, cap)
    if state != "disabled":                      # the lit edge on the dome
        pygame.draw.line(surf, (255, 255, 255, 120 if state == "normal" else 60),
                         (cap.x + int(10 * k), cap.y + 1),
                         (cap.right - int(10 * k), cap.y + 1))
    if state == "pressed" or state == "active":
        off = max(1, int(round(4 * k)))
        pygame.draw.line(surf, PRESSED_EDGE, (cap.x + (cap.w - int(341 * k)) // 2,
                                              cap.bottom - off),
                         (cap.x + (cap.w + int(341 * k)) // 2, cap.bottom - off),
                         off)
    if state == "hover":
        m = max(2, int(round(3 * k)))
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surf, HOVER_RIM, cap.inflate(-2 * m, -2 * m),
                         max(1, int(round(2 * k))), border_radius=int(7 * k))
    gw, gh, gm = int(16 * k), int(51 * k), int(7 * k)
    gy = (h - gh) // 2
    _grip(surf, gm, gy, gw, gh, k)
    _grip(surf, w - gm - gw, gy, gw, gh, k)
    if done_lit and state == "normal":
        lw, lh = int(341 * k), max(2, int(round(4 * k)))
        lx, ly = (w - lw) // 2, int(74 * k)
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surf, AMBER, (lx, ly, lw, lh), border_radius=lh // 2)
        pygame.draw.line(surf, (255, 230, 173), (lx + lh, ly + lh // 2),
                         (lx + lw - lh, ly + lh // 2))
    _caps[key] = surf
    return surf


_font = astragfx.font


def _label(word, state, k, mul=1.0):
    px = max(8, int(round(35 * k * mul)))
    word = lang.tr(word)       # drawn glyph by glyph
    font, ink = _font(px), INK[state]
    track = 3 * k if state != "disabled" else 0
    glyphs = [font.render(c, True, ink) for c in word]
    width = int(sum(g.get_width() for g in glyphs) + track * (len(glyphs) - 1))
    up = max((astragfx.rise(g, font) for g in glyphs), default=0)
    out = pygame.Surface((width + 6, font.get_height() + 6 + 2 * up),
                         pygame.SRCALPHA)    # room for an umlaut, centred
    bold = 1 if state != "disabled" and k > 0.6 else 0
    for dx, dy in ((0, 0),) if not bold else \
            ((-bold, 0), (bold, 0), (0, -bold), (0, bold), (0, 0)):
        x = 3.0
        for g in glyphs:
            out.blit(g, (int(x) + dx, 3 + up + dy - astragfx.rise(g, font)))
            x += g.get_width() + track
    return out


def draw_cap(surface, rect, state, word, key=None, mul=1.0, arrow=None):
    """One button: `state` is the panel's own (normal, active, disabled);
    the pointer makes it hover or pressed. `mul` scales the word (the Fleets
    screen's 49 px on 134 against the battle's 35 on 86); `arrow` "left" or
    "right" draws Astra's arrow instead of a word."""
    rect = pygame.Rect(rect)
    if rect.w < 20 or rect.h < 12:
        return
    if state == "normal" and rect.collidepoint(mouse.pos()):
        state = "pressed" if pygame.mouse.get_pressed()[0] else "hover"
    surface.blit(_cap(rect.w, rect.h, state, key == "done"), rect)
    k = rect.h / NATIVE_H
    if arrow:
        _arrow_glyph(surface, rect, state, arrow)
        return
    text = _label(word, state, k, mul)
    dy = int(round(3 * k)) if state == "pressed" else 0
    surface.blit(text, text.get_rect(center=(rect.centerx,
                                             rect.centery + dy - int(k))))


# ---------------------------------------------------------------- glass
#: the window glass: smooth, as Astra painted it (beschreibung.md "Anzeigen")
GLASS = {"screen": ((9, 21, 39), (1, 3, 8)), "map": ((6, 13, 38), (2, 4, 33))}
HEAD = ((25, 38, 54), (7, 15, 25))
_glass = {}


_vgrad = astragfx.vgrad


def glass(surface, rect, kind="screen"):
    """A window's inside: the vertical glass gradient and a few soft stars
    (fixed positions, so nothing flickers)."""
    rect = pygame.Rect(rect)
    if rect.w < 4 or rect.h < 4:
        return
    key = (rect.w, rect.h, kind)
    surf = _glass.get(key)
    if surf is None:
        top, bottom = GLASS[kind]
        surf = _vgrad(rect.w, rect.h, top, bottom)
        seed = 7919 + rect.w * 31 + rect.h
        for _ in range(max(6, rect.w * rect.h // 9000)):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            x = (seed >> 8) % rect.w
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            y = (seed >> 8) % rect.h
            lum = 90 + (seed >> 5) % 120
            r = 1 + ((seed >> 3) % 7 == 0)
            pygame.draw.circle(surf, (lum, lum, min(255, lum + 25)), (x, y), r)
        _glass.clear() if len(_glass) > 24 else None
        _glass[key] = surf
    surface.blit(surf, rect)


def head(surface, rect):
    """A title bar: dark gradient, a light and a dark rule under it."""
    rect = pygame.Rect(rect)
    if rect.w < 4 or rect.h < 4:
        return
    key = (rect.w, rect.h, "head")
    surf = _glass.get(key)
    if surf is None:
        surf = _vgrad(rect.w, rect.h, *HEAD)
        pygame.draw.line(surf, (81, 98, 119), (0, rect.h - 2), (rect.w, rect.h - 2))
        pygame.draw.line(surf, (5, 11, 16), (0, rect.h - 1), (rect.w, rect.h - 1))
        _glass[key] = surf
    surface.blit(surf, rect)


def tab(surface, rect, word, active):
    """WEAPONS / SPECIALS: deep-blue glass with a cyan rule when active,
    dark and quiet otherwise."""
    rect = pygame.Rect(rect)
    if rect.w < 20 or rect.h < 10:
        return
    k = rect.h / 42.0
    key = (rect.w, rect.h, active, "tab")
    surf = _glass.get(key)
    if surf is None:
        surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        top, bottom = ((14, 52, 96), (6, 22, 52)) if active else \
            ((20, 24, 30), (8, 10, 14))
        body = pygame.Surface(rect.size, pygame.SRCALPHA)
        body.blit(_vgrad(rect.w, rect.h, top, bottom), (0, 0))
        _round_mask(body, max(3, int(7 * k)))
        surf.blit(body, (0, 0))
        # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
        pygame.draw.rect(surf, (74, 90, 110) if active else (52, 60, 72),
                         surf.get_rect(), max(1, int(round(1.5 * k))),
                         border_radius=max(3, int(7 * k)))
        if active:
            ly = rect.h - max(2, int(round(2 * k))) - 1
            pygame.draw.line(surf, (82, 225, 255), (int(8 * k), ly),
                             (rect.w - int(8 * k), ly), max(2, int(round(2 * k))))
        _glass[key] = surf
    surface.blit(surf, rect)
    px = max(8, int(round(28 * k)))
    word = lang.tr(word)       # drawn glyph by glyph
    font = _font(px)
    ink = (215, 246, 255) if active else (158, 171, 188)
    track = 2 * k
    glyphs = [font.render(c, True, ink) for c in word]
    width = int(sum(g.get_width() for g in glyphs) + track * (len(glyphs) - 1))
    x = rect.centerx - width // 2
    y = rect.centery - font.get_height() // 2 - int(k)
    for g in glyphs:
        at = y - astragfx.rise(g, font)
        surface.blit(g, (int(x), at))
        if active:                           # a little weight, as the target
            surface.blit(g, (int(x) + 1, at))
        x += g.get_width() + track


def _arrow_glyph(surface, rect, state, side):
    """Astra's arrow: (139,34) (97,34) (48,64) (97,94) (139,94) (93,64) on a
    192 x 128 button, mirrored for the right one."""
    pts = [(139, 34), (97, 34), (48, 64), (97, 94), (139, 94), (93, 64)]
    f = rect.h / 128.0
    ox = (rect.w - 192 * f) / 2
    out = []
    for x, y in pts:
        if side == "right":
            x = 192 - x
        out.append((rect.x + ox + x * f, rect.y + y * f))
    # LOOK EXCEPTION frame: the painted frame's own glass, bevel and cap colours, drawn only while the frame is active
    pygame.draw.polygon(surface, INK[state], out)


def text_at(surface, rect, word, px, ink, track=0.0, bold=0, dy=0):
    """A word centred in `rect`, letter-spaced, optionally thickened."""
    word = lang.tr(word)       # drawn glyph by glyph
    font = _font(max(8, int(px)))
    glyphs = [font.render(c, True, ink) for c in word]
    width = int(sum(g.get_width() for g in glyphs) + track * (len(glyphs) - 1))
    x = rect.centerx - width / 2.0
    y = rect.centery - font.get_height() // 2 + dy
    for g in glyphs:
        for d in range(bold + 1):
            surface.blit(g, (int(x) + d, y - astragfx.rise(g, font)))
        x += g.get_width() + track
