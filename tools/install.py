#!/usr/bin/env python3
"""Install OrionLayer from a package folder — work order 448 P3.

    python app/tools/install.py --package DIR --game FOLDER
    python app/tools/install.py --package DIR --uninstall

HD EXTENSION installer. A package (`tools/installer_build.py`) holds
`app/` (this tree), `engine/` (the program and its data) and a portable Python.
The base pack is downloaded, or taken from `packs/` where a zip lies. The rules are the contract of dev:doc/installer_notes.md: a pack
is checked before it is used, nothing of the player's is overwritten without
a kept copy, no file of the original game is shipped, and `--uninstall`
removes only what was installed here — never a save or a mod folder.

The engine must stand IN the game folder: it looks for `data/` beside itself
and for the game's files in its working directory (`core/paths.engine`). A
file that is already there and differs is moved to
`<game>/_orionlayer_backup/<time>/` first; an existing `data/orion2re.cfg`
is the player's settings and is left as it is.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(TOOLS)
for _p in (TREE, TOOLS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from core import basepack, enginerules, paths, usermod, usersettings  # noqa: E402

STATE = "install.json"
BACKUP = "_orionlayer_backup"
CONFIG = "data/orion2re.cfg"
BASE_ZIP = "orionlayer-base-pack.zip"


def state_file():
    return os.path.join(usermod.user_dir(), STATE)


def read_state():
    try:
        with open(state_file(), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except ValueError as err:
        # "nothing installed" would be a lie, and an uninstall would end
        # in success having removed nothing
        raise RuntimeError(f"the record of the installation is damaged: "
                           f"{state_file()} ({err})") from err


def write_state(state):
    os.makedirs(usermod.user_dir(), exist_ok=True)
    part = state_file() + ".part"
    with open(part, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")
    os.replace(part, state_file())      # whole or not at all


def game_candidates(platform=None, home=None):
    """Where a GOG or Steam copy usually is."""
    platform = sys.platform if platform is None else platform
    home = os.path.expanduser("~") if home is None else home
    name = "Master of Orion 2"
    if platform.startswith("win"):
        return [rf"C:\GOG Games\{name}",
                rf"C:\Program Files (x86)\GOG Galaxy\Games\{name}",
                rf"C:\Program Files (x86)\Steam\steamapps\common\{name}"]
    return [os.path.join(home, name), os.path.join(home, "GOG Games", name),
            *(os.path.join(library, "steamapps", "common", name)
              for library in steam_libraries(home))]


#: Where the Linux Steam clients keep their own folder, under the home:
#: Valve's and Debian/Ubuntu's package, the link both set, Flatpak, snap.
STEAM_ROOTS = (".local/share/Steam", ".steam/debian-installation",
               ".steam/steam",
               ".var/app/com.valvesoftware.Steam/.local/share/Steam",
               "snap/steam/common/.local/share/Steam")


def steam_libraries(home):
    """Every Steam library on this Linux: the clients' own folders and the
    further ones each names in `libraryfolders.vdf` (another disk)."""
    roots = [os.path.join(home, rel) for rel in STEAM_ROOTS]
    for root in list(roots):
        try:
            with open(os.path.join(root, "steamapps", "libraryfolders.vdf"),
                      encoding="utf-8", errors="replace") as f:
                roots += re.findall(r'"path"\s+"([^"]+)"', f.read())
        except OSError:
            pass
    seen = {}
    for root in roots:
        seen.setdefault(os.path.realpath(root), root)
    return list(seen.values())


def find_game(candidates=None):
    for folder in candidates if candidates is not None else game_candidates():
        if paths._has_marker(folder):
            return folder
    return ""


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def engine_files(engine_dir):
    """The relative paths a package's engine puts into the game folder."""
    out = [paths.engine_name()]
    data = os.path.join(engine_dir, "data")
    for root, _dirs, files in os.walk(data):
        out += [os.path.relpath(os.path.join(root, f), engine_dir)
                .replace(os.sep, "/") for f in files]
    return sorted(out)


def game_key(game):
    """One folder is one record, however its path is written."""
    return os.path.normcase(os.path.realpath(game))


def record_of(state, game):
    games = state.setdefault("games", {})
    return games.setdefault(game_key(game), {"path": game, "engine": {}})


def _keep(dst, backup, rel):
    """Move what stands at `dst` into the backup folder of this run."""
    kept = os.path.join(backup, *rel.split("/"))
    os.makedirs(os.path.dirname(kept), exist_ok=True)
    shutil.move(dst, kept)
    return kept


