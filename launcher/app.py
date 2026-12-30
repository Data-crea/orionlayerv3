"""The launcher's window — work order 457.

HD EXTENSION launcher. `run()` shows it and says how it ended: "play",
"quit", "restart" (the program was updated) or "setup" (an installed
package's set-up window is wanted).

Drawn and clicked in 1920 x 1080 and scaled to the window. Every frame the
controls are drawn anew, and drawing one is what makes it clickable
(`self.hits`), so what is seen and what is hit cannot differ.
"""
import os
import sys

import pygame

from core import enginerules, langsetup, modsetup, paths, winhost
from launcher import art as A
from launcher import dialogs, updates
from launcher.jobs import Job
from launcher.model import Model, cycle
from launcher.texts import NAMES, text

FPS = 30
#: The names orion2re's own mod manifests give (`data/mods/*/mod.json5`).
RULE_NAMES = {"basic": "Basic (1.50)", "improved": "Improved", "ice": "ICE",
              "ice-x": "ICE-X", "vdc-gm3": "VDC-GM3"}


def window_size(desktop):
    """The largest 16:9 window that leaves the desktop's bars their room."""
    if desktop:
        for size in ((1600, 900), (1280, 720)):
            if size[0] <= desktop[0] * 0.9 and size[1] <= desktop[1] * 0.9:
                return size
        return (1024, 576)
    return (1280, 720)


