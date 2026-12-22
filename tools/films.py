#!/usr/bin/env python3
"""The ambassadors' films, race by race — work order 450.

    python tools/films.py                  # what there is, what is installed
    python tools/films.py alkari darlok    # or: all

HD EXTENSION installer, OPTIONAL: without a film the audience shows its
still picture. `films.json` names the release and each race's zip with its
size and sha256; a zip is checked before it is unpacked into the mod folder
(`files/screens/audience/assets/video/<race>/`), where a player would put it
by hand.
"""
import json
import os
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(TOOLS)
for _p in (TREE, TOOLS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import update  # noqa: E402
from core import usermod  # noqa: E402

LIST = os.path.join(TREE, "films.json")
VIDEO = ("files", "screens", "audience", "assets", "video")


def listing(path=LIST):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def installed(race, folder=None):
    return os.path.isdir(os.path.join(folder or usermod.mod_dir(),
                                      *VIDEO, race))


def fetch(races, log=print, folder=None, data=None):
    """Load and unpack the named races; the list of those that failed. A film
    appears whole or not at all, and one that is there already is left: it may
    be the player's own."""
    data = data or listing()
    folder = folder or usermod.mod_dir()
    os.makedirs(folder, exist_ok=True)
    failed = []
    for race in races:
        entry = data["races"][race]
        target = os.path.join(folder, *VIDEO, race)
        if os.path.exists(target):
            log(f"The {race.title()} have a film already; it is left as it "
                "is.")
            continue
        log(f"Loading the film of the {race.title()} "
            f"({entry['size'] / 1e6:.0f} MB)...")
        part = {"url": data["url"] + entry["file"], "size": entry["size"],
                "sha256": entry["sha256"]}
        try:
            # beside the target, so that the last step is a rename
            with tempfile.TemporaryDirectory(prefix=".orionlayer_film_",
                                             dir=folder) as tmp:
                path = os.path.join(tmp, entry["file"])
                update.download(part, path)
                update.unpack(path, os.path.join(tmp, "new"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                os.replace(os.path.join(tmp, "new", *VIDEO, race), target)
        except update.ERRORS as err:
            log(f"  not installed: {err}")
            failed.append(race)
    return failed


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    races = sorted(listing()["races"])
    if not argv:
        for race in races:
            print(f"{'installed' if installed(race) else '-':10} {race}")
        return 0
    chosen = races if argv == ["all"] else argv
    unknown = [r for r in chosen if r not in races]
    if unknown:
        print("No such race: " + ", ".join(unknown))
        return 1
    return 1 if fetch(chosen) else 0


if __name__ == "__main__":
    sys.exit(main())
