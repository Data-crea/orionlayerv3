#!/usr/bin/env python3
"""Bring an installed OrionLayer up to date — work order 450.

HD EXTENSION installer. An installed package asks a small file, the update
feed, whether there is a newer build. It holds, per system:

    {"format": 1, "windows": {"build": 1766..., "version": "...",
     "requirements": "<sha256>",
     "app":    {"url": ..., "size": n, "sha256": ...},
     "engine": {"url": ..., "size": n, "sha256": ..., "digest": ...}}}

Only what changed is loaded: the program (a few MB), the engine when its files
differ from the installed ones (`digest`), and then `tools/install.py` of the NEW
program brings the pictures (single files, `tools/remotezip.py`) and the
engine in the game folder up to date. Nothing is loaded before the player
says yes, every download is checked against the feed's sha256, and without a
network the game starts as before. `requirements` names the Python packages
the program needs: when it differs, only a new installer can help.

`dev:tools/update_release.py` makes the feed. The player's saves, settings
and mod folder are not touched.
"""
import hashlib
import http.client
import json
import os
import shutil
import sys
import urllib.request
import zipfile

import winroots

FEED = ("https://github.com/Data-crea/orionlayerv3/releases/download/"
        "update-feed/update.json")
FEED_ENV = "ORIONLAYER_UPDATE_FEED"
#: In the package: the build's number, its files, the engine's digest.
BUILD, FILES, ENGINE_MARK = "BUILD.txt", "FILES.txt", "DIGEST.txt"
#: In the package: an update that is loaded and not yet in place.
STAGE, READY = "update_staged", "READY"
LIMIT = 512 * 1024 ** 2
ERRORS = (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile,
          http.client.HTTPException)


def system():
    return "windows" if sys.platform.startswith("win") else "linux"


def _read(path, default=""):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return default


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def files_of(folder):
    """The files of a package part, without the three notes beside them."""
    out = []
    for root, _dirs, files in os.walk(folder):
        out += [os.path.relpath(os.path.join(root, f), folder)
                .replace(os.sep, "/") for f in files]
    return sorted(set(out) - {BUILD, FILES, ENGINE_MARK})


def digest(folder):
    """One number for a folder's files and their contents."""
    h = hashlib.sha256()
    for rel in files_of(folder):
        h.update(f"{rel}\0{sha_file(os.path.join(folder, rel))}\n".encode())
    return h.hexdigest()


def stamp(folder, build):
    """Write what an update needs to know about a package part."""
    for name, text in ((FILES, "\n".join(files_of(folder))),
                       (ENGINE_MARK, digest(folder)), (BUILD, str(build))):
        with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
            f.write(text + "\n")


def check(package, url=None, timeout=4, name=None):
    """The update that is offered, or None: no network, no newer build, a
    package that is not an installed build. `info["size"]` is what would be
    loaded now, `info["new_installer"]` that a new installer is needed."""
    app = os.path.join(package, "app")
    build = _read(os.path.join(app, BUILD))
    if not build.isdigit():
        return None
    url = url or os.environ.get(FEED_ENV) or FEED
    try:
        winroots.use()
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            feed = json.loads(resp.read(1 << 20))
        info = dict(feed[name or system()])
        info["version"] = str(info["version"])
        if feed["format"] != 1 or int(info["build"]) <= int(build):
            return None
        req = os.path.join(app, "requirements.txt")
        info["new_installer"] = info["requirements"] != sha_file(req)
        engine_new = info["engine"]["digest"] != _read(
            os.path.join(package, "engine", ENGINE_MARK))
        info["parts"] = ["app"] + (["engine"] if engine_new else [])
        info["size"] = sum(int(info[p]["size"]) for p in info["parts"])
    except ERRORS:
        return None
    return info


def download(part, path, timeout=60):
    """One part of the update to `path`, checked against the feed."""
    got = 0
    winroots.use()
    with urllib.request.urlopen(part["url"], timeout=timeout) as resp, \
            open(path, "wb") as out:
        while True:
            block = resp.read(1 << 20)
            if not block:
                break
            got += len(block)
            if got > LIMIT:
                raise ValueError("the download is larger than it may be")
            out.write(block)
    if got != part["size"] or sha_file(path) != part["sha256"]:
        raise ValueError(f"{part['url']} did not arrive whole")


def unpack(zip_path, folder):
    """Every file of the zip into `folder`; a path that leaves it is
    refused."""
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or ":" in name or \
                    ".." in name.split("/"):
                raise ValueError(f"unsafe path in the update: {name}")
        z.extractall(folder)


def _lines(path):
    return set(_read(path).splitlines())


def _place(src, dst):
    """One file, whole or not at all."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst + ".part")
    os.replace(dst + ".part", dst)


def put(staged, target):
    """Copy a staged tree over `target`, the three notes last and the build
    number last of all: they say what is there, so they are written when it
    is. A file of the old build that the new one no longer has goes; what
    setup made from the player's game is in no list and stays. Run again
    after an interruption, it finishes."""
    old = _lines(os.path.join(target, FILES))
    # lower case: Windows takes Foo.py and foo.py for one file
    new = {n.lower() for n in _lines(os.path.join(staged, FILES))}
    notes = (ENGINE_MARK, FILES, BUILD)
    for rel in files_of(staged):
        parts = rel.split("/")
        _place(os.path.join(staged, *parts), os.path.join(target, *parts))
    for rel in sorted(old):
        path = os.path.join(target, *rel.split("/"))
        if rel and rel.lower() not in new and ".." not in rel.split("/") \
                and os.path.isfile(path):
            os.remove(path)
    for name in notes:
        if os.path.isfile(os.path.join(staged, name)):
            _place(os.path.join(staged, name), os.path.join(target, name))


def pending(package):
    """True when a loaded update is not yet (wholly) in place."""
    return os.path.isfile(os.path.join(package, STAGE, READY))


def finish(package):
    """Put the loaded update in place. The start calls this again until it
    has gone through: a half copied program is never started."""
    stage = os.path.join(package, STAGE)
    for part in ("engine", "app"):
        if os.path.isdir(os.path.join(stage, part)):
            put(os.path.join(stage, part), os.path.join(package, part))
    os.remove(os.path.join(stage, READY))
    shutil.rmtree(stage, ignore_errors=True)


def apply(package, info, log=print):
    """Load and put in place. Raises with a sentence on what failed; nothing
    is changed before every part has arrived and unpacked."""
    stage = os.path.join(package, STAGE)
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    try:
        for part in info["parts"]:
            log(f"Loading the new {'engine' if part == 'engine' else 'program'}"
                f" ({info[part]['size'] / 1e6:.1f} MB)...")
            path = os.path.join(stage, part + ".zip")
            download(info[part], path)
            unpack(path, os.path.join(stage, part))
            os.remove(path)
        with open(os.path.join(stage, READY), "w", encoding="ascii") as f:
            f.write("loaded\n")
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    finish(package)
