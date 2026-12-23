"""The ambassador's still for a player without the films.

**HD EXTENSION `ambassador_still`.** Without a clip for the race,
`files/screens/audience/assets/still/<race>.jpg` (mod folder first, then
the project, then the base pack) stands where the film would, fitted as a
film is, with the menu and the statement bar over it. It does not move, so
the screen is drawn only on change. No picture: the audience's own room,
as before. A file that will not load is said once and counts as none."""
import logging
import os

import pygame

from . import auvideo

log = logging.getLogger("audience")
REL = "screens/audience/assets/still"
_cache = {}
_refused = set()


def _path(race):
    from core import basepack, usermod
    from core.config import BASE_DIR
    for root in (os.path.join(usermod.mod_dir(), usermod.FILES), BASE_DIR,
                 basepack.base_dir()):
        if root:
            path = os.path.join(root, *REL.split("/"),
                                auvideo.RACES[race] + ".jpg")
            if os.path.isfile(path):
                return path
    return None


def frame(race, window):
    """`(picture, topleft)` in `window`, or None."""
    if race is None or not 0 <= race < len(auvideo.RACES):
        return None
    key = (race, window.size)
    got = _cache.get(key)
    if got is None:
        path = _path(race)
        if path is None or path in _refused:
            return None
        try:
            src = pygame.image.load(path).convert()
        except (pygame.error, OSError) as err:
            log.warning("the still %s will not load (%s)", path, err)
            _refused.add(path)
            return None
        w, h = src.get_size()
        lo, hi = sorted((window.w / w, window.h / h))
        k = hi if hi <= lo * auvideo.COVER else lo
        box = pygame.Rect(0, 0, round(w * k), round(h * k))
        box.center = window.center
        _cache.clear()
        got = _cache[key] = (pygame.transform.smoothscale(src, box.size),
                             box.topleft)
    return got
