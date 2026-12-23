#!/usr/bin/env python3
"""The set-up window and the start of an installed OrionLayer — work order
448 P6 (HD EXTENSION installer).

    python installer_gui.py --package DIR            # start; set up first if needed
    python installer_gui.py --package DIR --setup    # set up again
    python installer_gui.py --package DIR --uninstall

One small window (tkinter, in the package's own Python): the game folder, Install, and the log of what
happens. Everything it does is `tools/install.py`; nothing is decided here.

A PACKAGE THAT CANNOT BE WRITTEN (an AppImage is read-only; the extractors
write into the tree and an update replaces files) has its `app/` and `engine/`
copied to the player's data folder, and everything runs from there: the set-up
window, the updates (work order 451) and the game.
"""
import argparse
import os
import queue
import shutil
import subprocess
import sys
import threading

TOOLS = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(TOOLS)


def data_app_dir(environ=None):
    env = os.environ if environ is None else environ
    if sys.platform.startswith("win") and env.get("LOCALAPPDATA"):
        return os.path.join(env["LOCALAPPDATA"], "OrionLayer", "app")
    base = env.get("XDG_DATA_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "orionlayer", "app")


def _version(tree):
    try:
        with open(os.path.join(tree, "VERSION.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _build(app):
    import update
    try:
        with open(os.path.join(app, update.BUILD), encoding="utf-8") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 0        # no copy yet, or one that was never finished


def _digest(package):
    import update
    try:
        with open(os.path.join(package, "engine", update.ENGINE_MARK),
                  encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def data_package(package, environ=None, writable=None):
    """The package to run: its own, or — for an AppImage, which names itself
    in APPIMAGE — `app/` and `engine/` in the player's data folder, brought up
    from the package when that one is the newer. A copy an update has taken
    further is left as it is; what setup made in it stays."""
    env = os.environ if environ is None else environ
    app = os.path.join(package, "app")
    if writable is None:
        writable = not env.get("APPIMAGE") and os.access(app, os.W_OK)
    home = os.path.dirname(data_app_dir(env))
    if writable or os.path.realpath(package) == os.path.realpath(home):
        return package
    import update
    copy = os.path.join(home, "app")
    ours, theirs = _build(app), _build(copy)
    # equal builds: a rebuild of one commit; no update has touched the copy
    # (an update's number is larger)
    if theirs == 0 or ours > theirs or (ours == theirs and (
            _version(app) != _version(copy)
            or _digest(package) != _digest(home))):
        # a loaded update is offered again if it is still newer
        shutil.rmtree(os.path.join(home, update.STAGE), ignore_errors=True)
        # no build number until the whole copy is made: a copy that stops
        # half way is made again, whatever its files already say
        if theirs:
            os.remove(os.path.join(copy, update.BUILD))
        for part in ("engine", "app"):
            update.put(os.path.join(package, part), os.path.join(home, part))
    return home


def one_instance(environ=None):
    """The lock a running OrionLayer holds, or None when another one holds
    it: two must not set up or update the same folders. The system lets go
    when the process ends."""
    path = os.path.join(os.path.dirname(data_app_dir(environ)),
                        "running.lock")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    f = open(path, "a")
    try:
        if sys.platform.startswith("win"):
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def desktop_entry(appimage):
    return ("[Desktop Entry]\nType=Application\nName=OrionLayer\n"
            "Comment=Master of Orion 2 in HD\n"
            f"Exec=\"{appimage}\"\nTerminal=false\nCategories=Game;\n"
            "Actions=launcher;setup;\n\n[Desktop Action launcher]\n"
            "Name=Launcher\n"
            f"Exec=\"{appimage}\" --launcher\n\n[Desktop Action setup]\n"
            "Name=Set up or uninstall\n"
            f"Exec=\"{appimage}\" --setup\n")


def write_desktop_entry(appimage, data_home=None):
    base = data_home or os.environ.get("XDG_DATA_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "share")
    path = os.path.join(base, "applications", "orionlayer.desktop")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(desktop_entry(appimage))
    return path


def refresh_desktop_entry(appimage, data_home=None):
    """A newer AppImage may lie elsewhere: an entry that is there follows."""
    base = data_home or os.environ.get("XDG_DATA_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "share")
    if appimage and os.path.isfile(os.path.join(base, "applications",
                                                "orionlayer.desktop")):
        write_desktop_entry(appimage, data_home)


def remove_launcher(environ=None):
    """The Linux side of an uninstall: the menu entry and the copy of the
    program and engine in the data folder. All are only ever made by this
    file."""
    app = data_app_dir(environ)
    entry = os.path.join(os.path.dirname(os.path.dirname(app)),
                         "applications", "orionlayer.desktop")
    removed = []
    if os.path.isfile(entry):
        os.remove(entry)
        removed.append(entry)
    home = os.path.dirname(app)
    for path in (app, os.path.join(home, "engine"),
                 os.path.join(home, "update_staged")):
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
            removed.append(path)
    log = os.path.join(os.path.dirname(app), "last_start.log")
    if os.path.isfile(log):
        os.remove(log)
    return removed


def window(package, tree, install, starts=True):
    """Returns True when the installation succeeded. `starts`: the game
    follows when the window closes (not after --setup-only, which the
    Windows installer's last page runs)."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext

    root = tk.Tk()
    root.title("OrionLayer setup")
    root.geometry("760x520")
    lines, result = queue.Queue(), {"ok": False, "busy": False}
    game = tk.StringVar(value=install.read_state().get("game")
                        or install.find_game())

    tk.Label(root, text="Your Master of Orion 2 folder (GOG or your own "
             "copy):", anchor="w").pack(fill="x", padx=10, pady=(10, 0))
    row = tk.Frame(root)
    row.pack(fill="x", padx=10)
    tk.Entry(row, textvariable=game).pack(side="left", fill="x", expand=True)
    tk.Button(row, text="Browse...", command=lambda: game.set(
        filedialog.askdirectory(initialdir=game.get() or None)
        or game.get())).pack(side="left", padx=(6, 0))
    buttons = tk.Frame(root)
    buttons.pack(fill="x", padx=10)
    out = scrolledtext.ScrolledText(root, height=18, state="disabled")
    out.pack(fill="both", expand=True, padx=10, pady=10)

    def work(folder):
        try:
            install.install(package, folder, log=lines.put)
            result["ok"] = True
            lines.put("\nReady. " + (
                "Close this window to start the game." if starts else
                "Close this window, then start the game with OrionLayer."))
        except Exception as err:       # the window must say it, not die
            lines.put(f"\nNot installed: {err}")
        result["busy"] = False

    def remove():
        if result["busy"] or not messagebox.askyesno(
                "OrionLayer", "Remove OrionLayer's engine from your game "
                "folder and what the installer added? Your saves and "
                "settings stay."):
            return
        try:
            # the copy this window runs from goes when it closes, so
            # that Install still works after Uninstall
            result["removed"] = install.uninstall(log=lines.put)
        except Exception as err:       # under pythonw nothing else shows it
            lines.put(f"Not removed: {err}")
        result["ok"] = False

    def start():
        if result["busy"]:
            return
        result["busy"], result["removed"] = True, False
        go.config(state="disabled")
        threading.Thread(target=work, args=(game.get(),),
                         daemon=True).start()

    def pump():
        while not lines.empty():
            out.config(state="normal")
            out.insert("end", lines.get() + "\n")
            out.see("end")
            out.config(state="disabled")
        if not result["busy"]:
            go.config(state="normal")
        root.after(100, pump)

    import installer_extras as extras
    updates = tk.BooleanVar(value=extras.wants_updates())
    tk.Checkbutton(root, text="Check for updates at start", variable=updates,
                   command=lambda: extras.set_updates(updates.get())).pack(
        anchor="w", padx=8, before=out)
    go = tk.Button(buttons, text="Install", command=start)
    go.pack(side="left")
    tk.Button(buttons, text="Ambassador films...",
              command=lambda: extras.films_window(root)).pack(side="right",
                                                              padx=(0, 6))
    tk.Button(buttons, text="Uninstall", command=remove).pack(side="left",
                                                              padx=(6, 0))
    def close():
        if not result["busy"] and not extras.RUNNING:
            root.destroy()

    tk.Button(buttons, text="Close", command=close).pack(side="right")
    root.protocol("WM_DELETE_WINDOW", close)
    pump()
    root.mainloop()
    if result.get("removed"):
        remove_launcher()
    return result["ok"]


def show(text):
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    messagebox.showinfo("OrionLayer", text)
    root.destroy()


def play(tree, extra=(), package=None):
    """Start the game from `tree`, its output going to a log as it comes (a
    hang leaves it too). A failed start is shown in a window: a start from a
    menu has no console to read."""
    log = os.path.join(os.path.dirname(data_app_dir()), "last_start.log")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    python, flags = sys.executable, 0
    if python.lower().endswith("pythonw.exe"):
        # a hidden console, so that the client's output reaches the log too
        python = python[:-len("w.exe")] + ".exe"
        flags = subprocess.CREATE_NO_WINDOW
    env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    if package:     # HD EXTENSION launcher: it updates this package
        env["ORIONLAYER_PACKAGE"] = package
    with open(log, "w", encoding="utf-8") as out:
        rc = subprocess.run(
            [python, os.path.join(tree, "play.py"), *extra], cwd=tree,
            stdout=out, stderr=subprocess.STDOUT, creationflags=flags,
            env=env).returncode
    if rc not in (0, 75, 76):   # 75, 76: play.py's RESTART and SETUP
        import tkinter as tk
        from tkinter import messagebox
        with open(log, encoding="utf-8", errors="replace") as f:
            tail = "\n".join(f.read().strip().splitlines()[-15:])
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("OrionLayer", f"The game did not end well.\n\n"
                             f"{tail}\n\nThe whole log: {log}")
        root.destroy()
    return rc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--package", default=os.path.dirname(TREE))
    ap.add_argument("--setup", action="store_true",
                    help="show the set-up window again")
    ap.add_argument("--setup-only", action="store_true",
                    help="set up, do not start the game")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--launcher", action="store_true",
                    help="show the launcher even where it is switched off")
    argv = sys.argv[1:] if argv is None else argv
    a = ap.parse_args(argv)
    package = os.path.abspath(a.package)
    lock = one_instance()
    if lock is None:
        show("OrionLayer is already running.")
        return 1

    def again():
        """Start over as a new process: the program's files have changed."""
        lock.close()
        return subprocess.call(
            [sys.executable, os.path.abspath(__file__)] + argv)

    sys.path.insert(0, TOOLS)
    import update
    if not a.uninstall:
        try:
            home = data_package(package)
        except OSError as err:
            show(f"OrionLayer could not be copied to your data folder:\n{err}")
            return 1
        if home != package:
            # an AppImage: go on with the copy, which updates can change
            refresh_desktop_entry(os.environ.get("APPIMAGE"))
            lock.close()
            return subprocess.call(
                [sys.executable,
                 os.path.join(home, "app", "tools", "installer_gui.py")]
                + argv + ["--package", home])
    if update.pending(package):
        try:
            update.finish(package)
        except OSError as err:
            if not a.uninstall:
                show(f"An update could not be put in place:\n{err}\n\nStart "
                     "OrionLayer again; it goes on where it stopped.")
                return 1
        else:
            if not a.uninstall:
                return again()
    tree = os.path.join(package, "app")
    sys.path[:0] = [tree, os.path.join(tree, "tools")]
    import install
    if a.uninstall:
        said = []

        def note(line):
            said.append(line)
            print(line)

        done = install.uninstall(log=note)
        # the setup program runs this hidden: what stayed must be seen
        stayed = [s for s in said if s.startswith(("Left in place",
                                                   "Not reachable"))]
        if stayed and sys.platform.startswith("win"):
            show("\n".join(stayed))
        if not done:
            return 1
        for path in remove_launcher():
            print(f"Removed {path}")
        return 0
    state = install.read_state()
    ready = state.get("version") == _version(tree) and os.path.isfile(
        os.path.join(state.get("game", ""), install.paths.engine_name()))
    if a.setup or a.setup_only or not ready:
        if not window(package, tree, install, starts=not a.setup_only):
            return 1
        appimage = os.environ.get("APPIMAGE")
        if appimage:
            write_desktop_entry(appimage)
        if a.setup_only:
            return 0
    else:
        import installer_extras as extras
        before = _version(tree)
        # the launcher offers the update itself; without it the question
        # stays (work order 457)
        if not a.launcher and launcher_off():
            extras.offer_update(package, state["game"])
        # a new program: start over, so that an update that did not get all
        # the way through ends in the set-up window and not in the game
        if update.pending(package) or _version(tree) != before:
            return again()
    rc = play(tree, ["--launcher"] if a.launcher else [], package)
    if rc == 76:            # the launcher asked for the set-up window
        window(package, tree, install, starts=False)
        if not install.read_state().get("version"):
            return 0        # removed there: nothing is left to start
    if rc in (75, 76):      # an update, or the set-up: start over
        if "--setup" in argv:
            argv.remove("--setup")
        return again()
    return rc


def launcher_off():
    from core import usersettings
    return usersettings.load().get("launcher") == "off"


if __name__ == "__main__":
    sys.exit(main())
