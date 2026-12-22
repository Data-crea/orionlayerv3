#!/usr/bin/env python3
"""The Astra look as one downloadable pack — work order 447 part 5.

    python tools/astrapack.py fetch               # download this tree's pack and install it
    python tools/astrapack.py install PACK.zip    # install a zip you have
    python tools/astrapack.py check               # the installed folder, file by file
    python tools/astrapack.py make SRC OUT.zip    # the zip from a mod folder (maintainer)
    python tools/astrapack.py release OUT.zip     # tag and upload command (maintainer)

HD EXTENSION. Astra is OrionLayer's look (decision 106, amended 22 December
2026), shipped as a graphics mod (decision 72's picture slots, the frames of
`core/frameslot.py`) that `core/graphicsmods` lays under every choice.
Its pictures are not in the repository, like the base pack's, but they are
too many for a manifest of every file (2300 files would be 340 KB of JSON,
over decision 6's 40 KB), so `astrapack.json` pins the ONE zip: its size,
its sha256 and its file count. `install` checks the zip's hash before it
unpacks anything, unpacks only plain relative paths, and puts the mod into
`<user dir>/graphics_mods/astra` — where the Settings tab finds it. A
folder that is already there is moved to `graphics_mods/_replaced/`, never
deleted.

The pack's licence is Data's to name (the pictures are generated): while
`astrapack.json` has no `licence`, `release` refuses to print an upload
command.
"""
import argparse
import hashlib
import http.client
import json
import os
import shutil
import sys
import time
import zipfile

TREE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TREE)
from core import usermod  # noqa: E402

MANIFEST = os.path.join(TREE, "astrapack.json")
MOD_ID = "astra"
ASSET = "orionlayer-astra-pack.zip"
REPO = "Data-crea/orionlayerv3"
URL_ENV = "ORIONLAYER_ASTRA_PACK_URL"
#: The most a download may be (the pack is about 400 MB).
FETCH_LIMIT = 1536 * 1024 ** 2


def manifest(path=None):
    with open(path or MANIFEST, encoding="utf-8") as f:
        return json.load(f)


def tag(man=None):
    return "astra-pack-" + (man or manifest())["sha256"][:12]


def url(man=None):
    return os.environ.get(URL_ENV) or (
        f"https://github.com/{REPO}/releases/download/{tag(man)}/{ASSET}")


def target():
    return os.path.join(usermod.user_dir(), "graphics_mods", MOD_ID)


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _plain(name):
    """A zip entry that stays inside the mod folder."""
    parts = name.replace("\\", "/").split("/")
    return bool(name) and not name.startswith("/") and ".." not in parts \
        and not any(":" in part for part in parts)


def verify_zip(path, man=None):
    """[] when `path` is the pack this tree pins, else what differs."""
    man = man or manifest()
    faults = []
    if os.path.getsize(path) != man["size"]:
        faults.append(f"size {os.path.getsize(path)}, expected {man['size']}")
    elif _sha_file(path) != man["sha256"]:
        faults.append("sha256 differs from astrapack.json")
    return faults


def install(zip_path, man=None, log=print):
    """Check the zip's hash, then unpack into the user's graphics_mods;
    0 or 1. Nothing is touched unless the zip is the pinned one."""
    man = man or manifest()
    try:
        faults = verify_zip(zip_path, man)
    except OSError as err:
        log(f"{zip_path} cannot be read ({err}).")
        return 1
    if faults:
        log(f"{zip_path} is not the Astra pack this OrionLayer expects "
            f"({faults[0]}); nothing installed.")
        return 1
    dest = target()
    try:
        with zipfile.ZipFile(zip_path) as z:
            names = [n for n in z.namelist() if not n.endswith("/")]
            if not all(_plain(n) for n in names) or len(names) != man["files"]:
                log("The zip holds an unexpected file list; nothing installed.")
                return 1
            stage = dest + ".incoming"
            if os.path.exists(stage):
                log(f"{stage} is in the way (an earlier install broke off); "
                    "move it aside and run again.")
                return 1
            try:
                for n in names:
                    out = os.path.join(stage, *n.split("/"))
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    with z.open(n) as src, open(out, "wb") as f:
                        f.write(src.read())
            except BaseException:
                # a full disk or Ctrl-C must not leave a half folder that
                # blocks the next install (it is our own staging folder)
                shutil.rmtree(stage, ignore_errors=True)
                raise
    except zipfile.BadZipFile as err:
        log(f"What was downloaded is not a zip file ({err}).")
        return 1
    except OSError as err:
        log(f"The pack could not be unpacked ({err}); nothing installed.")
        return 1
    old = None
    try:
        if os.path.exists(dest):
            old = os.path.join(os.path.dirname(dest), "_replaced",
                               MOD_ID + time.strftime("-%Y%m%d-%H%M%S"))
            os.makedirs(os.path.dirname(old), exist_ok=True)
            os.rename(dest, old)
            log(f"The mod folder that was there is kept: {old}")
        os.rename(stage, dest)
        with open(marker(), "w", encoding="ascii") as f:
            f.write(man["sha256"] + "\n")
    except OSError as err:
        # HD EXTENSION windows: a folder with an open file (the running
        # game, a virus scanner) cannot be renamed there
        shutil.rmtree(stage, ignore_errors=True)
        if old and os.path.isdir(old) and not os.path.exists(dest):
            try:
                os.rename(old, dest)
            except OSError:
                log(f"The folder that was there is now {old}.")
        log(f"The new pack could not be put into place ({err}). Close "
            "OrionLayer and any window on that folder, then run this again.")
        return 1
    log(f"Installed {len(names)} files into {dest}. It is OrionLayer's look "
        "from the next start.")
    return 0


