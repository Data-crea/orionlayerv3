"""What choosing a language starts — work order 200 C.

The game's words in German come from the player's own German files
(`dev:doc/briefs/200-german-inventory.md`); `tools/setup.from_game()` names
each derived file and the extractor that writes it, per language. Choosing
German in Game Settings runs, in the background, every German extractor
whose file is absent (each its own process, as the mod switch's do,
`core/modsetup`). An extractor whose German source the installation lacks
fails, and its file stays absent — `core/lang.source` then reads the English
one. Nothing drawn changes before the restart the switch asks for.

`state()` is what the language row shows: idle, running (i of n), done
(how many German files exist now) — or, when `error` is set (no plan, a
step that raised, a job that stopped), a failure (work order 326 H1).
"""
import logging
import os
import shlex
import threading

from core import modsetup
from core.config import BASE_DIR

log = logging.getLogger("langsetup")

#: The extractors whose file holds every language (`tools/language_files.py`).
SHARED = ("techname_extract.py", "billtext_extract.py",
          "kentext_extract.py", "racestuf_extract.py")
#: The languages no second install is read for.
PACKED = ("fr", "es", "it")

_lock = threading.Lock()
_state = {"phase": "idle", "i": 0, "n": 0, "made": 0, "error": ""}


def plan(language, entries=None):
    """[(path, argv)]: the absent derived files of `language` with their
    extractor (the commands `setup.from_game` gives for that language)."""
    if entries is None:
        entries = modsetup.import_tool("setup").from_game(
            {"language": language})
    steps, seen = [], set()
    for path, _what, command in entries:
        if not path.endswith(f"_{language}.json") or os.path.exists(path) \
                or modsetup.PLACEHOLDER in command or command in seen:
            continue
        seen.add(command)           # one TECHNAME run writes three files
        argv = shlex.split(command)
        argv = argv[1:] if argv[:1] == ["python"] else argv
        # French, Spanish and Italian: only these hold every language in
        # one file of an English install; the other sources are absent, so
        # their extractors could only fail (work order 459)
        if language in PACKED and os.path.basename(argv[0]) not in SHARED:
            continue
        steps.append((path, argv))
    return steps


def state():
    with _lock:
        return dict(_state)


def plan_from(language, folder):
    """[(path, argv)] against the other install the player named
    (`language_dir`, `tools/language_files.py`): every extractor of the
    language, its files read from there."""
    language_files = modsetup.import_tool("language_files")
    return [(os.path.join(BASE_DIR, "assets", "shared", "names"), argv)
            for argv in language_files.steps(language, folder)]


def start(language, steps=None, runner=None, folder=None):
    """Begin in the background; nothing while one runs or for English.
    `folder`: the other install holding the language's files, if any."""
    if language == "en":
        return False
    with _lock:
        if _state["phase"] == "running":
            return False
        _state.update(phase="running", i=0, n=len(steps or ()), made=0,
                      error="")
    if steps is None:
        # Planning imports tools/setup and walks the registry here, on the
        # caller's thread — the UI thread (`screens/game_menu/oldrop.py`),
        # so the frame waits for it — and outside the lock; the job thread
        # starts after it (work orders 324 b, 326 H1).
        try:
            steps = plan_from(language, folder) \
                if folder and language == "de" else plan(language)
        except Exception as err:
            log.warning("language setup: could not plan: %s", err)
            with _lock:
                _state.update(phase="done", made=0,
                              error=f"could not plan: {err}")
            return True
        with _lock:
            _state["n"] = len(steps)
    threading.Thread(target=_work, args=(steps, runner or modsetup._run),
                     name="langsetup", daemon=True).start()
    return True


def _work(steps, runner):
    made = 0
    try:
        for i, (path, argv) in enumerate(steps, 1):
            with _lock:
                _state.update(i=i)
            ok = False
            try:
                ok = runner(argv)
            except Exception as err:      # one step never ends the job
                log.warning("language setup: %s: %s", " ".join(argv), err)
                with _lock:
                    _state["error"] = f"{' '.join(argv)}: {err}"
            if ok is False:
                # an extractor that exited non-zero or timed out wrote
                # nothing it can vouch for: a file left by an earlier run
                # must not turn the count into "found" (work order 326)
                with _lock:
                    if not _state["error"]:
                        _state["error"] = f"step failed: {' '.join(argv)}"
            # a step against the named folder writes where its extractor
            # says: it counts by its own success; a planned file by being
            # there
            made += bool(ok) if os.path.isdir(path) else \
                os.path.exists(path)
    except Exception as err:
        log.warning("language setup stopped: %s", err)
        with _lock:
            _state["error"] = f"stopped: {err}"
    with _lock:
        _state.update(phase="done", made=made)
    log.info("language setup done: %d of %d file(s) written", made,
             len(steps))
