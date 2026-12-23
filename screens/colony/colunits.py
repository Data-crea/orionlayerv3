"""The units stationed in the colony, at the screen's foot.

Split from `coldraw` at the seam of the surface panel's own strip
(decision 6); TRANSCRIPTION `unit_figures` and HD EXTENSION
`unit_figures_boost`, named where they happen.
"""
import pygame

from core.hestrings import printf
from core.hud import text as hudtext
from core import nativedraw as nd
from core import nativeview as nat

from . import colart
from . import colconsole
from . import coldraw


#: `Military_Anim_` (colony.cpp:1308-1328): marines (0) are figure 1, or 2
#: with Powered Armor (application 144); armour (1) is 3, or 4 with
#: Battleoids (24); a figure is RACEICON race * 13 + figure + 6.
MILITARY_FIGURES = {0: (1, 2, 144), 1: (3, 4, 24)}
RESEARCHED = 3


def unit_layout(counts):
    """`Do_Colony_Info_Military_Stuff_For_` (colony_main.cpp:1193-1290),
    both kinds in order: [(kind, slot, count)] — a figure at native
    x = slot * 30 on the screen's foot (:1222, :1239), and `count` printed
    at x = (slot + 1) * step beside it (or None, :1248). Eight units or
    fewer are drawn one figure each; more, and each kind is one figure and
    its count (`E 0x7C`), the next kind three slots on. Returns (figures,
    step).

    The step is 30 in both cases (WO 427): the squished branch sets
    `step_squish = 0` before the count and the click field (:1233)."""
    total = max(1, sum(counts))
    step = max(1, 260 // total)
    squish = 30 - step if step < 30 else 0
    out, start = [], 0
    for kind, n in enumerate(counts):
        if n <= 0:
            continue
        if squish == 0:
            for k in range(n):
                out.append((kind, start + k, None))
            start += n
        else:
            out.append((kind, start, n))
            start += 3
    return out, 30


def draw(surface, screen, view, words, state=None):
    """TRANSCRIPTION `unit_figures` (work order 226 G, Data's decision 6):
    the units at the screen's foot as the original draws them — the
    owner's race's figures (`Military_Anim_`), on the bottom edge, the
    count `E 0x7C` beside a lone figure (`unit_layout`)."""
    counts = view.units()
    figures, step = unit_layout(counts)
    # what the drawing covers per kind, the click's rects (decision 5): a
    # click there is the game's military field for that kind, which opens
    # its troop popup (colony.cpp:2007-2013, open fix 98)
    screen.unit_hits = []
    if not figures:
        return
    art = colart.load()
    owner = int(view.colony.owner)
    race = coldraw.race_of(state, owner) if state is not None else 0
    apps = _tech_apps(state, int(getattr(state, "player_num", 0) or 0)) \
        if state is not None else ()
    draws, texts = [], []
    for kind, slot, count in figures:
        plain, better, app = MILITARY_FIGURES[kind]
        fig = better if len(apps) > app and apps[app] == RESEARCHED else plain
        pic = art.sprite(f"military_{race}_{fig}", view.colony.climate,
                         coldraw.bg_type(view)) if art.available else None
        # HD EXTENSION `unit_figures_boost` (Data, 15 November 2026: the
        # units drowned in grass and flowers): UNIT_BOOST times larger,
        # spaced by the same factor, UNIT_LIFT native px off the frame,
        # on a plate with a shadow each (`_unit_plate`).
        x_native = UNIT_PAD + slot * 30 * UNIT_BOOST
        x, foot = nd.point(screen.layout, x_native, nat.NATIVE_H - UNIT_LIFT)
        big = nd.magnified(pic, screen.layout) if pic is not None else None
        if big is not None:
            big = pygame.transform.smoothscale(
                big, (int(big.get_width() * UNIT_BOOST),
                      int(big.get_height() * UNIT_BOOST)))
        top = foot - (big.get_height() if big is not None else
                      int(round(12 * UNIT_BOOST
                                * nd.native_scale(screen.layout))))
        if big is not None:
            draws.append((big, x, top))
        # a lone figure with its count spans the original's three slots
        # (colony_main.cpp:1208, :1217-1224), a figure of a row one
        span = nd.point(screen.layout, x_native + step * UNIT_BOOST * (
            3 if count is not None else 1), nat.NATIVE_H)[0] - x
        hit = pygame.Rect(x, top, max(span, big.get_width() if big is not None
                                      else 0), foot - top)
        known = next((h for h in screen.unit_hits if h[0] == kind), None)
        if known is None:
            screen.unit_hits.append((kind, hit, slot * step))
        else:
            known[1].union_ip(hit)
        if count is not None:
            # HD EXTENSION `unit_count_on_plate`: the count stands beside
            # its boosted figure and belongs to the plate, so it stays
            # inside the box (the native x put it over the edge)
            fmt = words.e(0x7C) or "x %d"
            surf = screen.style.render_text(
                printf(fmt, count), coldraw.font(screen.layout, "value"),
                hudtext.colour("value"))
            cx = x + (big.get_width() if big is not None else 0) \
                + int(3 * nd.native_scale(screen.layout))
            texts.append((surf, cx, foot - (foot - top + surf.get_height()) // 2))
    draws += texts                       # the plate holds figures and counts
    if draws:
        _plate(surface, screen, draws, hudtext)
    for big, x, top in draws:
        surface.blit(big, (x, top))


#: the stationed units' size factor, their lift off the frame (native px)
UNIT_BOOST = 1.275
UNIT_LIFT = 14
UNIT_PAD = 16


def _plate(surface, screen, draws, hudtext):
    """A dark, soft plate under the units and one shadow each, so they read
    against grass, flowers and rock alike."""
    scale = nd.native_scale(screen.layout)
    box = draws[0][0].get_rect(topleft=draws[0][1:])
    for big, x, top in draws[1:]:
        box.union_ip(big.get_rect(topleft=(x, top)))
    pad = int(10 * scale)
    plate = box.inflate(2 * pad, 2 * pad)
    plate.bottom = box.bottom + int(7 * scale)      # inside the frame
    if colconsole.active():             # ASTRA EXTENSION: Astra's frame
        colconsole.unit_glass(surface, screen, plate)
    else:
        layer = pygame.Surface(plate.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (6, 10, 16, 150), layer.get_rect(),
                         border_radius=int(12 * scale))
        pygame.draw.rect(layer, (255, 168, 60, 70), layer.get_rect(), width=1,
                         border_radius=int(12 * scale))
        surface.blit(layer, plate.topleft)
    for big, x, top in draws:
        w = big.get_width()
        h = max(4, int(big.get_height() * 0.16))
        sh = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 170), sh.get_rect())
        surface.blit(sh, (x, top + big.get_height() - h // 2))


def _tech_apps(state, player):
    from core.structs import player as player_struct
    raws = getattr(state, "player_raw", None) or []
    if not 0 <= player < len(raws):
        return ()
    return list(player_struct.parse(raws[player]).tech_applications)
