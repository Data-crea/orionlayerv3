"""What a Windows host needs of the program itself — HD EXTENSION `windows`,
work order 448 (UNVERIFIED on a real Windows, checked under Wine). Nothing
here starts or ends a process; that is `tools/winlaunch.py`, the player's
start's half.

A NARROW CONSOLE. Python writes to a Windows console in Unicode, but to a
pipe or a file (a terminal that redirects, a launcher's log) in the ANSI code
page, `cp1252` in the west. A line with an arrow or a non-Latin folder name in
it then raises `UnicodeEncodeError` from `print` and ends the start. The
streams get `errors="replace"`, and child processes are asked for UTF-8.

A SCALED SCREEN. Without the DPI hint Windows stretches the window's bitmap.

THE ENGINE'S LIFE, read off the process table where Linux has `/proc`
(`core/enginelink.py`).
"""
import ctypes
import os
import sys

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259
ERROR_ACCESS_DENIED = 5


def on_windows():
    return sys.platform.startswith("win")


def utf8_children(platform=None, environ=None):
    """On Windows, have every child Python started from here write and read
    UTF-8. Elsewhere nothing changes. True when the variable was set."""
    platform = sys.platform if platform is None else platform
    if not platform.startswith("win"):
        return False
    (os.environ if environ is None else environ).setdefault("PYTHONUTF8", "1")
    return True


def narrow_console_survives(streams=None, platform=None):
    """Make stdout and stderr replace what they cannot encode. Returns how
    many streams were changed (0 where there is nothing to do: a stream that
    is None under `pythonw.exe`, one already tolerant, or one that cannot be
    reconfigured, and every system but Windows). Also `utf8_children`, for
    what this program starts."""
    platform = sys.platform if platform is None else platform
    if not platform.startswith("win"):
        return 0
    utf8_children()
    changed = 0
    for stream in (streams if streams is not None
                   else (sys.stdout, sys.stderr)):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None or getattr(stream, "errors", None) in (
                "replace", "backslashreplace", "xmlcharrefreplace"):
            continue
        try:
            reconfigure(errors="replace")
        except (ValueError, OSError):
            continue
        changed += 1
    return changed


def display_hints(platform=None, environ=None):
    """Before pygame opens a window: tell SDL the client is DPI aware, or a
    screen set to 125 % or 150 % stretches the window's bitmap (blurred, and
    a 1920x1080 window is larger than a 1080p screen). UNVERIFIED on a real
    Windows — Wine has no scaling to show it. True when the hint was set; a
    value the player set stays."""
    platform = sys.platform if platform is None else platform
    if not platform.startswith("win"):
        return False
    (os.environ if environ is None else environ).setdefault(
        "SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
    return True


def kernel32():
    """kernel32 with 64-bit-safe prototypes, made on first use: a module
    that imports on Linux must not touch `ctypes.WinDLL`."""
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE,
                                       ctypes.POINTER(wintypes.DWORD)]
    k32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.WaitForSingleObject.restype = wintypes.DWORD
    return k32


def process_state(pid):
    """`(alive, start)` of process `pid` — the shape `core/enginelink`
    reads off `/proc` on Linux. `start` is the process's creation time
    (`GetProcessTimes`), which tells a reused pid from the engine. `(None,
    None)` where the process cannot be asked."""
    from ctypes import wintypes
    k32 = kernel32()
    handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        err = ctypes.get_last_error()
        return (None, None) if err == ERROR_ACCESS_DENIED else (False, None)
    try:
        created, ended, kernel, user = (wintypes.FILETIME() for _ in range(4))
        k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [
            ctypes.POINTER(wintypes.FILETIME)] * 4
        if not k32.GetProcessTimes(handle, ctypes.byref(created),
                                   ctypes.byref(ended), ctypes.byref(kernel),
                                   ctypes.byref(user)):
            return None, None
        start = (created.dwHighDateTime << 32) | created.dwLowDateTime
        code = wintypes.DWORD()
        if not k32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return None, None
        return code.value == STILL_ACTIVE, str(start)
    finally:
        k32.CloseHandle(handle)
