"""Parallax stars, phase transitions and monster disintegration.

HD EXTENSION `battle_effects` (`core/effects`).
"""
import random
from functools import lru_cache

import numpy as np
import pygame

from . import cbart
from .cbfxlight import glow


@lru_cache(maxsize=2)
def _stars(near):
    rng = random.Random(499 + near)
    return [(rng.random(), rng.random(), rng.choice(
        ((183, 212, 255), (112, 173, 255), (255, 221, 175))),
        rng.uniform(.26, .95)) for _ in range(72 if near else 165)]


def stars(surface, cam, near):
    # Sparse nearer layers avoid blending two transparent window-sized images.
    k = cam.scale
    w, h = max(1, round(640*k)), max(1, round(480*k))
    parallax = 1 if near else .5
    x0, y0, width, height = cam.area
    for u, v, colour, power in _stars(near):
        x = (w*u - cam.ox*k*parallax) % w
        y = (h*v - cam.oy*k*parallax) % h
        rgb = tuple(round(c*power) for c in colour)
        while x < width:
            py = y
            while py < height:
                px, sy = x0+x, y0+py
                glow(surface, px, sy, max(2, k*(.85 if near else .48)), rgb)
                if near and power > .83:
                    glow(surface, px, sy, k*2.7, tuple(c//5 for c in rgb))
                    glow(surface, px, sy, k*2.25, rgb, 1)
                py += h
            x += w


def phase(pic, kind, t, seed=0):
    """Render a moving cut across the ship's own alpha, in its own facing."""
    if pic is None or (kind in ("jump", "death") and t >= 1):
        return None
    if kind in ("jump", "death") and t <= 0:
        return pic
    k = cbart.hd_factor(pic)
    if k < 3:
        pic = pygame.transform.smoothscale_by(pic, 3)
        k *= 3
    out = pic.copy()
    w, h = pic.get_size()
    x = np.arange(w, dtype='f')[:, None] / w
    y = np.arange(h, dtype='f')[None, :] / h
    alpha = pygame.surfarray.pixels_alpha(out)
    rgb = pygame.surfarray.pixels3d(out)
    if kind == "outline":
        # Trace all disconnected components (ships often have detached pods).
        solid = alpha >= 128
        near = solid.copy()
        for _ in range(k):
            mask = near.copy()
            near[1:] |= mask[:-1]
            near[:-1] |= mask[1:]
            near[:, 1:] |= mask[:, :-1]
            near[:, :-1] |= mask[:, 1:]
        rgb[:] = (103, 207, 255)
        alpha[:] = (near & ~solid) * 195
        del rgb, alpha
        return cbart.painted_as(out, k)
    if kind == "cloak":
        dist = (x*.74 + y*.26 - seed/16) % 1
        power = np.maximum(0, 1-abs(dist-.5)*8)
        gain = 1-.79*t + power*.19*t
        hot = power**3*t
    else:
        bound = np.hypot(x-.5, y-.5)*1.6 if kind == "death" else x
        wave = np.sin(y*83 + seed)*.023 + np.sin(y*331)*.013
        d = bound + wave + .023*np.sin(x*68+y*119) - t*1.14 + .07
        if kind == "death":
            d += .083*np.sin(29*x+seed)*np.cos(21*y) + .038*np.sin(75*x-64*y)

        hot = np.maximum(0, 1-abs(d)*13)
        gain = np.clip(d*55+1, 0, 1)
    alpha[:] = np.clip(alpha*gain, 0, 255)
    for j,c in enumerate((90, 211, 255)):
        rgb[:,:,j] = np.minimum(255, rgb[:,:,j]+c*hot)
    del rgb, alpha
    return cbart.painted_as(out, k)


def dissipator(surface, cam, centre, radius, tick):
    """Two ripples along the local selection, never an area-of-effect radius."""
    x, y = cam.to_window(*centre)
    k = cam.scale
    for side in (-1, 1):
        for j in range(2):
            f = ((tick + j*6) % 12) / 12
            for i in range(-14, 15):
                v = i/14
                u = side*(radius - 4*f - 2*v*v)
                power = (1-v*v) * (1-abs(f*2-1))
                rgb = (round(51*power), round(33*power), round(102*power))
                glow(surface, x+u*k, y+v*radius*.53*k, k*2.7, rgb)


def damage_colour(kind, frame):
    """Keep the original three channels distinguishable against dark space.

    The wire's second number ('hull' in cbnumbers) is shield expenditure.
    """
    base = {"total": (255, 175, 71), "hull": (128, 191, 255),
            "shield": (137, 255, 130)}[kind]
    brightness = 1 - .63 * (frame / 8) ** 2
    return (5, 10, 23), tuple(round(c * brightness) for c in base)
