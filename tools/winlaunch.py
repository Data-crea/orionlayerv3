"""Starting and stopping the engine on Windows — HD EXTENSION `windows`.

HERE AND NOT IN `core/`: OrionLayer itself starts and ends no engine (smoke
check 006e); this is a launcher around it, used by `play.py` alone.

`tools/engine_start.py` starts the engine the way this project's machine
does: on a private Xvfb, found with `ps -C orion2re`, its hang read off
`/proc/<pid>/task/*/wchan`, stopped with `os.kill(pid, SIGTERM)` and
`os.waitpid`. None of that exists on Windows, and a player there has one
display, the game's own window and a console. This module is the player's
half of that tool for Windows: it starts the engine the way `play.py` needs,
waits for the Extension API's READY line in the engine's log, skips the
intro with one key, and stops the engine it started — and no other.

UNVERIFIED on a real Windows: the code was run under Wine 11 with a Windows
Python 3.12 (dev:doc/installer_notes.md) against an engine cross-built with MinGW. What
Wine is known to answer differently is named where it matters.

WHAT DIFFERS, and why each is here:

* **Finding an engine.** `tasklist` is slow and absent from some Wine
  builds; the toolhelp snapshot (`CreateToolhelp32Snapshot`) is the same
  call `tasklist` makes and returns the parent process too, which the
  "was it started by this run" decision needs.
* **The port test.** `SO_REUSEADDR` means two different things. On Linux it
  lets a bind succeed beside a connection in TIME-WAIT (work order 214), and
  a listener still refuses it. On Windows it lets a bind succeed BESIDE A
  LISTENER, so the test would call a taken port free and a second engine
  would be started beside the first. Windows' own answer is
  `SO_EXCLUSIVEADDRUSE`, which refuses a port a socket listens on and does
  not care about a closed session's leftovers.
* **Stopping.** There is no SIGTERM: `TerminateProcess` ends the engine at
  once, which is what `play.stop_engine` falls back to on Linux after five
  seconds (an SDL3 engine stuck in a present never reads a quit event
  either). The engine's saves are written by the player's own save action,
  never at exit, so nothing is lost that SIGKILL would not lose.
* **The intro.** `xdotool key --window` has no Windows twin that needs no
  installation, so one key goes to the engine's own windows as a posted
  `WM_KEYDOWN`/`WM_KEYUP` pair (`PostMessageW`, which reaches a hidden
  window, and never the foreground window). The key is space, for the
  reason `tools/intro_skip.py` gives.
* **Not here:** the start hang (open fix 31) is a Wayland/DRM present that
  never completes; Windows does not have it, so its detection is not ported.
"""
import ctypes
import os
import socket
import subprocess
import time

from core.winhost import (ERROR_ACCESS_DENIED, PROCESS_QUERY_LIMITED_INFORMATION,
                          STILL_ACTIVE, kernel32, on_windows)

#: kernel32 / user32 constants (winnt.h, winuser.h, tlhelp32.h)
TH32CS_SNAPPROCESS = 0x2
PROCESS_TERMINATE = 0x1
SYNCHRONIZE = 0x100000
WAIT_OBJECT_0 = 0
WM_KEYDOWN, WM_KEYUP = 0x100, 0x101
VK_SPACE = 0x20
SCAN_SPACE = 0x39
#: Seconds of file-time slack for "written since this launch" (FAT keeps
#: even seconds; clocks of a network drive differ a little).
STALE_SLACK = 2.0
#: `subprocess.CREATE_NEW_PROCESS_GROUP`, spelled out so the module imports
#: on a system that does not define it: a Ctrl+C in the console reaches the
#: client, never the engine (the twin of `start_new_session=True`)
CREATE_NEW_PROCESS_GROUP = 0x200


#: JOBOBJECTINFOCLASS and the limit flag (winnt.h)
JOB_EXTENDED_LIMITS = 9
JOB_KILL_ON_CLOSE = 0x2000
#: the job's handle: closing it is what ends the engine, so it is never
#: closed — Windows closes it when this process ends, however it ends
_JOB = []
#: the engines this process started, by pid. The `Popen` holds Windows'
#: process handle, and while a handle is open the pid is not given to another
#: process: without it a crashed engine's number could be reused, and the
#: stop at the end would have ended a stranger.
_LAUNCHED = {}


def die_with_us(proc):
    """Put the engine into a job object that ends it when this process ends.
    Closing the console window kills `play.py` without running its
    `finally`, and the engine, whose window is hidden, stayed on: it held
    the port and the next start was refused. True when done; a refusal is
    not fatal (the normal end still stops the engine)."""
    handle = getattr(proc, "_handle", None)
    if not on_windows() or handle is None:
        return False
    from ctypes import wintypes

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong),
                    ("PerJobUserTimeLimit", ctypes.c_longlong),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class EXTENDED(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("IoInfo", ctypes.c_ulonglong * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    k32 = kernel32()
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job = k32.CreateJobObjectW(None, None)
    if not job:
        return False
    limits = EXTENDED()
    limits.Basic.LimitFlags = JOB_KILL_ON_CLOSE
    if not k32.SetInformationJobObject(
            job, JOB_EXTENDED_LIMITS, ctypes.byref(limits),
            ctypes.sizeof(limits)) or \
            not k32.AssignProcessToJobObject(job, int(handle)):
        k32.CloseHandle(job)
        return False
    _JOB.append(job)
    return True


def _entry_type():
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD),
                    ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", wintypes.LONG),
                    ("dwFlags", wintypes.DWORD),
                    ("szExeFile", wintypes.WCHAR * 260)]
    return PROCESSENTRY32W


