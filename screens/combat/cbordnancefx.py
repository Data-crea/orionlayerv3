"""Ordnance light, in the coordinates and time of the displayed flight.
Draw under the original stacks and labels. No paths survive a snapshot.

HD EXTENSION `battle_effects` (`core/effects`).
"""
import math
from functools import lru_cache

import pygame

from core import effects

from .cbfxlight import glow, light
from . import cbdraw, cbflare, cbparticles

MAX_PLUMES = 72
MAX_TRAILS = 24
# CMBTMISL facing zero points right, four points up.
HEADINGS = tuple((math.cos(i * math.pi / 8), -math.sin(i * math.pi / 8))
                 for i in range(16))
EXHAUST = {14: (255, 156, 62), 15: (90, 197, 255), 16: (255, 100, 60),
           17: (255, 100, 60), 18: (98, 255, 98), 19: (255, 75, 38),
           20: (255, 152, 40), 40: (255, 152, 40)}


@lru_cache(maxsize=64)
def _wake(k, colour, large):
    """Samples from the nozzle back. The hot filament cools before the
    diffuse cone. Keep the small discs even for diagonal paths."""
    out = []
    for i in range(20):
        f = i / 20
        d = f * (43 if large else 32)
        r = max(1, round(k * (5 + f * 2) * (1.35 if large else 1)))
        tint = cbparticles._tint(colour, .48 * (1 - f) ** 2)
        out.append((d, r, light(r, r, tint)))
        if i < 13:
            r = max(1, round(k * (2.6 - f)))
            tint = cbparticles._tint(colour, .8 - f, 112 * (1 - f) ** 3)
            out.append((d, r, light(r, r, tint)))
    return out


def draw(surface, cam, ordnance, anim, now):
    if not effects.battle() or not ordnance:
        return
    moves = {}
    start = now
    if anim and anim[0]["kind"] == "flight":
        ev, start, _duration = anim
        moves = {mv["index"]: mv for mv in ev["_flight"]["moves"]}
    k = cam.scale
    bounds = surface.get_clip().inflate(round(120 * k), round(120 * k))
    visible = []
    for m in ordnance.get("missiles", ()):
        kind = m["type"]
        if kind not in cbdraw.MISSILE_TYPE:
            continue
        x, y = cam.to_window(m["x"], m["y"])
        if not bounds.collidepoint(x, y):
            continue
        visible.append((m, x, y))
    # Prefer flying stacks. Spread the long wakes across the fleet,
    # even when records are ordered by owner or squadron.
    if len(visible) > MAX_TRAILS:
        visible.sort(key=lambda item: item[0]["index"] not in moves)
    moving = sum(m["index"] in moves for m, _, _ in visible)
    stride = max(1, math.ceil(min(MAX_PLUMES, moving) / MAX_TRAILS))
    for i, (m, x, y) in enumerate(visible):
        kind = m["type"]
        mv = moves.get(m["index"])
        dx, dy = HEADINGS[m["facing_dir"] & 15]
        large = kind in cbdraw.TORPEDOES
        colour = EXHAUST[kind]
        if mv and "record" in mv:
            pulse = max(0, 1 - (now - start) / .105)
            if pulse:
                a, b = cam.to_window(*mv["from"])
                glow(surface, a, b, 23 * k, cbparticles._tint(colour, pulse))
                glow(surface, a, b, 29 * k, cbparticles._tint(colour, pulse, 70 * pulse), 2 * k)
                glow(surface, a, b, 9 * k, cbparticles._tint(colour, pulse, 150 * pulse))
        if i >= MAX_PLUMES:
            continue
        tail = 13 if large else 6
        u, v = x - dx * tail * k, y - dy * tail * k
        if not mv or (m["x"], m["y"]) == mv["to"]:
            glow(surface, u, v, k * (10 if large else 6),
                 cbparticles._tint(colour, .65))
            continue
        glow(surface, u, v, k * (16 if large else 9), colour)
        if i % stride:
            continue
        # A new launch has no tail behind the firing ship.
        length = math.hypot(m["x"] - mv["from"][0], m["y"] - mv["from"][1]) - tail
        for d, r, img in _wake(k, colour, large):
            if d > length:
                break
            surface.blit(img, (round(u - dx * d * k) - r, round(v - dy * d * k) - r),
                         special_flags=pygame.BLEND_RGB_ADD)


def hit(surface, cam, player, ev, age):
    """A shield can hold, leak, or be absent. Only positive damage counts."""
    if not effects.battle() or ev.get("anti_missile") or not ev.get("target"):
        return
    if ev.get("absorbed", 0) <= 0 and ev.get("past_shields", 0) <= 0:
        return
    target = player.unit(ev["target"])
    if target is None or ev.get("type") not in cbdraw.MISSILE_TYPE:
        return
    at = cbdraw.centre(target)
    m = next((m for m in (player.ordnance or {}).get("missiles", ())
              if m["index"] == ev["missile"]), None)
    if m:
        dx, dy = m["x"] - at[0], m["y"] - at[1]
        if not dx and not dy:
            hx, hy = HEADINGS[m["facing_dir"] & 15]
            dx, dy = -hx, -hy
    else:
        source = player.unit(ev.get("source", -1))
        sx, sy = cbdraw.centre(source) if source else at
        dx, dy = sx - at[0], sy - at[1]
    bearing = math.atan2(dy, dx)
    k = cam.scale
    x, y = cam.to_window(*at)
    seed = int(ev.get("seq", 0))
    if ev.get("absorbed", 0) > 0:
        size = cbflare.SHIP_SIZE.get(target["size_class"], 1)
        radius = cbflare.DIAMETERS[size] * .5 * k
        cbparticles._ripple(surface, (x, y), radius, bearing, k, age)
        point = (x + .85 * radius * math.cos(bearing),
                 y + .85 * radius * math.sin(bearing))
        blue = (99, 197, 255)
        glow(surface, *point, 23 * k, cbparticles._tint(blue, 1 - age))
        cbparticles._sparks(surface, point, k, bearing, age, seed, blue, True)
    if ev.get("past_shields", 0) > 0:
        hot = EXHAUST[ev["type"]]
        flash = max(0, 1 - age * 1.65)
        glow(surface, x, y, 34 * k, cbparticles._tint(hot, flash))
        glow(surface, x, y, 14 * k, cbparticles._tint((255, 211, 140), flash))
        glow(surface, x, y, 42 * k, cbparticles._tint(hot, flash, flash * 90), 2 * k)
        cbparticles._sparks(surface, (x, y), k, bearing, age, seed, hot, False)
