"""Quiet activity on the HD city's roofs and connecting roads — 
HD EXTENSION `colony_life` (`core/effects`).

Only small patches change. The city's hit masks cut the building silhouettes
out of each patch, so a car disappears behind a tower and even the light
around a beacon leaves every hover pixel alone.
"""
import math
from functools import lru_cache

import pygame

from core import effects, planetspin
from core.fxsprite import glow
from . import colcity, colgeom

INDUSTRY = (7, 12, 32, 33, 34, 36)
ROADS = 14                       # roads with traffic, CARS on each
CARS = 2
REFRESH = 1 / 12                 # idle only, on the planet animation clock


def still(screen):
    due = getattr(screen, "_city_due", None)
    return not effects.colony() or due is None or planetspin.now() < due


@lru_cache(maxsize=4)
def _layout(size, buildings, grid):
    """The occupied pixels, the tallest roof points and the road endpoints,
    local to the panel. Discard together when its size or artwork changes."""
    w, h = size
    k = min(w / colcity.REF_W, h / colcity.REF_H)
    blocked = pygame.Mask(size)
    vents, lamps = [], []
    for x, y, mask, bid in buildings:
        blocked.draw(mask, (x, y))
        if bid in colcity.ORBITAL or bid == colcity.HOUSE_HIT:
            continue
        parts = mask.get_bounding_rects()
        if not parts:
            continue
        main = max(parts, key=lambda r: r.w * r.h)
        # One point on the top row, even on an asymmetric painted roof.
        top = next(i for i in range(main.left, main.right)
                   if mask.get_at((i, main.top)))
        point = (x + top, y + main.top)
        if bid in INDUSTRY and len(vents) < 3:
            vents.append(point)
        elif len(lamps) < 7:
            lamps.append(point)

    spots = colcity._spots()
    used = set(colcity._stands({"grid": grid}, spots))

    def foot(i):
        x, y = spots[i][:2]
        return (w / 2 + (x - colcity.CENTRE_X) * k,
                h + (y - colcity.REF_H) * k)

    pairs = sorted(colcity.road_pairs(spots, used))
    # spread over the whole town, not the first roads of the list
    step = max(1.0, len(pairs) / ROADS)
    lanes = [(foot(a), foot(b)) for a, b in
             (pairs[int(i * step)] for i in range(min(ROADS, len(pairs))))]
    return k, blocked, vents, lamps, lanes


@lru_cache(maxsize=48)
def _mist(r):
    puff = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
    for i in range(r, 0, -1):
        alpha = round(142 * (1 - i / (r + 1)) ** 1.5)
        pygame.draw.circle(puff, (213, 227, 233, alpha), (r, r), i)
    return puff


def _steam(patch, k, seconds):
    """A loose column. Each wisp broadens and dissolves on the same breeze."""
    for i in range(9):
        t = (seconds / 4.7 + i / 9) % 1
        x = patch.get_width() / 2 + k * (32 * t ** 1.5 + 6 * math.sin(
            7 * t + seconds * 1.4) * t)
        y = patch.get_height() - k * (12 + 96 * t)
        puff = _mist(max(2, round(k * (10 + 34 * t))))
        puff.set_alpha(round(225 * (1 - t) ** 1.15))
        patch.blit(puff, puff.get_rect(center=(round(x), round(y))))


def _car(patch, k, direction, fade):
    """A low body with a warm tail light and a cool leading lamp."""
    x, y = patch.get_rect().center
    dx, dy = direction
    a = (x - dx * 8 * k, y - dy * 8 * k)
    b = (x + dx * 8 * k, y + dy * 8 * k)
    radius = max(2, round(9 * k))
    for r in range(radius, 0, -1):
        alpha = round(90 * (1 - r / (radius + 1)))
        pygame.draw.circle(patch, (166, 223, 255, alpha), b, r)
    pygame.draw.line(patch, (15, 27, 38), a, b, max(2, round(9 * k)))
    pygame.draw.line(patch, (126, 158, 177), a, b, max(1, round(5 * k)))
    for point, tint in ((a, (255, 139, 65)), (b, (202, 241, 255))):
        pygame.draw.circle(patch, tint, point, max(1, round(3.2 * k)))
    patch.set_alpha(round(255 * fade))


def draw(surface, screen, rect, placement):
    from . import collist
    if not effects.colony() or not colcity._hits or not rect or not placement:
        return None
    local = tuple((r.x - rect.x, r.y - rect.y, mask, bid)
                  for r, mask, bid in colcity._hits)
    k, blocked, vents, lamps, lanes = _layout(
        rect.size, local, tuple(map(tuple, placement["grid"])))
    if not (lamps or vents or lanes):
        return None

    # Leave the foot (troops, message and stacked actions) and the actual
    # list geometry clear, even with a moved box or an enlarged font.
    safe = rect.inflate(-6, -6)
    safe.height = max(0, round(safe.h * .78))
    avoid = list(colgeom.buttons(screen.layout, screen.box_screen_rect(
        colgeom.SURFACE_REGION[0])).values())
    if screen.list_count:
        avoid.append(collist._parts(screen)[0])
        if getattr(screen, "list_open", False):
            avoid.append(collist.geometry(screen, screen.list_count)[0])

    def put(patch, centre, additive=False):
        at = patch.get_rect(center=centre)
        dest = at.move(rect.topleft)
        if not safe.contains(dest) or dest.collidelist(avoid) >= 0:
            return
        blocked.to_surface(patch, dest=(-at.x, -at.y),
                           setcolor=(0, 0, 0, 0), unsetcolor=None)
        flags = pygame.BLEND_RGB_ADD if additive else 0
        surface.blit(patch, dest, special_flags=flags)

    now = planetspin.now()
    for i, (x, y) in enumerate(vents):
        side = max(4, round(k * 160))
        patch = pygame.Surface((side, side), pygame.SRCALPHA)
        _steam(patch, k, now + i * 2.3)
        put(patch, (x, y - side // 2 + round(k * 12)))
    for i, (x, y) in enumerate(lamps):
        phase = (now / (3.4 + i * .29) + i * .382) % 1
        if phase < .38:
            strength = math.sin(phase * math.pi / .38) ** 2
            tint = (96, 213, 255) if i % 2 else (255, 173, 65)
            rgb = tuple(round(v * strength) for v in tint)
            r = max(3, round(19 * k))
            patch = pygame.Surface((2 * r + 1, 2 * r + 1))
            glow(patch, r, r, r, rgb)
            glow(patch, r, r, .31 * r, rgb)
            put(patch, (x, y - max(1, round(2 * k))), True)
    for i, (a, b) in enumerate(lanes):
        for n in range(CARS):
            # the second car drives the other way, half a cycle apart
            phase = (now / (6.2 + i % 6 * .37) + .37 * i + n * .5) % 1
            if phase >= .72:
                continue
            p, q = (b, a) if (i + n) % 2 else (a, b)
            t = phase / .72
            dx, dy = q[0] - p[0], q[1] - p[1]
            length = math.hypot(dx, dy)
            # each direction keeps to its own side of the road
            off = 4 * k / length
            pos = (round(p[0] + dx * (.26 + .48 * t) - dy * off),
                   round(p[1] + dy * (.26 + .48 * t) + dx * off))
            side = max(8, round(36 * k))
            patch = pygame.Surface((side, side), pygame.SRCALPHA)
            _car(patch, k, (dx / length, dy / length),
                 min(1, 6 * t, 6 * (1 - t)))
            put(patch, pos)
    return now + REFRESH
