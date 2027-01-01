#!/usr/bin/env python3
"""Play: start the game and OrionLayer together — work order 183.

    python play.py

THE PLAYER'S START. Until work order 183 a player started orion2re by hand
in one terminal and `main.py` in another, and the
original's logos and intro played for 113 s, with their sound, before the
Extension API came up. Data decided (183): a player skips the intro exactly
as the tools do and lands in the HD main menu without a key of their own;
nothing of the intro may be heard.

On Linux this starts the engine through `tools/engine_start.start` — the SAME
function every live tool starts it with, so the skip is the tools' skip by
construction, not a copy of it: one space key to the engine's own window
while its log stands at "data space allocated" (`tools/intro_skip.py`,
the original's own skip, jim.cpp:59-61), and the original's intro is never
played (jim.cpp:150-152). Measured in work order 183: with the key, the
engine plays nothing before the main menu's music, which begins after
READY; without it, 108 s of intro sound from 5.0 s on.

What differs from a tool's start, and why:
  * the engine goes on the player's own desktop (`real_desktop`), with the
    player's own audio — the tools' virtual display plays no sound;
  * no liveguard backup (a player's saves are the player's to write) and no
    idle inhibitor (the tools hold the screen on for an unattended run);
  * OrionLayer is started after READY, in the player's own environment —
    never the tools' dummy drivers;
  * THE ENGINE IS STOPPED WHEN ORIONLAYER ENDS. Its window is hidden (open
    fix 41; since open fix 43, work order 186, because this start asks for
    it — `ORION2RE_HIDE_WINDOW` in `tools/vdisplay.engine_env` — and F12
    shows it on request), so an engine left behind would be invisible,
    would hold the port and could still play music — nothing the player
    could close.

Without `xdotool` the engine skips the intro itself (`-skip-intro`, work
order 455).

macOS uses Cocoa and `-skip-intro` directly (`tools/maclaunch.py`).
Windows uses `tools/winlaunch.py`.

OrionLayer ITSELF still starts no engine and stops none (work order 176,
smoke check 006e: main.py, core and the screens launch and signal nothing).
This is a launcher around it, like `tools/engine_start.py`: it stops only
the engine its own start returned, and an engine it did not start is never
touched — `engine_start` refuses to start beside one, and so does this.
"""
from contextlib import contextmanager, nullcontext
import os
import shutil
import signal
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import engine_start  # noqa: E402

#: Why the engine goes onto the player's desktop — `engine_start` requires a
#: reason for it, and prints it.
PLAYER_REASON = "player start (play.py)"


def default_log(platform=None, environ=None):
    """Where the engine's log goes. HD EXTENSION windows (UNVERIFIED on a
    real Windows, run under Wine): `%LOCALAPPDATA%\\OrionLayer\\logs` — a
    log is not roaming data, and `~/.cache` is not a Windows folder."""
    platform = sys.platform if platform is None else platform
    if platform.startswith("win"):
        env = os.environ if environ is None else environ
        base = env.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(base, "OrionLayer", "logs", "orion2re.log")
    return os.path.expanduser("~/.cache/orionlayer/orion2re.log")


LOG = default_log()
#: The variables the tools force on a client (work order 182) — a player's
#: OrionLayer must not inherit them from a shell that set them for a tool.
TOOL_ONLY = ("SDL_VIDEODRIVER", "SDL_AUDIODRIVER", "SDL_VIDEO_DRIVER",
             "SDL_AUDIO_DRIVER", "ORIONLAYER_REAL_DESKTOP")
#: The two this start sets itself (work order 322 C), which no shell may
#: hand down from another start.
ENGINE_ENV = ("ORIONLAYER_ENGINE_PID", "ORIONLAYER_ENGINE_LOG")