def deploy_engine(engine_dir, game, state, log=print, save=None):
    """Copy the engine into the game folder. The record of that folder says
    for each file: our hash, the copy kept of what stood there first
    (`kept`), or that the same file was the player's already (`theirs`, never
    removed). `save(state)` is called after every file, so a copy that fails
    half way loses nothing."""
    files = engine_files(engine_dir)
    if paths.engine_name() not in files or \
            not os.path.isfile(os.path.join(engine_dir, paths.engine_name())):
        raise FileNotFoundError(f"no engine in {engine_dir}")
    # the program itself first: while the game runs it cannot be replaced,
    # and then nothing else is touched either
    files.sort(key=lambda rel: rel != paths.engine_name())
    record = record_of(state, game)["engine"]
    state["game"] = game
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = os.path.join(game, BACKUP, stamp)
    n = 1
    while os.path.exists(backup):
        n += 1
        backup = os.path.join(game, BACKUP, f"{stamp}-{n}")
    for rel in files:
        src = os.path.join(engine_dir, *rel.split("/"))
        dst = os.path.join(game, *rel.split("/"))
        new = _sha(src)
        known = record.get(rel)
        entry = dict(known or {})
        there = os.path.isfile(dst)
        if there and rel == CONFIG:
            # the player's settings of the engine: never written over
            if not known:
                record[rel] = {"sha256": new, "theirs": True}
            continue
        old = _sha(dst) if there else None
        ours = (known or {}).get("sha256"), (known or {}).get("was")
        if old == new:
            if not known:
                entry["theirs"] = True
        elif there and (not known or known.get("theirs")
                        or old not in ours):
            kept = _keep(dst, backup, rel)
            log(f"Kept your {rel}: {kept}")
            entry.setdefault("kept", kept)
            entry.pop("theirs", None)
        elif not there:
            entry.pop("theirs", None)
        entry["sha256"] = new
        entry.pop("was", None)
        if old != new and known and not known.get("theirs") and old in ours:
            entry["was"] = old      # still ours if the copy below fails
        record[rel] = entry
        if save:
            save(state)
        if old != new:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            part = dst + ".part"
            try:
                shutil.copyfile(src, part)
                os.replace(part, dst)
            finally:
                if os.path.isfile(part):
                    os.remove(part)
        entry.pop("was", None)
        if rel == paths.engine_name():
            os.chmod(dst, 0o755)
    if save:
        save(state)
    log(f"Engine installed into {game} ({len(files)} files)")
    return os.path.join(game, paths.engine_name())


def install_base(packs, log=print):
    import basepack as tool
    if not basepack.problems() and not tool.outdated(basepack.base_dir()):
        log("Base pack: already installed")
        return
    zip_path = os.path.join(packs, BASE_ZIP)
    log("Installing the base pack (the pictures)...")
    # a package that carries the zip uses it; the small one downloads
    # (work order 450)
    failed = 1
    if os.path.isfile(zip_path):
        failed = tool.install(zip_path, basepack.base_dir())
    if failed:      # none there, or one an earlier set-up left behind
        failed = tool.fetch(basepack.base_dir(), log=log)
    if failed or basepack.problems():
        raise RuntimeError("the pictures could not be installed; check the "
                           "internet connection and set up again")


def extract(game, engine, log=print):
    """Read the texts and pictures from the player's own game files
    (`setup.py --extract`). A failure is said and is not the end: the game
    runs, some texts and pictures show their fallbacks."""
    log("Reading texts and pictures from your Master of Orion 2 "
        "(a few minutes)...")
    proc = subprocess.Popen(
        [sys.executable, os.path.join(TOOLS, "setup.py"), "--game", game,
         "--engine", engine, "--extract", "--skip-smoke", "--packaged"],
        cwd=TREE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
        errors="replace", env=dict(os.environ, PYTHONUTF8="1",
                                  PYTHONUNBUFFERED="1",
                                  PYGAME_HIDE_SUPPORT_PROMPT="1"))
    for line in proc.stdout:
        log("  " + line.rstrip())
    return proc.wait() == 0


