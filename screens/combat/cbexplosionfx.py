"""One bounded burst per playback event. Only the original picture owns
the ship's visibility, the blast range and the timing of the collapse.

HD EXTENSION `battle_effects` (`core/effects`).
"""
import math
import random
from functools import lru_cache

import pygame

from core import effects

from .cbfxlight import glow, light
from . import cbdraw, cbparticles

HOT = (255, 131, 43)
ICE = (96, 189, 255)
PLASMA = (194, 120, 255)
SCALE = (.42, .62, .75, .91, 1., 1.12)
MAX_PARTICLES = 43


@lru_cache(maxsize=32)
def _spray(seed):
    rng = random.Random(seed)
    out = []
    for i in range(MAX_PARTICLES):
        a = i * 2.4 + rng.uniform(-.35, .35) + seed
        out.append((math.cos(a), math.sin(a), rng.uniform(46, 99),
                    rng.uniform(.53, 1.), rng.uniform(-6, 6)))
    return out


@lru_cache(maxsize=8)
def _front(pattern):
    """Fixed gaps and crests travel out with the wave. Sample just the
    lit arcs, in polar coordinates relative to the event's centre."""
    rng = random.Random(pattern)
    samples = []
    i = 0
    while i < 512:
        length = rng.randrange(6, 43)
        strength = rng.uniform(.24, 1.)
        offset = rng.uniform(-.07, .025)
        echo = rng.uniform(-.6, .85)
        for j in range(length):
            if i + j >= 512:
                break
            angle = (i + j) * math.tau / 512
            crest = math.sin(math.pi * j / length)
            gain = strength * crest ** .7 * (.78 + .22 * math.sin(35 * angle))
            gain *= rng.uniform(.72, 1.25)
            drift = offset + .013 * math.sin(angle * 17) + .027 * crest
            drift += rng.uniform(-.006, .006)
            samples.append((math.cos(angle), math.sin(angle), drift, min(10, round(10 * gain))))
            if j < length * echo and j % 2 == 0:
                samples.append((math.cos(angle), math.sin(angle),
                                drift - .06 * crest - .025, round(6 * gain)))
        i += length + rng.randrange(4, 33)
    return samples


@lru_cache(maxsize=96)
def _rim(r, colour, power):
    return [light(r, r, cbparticles._tint(colour, power * i / 155))
            for i in range(11)]


def _wave(surface, x, y, k, radius, colour, age, seed, fixed=False):
    # A drive blast follows its actual ring table, including the pause
    # between pulses. Let the original picture carry the later phases.
    power = round(20 * max(0., 1 - age / (.55 if fixed else .38)) ** 1.4)
    if not power or radius <= 0:
        return
    r = max(1, round(1.95 * k))
    lights = _rim(r, colour, power)
    step = max(1, round(70 / radius))
    rim = _front(seed % 8)[::step]
    radius *= k
    spread = 0 if fixed else radius
    surface.blits([(lights[i], (int(x + dx * (radius + drift * spread)) - r,
                                int(y + dy * (radius + drift * spread)) - r),
                    None, pygame.BLEND_RGB_ADD) for dx, dy, drift, i in rim if i], False)


# Plate outlines in local coordinates. Each plate has a torn end on
# the right. The opposite lip catches the cold reflection.
_PLATES = (
    ((6, 9), (57, 9), (70, 19), (54, 25), (63, 35), (45, 53), (6, 53)),
    ((5, 17), (67, 17), (54, 26), (73, 31), (65, 42), (10, 42)),
    ((9, 7), (38, 7), (68, 34), (60, 35), (57, 51), (16, 51), (9, 38)),
    ((4, 22), (26, 22), (32, 12), (59, 12), (72, 26), (55, 32),
     (65, 39), (46, 39), (41, 47), (4, 47)),
)


@lru_cache(maxsize=24)
def _plate(kind, hot, level):
    """Build the plating, inset ribs and incandescent fracture once."""
    img = pygame.Surface((80, 64), pygame.SRCALPHA)
    hull = _PLATES[kind]
    shade = (23, 30, 43)
    steel = ((82, 99, 125), (151, 174, 193), (202, 221, 239))[level]
    face = ((88, 106, 130), (114, 110, 108), (68, 83, 109), (102, 122, 135))[kind]
    face = cbparticles._tint(face, (.58, .92, 1.25)[level])
    pygame.draw.polygon(img, shade, [(x, y + 6) for x, y in hull])
    pygame.draw.polygon(img, face, hull)
    pygame.draw.lines(img, steel, False, hull[:2], 4)
    pygame.draw.line(img, (222, 236, 248), hull[0], hull[1], 1)
    pygame.draw.line(img, shade, hull[0], hull[-1], 3)
    if kind in (0, 2):
        pygame.draw.polygon(img, (45, 54, 72), [(14, 14), (35, 14), (45, 25),
                                                (45, 45), (20, 45), (14, 36)])
        pygame.draw.lines(img, steel, False, [(20, 46), (46, 46), (46, 25)], 2)
        for y in range(19, 38, 7):
            pygame.draw.line(img, face, (19, y), (33, y), 3)
    else:
        pygame.draw.rect(img, shade, (9, 28, 44, 7))
        pygame.draw.rect(img, steel, (9, 26, 41, 2))
        pygame.draw.rect(img, shade, (20, 21, 5, 21))
        pygame.draw.rect(img, steel, (19, 21, 2, 20))
    cut = hull[4:8] if kind == 3 else hull[2:5]
    for width, gain, white in ((10, .59, 0), (6, 1, 0), (2, 1, 144)):
        pygame.draw.lines(img, cbparticles._tint(hot, gain, white), False, cut, width)
    return img


