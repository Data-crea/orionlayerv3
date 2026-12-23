"""What the launcher offers and what a choice stores — work order 457.

HD EXTENSION launcher. No window here: every choice is read from and written
to the player's settings (`core/usersettings`), at once.
"""
import os

from core import (displayprefs, enginerules, graphicsmods, lang, paths,
                  usersettings)


def cycle(values, current, step):
    """The neighbour of `current` in `values`, round the ends."""
    if not values:
        return current
    i = values.index(current) if current in values else 0
    return values[(i + step) % len(values)]


class Model:
    def __init__(self, settings=None, desktop=None, window=None):
        self.s = settings or usersettings.load()
        self.desktop = desktop
        self.window = window or {}

    def set(self, key, value):
        self.s.set(key, value)
        usersettings.save(self.s)

    def reload(self):
        """After a job that wrote the settings itself (language_files)."""
        self.s = usersettings.load(self.s.path)

    # --- display ----------------------------------------------------
    def sizes(self):
        return [f"{w}x{h}" for w, h in displayprefs.fitting(self.desktop)]

    def size(self):
        stored = self.s.get(displayprefs.SIZE_KEY)
        if stored in self.sizes():
            return stored
        w, h = self.window.get("width", 1920), self.window.get("height", 1080)
        fit = displayprefs.fitting(self.desktop)
        return f"{w}x{h}" if (w, h) in fit else "%dx%d" % fit[-1]

    def mode(self):
        stored = self.s.get(displayprefs.MODE_KEY)
        if stored in ("window", "fullscreen"):
            return stored
        return "fullscreen" if self.window.get("fullscreen") else "window"

    def keep_display(self):
        """What the window shows is what the game gets."""
        self.set(displayprefs.SIZE_KEY, self.size())
        self.set(displayprefs.MODE_KEY, self.mode())

    # --- game -------------------------------------------------------
    def language(self):
        value = self.s.get("language") or lang.DEFAULT
        return value if value in lang.LANGUAGES else lang.DEFAULT

    def german_missing(self):
        """The German files found nowhere; [] for another language or when
        complete."""
        if self.language() != "de":
            return []
        _env, gone = lang.engine_env(self.s.data, paths.game_dir(
            settings=self.s.data))
        return gone

    def graphics(self):
        return graphicsmods.current(self.s)

    def step_graphics(self, step):
        value = cycle(list(graphicsmods.choices()), self.graphics(), step)
        if graphicsmods.pick(self.s, value):
            usersettings.save(self.s)

    def rules_choices(self):
        return [""] + enginerules.available(
            paths.game_dir(settings=self.s.data))

    def rules(self):
        value = self.s.get(enginerules.RULES_KEY) or ""
        return value if value in self.rules_choices() else ""

    def launch_env(self):
        """What the engine's start needs from these choices: the config it
        is to read, set in this process's environment."""
        name = enginerules.prepare(paths.game_dir(settings=self.s.data),
                                   self.rules())
        if name:
            os.environ[enginerules.ENV] = name
        else:
            os.environ.pop(enginerules.ENV, None)
        return name
