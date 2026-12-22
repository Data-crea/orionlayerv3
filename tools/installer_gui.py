#!/usr/bin/env python3
"""The set-up window and the start of an installed OrionLayer — work order
448 P6 (HD EXTENSION installer).

    python installer_gui.py --package DIR            # start; set up first if needed
    python installer_gui.py --package DIR --setup    # set up again
    python installer_gui.py --package DIR --uninstall

One small window (tkinter, in the package's own Python): the game folder, Install, and the log of what
happens. Everything it does is `tools/install.py`; nothing is decided here.

A PACKAGE THAT CANNOT BE WRITTEN (an AppImage is read-only, and the
extractors write into the tree) has its `app/` copied to the player's data
folder first, and the game is started from that copy.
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


def working_tree(package, environ=None, writable=None):
    """The tree to run: the package's own, or — for an AppImage, which names
    itself in APPIMAGE — a copy in the player's data folder, copied again
    when the package brings another version (what setup extracted stays)."""
    env = os.environ if environ is None else environ
    app = os.path.join(package, "app")
    if writable is None:
        writable = not env.get("APPIMAGE") and os.access(app, os.W_OK)
    if writable:
        return app
    copy = data_app_dir(env)
    if _version(copy) != _version(app) or not os.path.isdir(copy):
        shutil.copytree(app, copy, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("VERSION.txt"))
        # written last: a copy that was interrupted is made again
        shutil.copyfile(os.path.join(app, "VERSION.txt"),
                        os.path.join(copy, "VERSION.txt"))
    return copy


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
            "Actions=setup;\n\n[Desktop Action setup]\n"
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


def remove_launcher(environ=None):
    """The Linux side of an uninstall: the menu entry and the copy of the
    program in the data folder. Both are only ever made by this file."""
    app = data_app_dir(environ)
    entry = os.path.join(os.path.dirname(os.path.dirname(app)),
                         "applications", "orionlayer.desktop")
    removed = []
    if os.path.isfile(entry):
        os.remove(entry)
        removed.append(entry)
    if os.path.isdir(app):
        shutil.rmtree(app, ignore_errors=True)
        removed.append(app)
    log = os.path.join(os.path.dirname(app), "last_start.log")
    if os.path.isfile(log):
        os.remove(log)
    return removed


def window(package, tree, install):
    """Returns True when the installation succeeded."""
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
            lines.put("\nReady. Close this window to start the game.")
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


def play(tree):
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
    with open(log, "w", encoding="utf-8") as out:
        rc = subprocess.run(
            [python, os.path.join(tree, "play.py")], cwd=tree,
            stdout=out, stderr=subprocess.STDOUT, creationflags=flags,
            env=dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
        ).returncode
    if rc != 0:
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

    import update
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
    tree = os.path.join(package, "app") if a.uninstall \
        else working_tree(package)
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
        if not window(package, tree, install):
            return 1
        appimage = os.environ.get("APPIMAGE")
        if appimage:
            write_desktop_entry(appimage)
        if a.setup_only:
            return 0
    elif tree == os.path.join(package, "app"):
        # only a package that can be written is updated in place (work order
        # 450: Windows first; an AppImage runs from a copy)
        import installer_extras as extras
        before = _version(tree)
        extras.offer_update(package, state["game"])
        # a new program: start over, so that an update that did not get all
        # the way through ends in the set-up window and not in the game
        if update.pending(package) or _version(tree) != before:
            return again()
    return play(tree)


if __name__ == "__main__":
    sys.exit(main())
