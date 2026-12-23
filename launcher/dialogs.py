"""The launcher's overlays and the system's folder dialogs — work order 457.

HD EXTENSION launcher. pygame has no file dialog: tkinter's is asked in its
own process, so that its window system never meets pygame's.
"""
import os
import subprocess
import sys

import pygame

from core.config import BASE_DIR
from launcher import art as A

PANEL = pygame.Rect(360, 180, 1200, 720)


def _ask(call, title):
    code = ("import sys, tkinter as tk\n"
            "from tkinter import filedialog\n"
            "root = tk.Tk(); root.withdraw()\n"
            f"got = filedialog.{call}(title=sys.argv[1])\n"
            "sys.stdout.write(got or '')\n")
    try:
        done = subprocess.run([sys.executable, "-c", code, title],
                              capture_output=True, encoding="utf-8",
                              errors="replace",
                              env=dict(os.environ, PYTHONUTF8="1"))
    except OSError:
        return ""
    if done.returncode != 0:
        print(f"no folder dialog: {done.stderr.strip()[-200:]}")
        return ""
    return done.stdout.strip()


def folder(title):
    return _ask("askdirectory", title)


def file(title):
    return _ask("askopenfilename", title)


def tool(argv, log):
    """One of the tree's tools, its lines into `log`."""
    proc = subprocess.Popen(
        [sys.executable] + argv, cwd=BASE_DIR, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
        encoding="utf-8", errors="replace")
    for line in proc.stdout:
        log(line.rstrip())
    return proc.wait() == 0


def draw(launcher, canvas):
    shade = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 185))
    canvas.blit(shade, (0, 0))
    launcher.art.frame(canvas, PANEL)
    {"job": _job, "films": _films, "problems": _problems}[launcher.overlay](
        launcher, canvas)


def _head(launcher, canvas, words):
    launcher.art.text(canvas, words, 32, "title",
                      center=(PANEL.centerx, PANEL.y + 44))


def _job(launcher, canvas):
    art, job = launcher.art, launcher.job
    _head(launcher, canvas, job.title)
    y = PANEL.y + 90
    for line in job.lines[-19:]:
        art.text(canvas, art.clip(line, 18, PANEL.width - 80), 18,
                 topleft=(PANEL.x + 40, y))
        y += 27
    state = "working" if not job.done else "done" if job.ok else "failed"
    art.text(canvas, launcher.t(state), 26,
             "warn" if job.done and not job.ok else "accent",
             midleft=(PANEL.x + 40, PANEL.bottom - 52))
    launcher.button(canvas, pygame.Rect(PANEL.right - 260,
                                        PANEL.bottom - 80, 220, 56),
                    launcher.t("close"), launcher.close_overlay, on=job.done)


def _films(launcher, canvas):
    art = launcher.art
    _head(launcher, canvas, launcher.t("films_title"))
    listing = launcher.up.films()
    for i, (race, size, have) in enumerate(listing):
        x = PANEL.x + 80 + (i % 2) * 560
        y = PANEL.y + 100 + (i // 2) * 68
        label = f"{race.title()}  ({launcher.t('have') if have else f'{size:.0f} MB'})"
        if have:
            art.text(canvas, label, 22, "dim", topleft=(x + 46, y + 4))
            continue

        def toggle(race=race):
            launcher.picked ^= {race}

        launcher.checkbox(canvas, x, y, race in launcher.picked, label,
                          toggle)

    def everything():
        launcher.picked = {race for race, _size, have in listing if not have}

    bottom = PANEL.bottom - 80
    launcher.button(canvas, pygame.Rect(PANEL.x + 40, bottom, 160, 56),
                    launcher.t("all"), everything)
    launcher.button(canvas, pygame.Rect(PANEL.right - 500, bottom, 220, 56),
                    launcher.t("load"), launcher.load_films,
                    on=bool(launcher.picked))
    launcher.button(canvas, pygame.Rect(PANEL.right - 260, bottom, 220, 56),
                    launcher.t("close"), launcher.close_overlay)


def _problems(launcher, canvas):
    art = launcher.art
    _head(launcher, canvas, launcher.t("problems"))
    y = PANEL.y + 110
    for problem in launcher.problems[:4]:
        y = art.paragraph(canvas, problem, 20, "warn", PANEL.x + 40, y,
                          PANEL.width - 80, limit=4) + 14
    bottom = PANEL.bottom - 80
    for i, what in enumerate(("game", "engine")):
        launcher.button(
            canvas, pygame.Rect(PANEL.x + 40 + i * 340, bottom, 320, 56),
            launcher.t("game_folder" if what == "game" else "engine_file"),
            lambda what=what: launcher.pick_path(what), size=22)
    launcher.button(canvas, pygame.Rect(PANEL.right - 260, bottom, 220, 56),
                    launcher.t("close"), launcher.close_overlay)
