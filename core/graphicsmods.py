"""The graphics-mod library — HD EXTENSION `graphics_mods` (design of 29 Nov 2026).

A graphics mod is a folder laid out like the player's mod folder
(`core.usermod`: `background.png`, `hud/`, `style.json`, `colour.json`, ...)
plus a `mod.json` that names it. They are looked for in two roots:

  * `<tree>/graphics_mods/<id>/`       shipped with OrionLayer
  * `<user dir>/graphics_mods/<id>/`   installed by the player

`<id>` is the folder's name. When both roots hold the same id the player's
folder wins (it is the one he put there on purpose).

The player picks ONE of them with `user_mod_name` in `user_settings.json`:
"" keeps the old behaviour (OrionLayer's own pictures, plus the player's own
mod folder while `user_mod` is on); an id selects that folder. The chosen
folder becomes `usermod`'s ROOT (its `init` with `root=<folder>`), so every
protection of the mod folder applies unchanged (a missing file falls back, a
broken one costs one log line, a picture of another size is scaled). There is
no second loader. Read at start like every resource choice (decision 18): a
change needs a restart (`core.modreload`).

NEVER A CRASH. A folder whose `mod.json` is missing, not JSON or not an
object is listed with the reason (`error`) and cannot be selected; a stored
id that is unknown or broken gives the default and ONE log line.

`mod.json`: {"name", "version", "author", "description" (strings), "api": 1,
"derive": {...}, "selective_colour": {...}} — the last two are read by other
modules (`core.artfilter`, `core.colourstate`), not here.
"""
import json
import logging
import os
import shutil
import subprocess
import sys

from core import basepack, safejson, usermod

log = logging.getLogger("graphicsmods")

FOLDER = "graphics_mods"
API = 1
#: The dropdown's value for the player's own mod folder; an id cannot start
#: with "@", so it never collides with a folder (see `_listable`).
OWN = "@own"
#: ASTRA IS THE LOOK (HD EXTENSION, Data, 22 December 2026: decision 106
#: amended). Its files are the folder `astra/` of the base pack and lie under
#: every choice; the player's folder and a chosen mod lay theirs over it. The
#: environment variable shows the drawing underneath (the suite measures it;
#: it is not offered to a player).
BASE_LOOK = "astra"
PLAIN_ENV = "ORIONLAYER_PLAIN_LOOK"
#: Longest field kept of a mod.json text (a hostile or careless file must not
#: fill the settings window).
MAX_FIELD = 400

_cache = {"entries": None}
_said = set()
#: What the running program started with (set by `resolve_at_start`).
_started = {"id": None, "known": False, "own": False}


def roots():
    """[(source, folder)] in search order: the tree's, then the player's."""
    from core.config import BASE_DIR
    return [("tree", os.path.join(BASE_DIR, FOLDER)),
            ("user", os.path.join(usermod.user_dir(), FOLDER))]


def _listable(name, path):
    return (os.path.isdir(path) and not name.startswith((".", "_", "@"))
            and name != usermod.CACHE)


def _text(data, key, default=""):
    value = data.get(key, default)
    return value.strip()[:MAX_FIELD] if isinstance(value, str) else default


def read_entry(source, path):
    """One library entry from the folder `path`; never raises. Keys: id,
    source, path, ok, error, name, version, author, description."""
    ident = os.path.basename(path)
    entry = {"id": ident, "source": source, "path": path, "ok": False,
             "error": "", "name": ident, "version": "", "author": "",
             "description": ""}
    meta_path = os.path.join(path, usermod.MOD_JSON)
    if not os.path.isfile(meta_path):
        entry["error"] = "mod.json missing"
        return entry
    data = safejson.read(meta_path, dict)
    if data is None:
        entry["error"] = "mod.json is not a valid JSON object"
        return entry
    api = data.get("api", API)
    if isinstance(api, bool) or api != API:
        entry["error"] = f"api {api!r} is not supported (this build: {API})"
        return entry
    entry.update(ok=True, name=_text(data, "name", ident) or ident,
                 version=_text(data, "version"), author=_text(data, "author"),
                 description=_text(data, "description"))
    return entry


def scan(force=False):
    """Every folder of both roots, sorted by id (cached; `rescan` forces)."""
    if _cache["entries"] is not None and not force:
        return _cache["entries"]
    found = {}
    for source, root in roots():
        try:
            names = sorted(os.listdir(root))
        except OSError:
            continue
        for name in names:
            path = os.path.join(root, name)
            if _listable(name, path):
                found[name] = read_entry(source, path)
    _cache["entries"] = [found[k] for k in sorted(found)]
    return _cache["entries"]


def rescan():
    return scan(force=True)


