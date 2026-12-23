"""The galaxy map's styles — HD EXTENSION `map_style` (Data, 23 December 2026).

Five looks for the map alone: the picture behind it, the point stars, the
star icons, the black hole and the twelve nebulae. MOO2 has one. "current"
is the map as it was, with the player's mods.

A style is a folder in the player's OrionLayer folder, never in this tree
(no picture is in git)::

    map_styles/<n>/backgrounds/galaxy_map.png
    map_styles/<n>/stars/<class>/<step>.png
    map_styles/<n>/galaxy_map/black_hole.png
    map_styles/<n>/galaxy_map/nebula/type_NN.png
    map_styles/<n>/dots_0.png .. dots_2.png

A style's file wins over a mod's for the map; a file it lacks falls back
to what the map shows without a style. The point stars are three pictures,
one per parallax layer, moved as `starfield` moves its own.
"""
import logging
import os

import pygame

from core import usermod

SETTING, CURRENT = "map_style", "current"
STYLES = ("1", "2", "3", "4", "5")
LAYERS = 3

log = logging.getLogger("galaxy_map")


def folder(style):
    return os.path.join(usermod.user_dir(), "map_styles", style)


def choices():
    """"current" and the styles that are installed."""
    return (CURRENT,) + tuple(s for s in STYLES if os.path.isdir(folder(s)))


def current(app):
    """The chosen style, or "current" for none, unknown or removed."""
    settings = getattr(app, "user_settings", None)
    value = settings.get(SETTING) if settings is not None else CURRENT
    return value if value in choices() else CURRENT


def path(style, *parts):
    """The style's file, or None."""
    if style == CURRENT:
        return None
    full = os.path.join(folder(style), *parts)
    return full if os.path.isfile(full) else None


def load(file):
    """The picture, or None and one log line: a damaged file must not take
    the map down."""
    try:
        return pygame.image.load(file)
    except (pygame.error, OSError) as err:
        log.warning("map style: %s cannot be read (%s)", file, err)
        return None


def override(cache, style, forms, classes, steps):
    """Put the style's star, black hole and nebula pictures into `cache`
    over the ones the map loaded."""
    if style == CURRENT:
        return
    names = [(f"stars/{c}/{s}", ("stars", c, f"{s}.png"))
             for c in classes for s in range(steps)]
    names.append(("black_hole", ("galaxy_map", "black_hole.png")))
    names += [(f, ("galaxy_map", "nebula", f"{f}.png")) for f in forms]
    for name, parts in names:
        file = path(style, *parts)
        picture = load(file) if file else None
        if picture is not None:
            cache.put(name, picture.convert_alpha())


def _dots(style):
    return [path(style, f"dots_{i}.png") for i in range(LAYERS)]


def has_dots(style):
    """True if the style brings all its point-star layers; without them the
    map keeps its own field."""
    return style != CURRENT and all(_dots(style))


class StyleField:
    """A style's point stars, in place of `starfield.StarfieldLayer`."""

    def __init__(self, style):
        self.enabled = True
        self._masters = _dots(style)
        self._size = None
        self._layers = []

    def set_enabled(self, flag):
        """As `StarfieldLayer.set_enabled`: the F3 editor's S key."""
        self.enabled = bool(flag)
        return self.enabled

    def toggle(self):
        return self.set_enabled(not self.enabled)

    def clear(self):
        self._size = None
        self._layers = []

    def render(self, surface, box, native_px=None, offsets=None):
        """Add the layers inside `box`, each a tile the box's size that
        wraps (as `StarfieldLayer.render` draws its own)."""
        x, y, w, h = (int(v) for v in box)
        if not self.enabled or w <= 0 or h <= 0:
            return
        if (w, h) != self._size:
            # one entry a layer, None for a damaged one: each keeps its speed
            self._layers = [
                None if m is None else
                pygame.transform.smoothscale(m.convert(), (w, h))
                for m in map(load, self._masters)]
            self._size = (w, h)
        offsets = offsets or ((0, 0),) * LAYERS
        clip = surface.get_clip()
        surface.set_clip(pygame.Rect(x, y, w, h).clip(clip))
        for layer, (dx, dy) in zip(self._layers, offsets):
            if layer is None:
                continue
            ox, oy = int(round(dx)) % w, int(round(dy)) % h
            for tx in (ox, ox - w):
                for ty in (oy, oy - h):
                    if tx > -w and ty > -h:
                        surface.blit(layer, (x + tx, y + ty),
                                     special_flags=pygame.BLEND_RGB_ADD)
        surface.set_clip(clip)