def processes():
    """[(pid, parent pid, exe file name)] of every process; [] off Windows
    or when the snapshot cannot be taken."""
    if not on_windows():
        return []
    k32, entry_type = kernel32(), _entry_type()
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap in (None, ctypes.c_void_p(-1).value):
        return []
    rows = []
    try:
        entry = entry_type()
        entry.dwSize = ctypes.sizeof(entry_type)
        more = k32.Process32FirstW(snap, ctypes.byref(entry))
        while more:
            rows.append((entry.th32ProcessID, entry.th32ParentProcessID,
                         entry.szExeFile))
            more = k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    return rows


def running_engines(name=None, rows=None):
    """[(pid, ppid)] of every live process whose exe is `name` (default
    `orion2re.exe`), compared without case: Windows file names have none.
    `rows` is `processes()`'s answer, handed in by a check."""
    from core import paths
    want = (name or paths.engine_name()).lower()
    return [(pid, ppid) for pid, ppid, exe in
            (processes() if rows is None else rows) if exe.lower() == want]


def port_free(port=None, platform=None):
    """True if nothing listens on `port` (default: the Extension API's) —
    asked by BINDING it, never by connecting (a connection would be a client
    in somebody's game). See the module's text for `SO_EXCLUSIVEADDRUSE`:
    off Windows the Linux rule (`SO_REUSEADDR`) is kept, so this one function
    serves a check on either."""
    from core import ports
    port = ports.ext_port() if port is None else port
    windows = on_windows() if platform is None else platform.startswith("win")
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if windows:
        # the constant exists on Windows only; a check on another system
        # simulates the call and gets the plain bind
        exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if exclusive is not None:
            s.setsockopt(socket.SOL_SOCKET, exclusive, 1)
    else:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def gone(pid):
    """True once process `pid` has ended. A process this user may not open
    is NOT called gone: the answer must never end a wait early."""
    k32 = kernel32()
    handle = k32.OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION,
                             False, pid)
    if not handle:
        return ctypes.get_last_error() != ERROR_ACCESS_DENIED
    try:
        from ctypes import wintypes
        code = wintypes.DWORD()
        if not k32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value != STILL_ACTIVE
    finally:
        k32.CloseHandle(handle)


def terminate(pid, wait=5.0):
    """End process `pid` at once and wait up to `wait` seconds for it to be
    gone. True when it is. Only ever called with a pid this start launched."""
    k32 = kernel32()
    handle = k32.OpenProcess(PROCESS_TERMINATE | SYNCHRONIZE, False, pid)
    if not handle:
        return gone(pid)
    try:
        k32.TerminateProcess(handle, 1)
        return k32.WaitForSingleObject(handle, int(wait * 1000)) == \
            WAIT_OBJECT_0
    finally:
        k32.CloseHandle(handle)


