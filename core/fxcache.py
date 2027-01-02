"""The battle effects' pictures, made on the player's own machine — HD
EXTENSION `battle_effects`.

Missiles, fighters, bombs, fields, blasts and the star field of the effects
are computed by `tools/fx_sprites.py` (no input picture, nothing from the
game's files), so neither the repository nor the base pack carries them and
an update brings them as code. They are written once into the player's
cache, by a separate low-priority process, about twenty seconds of one
core; until they are there the battle draws the pictures it drew before.

The folder is named after `VERSION`: a changed generator raises it and the
pictures are made again. The folder appears only when complete (the
generator renames it into place), so a run stopped half way is simply
repeated at the next start.
"""
import logging
import os
import re
import shutil
import subprocess
import sys
import time

from core import usermod

log = logging.getLogger("fxcache")

#: raise it whenever the generator draws something else
VERSION = 1
MARKER = "complete"
#: a half-made folder nothing was written into for this long is abandoned
#: (a run takes under a minute)
STALE = 3600.0
_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(_BASE, "tools", "fx_sprites.py")
_state = {"proc": None, "folder": None, "ready": False, "asked": 0.0,
          "failed": False}


def folder():
    return os.path.join(usermod.user_dir(), usermod.CACHE, "fx",
                        f"v{VERSION}")


def ready():
    """True once the pictures are complete; the disk is asked at most once
    a second until then (a battle asks every frame)."""
    here = folder()
    if _state["folder"] != here:
        _state.update(folder=here, ready=False, asked=0.0)
    if not _state["ready"] and time.monotonic() - _state["asked"] >= 1.0:
        _state["asked"] = time.monotonic()
        _state["ready"] = os.path.isfile(os.path.join(here, MARKER))
        _report()
    return _state["ready"]


def path(family, entry, frame):
    return os.path.join(folder(), family, f"{int(entry)}_{int(frame)}.png")


def tidy(root):
    """Inside the effects' cache `root` only: older versions' folders go,
    abandoned half-made ones go, and a finished one whose rename failed is
    put into place. A folder a live run may be writing is left alone."""
    if not os.path.isdir(root):
        return
    for name in sorted(os.listdir(root)):
        found = re.fullmatch(r"v(\d+)(\.log|\.partial-\d+)?", name)
        if not found:
            continue
        version, what = int(found.group(1)), found.group(2) or ""
        old = os.path.join(root, name)
        try:
            if version < VERSION and what != ".log" \
                    and not what.startswith(".partial"):
                shutil.rmtree(old)
            elif version < VERSION and what == ".log":
                os.remove(old)
            elif what.startswith(".partial"):
                final = os.path.join(root, f"v{version}")
                if version == VERSION and not os.path.exists(final) \
                        and os.path.isfile(os.path.join(old, MARKER)):
                    os.replace(old, final)
                    _state["asked"] = 0.0
                elif time.time() - _newest(old) > STALE:
                    shutil.rmtree(old)
        except OSError as err:
            log.info("battle effects: %s stays for now (%s)", old, err)


def _newest(folder):
    """The last time anything was written in `folder`."""
    return max(os.path.getmtime(os.path.join(top, f))
               for top, dirs, files in os.walk(folder)
               for f in [""] + files)


def _report():
    proc = _state["proc"]
    if proc is None or _state["ready"] or _state["failed"]:
        return
    if proc.poll() not in (None, 0):
        _state["failed"] = True
        log.warning("battle effects: their pictures could not be made (see "
                    "%s.log) — the battle draws the former ones", folder())


def start():
    """Make the pictures in the background if they are missing. True when a
    process was started; never an error."""
    try:
        tidy(os.path.dirname(folder()))
    except OSError as err:
        log.info("battle effects: their cache was not tidied (%s)", err)
    if ready() or not os.path.isfile(TOOL):
        return False
    proc = _state["proc"]
    if proc is not None and (proc.poll() is None or _state["failed"]):
        return False
    here = folder()
    extra = {"start_new_session": True}
    if os.name == "nt":
        extra = {"creationflags": subprocess.CREATE_NO_WINDOW
                 | subprocess.BELOW_NORMAL_PRIORITY_CLASS}
    try:
        os.makedirs(os.path.dirname(here), exist_ok=True)
        with open(here + ".log", "w", encoding="utf-8") as out:
            _state["proc"] = subprocess.Popen(
                [sys.executable, TOOL, here], stdin=subprocess.DEVNULL,
                stdout=out, stderr=subprocess.STDOUT,
                env=dict(os.environ, OPENBLAS_NUM_THREADS="1",
                         OMP_NUM_THREADS="1"), **extra)
    except OSError as err:
        _state["failed"] = True
        log.warning("battle effects: their pictures cannot be made (%s)", err)
        return False
    log.info("battle effects: making their pictures in %s", here)
    return True