def client_env(base=None, pid=None, log=None):
    """OrionLayer's environment: the player's own, minus the tools' forcing
    — and, with `pid`, the engine this start owns and its log, so that a
    lost connection to an engine that has ENDED is said, not retried
    forever (HD EXTENSION `engine_lost`, `core/enginelink.py`; the names
    are its ENV_PID and ENV_LOG)."""
    env = dict(os.environ if base is None else base)
    for key in TOOL_ONLY + ENGINE_ENV:
        env.pop(key, None)
    if pid:
        env["ORIONLAYER_ENGINE_PID"] = str(pid)
        if log:
            env["ORIONLAYER_ENGINE_LOG"] = log
    return env


def gone(pid):
    """True once `pid` has exited. The engine is this process's own child,
    and an exited child stays a zombie — which `kill(pid, 0)` still finds —
    until it is reaped, so it is reaped here; `kill(pid, 0)` only for a
    process that is not ours. (The first version SIGKILLed a zombie and
    reported an engine that had ended in a second as one that would not.)"""
    if sys.platform.startswith("win"):
        import winlaunch
        return winlaunch.gone(pid)
    try:
        return os.waitpid(pid, os.WNOHANG)[0] == pid
    except ChildProcessError:
        pass
    try:
        os.kill(pid, 0)
    except OSError:
        return True
    return False


#: What a Windows process's exit code says when it is an NTSTATUS the system
#: ended it with (a crash has no signal number there; Python reports the
#: status as an unsigned number). HD EXTENSION windows.
WINDOWS_STATUS = {
    0xC0000005: "an access violation",
    0xC000001D: "an illegal instruction",
    0xC0000094: "an integer division by zero",
    0xC00000FD: "a stack overflow",
    0xC0000409: "a fast fail (the program aborted itself)",
    0xC000013A: "Ctrl+C or the console window was closed",
}


def ending(rc):
    """The line that says how OrionLayer ended, from its return code — work
    order 213: Data's client died with SIGSEGV as a battle opened and his
    terminal showed only the engine being stopped. The client's own last
    word (`core/lastword.py`) says why from inside; this line is the one
    that is always there, SIGKILL included, and it comes BEFORE the
    engine's, so the terminal shows which side ended first."""
    if rc is None:
        # play.py itself was interrupted (Ctrl+C reaches both processes)
        return "OrionLayer ended: play.py was interrupted before it returned"
    if sys.platform.startswith("win") and rc >= 0xC0000000:
        what = WINDOWS_STATUS.get(rc)
        if rc == 0xC000013A:          # the player's own doing, no crash
            return f"OrionLayer ended: status 0x{rc:08X} ({what})"
        return (f"OrionLayer ended: status 0x{rc:08X} "
                + (f"({what}; " if what else "(") + "it crashed — the "
                "lines above say where; Windows' Event Viewer, Windows Logs, "
                "Application, names the module)")
    if rc < 0:
        try:
            name = signal.Signals(-rc).name
        except ValueError:
            name = f"signal {-rc}"
        # SIGBUS does not exist on Windows (and a negative code never comes
        # from there), so the names are looked up, not spelled
        fatal = [getattr(signal, n) for n in ("SIGSEGV", "SIGFPE", "SIGABRT",
                                              "SIGBUS", "SIGILL")
                 if hasattr(signal, n)]
        why = "it crashed — the lines above say where; `coredumpctl " \
            "list python` names the core" if -rc in fatal \
            else "it was stopped from outside"
        return f"OrionLayer ended: {name} ({why})"
    return f"OrionLayer ended: exit status {rc}"


def stop_engine(pid, out=print, wait=5.0):
    """SIGTERM the engine this start owns, SIGKILL if it stays. Returns how
    it ended, or None when it had already gone."""
    if gone(pid):
        out(f"orion2re PID {pid} had already ended")
        return None
    if sys.platform.startswith("win"):
        # no SIGTERM there: the engine is ended at once, which is what the
        # SIGKILL below does on Linux after `wait` seconds (tools/winlaunch)
        import winlaunch
        ended = winlaunch.terminate(pid, wait)
        out(f"orion2re PID {pid} stopped (TerminateProcess)" if ended else
            f"orion2re PID {pid} did not stop")
        return "TerminateProcess"
    os.kill(pid, signal.SIGTERM)
    end = time.time() + wait
    while time.time() < end:
        if gone(pid):
            out(f"orion2re PID {pid} stopped (SIGTERM)")
            return "SIGTERM"
        time.sleep(0.1)
    os.kill(pid, signal.SIGKILL)
    out(f"orion2re PID {pid} did not stop; SIGKILL")
    return "SIGKILL"


