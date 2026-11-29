"""The galaxy map HUD's icons turn to colour under the pointer.

**HD EXTENSION `graphics_mods`** (selective colour, Monochrome). The HUD
icons of the readout panel (`core.hud.art.icon`) are grey with a graphics
mod and fade to colour while the pointer is on their row; the nav buttons'
icons, the TURN triangle and the stardate's galaxy are PART of the frame
picture, which the mod shows grey, so the same parts of the picture AS
PAINTED (`art.frame_crop`) are laid over them for the box under the
pointer. One key per box, aimed every frame (`art.aim`); without the mod
`colourstate` is off and nothing here draws or allocates. While the
engine's modal stands over the map, or the map is only a backdrop, no box
is hot.
"""
import pygame

from core import colourstate, mouse as mouse_input
from core.hud import art as hudart


def live(screen):
    """The pointer may colour a box: the mod is on, the map is the screen
    in use and no modal stands over it."""
    return (colourstate.enabled() and bool(getattr(screen, "active", False))
            and not screen._modal.active)


def hot(screen, rect):
    """The pointer is on window rect `rect` and may colour it."""
    if not live(screen):
        return False
    x, y = mouse_input.pos()
    return pygame.Rect(rect).collidepoint(x, y)


def piece(screen, surface, name, key, is_hot):
    """Aim box `key` and lay the frame's part `name` over the picture's
    grey one while it has colour (nothing at grey: the frame shows)."""
    hudart.aim(key, is_hot and live(screen))
    if not colourstate.enabled() or \
            colourstate.degree(hudart.COLOUR_SCOPE, key) <= 0.0:
        return
    from screens.galaxy_map import hudview
    spot = hudview.geometry().get("colour_pieces", {}).get(name)
    if not spot:
        return
    r = hudview.picture_rect(screen, spot)
    pic = hudart.frame_crop(spot, r.size)
    if pic is not None:
        surface.blit(colourstate.mix(pic, hudart.COLOUR_SCOPE, key), r)
