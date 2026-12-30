"""What the launcher's UPDATES panel does — work order 457.

HD EXTENSION launcher. NOTHING IS LOADED WITHOUT A CLICK: a check only asks,
and an update can be left for later or skipped for good.

Two kinds of copy. An installed package (`ORIONLAYER_PACKAGE`, set by
`tools/installer_gui.py`) asks the update feed (`tools/update.py`). A git
clone is compared with its upstream branch and brought forward only when it
has no changes of its own (`git pull --ff-only`, then setup). The engine
clone beside it is compared and rebuilt too (`launcher/engine.py`).
"""
import os
import subprocess
import sys

from core.config import BASE_DIR

sys.path.append(os.path.join(BASE_DIR, "tools"))

from launcher import engine as engines  # noqa: E402  (needs tools/)

PACKAGE_ENV = "ORIONLAYER_PACKAGE"
GIT_TIMEOUT = 25


def package(environ=None):
    return (os.environ if environ is None else environ).get(PACKAGE_ENV)


def _git(tree, *args, timeout=GIT_TIMEOUT):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")   # never ask, never hang
    got = subprocess.run(["git", "-C", tree, *args], capture_output=True,
                         text=True, encoding="utf-8", errors="replace",
                         timeout=timeout, env=env,
                         stdin=subprocess.DEVNULL)
    if got.returncode != 0:
        raise OSError(got.stderr.strip() or f"git {args[0]} failed")
    return got.stdout.strip()


def installed_version(tree=BASE_DIR, environ=None):
    """The short name of what runs."""
    if package(environ):
        try:
            with open(os.path.join(tree, "VERSION.txt"),
                      encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            return "?"
    from core.config import build_id
    return build_id(tree)[0]


def stamp(tree=BASE_DIR, environ=None):
    """What changes when an update changes any file of what runs."""
    folder = package(environ)
    if folder:
        import update
        return (installed_version(tree, environ), update.pending(folder),
                update._read(os.path.join(folder, "app", update.BUILD)))
    return installed_version(tree, environ)


def check(tree=BASE_DIR, environ=None):
    """`{"state": ...}`: "current"; "available" with what `apply` needs;
    "dirty" (a clone with changes of its own that is behind); "none" (no way
    to update this copy); "no_answer"."""
    if package(environ):
        return _check_package(package(environ))
    if not os.path.exists(os.path.join(tree, ".git")):
        return {"state": "none"}
    try:
        upstream = _git(tree, "rev-parse", "--abbrev-ref", "@{u}")
    except (OSError, subprocess.SubprocessError):
        return {"state": "none"}
    try:
        _git(tree, "fetch", "--quiet", upstream.split("/")[0])
        behind = int(_git(tree, "rev-list", "--count", "HEAD..@{u}"))
        engine = engines.state(tree, _git)
        if not behind:
            if not engine:
                return {"state": "current"}
            if not engine["auto"]:
                return {"state": "engine_manual"}
            return {"state": "available", "kind": "git", "behind": 0,
                    "version": engine["head"], "build": engine["head"],
                    "notes": [], "engine": engine}
        ahead = int(_git(tree, "rev-list", "--count", "@{u}..HEAD"))
        changed = _git(tree, "status", "--porcelain", "--untracked-files=no")
        notes = _git(tree, "log", "--format=%s", "-5", "HEAD..@{u}")
        head = _git(tree, "rev-parse", "--short", "@{u}")
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"state": "no_answer"}
    return {"state": "dirty" if changed or ahead else "available",
            "kind": "git", "behind": behind, "version": head,
            "build": f"{head}+{engine['head']}" if engine else head,
            "notes": notes.splitlines(), "engine": engine}


def _check_package(folder):
    import update
    app = os.path.join(folder, "app")
    build = update._read(os.path.join(app, update.BUILD))
    if not build.isdigit():
        return {"state": "none"}
    info = update.check(folder, timeout=6)
    if info is None:
        # `update.check` says None both for "nothing newer" and for "no
        # answer"; a launcher must not call the second one up to date
        return {"state": "current" if _feed_answers(update) else "no_answer"}
    return {"state": "available", "kind": "package", "info": info,
            "version": info["version"], "build": int(info["build"]),
            "size": info["size"],
            "new_installer": bool(info.get("new_installer"))}


def _feed_answers(update):
    import urllib.request
    try:
        update.winroots.use()
        url = os.environ.get(update.FEED_ENV) or update.FEED
        with urllib.request.urlopen(url, timeout=6) as resp:
            resp.read(1)
        return True
    except update.ERRORS:
        return False


def _run(argv, log, tree):
    return _code(argv, log, tree) == 0


def _code(argv, log, tree):
    proc = subprocess.Popen(
        argv, cwd=tree, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
        errors="replace", env=dict(os.environ, PYTHONUTF8="1",
                                   PYTHONUNBUFFERED="1"))
    for line in proc.stdout:
        log(line.rstrip())
    return proc.wait()


def apply(found, log, tree=BASE_DIR, environ=None):
    """Load and put in place the update `check` offered. True when it is."""
    if found.get("kind") == "package":
        import install
        import installer_extras
        game = install.read_state().get("game")
        if not game:
            log("No installation is recorded; run the set-up.")
            return False
        return installer_extras.bring_up_to_date(
            package(environ), found["info"], game, log)
    if found.get("state") != "available":
        return False
    if found.get("behind", 1):
        _git(tree, "pull", "--ff-only", "--quiet")
        log("The program is updated.")
    engine = found.get("engine")
    if engine and engine["auto"]:       # install.sh ends with the set-up
        return engines.update(engine, log, tree, _git, _run)
    log("Setting up...")
    python = sys.executable
    ok = _run([python, os.path.join(tree, "tools", "setup.py"), "--extract",
               "--skip-smoke"], log, tree)
    rc = _code([python, os.path.join(tree, "tools", "version_check.py")],
               log, tree)
    if rc == 1:     # 2: there is no engine source here to look at
        log("The engine needs a rebuild: tools/install.sh <game folder>")
        return False
    return ok


def films():
    """[(race, size in MB, installed)], by name."""
    import films as tool
    data = tool.listing()
    return [(race, data["races"][race]["size"] / 1e6, tool.installed(race))
            for race in sorted(data["races"])]


def fetch_films(races, log, settings_load, settings_save):
    import films as tool
    failed = tool.fetch(races, log)
    if len(failed) < len(races):    # they lie in the mod folder: switch it on
        s = settings_load()
        s.set("user_mod", "on")
        settings_save(s)
    return not failed