def app_version(tree=TREE):
    try:
        with open(os.path.join(tree, "VERSION.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "tree"


def install(package, game, log=print, read_game=True):
    """The whole installation. Raises with a sentence on what failed."""
    game = os.path.abspath(os.path.expanduser(game))
    if not paths._has_marker(game):
        raise RuntimeError(f"{game} is not a Master of Orion 2 folder (no "
                           f"{paths.GAME_MARKER} in it or its DATA folder)")
    packs = os.path.join(package, "packs")
    state = read_state()
    # recorded BEFORE each install, so a run that stops half way can still
    # be uninstalled; only a folder that was not there is ours to remove
    if not os.path.isdir(basepack.base_dir()):
        state["made_base"] = basepack.base_dir()
        write_state(state)
    install_base(packs, log)
    engine = deploy_engine(os.path.join(package, "engine"), game, state, log,
                           save=write_state)
    paths.remember(engine, game)
    if read_game and not extract(game, engine, log):
        log("Some texts or pictures could not be read from your game; the "
            "lines above say which. OrionLayer still starts.")
    state["version"] = app_version()
    write_state(state)
    log("Done.")
    return state


def remove_made(state, log=print):
    """Remove the pack folder this installer created, and what was derived
    from the look in it. A folder that was there stays."""
    folder = state.pop("made_base", None)
    if folder and os.path.isdir(folder):
        shutil.rmtree(folder, ignore_errors=True)
        log(f"Removed the base pack: {folder}")
        shutil.rmtree(os.path.join(usermod.user_dir(), "graphics_mods_cache",
                                   "astra"), ignore_errors=True)


def _remove_engine(record, log):
    """One game folder. Returns the entries that could not be handled."""
    game, left = record["path"], {}
    for rel, entry in record["engine"].items():
        dst = os.path.join(game, *rel.split("/"))
        kept = entry.get("kept")
        if entry.get("theirs"):
            continue
        try:
            if os.path.isfile(dst):
                if _sha(dst) not in (entry["sha256"], entry.get("was")):
                    log(f"Left in place (changed since): {dst}" + (
                        f"  -- your earlier file: {kept}" if kept else ""))
                    continue
                os.remove(dst)
            if kept and os.path.isfile(kept):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.move(kept, dst)
                log(f"Restored your {rel}")
        except OSError as err:
            log(f"Could not remove {dst}: {err}")
            left[rel] = entry
    rules = os.path.join(game, "data", enginerules.RULES_CFG)
    if os.path.isfile(rules):       # the launcher's copy, not the player's
        os.remove(rules)
    for root, _dirs, _files in os.walk(os.path.join(game, BACKUP),
                                       topdown=False):
        try:
            os.rmdir(root)          # only what is empty goes
        except OSError:
            pass
    return left


def forget_engine_paths(games):
    """The settings must not go on naming an engine that was taken out."""
    s = usersettings.load()
    engine = s.get(paths.ENGINE_KEY)
    if engine and not os.path.isfile(engine) and \
            game_key(os.path.dirname(engine)) in games:
        s.set(paths.ENGINE_KEY, "")
        usersettings.save(s)


def uninstall(log=print):
    """Take out what the install put in, from every game folder it went
    into: the engine files (a file the player changed since stays, one that
    was theirs already stays, what was kept goes back) and the pack folders
    it created. Settings, saves and mod folders stay: they are the player's.
    False when something could not be removed; the record stays for that."""
    state = read_state()
    games = state.get("games", {})
    handled, away = set(), []
    for key in list(games):
        if not os.path.isdir(games[key]["path"]):
            log(f"Not reachable, so nothing there was removed (the record "
                f"stays): {games[key]['path']}")
            away.append(key)
            continue
        handled.add(key)
        left = _remove_engine(games[key], log)
        if left:
            games[key]["engine"] = left
        else:
            del games[key]
    if set(games) - set(away):
        write_state(state)
        log("Not everything could be removed. Close the game and uninstall "
            "again.")
        return False
    forget_engine_paths(handled)
    remove_made(state, log)
    if away:
        state.pop("version", None)
        write_state(state)
    elif os.path.isfile(state_file()):
        os.remove(state_file())
    log("OrionLayer was taken out. Your saves, settings and mod folders "
        f"stay (settings in {usermod.user_dir()}).")
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--package", default=os.path.dirname(TREE))
    ap.add_argument("--game", default="")
    ap.add_argument("--uninstall", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.uninstall:
            return 0 if uninstall() else 1
        game = a.game or find_game()
        if not game:
            print("No Master of Orion 2 folder found; name it with --game.")
            return 1
        install(a.package, game)
    except (RuntimeError, OSError) as err:
        print(f"Not installed: {err}")
        return 1
    return 0


if __name__ == "__main__":
    from core import winhost
    winhost.narrow_console_survives()
    sys.exit(main())