def skip_intro(pid):
    """Post one space key press to every top-level window of `pid`. True if
    at least one window took it (PostMessageW returned non-zero)."""
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND,
                                  wintypes.LPARAM)
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                    wintypes.WPARAM, wintypes.LPARAM]
    user32.GetWindowThreadProcessId.argtypes = [
        wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    sent = []

    def each(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            down = 1 | (SCAN_SPACE << 16)
            up = down | (1 << 30) | (1 << 31)
            sent.append(bool(user32.PostMessageW(hwnd, WM_KEYDOWN,
                                                 VK_SPACE, down)))
            sent.append(bool(user32.PostMessageW(hwnd, WM_KEYUP,
                                                 VK_SPACE, up)))
        return True

    user32.EnumWindows(callback(each), 0)
    return any(sent)


#: The engine's option prefix: `/` on Windows, `-` elsewhere
#: (`src/command_line.h`, `OPTION_PREFIX`). `-log` made the engine show a
#: modal "unexpected argument '-log'" box and wait for a click that nobody
#: sees — found by running it under Wine.
OPTION_PREFIX = "/"


def command(engine=None, extra_args=()):
    """The engine command: `/log` last, for the reason `engine_start.command`
    gives (a release build prints no log without it, and READY is read off
    that log). `extra_args` are given WITH their prefix by the caller."""
    from core import paths
    from core import enginerules    # HD EXTENSION launcher: the rule mod
    return [engine or paths.engine(), *extra_args,
            *enginerules.launch_args(OPTION_PREFIX), OPTION_PREFIX + "log"]


def engine_env(base=None):
    """The environment an engine starts in on the player's machine: their
    own, with the window hidden at the start because OrionLayer draws the
    game (open fix 43; F12 shows it) and the language the player chose
    (`core/lang.engine_env`, work order 200 C)."""
    env = dict(os.environ if base is None else base)
    env["ORION2RE_HIDE_WINDOW"] = "1"
    from core import lang, paths, usersettings
    extra, _gone = lang.engine_env(usersettings.load().data, paths.game_dir())
    env.update(extra)
    return env


def engine_log_path(pid, engine=None):
    """Where the engine writes its own log: `logs/game.<pid>.log` beside the
    exe (`Configure_Game_Log_`, src/main.cpp). On Linux the same lines go to
    stdout, which the launcher captures; a Windows engine is a GUI program
    with no stdout worth reading, so THIS file is the one READY, the
    port-taken line and a crash are read from."""
    from core import paths
    return os.path.join(os.path.dirname(os.path.abspath(
        engine or paths.engine())), "logs", f"game.{pid}.log")


def rotate_log(path, keep=5):
    """`<path>` becomes `<path>.1`, `.1` becomes `.2`, … the oldest of
    `keep` is dropped: a crash stays readable after the next start (work
    order 262, `engine_start._rotate_player`, which does the same under
    `~/`)."""
    for n in range(keep, 0, -1):
        newer = f"{path}.{n - 1}" if n > 1 else path
        if os.path.exists(newer):
            try:
                os.replace(newer, f"{path}.{n}")
            except OSError:        # open in a viewer that blocks renaming
                pass


def start(log_path, out=print, engine=None, timeout=None, port=None,
          skip=skip_intro, popen=subprocess.Popen, clock=time):
    """Start the engine and return its pid once the Extension API says it is
    ready, or None (with the reason said through `out`). `skip`, `popen` and
    `clock` are what a check replaces; nothing else is."""
    import engine_start as es
    import intro_skip
    from core import paths, ports
    timeout = es.START_DEADLINE if timeout is None else timeout
    port = ports.ext_port() if port is None else port
    strangers = running_engines()
    if strangers:
        for pid, ppid in strangers:
            out(f"REFUSED: orion2re PID {pid} (parent {ppid}) is running "
                f"and was not started by this run — never connected to; "
                f"close it first (Task Manager)")
        return None
    if not port_free(port):
        out(f"REFUSED: port {port} is taken")
        return None
    os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
    rotate_log(log_path)
    handle = open(log_path, "w", encoding="utf-8")
    proc = popen(command(engine), cwd=paths.game_dir(), env=engine_env(),
                 stdin=subprocess.DEVNULL, stdout=handle,
                 stderr=subprocess.STDOUT,
                 creationflags=CREATE_NEW_PROCESS_GROUP)
    die_with_us(proc)
    _LAUNCHED[proc.pid] = proc
    start_at = clock.time()
    # THE ENGINE'S LOG IS NAMED BY ITS PID, and a pid is used again: the
    # file of an earlier engine with this pid, READY line and all, is still
    # there for the moments before the new engine opens it afresh (found
    # under Wine, where pids restart low every run: the client was started
    # at once, against an engine still in its logos). A file older than this
    # launch is not read.
    launched = time.time() - STALE_SLACK
    skips = 0
    text = ""
    own_log = engine_log_path(proc.pid, engine)
    try:
        while clock.time() - start_at < timeout:
            text = ""
            # the launcher's capture (stdout/stderr, normally empty) and the
            # engine's own file; the file does not exist for the first moments
            for source in (log_path, own_log):
                try:
                    if source == own_log and \
                            os.path.getmtime(source) < launched:
                        continue
                    with open(source, encoding="utf-8",
                              errors="replace") as f:
                        text += f.read()
                except OSError:
                    pass
            if es.READY in text:
                out(f"READY: orion2re PID {proc.pid}, log {own_log}")
                return proc.pid
            failed = es.server_failure(text)
            if failed:
                out(f"PORT TAKEN: the engine says {failed!r} — another "
                    f"process took the port after the bind test; stopping "
                    f"PID {proc.pid} (ours)")
                break
            if proc.poll() is not None:
                out(f"EXITED with {proc.returncode} before {es.READY!r}")
                out(f"The engine's own log is {own_log}")
                return None
            # the logos and the intro play while the log stands here; one
            # key (at most 20, half a second apart) ends them, as in
            # `intro_skip.step`
            if es.HANG_LINE in text and intro_skip.LOGOS_DONE not in text \
                    and skips < 20 and skip(proc.pid):
                if skips == 0:
                    out("INTRO SKIPPED: one 'space' key posted to the "
                        "engine's window (the original's own skip, "
                        "jim.cpp:59-61)")
                skips += 1
                clock.sleep(0.5)
                continue
            clock.sleep(0.5)
        else:
            last = (text.strip().splitlines() or ["<empty log>"])[-1]
            out(f"TIMEOUT after {timeout} s: last line {last!r}; "
                f"stopping PID {proc.pid} (ours)")
        out(f"The engine's own log is {own_log}")
        terminate(proc.pid)
        return None
    except BaseException:
        terminate(proc.pid)
        raise
    finally:
        handle.close()
