"""Switch a graphics mod while the game runs — HD EXTENSION `soft_reload`.

(original: none; replaces the restart of `core.modreload` for the graphics
mod choice.) More than thirty modules and every screen keep what they
loaded: colours bound at import (decision 18), scaled pictures, cut sprites,
boxes. A reload that clears them one by one shows a stale picture the day
one is forgotten, so this does the thorough thing inside the SAME process:

  1. the choice is stored and `request` notes the screen and window size;
  2. once the mod's grey pictures are made (`graphicsmods.prewarming`, at
     most `MAX_WAIT_S`) the App's loop ends WITHOUT `pygame.quit`;
  3. `purge` drops every module of the program (`main`, `core`, `screens`)
     from `sys.modules`, with the package attributes — `from core import x`
     would otherwise find the old module on the package;
  4. `run_forever` imports `main` again and builds a new App on the same
     window; the new App asks `take_carry` for the screen and size and goes
     back to them. The engine is not touched (its link is closed and opened
     again, as at every start).

Nothing a mod changes survives in an old module, because there is none. What
is lost is the same as in a restart (an unsaved F3 layout; the dispatcher's
state: a game screen is found again from the game's own snapshots).
`KEEP` is what must outlive it: the exit hooks and the redacted log.
"""
import importlib
import logging
import sys
import time

log = logging.getLogger("softreload")

#: Modules that hold process-wide hooks and stay loaded.
KEEP = frozenset({"core.softreload", "core.lastword", "core.logredact"})
#: Top-level names of the program's own code.
ROOTS = ("main", "core", "screens", "mods")
#: The longest the loop waits for the grey pictures to be made ahead.
MAX_WAIT_S = 30.0

_s = {"want": False, "carry": None, "since": 0.0}


def request(app):
    """Ask for a reload after the current frame. Notes where to come back to."""
    disp = getattr(app, "dispatcher", None)
    _s.update(want=True, since=time.monotonic(), carry={
        "screen": getattr(disp, "active_name", "") or "",
        "size": (getattr(app, "win_w", 0), getattr(app, "win_h", 0))})
    log.info("graphics mod: reload in place asked (screen %r)",
             _s["carry"]["screen"])


def requested():
    return bool(_s["want"])


def due():
    """True when the loop should end for the reload: asked for, and the
    pictures are ready (or the wait is over)."""
    if not _s["want"]:
        return False
    try:
        from core import graphicsmods
        if graphicsmods.prewarming() \
                and time.monotonic() - _s["since"] < MAX_WAIT_S:
            return False
    except Exception:                       # never stand in the way
        pass
    return True


def finish():
    _s["want"] = False


def take_carry():
    """Where the last App was, once (None at a normal start)."""
    got, _s["carry"] = _s["carry"], None
    return got


def purge():
    """Drop the program's modules; returns how many."""
    gone = 0
    for name in list(sys.modules):
        top = name.partition(".")[0]
        if top in ROOTS and name not in KEEP:
            pkg, _, leaf = name.rpartition(".")
            del sys.modules[name]
            gone += 1
            parent = sys.modules.get(pkg)
            if parent is not None and hasattr(parent, leaf):
                try:
                    delattr(parent, leaf)
                except AttributeError:
                    pass
    importlib.invalidate_caches()
    return gone


def run_forever(entry="main"):
    """The program's loop: build the App, run it, and while it ends for a
    reload do it again from fresh modules. A normal end exits."""
    while True:
        gone = purge()
        if gone:
            log.info("graphics mod: %d modules dropped, starting again", gone)
        module = importlib.import_module(entry)
        app = module.App()
        if app.run() != "reload":
            return
