"""Small procedural lights for additive blits, in window pixels.

HD EXTENSION `battle_effects` (`core/effects`).
"""
from functools import lru_cache

import numpy as np
import pygame


@lru_cache(maxsize=1)
def _falloff():
    axis = np.linspace(-1, 1, 81, dtype=np.float32) ** 2
    weight = np.maximum(0, 1 - np.sqrt(axis[:, None] + axis)) ** 2
    grey = (weight * 255).astype(np.uint8)
    return pygame.surfarray.make_surface(np.stack((grey, grey, grey), axis=2))


@lru_cache(maxsize=32)
def _disc(rx, ry):
    return pygame.transform.smoothscale(_falloff(), (2 * rx + 1, 2 * ry + 1))


@lru_cache(maxsize=256)
def light(rx, ry, colour):
    img = _disc(rx, ry).copy()
    img.fill(colour, special_flags=pygame.BLEND_RGB_MULT)
    return img


def glow(surface, x, y, radius, colour, height=None):
    rx = max(1, round(radius))
    ry = max(1, round(height)) if height is not None else rx
    surface.blit(light(rx, ry, colour), (round(x) - rx, round(y) - ry),
                 special_flags=pygame.BLEND_RGB_ADD)
