#!/usr/bin/env python3
"""Make the grey pictures of a graphics mod before it is first started.

    python tools/derive_prewarm.py <mod id>

HD EXTENSION `graphics_mods`. A mod's `derive.greyscale` rules make a grey
copy of each picture the first time it is asked for (`core.artfilter`); with
Monochrome that is 79 pictures, 26 MB and about 7 seconds (five of them the
nebulae), felt as a pause at the first start or when the galaxy map first
opens. The settings window starts this tool in a SEPARATE PROCESS when the
player picks a mod, so the pictures are ready at the restart. A process, not
a thread: it shares no state with the running game (the mod is not the one in
use yet) and the cache's atomic writes make a race with a game that starts
before it ends harmless — both make the same file. Its link mirror has
its own folder name (`artfilter.MIRROR_TAG`) and is removed at the end, so it
never deletes the links a running game stands on.

Prints one line. Exits 0 even when there is nothing to do or a picture could
not be made (the game would meet the same fault and say so itself).
"""
import os
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vdisplay  # noqa: E402  (work order 182: never a window or a sound)
vdisplay.headless_clients()


def _scratch(root, tag):
    """Remove the folder `graphicsmods.layered` made for this process, and
    only that one (a failed layering hands back the mod's own folder)."""
    if os.path.basename(root) == "layered" + tag:
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(root + "_cache", ignore_errors=True)


def main(argv):
    if len(argv) not in (1, 2) or (len(argv) == 2 and argv[1] != "own"):
        print("usage: derive_prewarm.py <mod id> [own]")
        return 2
    try:
        os.nice(10)             # the game is running: be polite
    except (AttributeError, OSError):
        pass
    from core import artfilter, graphicsmods, resources, usermod
    ident, _enabled, root = graphicsmods.resolve({"user_mod_name": argv[0]})
    if not ident or root is None:
        print("derive_prewarm: %r is not a usable graphics mod" % argv[0])
        return 0
    tag = "-prewarm-%d" % os.getpid()
    artfilter.MIRROR_TAG = tag
    mine, under = "own" in argv[1:], graphicsmods.base_look()
    if mine or under:                        # as the start lays them
        root = graphicsmods.layered(ident, root, tag, under=under, own=mine)
    usermod.init(True, root=root)
    res = resources.init({})
    t0 = time.time()
    if not artfilter.active():
        print("derive_prewarm: %s derives nothing" % ident)
        _scratch(root, tag)
        return 0
    n = len(os.listdir(artfilter.cache_dir())) \
        if os.path.isdir(artfilter.cache_dir()) else 0
    res.roots()                       # builds the mirror: derives every file
    for folder in ("assets/shared/banner",
                   "assets/shared/skins/default"):   # whole-folder resources
        res.resolve_dir(folder)
    for sub in (os.path.join(artfilter.cache_dir(), "mirror"),
                artfilter._dirs_parent()):         # our own scratch links
        shutil.rmtree(os.path.join(sub, (artfilter._state["sig"]
                                         + artfilter.MIRROR_TAG)),
                      ignore_errors=True)
    after = len(os.listdir(artfilter.cache_dir()))
    _scratch(root, tag)
    print("derive_prewarm: %s — %d new grey picture(s), %.1f s"
          % (ident, max(0, after - n), time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
