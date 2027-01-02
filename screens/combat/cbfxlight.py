"""Tint before scaling. Multiplying a full-sized flash per colour step
is much more expensive than scaling a small pre-coloured light.

HD EXTENSION `battle_effects` (`core/effects`).
"""
from functools import lru_cache

import pygame

from core import fxsprite


@lru_cache(maxsize=256)
def light(rx, ry, colour):
    base = fxsprite.light(7, 7, colour)
    return pygame.transform.smoothscale(base, (2 * rx + 1, 2 * ry + 1))


def glow(surface, x, y, radius, colour, height=None):
    rx = max(1, round(radius))
    ry = max(1, round(height)) if height is not None else rx
    surface.blit(light(rx, ry, colour), (round(x) - rx, round(y) - ry),
                 special_flags=pygame.BLEND_RGB_ADD)