def entry(ident):
    return next((e for e in scan() if e["id"] == ident), None)


def choices():
    """The dropdown's values: the default first, the player's own mod
    folder (the behaviour before this library), then every usable mod."""
    return ["", OWN] + [e["id"] for e in scan()
                        if e["ok"] and e["id"] != BASE_LOOK]


def base_look():
    """The Astra folder of the installed base pack, or None."""
    if os.environ.get(PLAIN_ENV):
        return None
    folder = os.path.join(basepack.base_dir(), BASE_LOOK)
    meta = os.path.join(folder, usermod.MOD_JSON)
    return folder if os.path.isfile(meta) else None


def label(value):
    """The shown name of a dropdown value, or None for the two fixed ones
    (their words are in layout.json)."""
    e = entry(value) if value not in ("", OWN) else None
    return e["name"] if e else None


def _stored(user_settings):
    value = user_settings.get("user_mod_name") if user_settings else ""
    return value if isinstance(value, str) else ""


def resolve(user_settings):
    """What the start does with the settings: (id, enabled, root). `id` is ""
    for the default or the own folder; `root` None means `usermod`'s own
    folder. An unknown or broken id gives the default (one log line)."""
    stored = _stored(user_settings)
    own_on = (user_settings.get("user_mod") if user_settings else "off") \
        != "off"
    if not stored or stored == BASE_LOOK:
        return "", own_on, None
    e = entry(stored)
    if e is not None and e["ok"]:
        return stored, True, e["path"]
    if stored not in _said:
        _said.add(stored)
        log.warning("graphics mod %r: %s — the default is used", stored,
                    "not found" if e is None else e["error"])
    return "", own_on, None


#: Files that are read whole but mean their keys: a layer that sets a few of
#: them keeps the rest of the layer below.
MERGED = (usermod.STYLE, usermod.COLOUR, usermod.PALETTE)


def _targets(folders):
    """The pictures of the tree that the files in `folders` stand for."""
    found = set()
    for src in folders:
        for here, dirs, files in os.walk(src):
            if here == src:
                dirs[:] = [d for d in dirs
                           if d not in (usermod.ORIGINALS, usermod.TEMPLATES)]
            for f in files:
                name = os.path.relpath(os.path.join(here, f), src)
                found.add(usermod.tree_path(name.replace(os.sep, "/")))
    return found - {None}


def _merge(low, high):
    if not (isinstance(low, dict) and isinstance(high, dict)):
        return high
    out = dict(low)
    for key, value in high.items():
        out[key] = _merge(low.get(key), value)
    return out


def _merge_json(below, above, out):
    """Write `above` over `below` (both JSON objects) as `out`; False when
    either is not one, and the caller takes `above` as it is."""
    low, high = safejson.read(below, dict), safejson.read(above, dict)
    if low is None or high is None:
        return False
    os.remove(out)          # a link into the lower layer is never written
    with open(out, "w", encoding="utf-8") as f:
        json.dump(_merge(low, high), f, indent=2)
    return True


def layered(ident, root, tag="", under=None, own=True):
    """The folder `usermod` is given for the library mod `ident`: the
    player's own mod folder with the mod's files laid over it. A graphics mod
    changes the look; it must not take the player's own pictures away (the
    HD portraits, ships, landscapes they installed), so what the mod names
    wins and everything else stays the player's. The folder is rebuilt at
    each start from links under `graphics_mods_cache/<id>/layered<tag>`;
    nothing in any source folder is written. `under` (the Astra look) lies
    below the player's folder, `own` says whether theirs is in the stack;
    `root` None is no chosen mod. Any failure gives `root` or `under`
    alone (one log line). HD EXTENSION `graphics_mods`."""
    mine = usermod.mod_dir() if own else None
    if mine is not None and not os.path.isdir(mine):
        mine = None
    stack = [s for s in (under, mine, root) if s is not None]
    if len(stack) == 1:
        return stack[0]
    dest = os.path.join(usermod.user_dir(), "graphics_mods_cache", ident,
                        "layered" + tag)
    try:
        shutil.rmtree(dest, ignore_errors=True)
        # a picture has two names; whichever a higher layer uses, it
        # replaces the Astra look's
        replaced = _targets(s for s in stack if s != under) if under else set()
        for src in stack:
            for here, dirs, files in os.walk(src):
                dirs.sort()
                rel = os.path.relpath(here, src)
                if src == mine and rel == ".":
                    dirs[:] = [d for d in dirs
                               if d not in (usermod.ORIGINALS,
                                            usermod.TEMPLATES)]
                os.makedirs(os.path.join(dest, rel), exist_ok=True)
                for f in files:
                    out = os.path.join(dest, rel, f)
                    name = os.path.normpath(os.path.join(rel, f))
                    name = name.replace(os.sep, "/")
                    if src == under and usermod.tree_path(name) in replaced:
                        continue
                    if (name in MERGED and os.path.lexists(out)
                            and _merge_json(out, os.path.join(here, f), out)):
                        continue
                    if os.path.lexists(out):
                        os.remove(out)
                    full = os.path.abspath(os.path.join(here, f))
                    try:
                        os.symlink(full, out)
                    except OSError:
                        try:
                            os.link(full, out)
                        except OSError:
                            shutil.copyfile(full, out)
    except OSError as err:
        log.warning("graphics mod %r: the player's own mod folder cannot be "
                    "laid under it (%s) — the mod alone is used", ident, err)
        return root or under
    return dest


