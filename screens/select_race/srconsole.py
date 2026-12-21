"""Select Race under Astra's steel frame (ASTRA EXTENSION, 20 Dez 2026):
the two openings show dark glass instead of the HUD panels' edges; the
title and caps come from `core.shellconsole`. Contents are the game's own.
"""
from core import frameslot, shellconsole


def active():
    return frameslot.active("select_race")


def under(screen, surface, skip=()):
    for name in ("race_grid", "info_panel"):
        if name in skip:
            continue
        r = screen.box_screen_rect(name)
        if r is not None:
            shellconsole.glass(surface, r)
