"""Mod-aware resource resolution.

Every file the game loads (assets, JSON data, skins, screens)
is resolved through this module. The player's mod folder outside the
tree comes first (`core/usermod.py`, decision 72 — the route for
somebody who is not a developer); active mods are searched next,
in the order listed in settings.json ("active_mods"); the base
project is next, and the base pack outside the tree is the final
fallback (`core/basepack.py`, work order 241: the repository holds no
picture, so every default picture is found there).

A mod is a folder under mods/<mod_name>/ that mirrors the
project structure. To override a file, a mod ships the same
relative path:

    mods/my_mod/screens/select_race/races.json
    mods/my_mod/screens/main_menu/assets/logo.png
    mods/my_mod/assets/shared/skins/neon/...      (a whole skin)
    mods/my_mod/screens/my_screen/screen.py       (a new screen)

Rules:
  - File-level override: first mod that has the file wins.
  - Skins are resolved as whole directories (skin_dir()).
  - Writes (the editor's boxes) go where the boxes were LOADED from:
    a mod's file when a mod supplied it, else the base (work order 324 d).

Usage: core.resources.init(settings) once at startup, then
use the module-level helpers or the `res` singleton.
"""
import os
import json
import logging
from core import artfilter, basepack, safejson, usermod
from core.config import BASE_DIR, MODS_DIR

log = logging.getLogger("resources")


