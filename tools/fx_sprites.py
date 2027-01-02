#!/usr/bin/env python3
"""Draw the battle effects' pictures into a folder (`core/fxcache.py`).

    python tools/fx_sprites.py FOLDER

HD EXTENSION `battle_effects`: computed from nothing but this code. The
folder appears complete or not at all.
"""
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    if hasattr(os, "nice"):
        os.nice(10)
    from core import fxcache
    from screens.combat import fxgen_field, fxgen_fly
    final = os.path.abspath(argv[0])
    partial = f"{final}.partial-{os.getpid()}"
    # a run that was killed left its half behind
    parent = os.path.dirname(final)
    os.makedirs(parent, exist_ok=True)
    for name in os.listdir(parent):
        old = os.path.join(parent, name)
        if ".partial-" in name and time.time() - os.path.getmtime(old) > 3600:
            shutil.rmtree(old, ignore_errors=True)
    try:
        fxgen_fly.ordnance(partial)
        fxgen_field.fields(partial)
        fxgen_field.space(partial)
        with open(os.path.join(partial, fxcache.MARKER), "w",
                  encoding="utf-8") as fh:
            fh.write("ok\n")
        try:
            os.replace(partial, final)
        except OSError:
            if not os.path.isfile(os.path.join(final, fxcache.MARKER)):
                raise                       # not another instance's folder
    finally:
        shutil.rmtree(partial, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
