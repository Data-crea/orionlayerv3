"""The short fade of something the player's input has just opened.

The clock lives here and not in a screen: a STILL screen may not move with
time (check 006q), except for what input starts and ends at once — the draw
gate draws every frame for `framerate.IDLE_AFTER` after input, so a fade
shorter than that is drawn whole (as a button's press flash is).
"""
import pygame

SECONDS = 0.18


def start():
    """The moment to hand back to `cover`."""
    return pygame.time.get_ticks()


def cover(since):
    """The share of the old picture still lying over the new one, 1 at the
    input and 0 from `SECONDS` on; 0 for `since` None."""
    if since is None:
        return 0.0
    t = (pygame.time.get_ticks() - since) / (SECONDS * 1000.0)
    return max(0.0, min(1.0, 1.0 - t))
