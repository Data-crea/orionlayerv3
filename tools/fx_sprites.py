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

#: a virus scanner may hold a fresh file: the rename is tried this often
TRIES, WAIT = 20, 0.5

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    from core import fxcache
    from screens.combat import fxgen_field, fxgen_fly
    final = os.path.abspath(argv[0])
    partial = f"{final}.partial-{os.getpid()}"
    os.makedirs(os.path.dirname(final), exist_ok=True)
    fxcache.tidy(os.path.dirname(final))
    try:
        fxgen_fly.ordnance(partial)
        fxgen_field.fields(partial)
        fxgen_field.space(partial)
        with open(os.path.join(partial, fxcache.MARKER), "w",
                  encoding="utf-8") as fh:
            fh.write("ok\n")
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    return _install(partial, final, fxcache.MARKER)


def _install(partial, final, marker):
    """Rename the finished folder into place. Should that keep failing, the
    work stays where it is: the next start takes it (`fxcache.tidy`)."""
    for attempt in range(TRIES):
        try:
            os.replace(partial, final)
            return 0
        except OSError as err:
            if os.path.isfile(os.path.join(final, marker)):  # another's
                shutil.rmtree(partial, ignore_errors=True)
                return 0
            if attempt + 1 == TRIES:
                print(f"could not rename {partial}: {err}")
                return 1
            time.sleep(WAIT)


if __name__ == "__main__":
    if hasattr(os, "nice"):
        os.nice(10)
    sys.exit(main(sys.argv[1:]))