def marker():
    """Which pack stands in `target()`: a file beside the folder."""
    return target() + ".sha256"


def check(log=print):
    """The installed folder against the pinned file count and mod.json."""
    man, dest = manifest(), target()
    if not os.path.isfile(os.path.join(dest, "mod.json")):
        log(f"The Astra pack is not installed ({dest}).")
        return 1
    try:
        with open(marker(), encoding="ascii") as f:
            there = f.read().strip()
    except OSError:
        there = ""              # put there before the marker existed
    if there and there != man["sha256"]:
        log(f"{dest} holds another pack than this OrionLayer's.")
        return 1
    n = sum(len(fs) for _, _, fs in os.walk(dest))
    if n != man["files"]:
        log(f"{dest} holds {n} files, the pack has {man['files']}.")
        return 1
    log(f"Astra pack: ok — {n} files in {dest}")
    return 0


def _discard(path, folder):
    try:
        os.remove(path)
    except OSError:
        pass
    try:
        os.rmdir(folder)
    except OSError:
        pass


def fetch(link=None, log=print, timeout=600):
    import tempfile
    import urllib.request
    link = link or url()
    log(f"Fetching the Astra pack: {link}")
    tmp = tempfile.mkdtemp(prefix="orionlayer_astra_")
    path = os.path.join(tmp, ASSET)
    try:
        with urllib.request.urlopen(link, timeout=timeout) as resp, \
                open(path, "wb") as out:
            got = 0
            for block in iter(lambda: resp.read(1 << 20), b""):
                got += len(block)
                if got > FETCH_LIMIT:
                    raise OSError(f"larger than {FETCH_LIMIT} bytes")
                out.write(block)
    except (OSError, ValueError, http.client.HTTPException) as err:
        log(f"The Astra pack could not be downloaded ({err}).")
        _discard(path, tmp)
        return 1
    try:
        return install(path, log=log)
    finally:
        _discard(path, tmp)


def make(src, out, log=print):
    """Zip the mod folder `src` (sorted, stored, fixed timestamps, so the
    same folder is the same zip) and write `astrapack.json` for it."""
    if not os.path.isfile(os.path.join(src, "mod.json")):
        log(f"{src} has no mod.json: not a mod folder.")
        return 1
    rels = sorted(os.path.relpath(os.path.join(r, f), src).replace(os.sep, "/")
                  for r, _, fs in os.walk(src) for f in fs)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
        for rel in rels:
            info = zipfile.ZipInfo(rel, (2026, 12, 21, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            with open(os.path.join(src, *rel.split("/")), "rb") as f:
                z.writestr(info, f.read())
    old = manifest() if os.path.exists(MANIFEST) else {}
    man = {"asset": ASSET, "repo": REPO, "files": len(rels),
           "size": os.path.getsize(out), "sha256": _sha_file(out)}
    if old.get("licence"):
        man["licence"] = old["licence"]
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(man, f, indent=2)
        f.write("\n")
    log(f"{out}: {len(rels)} files, {man['size'] / 1e6:.1f} MB; "
        f"astrapack.json rewritten (tag {tag(man)})")
    return 0


def missing(src):
    """The pictures the Astra code asks for by name (`core.usermod.SLOTS`,
    the `*_astra/` folders of `assets/shared`) that the mod folder `src` does
    not hold. Work order 448: the first pack was zipped without them, because
    they lay in the maintainer's own mod folder, and a player's main menu
    showed six empty buttons."""
    return [s for s in usermod.SLOTS
            if s.startswith("assets/shared/") and "_astra/" in s
            and not os.path.isfile(os.path.join(src, "files", *s.split("/")))]


def release(out, log=print):
    man = manifest()
    if not man.get("licence"):
        log("astrapack.json has no `licence`: Data names it first; no "
            "upload command is printed.")
        return 1
    if verify_zip(out, man):
        log(f"{out} is not the pinned zip; run `make` first.")
        return 1
    log(f"release tag: {tag(man)}")
    log(f"upload: gh release create {tag(man)} {out}#{ASSET} "
        f"--repo {REPO} --title \"Astra pack {tag(man)[11:]}\" "
        f"--notes \"The Astra look for OrionLayer ({man['licence']}).\"")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch")
    sub.add_parser("check")
    p = sub.add_parser("install")
    p.add_argument("zip")
    p = sub.add_parser("make")
    p.add_argument("src")
    p.add_argument("out")
    p = sub.add_parser("release")
    p.add_argument("out")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        return fetch()
    if a.cmd == "check":
        return check()
    if a.cmd == "install":
        return install(a.zip)
    if a.cmd == "make":
        gone = missing(a.src)
        if gone:
            print(f"{a.src} misses {len(gone)} of the pictures the Astra code "
                  f"draws with, for example files/{gone[0]}; no pack made.")
            return 1
        return make(a.src, a.out)
    return release(a.out)


if __name__ == "__main__":
    from core import winhost
    winhost.narrow_console_survives()
    sys.exit(main())