@lru_cache(maxsize=256)
def _tilted(kind, hot, width, tilt):
    img = _plate(kind, hot, abs(tilt) // 4)
    if tilt < 0:
        img = pygame.transform.flip(img, False, True)
    height = max(2, round(width * (.12 + .68 * abs(tilt) / 8)))
    return pygame.transform.smoothscale(img, (width, height))


def _fragment(surface, x, y, k, p, turn, kind, hot):
    angle = turn * (p + .5)
    tilt = round(8 * math.cos(turn + p * (5 + abs(turn))))
    width = max(5, round(k * (6.2 + abs(turn) * .85)))
    img = pygame.transform.rotate(_tilted(kind, hot, width, tilt), -math.degrees(angle))
    img.set_alpha(round(255 * min(1., (1 - p) * 2.4)))
    surface.blit(img, img.get_rect(center=(round(x), round(y))),
                 special_flags=pygame.BLEND_ALPHA_SDL2)
    # The fractured edge stays on the spinning plate as its glow cools.
    d = width * .28
    glow(surface, x + d * math.cos(angle), y + d * math.sin(angle),
         max(2, round(k * 3)), cbparticles._tint(hot, round(16 * (1 - p) ** 1.5) / 16))


def _burst(surface, x, y, k, age, seed, hot, count, debris):
    flash = round(24 * max(0, 1 - age * 2.5) ** 2) / 24
    if flash:
        glow(surface, x, y, 43 * k, cbparticles._tint(hot, flash))
        glow(surface, x, y, 18 * k, cbparticles._tint(hot, flash, flash * 185))
        glow(surface, x, y, 74 * k, cbparticles._tint(hot, flash, flash * 98), 3 * k)
    for i, (dx, dy, distance, life, turn) in enumerate(_spray(seed)[:count]):
        shard = debris and i % 5 == 0
        p = age / (.85 + .15 * life if shard else life)
        if p >= 1:
            continue
        d = k * distance * (.08 + p * (1.7 - .7 * p))
        fade = 1 - p * p
        if shard:
            # Heavier fragments drift on after the bright ejecta cool.
            u, v = x + d * dx * .82, y + d * dy * .82
            _fragment(surface, u, v, k, p, turn, (seed + i) % len(_PLATES), hot)
            continue
        u, v = x + d * dx, y + d * dy
        length = min(d, k * (.8 + distance * .19 * (1 - p) ** 2))
        tail = (u - dx * length, v - dy * length)
        glow(surface, u, v, k * 4, cbparticles._tint(hot, fade))
        pygame.draw.line(surface, cbparticles._tint(hot, fade, fade * (55 + i % 3 * 54)),
                         tail, (u, v), max(1, round(k * life * .75 * fade)))


def death(surface, cam, unit, age, seed, monster=False):
    if not effects.battle() or unit is None:
        return
    x, y = cam.to_window(*cbdraw.centre(unit))
    size = SCALE[max(0, min(5, unit["size_class"]))]
    k = cam.scale * size
    _wave(surface, x, y, k, 10 + 67 * (1 - (1 - age) ** 9),
          PLASMA if monster else ICE, age, seed)
    _burst(surface, x, y, k, age, seed, ICE if monster else HOT,
           min(MAX_PARTICLES, round(38 * size)), True)


def spherical(surface, cam, centre, unit, kind, frame, frames, ring, dying=False):
    """Follow the two pulses of the detonator separately. The special
    weapons keep their source intact, so only deaths shed fragments."""
    if not effects.battle():
        return
    x, y = cam.to_window(*centre)
    size = SCALE[max(0, min(5, unit["size_class"]))]
    dying = dying or kind >= 3
    colour = (ICE, ICE, (110, 255, 144), PLASMA, PLASMA)[kind]
    if kind == 4:
        if frame < 11:
            frames = 11
        else:
            frame, frames = frame - 11, frames - 11
    age = min(1., frame / max(1, frames))
    seed = int(centre[0] + centre[1])
    radius = ring if kind >= 3 else 18 + (80 if kind == 2 else 104) * (1 - (1 - age) ** 6)
    _wave(surface, x, y, cam.scale, radius, colour, age, seed, fixed=kind >= 3)
    _burst(surface, x, y, cam.scale * size, age, seed,
           HOT if dying else colour, round(38 * size), dying)
