"""The engine of a git clone, beside the program — work order 467.

HD EXTENSION launcher. An installed package gets its engine from the update
feed. A copy built from source has the engine's clone beside it (`../orion2re`,
README "Building from source"), and `git pull` of OrionLayer alone leaves it
old, with nothing saying so. So the clone is compared with its upstream too.
On Linux, in the layout `tools/install.sh` makes, "Update now" pulls it and
runs that script; anywhere else the panel says that it has to be done by hand.

A clone with changes or commits of its own is never touched.
"""
import os
import subprocess
import sys

import version_check
from core import paths

#: In the clone's build folder (git ignores it): pulled and not yet built.
#: `tools/install.sh` removes it when the build went through.
UNBUILT = os.path.join("out", ".orionlayer_unbuilt")
#: Loading a new submodule on a slow line takes far longer than a check.
LOAD_TIMEOUT = 1800


def find(tree):
    """The engine's clone of the program in `tree`, or None."""
    found = version_check.find_tree(
        [None, os.path.join(os.path.dirname(tree), "orion2re"),
         "~/orion2re"])
    if found and os.path.exists(os.path.join(found, ".git")):
        return found
    return None


def builds_here(tree, clone):
    """True when `tools/install.sh` rebuilds the engine that is played."""
    if not sys.platform.startswith("linux"):
        return False
    beside = os.path.join(os.path.dirname(tree), "orion2re")
    game = paths.game_dir()
    return (os.path.realpath(clone) == os.path.realpath(beside)
            and os.path.realpath(paths.engine()) == os.path.realpath(
                os.path.join(game, paths.engine_name())))


def state(tree, git):
    """None when the engine is current or cannot be told; else `clone`,
    `head` (the upstream's) and `auto` (True: "Update now" can do it)."""
    clone = find(tree)
    if clone is None:
        return None
    try:
        upstream = git(clone, "rev-parse", "--abbrev-ref", "@{u}")
        git(clone, "fetch", "--quiet", upstream.split("/")[0])
        behind = int(git(clone, "rev-list", "--count", "HEAD..@{u}"))
        if not behind and not os.path.exists(os.path.join(clone, UNBUILT)):
            return None
        ahead = int(git(clone, "rev-list", "--count", "@{u}..HEAD"))
        # submodules are not "changes": one left behind by a pull is what
        # `update` puts right, and it never forces one
        changed = git(clone, "status", "--porcelain", "--untracked-files=no",
                      "--ignore-submodules=all")
        head = git(clone, "rev-parse", "--short", "@{u}")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return {"clone": clone, "head": head,
            "auto": not ahead and not changed and builds_here(tree, clone)}


def update(found, log, tree, git, run):
    """Pull the engine and build it. True when it is built."""
    clone = found["clone"]
    unbuilt = os.path.join(clone, UNBUILT)
    os.makedirs(os.path.dirname(unbuilt), exist_ok=True)
    with open(unbuilt, "w", encoding="utf-8") as f:
        f.write(found["head"] + "\n")
    log("Loading the engine...")
    git(clone, "pull", "--ff-only", "--quiet", timeout=LOAD_TIMEOUT)
    git(clone, "submodule", "update", "--init", "--recursive", "--quiet",
        timeout=LOAD_TIMEOUT)
    log("Building the engine. This takes a few minutes...")
    if not run(["sh", os.path.join(tree, "tools", "install.sh"),
                paths.game_dir()], log, tree):
        log("The engine was not built. README, \"Updating\".")
        return False
    if os.path.exists(unbuilt):
        os.remove(unbuilt)
    return True