class Resources:
    """Resolves relative paths against active mods, then the base."""

    def __init__(self, active_mods=None, skin="default"):
        self.skin = skin
        self.mod_dirs = []      # absolute mod roots, in priority order
        self.mods_meta = []     # parsed mod.json per active mod

        for name in (active_mods or []):
            mod_dir = os.path.join(MODS_DIR, name)
            if not os.path.isdir(mod_dir):
                log.warning("Active mod not found: %s", name)
                continue
            self.mod_dirs.append(mod_dir)
            meta = self._read_meta(mod_dir, name)
            self.mods_meta.append(meta)
            log.info("Mod active: %s %s", meta.get("name", name),
                     meta.get("version", ""))

    @staticmethod
    def _read_meta(mod_dir, fallback_name):
        path = os.path.join(mod_dir, "mod.json")
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8-sig") as f:   # BOM
                    data = json.load(f)
                # `meta.get(...)` follows: a list, a string or null is valid
                # JSON and would end the start with an AttributeError
                # (WO 426)
                if isinstance(data, dict):
                    return data
                log.warning("Bad mod.json in %s: the top level is %s, "
                            "not an object", fallback_name,
                            type(data).__name__)
            except (ValueError, OSError, RecursionError) as e:
                log.warning("Bad mod.json in %s: %s", fallback_name, e)
        return {"name": fallback_name}

    # ── Core resolution ──────────────────────────────────

    def resolve(self, relpath):
        """Return the absolute path of relpath: the player's mod folder
        first (`core.usermod`, decision 72), then mods, then the base.

        Returns None if the file exists nowhere.
        """
        default = self._resolve_tree(relpath)
        path = usermod.override(relpath, default) or default
        # HD EXTENSION `graphics_mods`: a graphics mod's `derive.greyscale` rule (core/
        # artfilter.py); without a rule this is one dict lookup.
        return artfilter.apply(relpath, path) if artfilter.active() else path

    def original(self, relpath):
        """HD EXTENSION `graphics_mods`: the file `resolve` would answer
        WITHOUT a derive rule (the picture as painted), or None. For the
        pieces a graphics mod shows grey and gives colour back on hover."""
        default = self._resolve_tree(relpath)
        return usermod.override(relpath, default) or default

    def _resolve_tree(self, relpath):
        for mod_dir in self.mod_dirs:
            p = os.path.join(mod_dir, relpath)
            if os.path.exists(p):
                return p
        for base in (BASE_DIR, basepack.base_dir()):
            p = os.path.join(base, relpath)
            if os.path.exists(p):
                return p
        return None

    def roots(self):
        """Every search root in priority order: mods first, base last.

        `resolve` answers "which file wins"; this answers "which
        SOURCE would answer", which a caller needs when one logical
        asset has several file forms and the choice between them must
        be made INSIDE a source rather than across sources. The
        figures are the case (decision 50): a mod that ships a 28x28
        master and no step files must beat the base project's step
        files, so the step/master preference is resolved per root and
        the roots are then tried in order. Doing it with two
        `resolve` calls would let a base step file outrank a mod's
        master, which is the opposite of what a mod is for.

        Still decision 16 — the caller gets roots from here and never
        builds a path from `BASE_DIR` itself. The player's mod folder's
        `files/` comes first when it is in use (decision 72's order: the
        player, then mods, then the base; work order 199 D).
        """
        player = usermod.files_root()
        real = ([player] if player else []) + list(self.mod_dirs) + \
            [BASE_DIR, basepack.base_dir()]
        if artfilter.active():
            # derived grey pictures come from the file that would have won,
            # so the mirror answers first (HD EXTENSION, artfilter.py)
            mirror = artfilter.mirror_root(real)
            if mirror:
                return [mirror] + real
        return real

    def resolve_dir(self, relpath):
        """Return the first existing DIRECTORY for relpath, mods first.

        Used for resources that load as a unit (skins, frame tile
        sets). A mod overrides the whole directory or nothing.
        """
        for mod_dir in self.mod_dirs:
            p = os.path.join(mod_dir, relpath)
            if os.path.isdir(p):
                return artfilter.derived_dir(relpath, p)
        for base in (BASE_DIR, basepack.base_dir()):
            p = os.path.join(base, relpath)
            if os.path.isdir(p):
                return artfilter.derived_dir(relpath, p)
        return None

    # ── Convenience helpers ──────────────────────────────

    def screen_file(self, screen_name, *parts):
        """Resolve a file inside screens/<screen_name>/."""
        return self.resolve(os.path.join("screens", screen_name, *parts))

    def shared(self, *parts):
        """Resolve a file inside assets/shared/."""
        return self.resolve(os.path.join("assets", "shared", *parts))

    def skin_dir(self):
        """Absolute directory of the active skin (whole-dir override)."""
        return self.resolve_dir(
            os.path.join("assets", "shared", "skins", self.skin))

    def font(self, filename="Aldrich-Regular.ttf"):
        return self.shared("fonts", filename)

    def candidates(self, relpath):
        """Every existing file of `relpath` in priority order (what
        `resolve` returns first, then the rest of the tree): a damaged
        mod file must leave the base file to fall back on (work order
        324 c)."""
        default = self._resolve_tree(relpath)
        first = usermod.override(relpath, default) or default
        found = [first] if first else []
        for mod_dir in self.mod_dirs:
            p = os.path.join(mod_dir, relpath)
            if os.path.exists(p) and p not in found:
                found.append(p)
        for base in (BASE_DIR, basepack.base_dir()):
            p = os.path.join(base, relpath)
            if os.path.exists(p) and p not in found:
                found.append(p)
        if artfilter.active() and artfilter.matches(relpath):
            keep = artfilter.keep_for(relpath)
            found = [artfilter.derive_path(p, keep) for p in found]
        return found

    def load_json(self, relpath, default=None, shape=None):
        """Load a JSON file through mod resolution; the first file of
        `candidates` that loads AND has the right top-level kind wins
        (`shape`, else the kind of `default` when that is a dict or a
        list), a bad one is logged once (`core.safejson`)."""
        if shape is None and isinstance(default, (dict, list)):
            shape = type(default)
        for path in self.candidates(relpath):
            data = safejson.read(path, shape)
            if data is not None:
                return data
        return default

    def screen_roots(self):
        """All screens/ directories, mods first, then base.

        Used by the screen loader to discover screens added by mods.
        """
        roots = [os.path.join(d, "screens") for d in self.mod_dirs]
        roots.append(os.path.join(BASE_DIR, "screens"))
        return [r for r in roots if os.path.isdir(r)]


# ── Module-level singleton ───────────────────────────────

res = Resources()  # replaced by init(); safe default (no mods)


def init(settings):
    """Initialize the global resolver from settings.json."""
    global res
    res = Resources(active_mods=settings.get("active_mods", []),
                    skin=settings.get("skin", "default"))
    return res
