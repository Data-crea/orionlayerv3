#!/usr/bin/env python3
"""Build the engine OrionLayer needs, from the fork's source — work order 448
P2 (HD EXTENSION).

    python tools/engine_build.py linux   OUT   [--source /path/to/orion2re]
    python tools/engine_build.py macos   OUT   [--source /path/to/orion2re]
    python tools/engine_build.py windows OUT   [--source /path/to/orion2re]

`linux` and `macos` (Apple silicon) are native release builds. `windows`
is a MinGW-w64 cross build. All enable `-DORION2RE_EXT=ON`. The default
source is ~/orion2re. On macOS, prefer the checkout beside OrionLayer.
The build tree goes to `OUT/build`, never into the
source tree, and `OUT` gets what a player needs: the program, its `data/`
folder and `BUILDINFO.txt` with the exact commit. The engine looks for
`data/` beside itself and for the game's files in the same folder, so an
installer copies both into the game folder. Binaries are never committed.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

PRESETS = {"linux": ("linux-release", "orion2re"),
           "macos": ("osx-release", "orion2re"),
           "windows": ("mingw-win64-release", "orion2re.exe")}
#: What the engine reads at run time, beside its program.
DATA = ("data/base.zip", "data/orion2re.cfg", "data/mods")


def configure_args(target, source, build):
    """The documented build, as argument lists: configure, then compile."""
    preset = PRESETS[target][0]
    configure = ["cmake", "--preset", preset, "-S", source, "-B", build,
                 "-DORION2RE_EXT=ON", "-DORION2RE_GAME_DIR="]
    if target == "macos":
        configure.append("-DCMAKE_OSX_ARCHITECTURES=arm64")
    return [configure, ["cmake", "--build", build, "--target", "orion2re"]]


def commit_of(source):
    got = subprocess.run(["git", "-C", source, "rev-parse", "HEAD"],
                         capture_output=True, text=True)
    dirty = subprocess.run(["git", "-C", source, "status", "--porcelain",
                            "--untracked-files=no"],
                           capture_output=True, text=True).stdout.strip()
    return (got.stdout.strip() or "unknown") + (" (modified)" if dirty
                                                else "")


def collect(target, build, out, commit):
    """Copy the program and its data out of the build tree. Raises when
    something is missing: a package without `data/base.zip` starts and then
    fails in front of the player."""
    name = PRESETS[target][1]
    for rel in (name,) + DATA:
        if not os.path.exists(os.path.join(build, *rel.split("/"))):
            raise FileNotFoundError(f"the build made no {rel} in {build}")
    os.makedirs(os.path.join(out, "data"), exist_ok=True)
    shutil.copy2(os.path.join(build, name), os.path.join(out, name))
    for rel in DATA:
        src, dst = (os.path.join(d, *rel.split("/")) for d in (build, out))
        if os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)
    with open(os.path.join(out, "BUILDINFO.txt"), "w", encoding="utf-8") as f:
        f.write(f"orion2re for OrionLayer\ntarget: {target}\n"
                f"commit: {commit}\nbuild: cmake --preset "
                f"{PRESETS[target][0]} -DORION2RE_EXT=ON\n"
                "licence: GPL-3.0-or-later, source "
                "github.com/Data-crea/orion2re\n")


def build(target, source, out, run=subprocess.run):
    checker = Path(__file__).with_name("version_check.py")
    if subprocess.run([sys.executable, checker, source],
                      stdout=subprocess.DEVNULL).returncode:
        print(f"{source} is not the matching OrionLayer engine. Use the "
              "orionlayer fork from github.com/Data-crea/orion2re, or run "
              f'tools/version_check.py "{source}" for details.', file=sys.stderr)
        return 1
    tree = os.path.join(out, "build")
    for argv in configure_args(target, source, tree):
        if run(argv, cwd=source).returncode != 0:
            print(f"FAILED: {' '.join(argv)}")
            return 1
    collect(target, tree, out, commit_of(source))
    print(f"{target} engine in {out}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("target", choices=sorted(PRESETS))
    ap.add_argument("out")
    ap.add_argument("--source", help="engine source (default: ~/orion2re; "
                    "macos prefers the sibling checkout)")
    a = ap.parse_args(argv)
    source = a.source or "~/orion2re"
    if a.target == "macos" and a.source is None:
        sibling = Path(__file__).resolve().parents[2] / "orion2re"
        if sibling.is_dir():
            source = sibling
    return build(a.target, os.path.abspath(os.path.expanduser(source)),
                 os.path.abspath(os.path.expanduser(a.out)))


if __name__ == "__main__":
    sys.exit(main())
