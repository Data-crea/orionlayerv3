"""Client-side light and sparks for Beam_SFX_ — HD EXTENSION
`battle_effects` (`core/effects`). No particle simulation:
positions are functions of the shot's seed and fractional playback tick.
A redraw, skipped frame or camera change needs no catch-up work.
"""
import math
import random
from functools import lru_cache

import pygame

from core.fxsprite import glow, light
from . import cbbeam, cbflare

LIFE = 8                         # passes of the existing firing loop


def _tint(rgb, gain, white=0):
    return tuple(min(255, round(v * gain + white)) for v in rgb)


def _colour(b, art):
    if b.get("fragment") is not None:
        ramp = cbbeam.fragment_colours(art, b["fragment"])
        if ramp:
            return ramp[10]
    return b["fx"]["c1"]


def _strand(surface, a, end, radius, rgb):
    """Overlapping light discs follow the bolt, even at a shallow angle.
    Work scales with its length, never with a diagonal's bounding box."""
    x, y = a
    dx, dy = end[0] - x, end[1] - y
    r = max(2, round(radius))
    count = max(1, math.ceil(math.hypot(dx, dy) * 2.5 / r))
    img = light(r, r, rgb)
    for i in range(count + 1):
        surface.blit(img, (round(x + dx * i / count) - r,
                           round(y + dy * i / count) - r),
                     special_flags=pygame.BLEND_RGB_ADD)


def _charge(surface, cam, b, frame, phase, colour):
    src = b["src"]
    k = cam.scale
    x, y = cam.to_window(*src)
    if frame < 3:
        # Draw inward during the original muzzle-only pass.
        strength = (0.45 + phase * .55 if frame == 0 else
                    1 - .4 * (frame - 1 + phase))
        tint = _tint(colour, strength, 10)
        glow(surface, x, y, 19 * k, tint)
        glow(surface, x, y, 22 * k, tint, 1.6 * k)
        glow(surface, x, y, 5 * k, _tint(tint, .85, 68))
        if not frame:
            for i in range(7):
                angle = i * 2.4 + phase * .35
                d = k * (1 - phase) * (8 + i)
                glow(surface, x + d * math.cos(angle), y + d * math.sin(angle),
                     k * 1.7, _tint(tint, 1, 65))


@lru_cache(maxsize=64)
def _spray(seed):
    rng = random.Random(seed)
    return [(rng.uniform(-1.85, 1.85), rng.uniform(18, 60),
             rng.uniform(.45, 1), rng.uniform(-5, 5)) for _ in range(30)]


def _sparks(surface, point, k, bearing, age, seed, colour, shield):
    x, y = point
    for i, (angle, distance, life, turn) in enumerate(_spray(seed)):
        p = age / life
        if p >= 1:
            continue
        shard = not shield and i % 5 == 0
        heading = bearing + angle * (1 if shield else 1.6)
        dx, dy = math.cos(heading), math.sin(heading)
        d = distance * k * (1 - (1 - p) ** 2)
        if shield or shard:
            d *= .75
        u, v = x + d * dx, y + d * dy
        if shard:
            from . import cbexplosionfx
            cbexplosionfx._fragment(surface, u, v, k*.54, p, turn,
                                    (i+seed) % 4, (255, 155, 70))
            continue
        hot = colour if shield or i % 3 == 0 else (255, 129, 41)
        trail = min(d, (1 - p) * k * (2.1 + distance * .17))
        tail = (u - dx * trail, v - dy * trail)
        glow(surface, u, v, k * 3, _tint(hot, 1 - p * p, 16))
        pygame.draw.line(surface, _tint(hot, 1 - p * p, 100 * (1 - p)),
                         tail, (u, v), max(1, round(k * .6 * (1 - p))))


def _ripple(surface, centre, radius, bearing, k, age):
    """Two tapered wave fronts spreading out from the lit shield face."""
    x, y = centre
    for t in (age, age - .19):
        if t < 0:
            continue
        spread = .23 + 1.65 * math.sqrt(t)
        r = radius * (.86 + t * .24)
        steps = max(4, round(r * spread / (2 * k)))
        for i in range(-steps, steps + 1):
            a = bearing + spread * i / steps
            u, v = x + math.cos(a) * r, y + math.sin(a) * r
            power = round(24 * (1 - abs(i / steps) ** 3) * (1 - age)) / 24
            glow(surface, u, v, 6 * k, _tint((28, 93, 164), power))
            glow(surface, u, v, 2 * k, _tint((105, 213, 255), power))


def _impact(surface, cam, art, ev, b, size, age):
    colour = _colour(b, art)
    cx, cy = cam.to_window(*b["dst"])
    sx, sy = cam.to_window(*b["src"])
    bearing = math.atan2(sy - cy, sx - cx)
    k = cam.scale
    seed = int(ev.get("seq") or 0)
    if b["result"] & 1 and size is not None:
        radius = cbflare.DIAMETERS[size] * .5 * k
        _ripple(surface, (cx, cy), radius, bearing, k, age)
        point = (cx + radius * .85 * math.cos(bearing),
                 cy + radius * .85 * math.sin(bearing))
        glow(surface, *point, 17 * k, _tint(colour, 1 - age, 18))
        _sparks(surface, point, k, bearing, age, seed, (99, 197, 255), True)
    if b["result"] & 2:
        flash = max(0, 1 - 2 * age)
        glow(surface, cx, cy, 25 * k, _tint(colour, flash))
        glow(surface, cx, cy, 10 * k, _tint((255, 203, 121), flash))
        _sparks(surface, (cx, cy), k, bearing, age, seed, colour, False)


def draw(surface, cam, art, firing, tick, time):
    rows = firing["rows"]
    size = firing["b"].get("flare_size")
    for c, frame in rows[tick]:
        _ev, b, _shots = firing["entries"][c]
        if frame < b["frames"]:
            _charge(surface, cam, b, frame, time - tick, _colour(b, art))
    # Repeats restart the same entry at frame zero. The first hit's
    # distance from that row already includes fast mode and multi-bolts.
    for c, hit in enumerate(firing["hits"]):
        ev, b, _shots = firing["entries"][c]
        if hit > tick or not b["result"] & 3:
            continue
        if b.get("specials", 0) & 0x80:
            first = next(i for i, row in enumerate(rows) if (c, 0) in row)
            offset = hit - first
            for i in range(tick - offset, first, -1):
                if (c, 0) in rows[i]:
                    hit = i + offset
                    break
        if tick - hit < LIFE:
            _impact(surface, cam, art, ev, b, size, (time - hit) / LIFE)