class Launcher:
    def __init__(self, model, art, problems=None, updater=updates,
                 auto_check=True):
        self.model, self.art, self.up = model, art, updater
        self.problems = list(problems or [])
        self.hits, self.mouse = [], (-1, -1)
        self.result = None
        self.overlay = None             # None | "job" | "films" | "problems"
        self.job = self.check_job = None
        self.found = None               # what the last check said
        self.picked = set()             # films ticked
        self.after_job = None
        self.changed = False            # an update stopped half way
        self.version = self.up.installed_version()
        if self.problems:
            self.overlay = "problems"
        if auto_check and self.model.s.get("update_check") != "off":
            self.check()

    def t(self, key, **values):
        return text(self.model.language(), key, **values)

    # --- actions ------------------------------------------------------
    def check(self):
        if self.check_job and not self.check_job.done:
            return
        self.found = None
        self.check_job = Job(lambda log: self.up.check(), "check")

    def run_job(self, title, fn, after=None):
        self.job = Job(fn, title)
        self.overlay, self.after_job = "job", after

    def update_now(self):
        found = self.found
        before = self.up.stamp()

        def after(ok):
            if ok:
                self.result = "restart"
            elif self.up.stamp() != before:
                # files have changed under this process: nothing may be
                # played from it, only closed, which starts it over
                self.changed = True
        self.run_job(self.t("updates"),
                     lambda log: self.up.apply(found, log), after)

    def skip(self):
        self.model.set("update_skip", self.found["build"])

    def play(self):
        if self.problems:
            self.overlay = "problems"
            return
        self.model.keep_display()
        steps = self._german_steps()
        if steps:
            def make(log):
                for path, argv in steps:
                    log(" ".join(argv))
                    modsetup._run(argv)
                return True

            def after(_ok):             # a text that fails stays English
                self.result = "play"
            self.run_job(self.t("language"), make, after)
        else:
            self.result = "play"

    def _german_steps(self):
        language = self.model.language()
        if language == "en" or self.model.german_missing():
            return []
        try:
            steps = langsetup.plan(language)
            folder = self.model.s.get("language_dir")
            if steps and folder and language == "de":
                steps = langsetup.plan_from(language, folder)
        except Exception as err:        # English texts are a playable game
            print(f"German texts not made: {err}")
            return []
        return steps

    def pick_german(self):
        folder = dialogs.folder(self.t("german_folder"))
        if folder:
            self.run_job(
                self.t("language"),
                lambda log: dialogs.tool(["tools/language_files.py", folder],
                                         log),
                lambda _ok: self.model.reload())

    def pick_path(self, what):
        chosen = dialogs.folder(self.t("game_folder")) if what == "game" \
            else dialogs.file(self.t("engine_file"))
        if not chosen:
            return
        paths.remember(chosen if what == "engine" else None,
                       chosen if what == "game" else None)
        self.model.reload()
        self.recheck()

    def recheck(self):
        from core import basepack
        self.problems = paths.problems() + basepack.problems()
        self.overlay = "problems" if self.problems else None

    def load_films(self):
        races = sorted(self.picked)
        if not races:
            return
        from core import usersettings
        self.picked = set()
        self.run_job(
            self.t("films_title"),
            lambda log: self.up.fetch_films(races, log, usersettings.load,
                                            usersettings.save),
            lambda _ok: self.model.reload())

    def close_overlay(self):
        if self.overlay == "job" and self.job and not self.job.done:
            return
        self.overlay = None
        if self.changed:
            self.result = "restart"

    def tick(self):
        """Take in what a thread finished."""
        if self.check_job and self.check_job.done and self.found is None:
            self.found = self.check_job.result or {"state": "no_answer"}
        if self.job and self.job.done and self.after_job:
            after, self.after_job = self.after_job, None
            after(self.job.ok)

    # --- controls -----------------------------------------------------
    def button(self, canvas, rect, words, action, on=True, size=26):
        hover = on and rect.collidepoint(self.mouse)
        self.art.frame(canvas, rect,
                       (30, 62, 104) if hover else (16, 30, 52),
                       self.art.color("accent") if hover else (96, 122, 150))
        self.art.text(canvas, self.art.clip(words, size, rect.width - 20),
                      size, "title" if on else "dim", center=rect.center)
        if on:
            self.hits.append((rect, action))

    def selector(self, canvas, panel, y, label, value, step):
        self.art.text(canvas, label, 22, "dim", topleft=(panel.x + 36, y))
        box = pygame.Rect(panel.x + 92, y + 32, panel.width - 184, 56)
        self.art.frame(canvas, box, (10, 18, 32), (60, 88, 122))
        self.art.text(canvas, self.art.clip(value, 28, box.width - 20), 28,
                      center=box.center)
        self.button(canvas, pygame.Rect(panel.x + 30, y + 32, 56, 56), "<",
                    lambda: step(-1), size=30)
        self.button(canvas, pygame.Rect(panel.right - 86, y + 32, 56, 56),
                    ">", lambda: step(1), size=30)
        return y + 108

    def checkbox(self, canvas, x, y, on, words, action):
        box = pygame.Rect(x, y, 32, 32)
        self.art.frame(canvas, box, (10, 18, 32), self.art.color("accent")
                       if box.collidepoint(self.mouse) else (96, 122, 150))
        if on:
            pygame.draw.rect(canvas, self.art.color("accent"),
                             box.inflate(-14, -14))
        label = self.art.text(canvas, words, 22, midleft=(x + 46, y + 16))
        self.hits.append((box.union(label), action))

    def title(self, canvas, panel, words):
        self.art.text(canvas, words, 30, "title",
                      center=(panel.centerx, panel.y + A.TITLE_H // 2))

    # --- panels -------------------------------------------------------
    def display_panel(self, canvas, p):
        m = self.model
        self.title(canvas, p, self.t("display"))

        def size(step):
            m.set("window_size", cycle(m.sizes(), m.size(), step))

        def mode(_step):
            m.set("window_mode",
                  "window" if m.mode() == "fullscreen" else "fullscreen")

        y = self.selector(canvas, p, p.y + 90, self.t("size"),
                          m.size().replace("x", " × "), size)
        y = self.selector(canvas, p, y + 10, self.t("mode"),
                          self.t(m.mode()), mode)
        self.art.paragraph(canvas, self.t("display_note"), 20, "dim",
                           p.x + 36, y + 24, p.width - 72)

    def game_panel(self, canvas, p):
        m = self.model
        self.title(canvas, p, self.t("game"))

        def language(step):
            m.set("language", cycle(list(NAMES), m.language(), step))

        def graphics_name(value):
            from core import graphicsmods
            if value in ("", graphicsmods.OWN):
                return self.t("own" if value else "default")
            return graphicsmods.label(value) or value

        def rules(step):
            m.set("engine_rules", cycle(m.rules_choices(), m.rules(), step))

        y = self.selector(canvas, p, p.y + 82, self.t("language"),
                          NAMES.get(m.language(), "English"),
                          language)
        y = self.selector(canvas, p, y, self.t("graphics"),
                          graphics_name(m.graphics()), m.step_graphics)
        y = self.selector(canvas, p, y, self.t("rules"),
                          RULE_NAMES.get(m.rules()) or self.t("rules_own"),
                          rules)
        missing = m.german_missing()
        if m.rules():           # what a rule mod costs comes first
            self.art.paragraph(canvas, self.t("rules_note"), 18, "warn",
                               p.x + 30, y, p.width - 60, limit=3)
        elif missing:
            self.art.paragraph(canvas, self.t("german_missing"), 18, "warn",
                               p.x + 30, y, p.width - 60, limit=3)
        elif m.language() == "de" and self._plan_cached():
            self.art.paragraph(canvas, self.t("german_make"), 18, "dim",
                               p.x + 30, y + 6, p.width - 60, limit=3)
        if missing:
            self.button(canvas, pygame.Rect(p.x + 92, p.bottom - 80,
                                            p.width - 184, 52),
                        self.t("german_folder"), self.pick_german, size=22)

    def _plan_cached(self):
        if not hasattr(self, "_steps_wanted"):
            self._steps_wanted = bool(self._german_steps())
        return self._steps_wanted

    def update_state(self):
        """(words, colour, can update, can skip) of the panel."""
        if self.check_job and not self.check_job.done:
            return self.t("checking"), "dim", False, False
        found = self.found
        if found is None:
            return self.t("no_check"), "dim", False, False
        state = found["state"]
        if state == "current":
            return self.t("current"), "text", False, False
        if state == "no_answer":
            return self.t("no_answer"), "warn", False, False
        if state == "none":
            return self.t("no_updates"), "dim", False, False
        if state == "engine_manual":
            return self.t("engine_manual"), "warn", False, False
        if state == "dirty":
            return self.t("dirty"), "warn", False, False
        if self.model.s.get("update_skip") == found["build"]:
            return (self.t("skipped", version=found["version"]), "dim",
                    not found.get("new_installer"), False)
        if found.get("new_installer"):
            return (self.t("new_installer", version=found["version"]),
                    "warn", False, True)
        if found["kind"] == "git":
            words = [self.t("behind", n=found["behind"])] \
                if found["behind"] else []
            engine = found.get("engine")
            if engine:
                words.append(self.t("engine_auto" if engine["auto"]
                                    else "engine_manual"))
            return " ".join(words), "accent", True, True
        return (self.t("available", version=found["version"],
                       size=f"{found['size'] / 1e6:.0f} MB"), "accent",
                True, True)

    def updates_panel(self, canvas, p):
        m = self.model
        self.title(canvas, p, self.t("updates"))
        x, width = p.x + 36, p.width - 72
        self.art.text(canvas, self.art.clip(
            f"{self.t('installed')}: {self.version}", 22, width), 22, "dim",
            topleft=(x, p.y + 84))
        words, color, can, skippable = self.update_state()
        y = self.art.paragraph(canvas, words, 22, color, x, p.y + 120, width,
                               limit=3)
        if self.found and self.found.get("notes"):
            for note in self.found["notes"][:3]:
                self.art.text(canvas, self.art.clip("· " + note, 18, width),
                              18, "dim", topleft=(x, y))
                y += 24
        half = (width - 16) // 2
        row = p.y + 278
        self.button(canvas, pygame.Rect(x, row, half, 52), self.t("update"),
                    self.update_now, on=can, size=22)
        self.button(canvas, pygame.Rect(x + half + 16, row, half, 52),
                    self.t("skip"), self.skip, on=skippable, size=18)
        self.button(canvas, pygame.Rect(x, row + 66, width, 52),
                    self.t("check_now"), self.check, size=22)
        on = m.s.get("update_check") != "off"
        self.checkbox(canvas, x, row + 136, on, self.t("check_at_start"),
                      lambda: m.set("update_check", "off" if on else "on"))
        self.button(canvas, pygame.Rect(x, row + 186, width, 48),
                    self.t("films"),
                    lambda: setattr(self, "overlay", "films"), size=22)
        if self.up.package():
            self.button(canvas, pygame.Rect(x, row + 242, width, 48),
                        self.t("setup"),
                        lambda: setattr(self, "result", "setup"), size=22)

    def bottom(self, canvas):
        m = self.model
        skipped = m.s.get("launcher") == "off"
        self.checkbox(canvas, 130, 900, skipped, self.t("no_launcher"),
                      lambda: m.set("launcher", "on" if skipped else "off"))
        if skipped:
            key = "no_launcher_note"     # an installed one has no play.py
            if os.environ.get("ORIONLAYER_PACKAGE"):
                key = "no_launcher_" + ("win32" if sys.platform == "win32"
                                        else "linux")
            self.art.text(canvas, self.t(key), 18, "dim",
                          topleft=(176, 945))
        hover = A.PLAY.collidepoint(self.mouse)
        picture = self.art.play[1 if hover else 0]
        if picture:
            canvas.blit(picture, A.PLAY)
        else:
            self.art.frame(canvas, A.PLAY, (34, 78, 136) if hover
                           else (22, 52, 96), self.art.color("accent"))
        self.art.text(canvas, self.t("play"), 54, "title",
                      center=A.PLAY.center)
        self.hits.append((A.PLAY, self.play))
        self.button(canvas, pygame.Rect(1590, 908, 200, 56), self.t("quit"),
                    lambda: setattr(self, "result", "quit"))

    # --- frame and input ------------------------------------------------
    def draw(self, canvas):
        self.hits = []
        self.art.base(canvas)
        self.display_panel(canvas, A.PANELS[0])
        self.game_panel(canvas, A.PANELS[1])
        self.updates_panel(canvas, A.PANELS[2])
        self.bottom(canvas)
        if self.overlay:
            self.hits = []              # nothing under it can be clicked
            dialogs.draw(self, canvas)

    def click(self, pos):
        for rect, action in reversed(self.hits):
            if rect.collidepoint(pos):
                action()
                if hasattr(self, "_steps_wanted"):
                    del self._steps_wanted
                return True
        return False

    def key(self, key):
        if key == pygame.K_ESCAPE:
            if self.overlay:
                self.close_overlay()
            else:
                self.result = "quit"
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER) and not self.overlay:
            self.play()


def _desktop():
    try:
        return pygame.display.get_desktop_sizes()[0]
    except (AttributeError, IndexError, pygame.error):
        return None


def run(problems=None, window=None, updater=updates, events=None):
    """Show the launcher until the player leaves it. `events` replaces
    pygame's queue (a check's); the result is how it ended."""
    winhost.display_hints()     # before the desktop is asked for its size
    pygame.display.init()
    pygame.font.init()
    try:
        desktop = _desktop()
        size = window_size(desktop)
        screen = pygame.display.set_mode(size)
        pygame.display.set_caption("OrionLayer")
        from core.config import load_settings
        model = Model(desktop=desktop,
                      window=window or load_settings().get("window", {}))
        launcher = Launcher(model, A.Art(), problems, updater)
        canvas = pygame.Surface((A.W, A.H)).convert()
        clock = pygame.time.Clock()

        def to_canvas(pos):
            return (pos[0] * A.W // size[0], pos[1] * A.H // size[1])

        while launcher.result is None:
            for event in (events or pygame.event.get)():
                if event.type == pygame.QUIT:
                    if not (launcher.job and not launcher.job.done):
                        launcher.result = "restart" if launcher.changed \
                            else "quit"
                elif event.type == pygame.MOUSEMOTION:
                    launcher.mouse = to_canvas(event.pos)
                elif event.type == pygame.MOUSEBUTTONDOWN \
                        and event.button == 1:
                    launcher.mouse = to_canvas(event.pos)
                    launcher.click(launcher.mouse)
                elif event.type == pygame.KEYDOWN:
                    launcher.key(event.key)
            launcher.tick()
            launcher.draw(canvas)
            pygame.transform.smoothscale(canvas, size, screen)
            pygame.display.flip()
            clock.tick(FPS)
        return launcher.result
    finally:
        pygame.quit()


if __name__ == "__main__":
    print(run())
    sys.exit(0)
