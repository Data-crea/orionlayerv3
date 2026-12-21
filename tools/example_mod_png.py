#!/usr/bin/env python3
"""Draw the pictures of the example and test graphics mods (no game artwork).

    python tools/example_mod_png.py

`graphics_mods/example_minimal/hud/icon_leaders.png` is a 90 x 86 pixel icon
with transparency, made from circles and lines: it replaces the HUD's
`icon_leaders.png`, which has that size. `graphics_mods/testmod_one_image/
hud/icon_food.png` is a 64 x 64 magenta disc that replaces `icon_food.png`.

**WHY A TOOL AND NO PICTURE IN GIT** (Data's rule, work order 241: no picture
is tracked in either repository): the two mods' folders hold their
`mod.json`, and this tool writes their pictures; `ensure()` does it when one
is missing (the smoke checks and a fresh clone call it). Run it by hand to
see how a picture for a mod can be made without any program but this one.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vdisplay  # noqa: E402
vdisplay.headless_clients()
import pygame  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODS = os.path.join(ROOT, "graphics_mods")
OUT = os.path.join(MODS, "example_minimal", "hud", "icon_leaders.png")
OUT_TEST = os.path.join(MODS, "testmod_one_image", "hud", "icon_food.png")
W, H = 90, 86


def _example():
    surf = pygame.Surface((W, H), pygame.SRCALPHA, 32)   # alpha = see-through
    pygame.draw.circle(surf, (40, 120, 220, 255), (W // 2, H // 2), 40)
    pygame.draw.circle(surf, (235, 245, 255, 255), (W // 2, H // 2), 40, 4)
    pygame.draw.circle(surf, (235, 245, 255, 255), (W // 2, 32), 12)
    pygame.draw.polygon(surf, (235, 245, 255, 255),
                        [(22, 70), (W // 2, 46), (W - 22, 70)])
    return surf


def _test():
    surf = pygame.Surface((64, 64), pygame.SRCALPHA, 32)
    pygame.draw.circle(surf, (255, 0, 255, 255), (32, 32), 30)
    return surf


def main():
    for out, make in ((OUT, _example), (OUT_TEST, _test)):
        # the test mod is the developer's: not in a public clone
        if out == OUT_TEST and not os.path.isfile(os.path.join(
                MODS, "testmod_one_image", "mod.json")):
            continue
        os.makedirs(os.path.dirname(out), exist_ok=True)
        pygame.image.save(make(), out)
        print("wrote", out)


def ensure():
    """Write the pictures that are missing (a fresh clone has none)."""
    test = os.path.isfile(os.path.join(MODS, "testmod_one_image", "mod.json"))
    if not (os.path.isfile(OUT) and (os.path.isfile(OUT_TEST) or not test)):
        main()


if __name__ == "__main__":
    main()