def own_on(user_settings):
    return bool(user_settings) and user_settings.get("user_mod") != "off"


def resolve_at_start(user_settings):
    """`resolve`, remembered as what this run started with (main.py), with
    the layers put together (`layered`): Astra under the player's folder
    under the chosen mod."""
    ident, enabled, root = resolve(user_settings)
    _started.update(id=ident, known=True, own=own_on(user_settings))
    under, mine = base_look(), own_on(user_settings)
    if under is not None:
        return (ident, True, layered(ident or BASE_LOOK, root, under=under,
                                     own=mine))
    if ident and root and mine:
        root = layered(ident, root)
    return (ident, enabled, root)


def started_id():
    """The id this run started with; None when it never started (tools)."""
    return _started["id"] if _started["known"] else None


def pending(user_settings):
    """True when the stored choice differs from the one in force — the
    'Restart to apply' note."""
    if not _started["known"]:
        return False
    ident, enabled, _root = resolve(user_settings)
    if base_look() is not None:     # "on" says nothing then: Astra is in use
        return ident != _started["id"] \
            or own_on(user_settings) != _started["own"]
    started = usermod.started_enabled()
    return ident != _started["id"] or (
        started is not None and enabled != started)


def pick(user_settings, value):
    """Store a dropdown value; False (nothing stored) for a value that is
    not in `choices()`. The own folder is the old switch: `user_mod`."""
    if value not in choices():
        log.warning("graphics mod %r is not in the list — not stored", value)
        return False
    if value in ("", OWN):
        user_settings.set("user_mod_name", "")
        user_settings.set("user_mod", "on" if value == OWN else "off")
    else:
        user_settings.set("user_mod_name", value)
    return True


_prewarm = {"proc": None, "id": None}


def prewarm(ident, with_own=False):
    """Start `tools/derive_prewarm.py` for the library mod `ident` in a
    separate process, so its grey pictures exist at the restart (about 7 s of
    work that would be a pause at the first start). True when one was
    started; never an error — without the tool or with a mod that is not in
    the list nothing happens, and the pictures are then made lazily as they
    always were."""
    from core.config import BASE_DIR
    if not ident or ident == OWN or ident not in choices():
        return False
    proc = _prewarm["proc"]
    if proc is not None and proc.poll() is None and _prewarm["id"] == ident:
        return False                              # already at it
    tool = os.path.join(BASE_DIR, "tools", "derive_prewarm.py")
    if not os.path.isfile(tool):
        return False
    try:
        _prewarm.update(id=ident, proc=subprocess.Popen(
            [sys.executable, tool, ident] + (
                ["own"] if with_own else []), stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True))
    except OSError as err:
        log.warning("graphics mod %r: the pictures are not prepared ahead "
                    "(%s); they are made when first needed", ident, err)
        return False
    return True


def prewarming():
    """True while the process `prewarm` started is still working."""
    proc = _prewarm["proc"]
    return proc is not None and proc.poll() is None


def current(user_settings):
    """The dropdown value the stored settings stand at."""
    ident, enabled, _root = resolve(user_settings)
    if ident:
        return ident
    return OWN if enabled else ""


def info(value):
    """{name, version, author, description, files, error} of a dropdown
    value for the info field. `files` is the count in use — known only for
    the mod the run started with (the index is `usermod`'s)."""
    if value in ("", OWN):
        return {"name": "", "version": "", "author": "", "description": "",
                "files": usermod.in_use() if value == OWN
                and started_id() == "" else None, "error": ""}
    e = entry(value)
    if e is None:
        return {"name": value, "version": "", "author": "",
                "description": "", "files": None, "error": "not found"}
    files = usermod.in_use() if started_id() == value else None
    return {"name": e["name"], "version": e["version"],
            "author": e["author"], "description": e["description"],
            "files": files, "error": e["error"]}
