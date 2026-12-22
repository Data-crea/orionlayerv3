"""Where the game engine and the game are — work order 229 D.

Until 229 both were this project's machine: `tools/engine_start.py` started
`~/orion2re/out/build/Linux/linux-debug/orion2re`, and every extractor read
`~/Master of Orion 2`. A player whose files are elsewhere failed with a
traceback, or found nothing and was not told why. Now each comes from, in
this order:

  1. the environment: `ORIONLAYER_ENGINE`, `ORIONLAYER_GAME_DIR`
  2. the player's own settings (`user_settings.json` in the player's folder,
     `core.usermod.user_dir`): `engine_path`, `game_dir` — `python play.py
     --engine PATH --game DIR` writes them
  3. the old defaults, which are where this project's own machine keeps
     them — so `cd ~/orionlayerv3 && python play.py` keeps working there
     with nothing set.

`problems()` names what is missing and how to set it; `play.py` prints it
and stops instead of failing deep inside the start.
"""
import os
import sys

ENGINE_ENV = "ORIONLAYER_ENGINE"
GAME_ENV = "ORIONLAYER_GAME_DIR"
ENGINE_KEY = "engine_path"
GAME_KEY = "game_dir"
DEFAULT_ENGINE = "~/orion2re/out/build/Linux/linux-debug/orion2re"
DEFAULT_GAME = "~/Master of Orion 2"
#: HD EXTENSION windows (UNVERIFIED on a real Windows, run under Wine): the
#: places a Windows player has them — the GOG installer's default folder,
#: with the engine deployed into it (`-DORION2RE_GAME_DIR`) as `orion2re.exe`.
WIN_DEFAULT_GAME = r"C:\GOG Games\Master of Orion 2"
#: A file every Master of Orion 2 install has (the extractors read it).
GAME_MARKER = "HESTRNGS.LBX"


def _settings(settings):
    if settings is not None:
        return settings
    from core import usersettings
    return usersettings.load().data


def on_windows():
    """Asked at every call, not at import, so a check can force both."""
    return sys.platform.startswith("win")


def engine_name():
    """The engine's file name: `orion2re` or, on Windows, `orion2re.exe`."""
    return "orion2re.exe" if on_windows() else "orion2re"


def _default_game():
    return WIN_DEFAULT_GAME if on_windows() else DEFAULT_GAME


def _default_engine(environ, settings):
    if not on_windows():
        return DEFAULT_ENGINE
    return os.path.join(game_dir(environ, settings), engine_name())


def _pick(env, key, default, environ, settings):
    environ = os.environ if environ is None else environ
    value = environ.get(env) or (_settings(settings) or {}).get(key) \
        or default
    return os.path.abspath(os.path.expanduser(value))


def engine(environ=None, settings=None):
    """The orion2re binary to start.

    With nothing set, the engine DEPLOYED INTO THE GAME FOLDER comes before
    the old build-tree default (work order 418): orion2re v2.0.1 looks for
    its data (`data/base.zip`, `orion2re.cfg`, the mods) and the original's
    files in the folder its binary stands in, and a build made with
    `-DORION2RE_GAME_DIR` puts the engine and that data into the game folder.
    The build tree's own binary stops with "fonts.lbx could not be found"."""
    environ_ = os.environ if environ is None else environ
    if not environ_.get(ENGINE_ENV) and \
            not (_settings(settings) or {}).get(ENGINE_KEY):
        deployed = os.path.join(game_dir(environ, settings), engine_name())
        if os.path.isfile(deployed):
            return os.path.abspath(deployed)
    return _pick(ENGINE_ENV, ENGINE_KEY, _default_engine(environ, settings),
                 environ, settings)


def game_dir(environ=None, settings=None):
    """The Master of Orion 2 folder: the engine's working directory, where
    the saves live, and what the extractors read."""
    return _pick(GAME_ENV, GAME_KEY, _default_game(), environ, settings)


def game_dirs(environ=None, settings=None):
    """The folders an extractor looks in for a game file: the game folder
    and its DATA subfolder."""
    base = game_dir(environ, settings)
    return [base, data_dir(base)]


def lbx_dir():
    """The folder the game's own files are in: the game folder, or its DATA
    subfolder when the marker is only there (Steam's Linux copy)."""
    base = game_dir()
    try:
        here = any(n.upper() == GAME_MARKER for n in os.listdir(base))
    except OSError:
        here = True
    return base if here else data_dir(base)


def data_dir(base=None):
    """The game's DATA subfolder, however it is written. Steam's Linux copy
    calls it `data` and Linux tells the two apart (work order 455: the
    set-up did not find that copy)."""
    base = game_dir() if base is None else base
    try:
        found = sorted(n for n in os.listdir(base) if n.upper() == "DATA")
    except OSError:
        found = []
    return os.path.join(base, found[0] if found else "DATA")


def _has_marker(folder):
    try:
        names = {n.upper() for n in os.listdir(folder)}
    except OSError:
        return False
    return GAME_MARKER in names or (
        "DATA" in names and _has_marker(data_dir(folder)))


def problems(environ=None, settings=None):
    """Plain sentences, one per path that is missing or wrong; [] when both
    are usable."""
    out = []
    eng, game = engine(environ, settings), game_dir(environ, settings)
    how = ("set it once with  python play.py --engine /path/to/orion2re  "
           f"(or the environment variable {ENGINE_ENV})")
    if not os.path.isfile(eng):
        out.append(f"The game engine (orion2re) is not at {eng} — {how}.")
    elif not os.access(eng, os.X_OK):
        # Windows has no execute bit: `os.access` is True for any file there
        out.append(f"The game engine at {eng} is not executable — "
                   f"chmod +x it, or {how}.")
    how = ("set it once with  python play.py --game /path/to/'Master of "
           f"Orion 2'  (or the environment variable {GAME_ENV})")
    if not os.path.isdir(game):
        out.append(f"The Master of Orion 2 folder is not at {game} — {how}.")
    elif not _has_marker(game):
        out.append(f"{game} does not look like Master of Orion 2 (no "
                   f"{GAME_MARKER} in it or its DATA folder) — {how}.")
    elif os.path.isfile(eng) and os.path.isfile(os.path.join(
            os.path.dirname(eng), "data", "base.zip")) and not os.path.isfile(
            os.path.join(game, "data", "base.zip")):
        # orion2re v2 reads its own data (data/base.zip: pictures the
        # original lacks) from the game folder, its working directory; its
        # build puts them there with -DORION2RE_GAME_DIR (work order 243).
        out.append(f"The engine's own data (data/base.zip) is not in {game} — "
                   f"build orion2re with -DORION2RE_GAME_DIR=\"{game}\", or "
                   f"copy the folder {os.path.join(os.path.dirname(eng), 'data')}"
                   f" there.")
    return out


def remember(engine_path=None, game=None):
    """Write the player's choice into their own settings file."""
    from core import usersettings
    s = usersettings.load()
    if engine_path:
        s.set(ENGINE_KEY, os.path.abspath(os.path.expanduser(engine_path)))
    if game:
        s.set(GAME_KEY, os.path.abspath(os.path.expanduser(game)))
    usersettings.save(s)
    return s.path