def configure(argv, out=print):
    """`--engine PATH` and `--game DIR`, saved into the player's own
    settings (work order 229 D, `core/paths.py`); then what is still
    missing, in plain words. Returns the list of problems ([] to go on)."""
    from core import paths
    argv = list(argv or [])
    want = {}
    for flag in ("--engine", "--game"):
        # `--engine=PATH` too: it was ignored without a word, and the next
        # message said the engine was not at its default place (WO 427)
        joined = next((a for a in argv if a.startswith(flag + "=")), None)
        if joined is not None:
            want[flag] = joined[len(flag) + 1:]
        elif flag in argv:
            i = argv.index(flag)
            if i + 1 >= len(argv):
                return [f"{flag} needs a path after it"]
            want[flag] = argv[i + 1]
    unknown = [a for a in argv if a.startswith("--") and not any(
        a == f or a.startswith(f + "=") for f in ("--engine", "--game"))]
    if unknown:
        return [f"unknown argument {unknown[0]} — see the usage"]
    if want:
        where = paths.remember(want.get("--engine"), want.get("--game"))
        out(f"Saved in {where}: " + ", ".join(
            f"{k[2:]} = {v}" for k, v in want.items()))
    from core import basepack
    return paths.problems() + basepack.problems()


USAGE = """python play.py [--engine PATH] [--game DIR] [--launcher | --no-launcher]

Shows the launcher, then starts the game (orion2re) and OrionLayer together.
--engine and --game are saved in your OrionLayer settings, so they are needed
once. --no-launcher starts the game at once; --launcher shows the launcher
even where it was switched off."""

#: HD EXTENSION launcher (work order 457): how `main` ends when the launcher
#: did not lead to the game. An installed package's start
#: (`tools/installer_gui.py`) reads them.
RESTART, SETUP = 75, 76


#: How long the client is given to end itself after Ctrl+C before it is
#: asked to, and then made to.
INTERRUPT_GRACE_S = 5.0


def run_client(argv, *, waiting=nullcontext, **kwargs):
    """Run the client and return its exit code.

    `subprocess.call` kills its child (SIGKILL) when the caller is
    interrupted, and Ctrl+C reaches both: the client was ending itself —
    its last word (`core/lastword.py`) and its log flushed — while play.py
    killed it from under that. Here an interrupt waits for the client,
    then asks (SIGTERM), and only then kills. A HUP or TERM addressed to
    the macOS launcher need not have reached the client: forward TERM."""
    proc = subprocess.Popen(argv, **kwargs)
    try:
        with waiting():
            return proc.wait()
    except (KeyboardInterrupt, SystemExit) as interrupt:
        try:
            if isinstance(interrupt, KeyboardInterrupt):
                try:
                    proc.wait(INTERRUPT_GRACE_S)
                except subprocess.TimeoutExpired:
                    pass
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(INTERRUPT_GRACE_S)
                except subprocess.TimeoutExpired:
                    pass
        finally:
            # also when the player presses it again while we wait: the
            # engine is stopped next, and a client left running under it
            # is an orphan
            if proc.poll() is None:
                proc.kill()
            proc.wait()
        raise


def headless(environ=None, platform=None):
    """True where no window can be seen: a launcher there would wait for a
    click that never comes."""
    env = os.environ if environ is None else environ
    if env.get("SDL_VIDEODRIVER") in ("dummy", "offscreen"):
        return True
    platform = sys.platform if platform is None else platform
    return platform.startswith("linux") and not (
        env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))


