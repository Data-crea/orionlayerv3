"""The painted battlefield under a ground combat.

**HD EXTENSION `painted_battlefield`.** Astra's picture per world,
repainted from the original's ground, fills the whole field panel in place
of the original's scene; its lower half is open ground, where the units
move. The names are the colony surface's (`colsurface.names`: the
climate's ground of its own, then the climate's), resolved through the
resource roots, so a mod can replace one. No picture for a world: the
original's scene, as before. A file that will not load is said once."""
import logging

import pygame

from core import resources
from screens.colony import colsurface

log = logging.getLogger("ground_combat")
FOLDER = "screens/ground_combat/assets/fields"
_cache = {}
_refused = set()


def picture(climate, ground):
    """The painting for this world, or None."""
    for name in colsurface.names(climate, ground):
        path = resources.res.resolve(f"{FOLDER}/{name}")
        if not path or path in _refused:
            continue
        if path not in _cache:
            try:
                pic = pygame.image.load(path).convert()
            except (pygame.error, OSError) as err:
                log.warning("battlefield %s will not load (%s)", path, err)
                _refused.add(path)
                continue
            _cache.clear()
            _cache[path] = pic
        return _cache[path]
    return None
