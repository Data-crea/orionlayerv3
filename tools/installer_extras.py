#!/usr/bin/env python3
"""The update question and the films window of the installer — work order 450.

HD EXTENSION installer. `tools/installer_gui.py` calls these; what they do is
`tools/update.py` and `tools/films.py`. Nothing is loaded before a click.
"""
import os
import queue
import subprocess
import sys
import threading

CHECK_KEY = "update_check"
#: Jobs running in a log window; the set-up window does not close under them.
RUNNING = []


def wants_updates():
    from core import usersettings
    return usersettings.load().get(CHECK_KEY) != "off"


def set_updates(on):
    from core import usersettings
    s = usersettings.load()
    s.set(CHECK_KEY, "on" if on else "off")
    usersettings.save(s)


def question(info):
    text = (f"An update of OrionLayer is there ({info['version']}).\n"
            f"Program{' and engine' if 'engine' in info['parts'] else ''}: "
            f"{info['size'] / 1e6:.0f} MB. Changed pictures come on top.")
    if info.get("new_installer"):
        text = (f"A new version of OrionLayer is there ({info['version']}).\n"
                "It needs a new installer from the project's download page.")
    return text


def ask(info):
    """True to update now. "Do not ask again" switches the question off."""
    import tkinter as tk
    root = tk.Tk()
    root.title("OrionLayer")
    answer, never = {"yes": False}, tk.BooleanVar(value=False)
    tk.Label(root, text=question(info), justify="left").pack(padx=16, pady=12)
    tk.Checkbutton(root, text="Do not ask again", variable=never).pack(
        anchor="w", padx=12)
    row = tk.Frame(root)
    row.pack(fill="x", padx=12, pady=10)

    def done(yes):
        answer["yes"] = yes
        if never.get():
            set_updates(False)
        root.destroy()

    if not info.get("new_installer"):
        tk.Button(row, text="Update", command=lambda: done(True)).pack(
            side="right", padx=(6, 0))
    tk.Button(row, text="Not now", command=lambda: done(False)).pack(
        side="right")
    root.protocol("WM_DELETE_WINDOW", lambda: done(False))
    root.mainloop()
    return answer["yes"]


def run_logged(title, job, parent=None):
    """`job(log)` in a thread, its lines in a window that stays until the job
    is done (and on a failure, until it is closed). True when it did not
    raise and did not return False."""
    import tkinter as tk
    from tkinter import scrolledtext
    root = tk.Toplevel(parent) if parent else tk.Tk()
    root.title(title)
    out = scrolledtext.ScrolledText(root, width=80, height=18,
                                    state="disabled")
    out.pack(fill="both", expand=True, padx=10, pady=10)
    lines, result = queue.Queue(), {"ok": False, "busy": True}

    def work():
        try:
            result["ok"] = job(lines.put) is not False
        except Exception as err:       # the window must say it, not die
            lines.put(f"\nNot done: {err}")
        result["busy"] = False
        RUNNING.remove(title)

    def pump():
        busy = result["busy"]       # read first: no line may come after
        while not lines.empty():
            out.config(state="normal")
            out.insert("end", lines.get() + "\n")
            out.see("end")
            out.config(state="disabled")
        if busy:
            root.after(100, pump)
        elif result["ok"] and not parent:
            root.after(800, root.destroy)

    root.protocol("WM_DELETE_WINDOW",
                  lambda: None if result["busy"] else root.destroy())
    RUNNING.append(title)
    threading.Thread(target=work, daemon=True).start()
    pump()
    if parent:
        parent.wait_window(root)
    else:
        root.mainloop()
    return result["ok"]


def bring_up_to_date(package, info, game, log):
    """Load the update, then let the NEW installer bring the game folder and
    the pictures along."""
    import update
    update.apply(package, info, log)
    python, flags = sys.executable, 0
    if python.lower().endswith("pythonw.exe"):
        python = python[:-len("w.exe")] + ".exe"
        flags = subprocess.CREATE_NO_WINDOW
    proc = subprocess.Popen(
        [python, os.path.join(package, "app", "tools", "install.py"),
         "--package", package, "--game", game],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace",
        creationflags=flags, env=dict(os.environ, PYTHONUTF8="1",
                                      PYTHONUNBUFFERED="1"))
    for line in proc.stdout:
        log(line.rstrip())
    return proc.wait() == 0


def offer_update(package, game):
    """At the start of an installed OrionLayer. Never stops the start."""
    import update
    try:
        if not wants_updates():
            return
        info = update.check(package)
        if info and ask(info):
            run_logged("OrionLayer update", lambda log: bring_up_to_date(
                package, info, game, log))
    except Exception as err:        # a bad feed must not keep the game shut
        print(f"No update: {err}")


def films_window(parent):
    """Tick the races, load their films."""
    import tkinter as tk
    import films
    from core import usersettings
    data = films.listing()
    win = tk.Toplevel(parent)
    win.title("Ambassador films (optional)")
    ticks = {}
    for i, race in enumerate(sorted(data["races"])):
        have = films.installed(race)
        ticks[race] = tk.BooleanVar(value=False)
        size = data["races"][race]["size"] / 1e6
        tk.Checkbutton(
            win, variable=ticks[race],
            state="disabled" if have else "normal",
            text=f"{race.title()} ({'installed' if have else f'{size:.0f} MB'})"
        ).grid(row=i // 2, column=i % 2, sticky="w", padx=12)

    def everything():
        for race, var in ticks.items():
            var.set(not films.installed(race))

    def load():
        chosen = [r for r, v in ticks.items() if v.get()]
        if not chosen:
            return

        def job(log):
            failed = films.fetch(chosen, log)
            if len(failed) < len(chosen):
                # the films lie in the player's mod folder, which must be on
                s = usersettings.load()
                s.set("user_mod", "on")
                usersettings.save(s)
                log("Done. The mod folder is switched on.")
            return not failed

        run_logged("Loading films", job, parent=win)
        win.destroy()

    row = tk.Frame(win)
    row.grid(row=20, column=0, columnspan=2, sticky="we", padx=12, pady=10)
    tk.Button(row, text="All", command=everything).pack(side="left")
    tk.Button(row, text="Load", command=load).pack(side="right")