def launch(show, argv, problems, out=print):
    """The launcher, when `show` is given and wanted: how it ended, or None
    for "no launcher" — also when it failed, which must not keep the game
    shut."""
    if show is None or "--no-launcher" in argv:
        return None
    from core import usersettings
    if "--launcher" not in argv and \
            usersettings.load().get("launcher") == "off":
        return None
    try:
        return show(problems)
    except Exception as err:        # noqa: BLE001 — the game comes first
        out(f"The launcher did not work ({type(err).__name__}: {err})")
        return None


def start_again(argv):
    """The program over, as a new process. Not `os.execv`: Windows does not
    quote its arguments. The path flags are saved already, and a folder
    picked in the launcher since must not be undone by them."""
    keep = [a for a in argv if a in ("--launcher", "--no-launcher")]
    return subprocess.call(
        [sys.executable, os.path.join(ROOT, "play.py")] + keep)


def engine_rules(out=print):
    """Set the config the engine is to read for the player's rule mod."""
    from launcher.model import Model
    try:
        name = Model().launch_env()
    except OSError as err:
        out(f"The game rules could not be set ({err}); the game folder's "
            "own apply")
        return
    if name:
        out(f"Game rules: {name}")


@contextmanager
def _player_engine(out, prepare):
    """Yield the engine PID, its log, and the client's interruptible wait."""
    if sys.platform == "darwin":
        import maclaunch
        with maclaunch.shutdown_signals() as waiting:
            with maclaunch.engine(LOG, client_env(), out, prepare=prepare,
                                  waiting=waiting) as pid:
                yield pid, LOG, waiting
        return
    if prepare is not None:
        prepare(out)
    if sys.platform.startswith("win"):
        import winlaunch
        pid = winlaunch.start(LOG, out=out)
        engine_log = winlaunch.engine_log_path(pid) if pid else LOG
    else:
        if not shutil.which("xdotool"):
            out("NOTE: xdotool is not installed — the engine is started with its "
                "own -skip-intro instead (tools/intro_skip.py)")
        pid = engine_start.start(LOG, inhibit=False, guard=None, out=out,
                                 real_desktop=PLAYER_REASON)
        engine_log = LOG
    try:
        yield pid, engine_log, nullcontext
    finally:
        if pid:
            stop_engine(pid, out)


def main(argv=None, out=print, launcher=None):
    argv = list(argv or [])
    if argv and any(a in ("-h", "--help") for a in argv):
        out(USAGE)
        return 0
    sys.path.insert(0, ROOT)
    rest = [a for a in argv if a not in ("--launcher", "--no-launcher")]
    problems = configure(rest, out)
    ended = launch(launcher, argv, problems, out)
    if ended == "quit" and not problems:
        return 0
    if ended in ("restart", "setup"):
        if os.environ.get("ORIONLAYER_PACKAGE"):
            return RESTART if ended == "restart" else SETUP
        sys.stdout.flush()      # a clone: the updated program starts itself
        return start_again(argv)
    if ended == "quit":         # the problems are printed below
        launcher = None
    if ended == "play":
        problems = configure([], out)       # the launcher may have set paths
    if problems:
        out("OrionLayer cannot start the game yet:")
        for line in problems:
            out("  - " + line)
        return 2
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    prepare = engine_rules if launcher is not None else None
    with _player_engine(out, prepare) as (pid, engine_log, waiting):
        if not pid:
            out(f"The game did not start — its log is {engine_log}")
            return 1
        rc = None
        try:
            rc = run_client([sys.executable, os.path.join(ROOT, "main.py")],
                            cwd=ROOT, waiting=waiting, env=dict(
                                client_env(pid=pid, log=engine_log),
                                ORIONLAYER_PLAYER="1"))
            return rc
        finally:
            out(ending(rc))


if __name__ == "__main__":
    from core import winhost
    winhost.narrow_console_survives()
    sys.path.insert(0, ROOT)

    def show(problems):
        if headless():
            return None
        from launcher.app import run
        return run(problems)

    sys.exit(main(sys.argv[1:], launcher=show))
