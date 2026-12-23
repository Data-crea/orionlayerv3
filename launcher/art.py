"""The launcher's pictures and drawing — work order 457.

HD EXTENSION launcher. The Astra plate and PLAY button (`plate.png`,
`play.png`, `play_hover.png`, `colors.json`) are pictures and so not in the
repository (decision 40): they are read from the player's data folder or the
base pack. WITHOUT THEM THE WINDOW IS DRAWN, so that a fresh install and a
clone have the same launcher, plainer.

Everything is laid out in 1920 x 1080.
"""
import json
import os

import pygame

from core import basepack
from core.config import BASE_DIR

W, H = 1920, 1080
HEADER = pygame.Rect(80, 40, 1760, 150)
PANELS = tuple(pygame.Rect(x, 230, 560, 580) for x in (80, 680, 1280))
BOTTOM = pygame.Rect(80, 850, 1760, 170)
PLAY = pygame.Rect(660, 870, 600, 130)
TITLE_H = 64

COLORS = {"text": "#E6EFF9", "title": "#F5FAFF", "dim": "#98ABC1",
          "accent": "#72D4FF", "warn": "#FFBA68"}


def folders(environ=None):
    env = os.environ if environ is None else environ
    base = basepack.base_dir()
    return [f for f in (env.get("ORIONLAYER_LAUNCHER_ART"),
                        os.path.join(os.path.dirname(base), "launcher"),
                        os.path.join(base, "launcher")) if f]


def _find(relpaths):
    for path in relpaths:
        if os.path.isfile(path):
            return path
    return None


def _picture(path, size):
    """The picture at `path` in `size`, or None: a damaged file is drawn
    over, never an error."""
    if not path:
        return None
    try:
        image = pygame.image.load(path)
    except (pygame.error, OSError):
        return None
    if image.get_size() != size:
        image = pygame.transform.smoothscale(image.convert_alpha(), size)
    return image


class Art:
    def __init__(self, environ=None):
        where = folders(environ)

        def named(name):
            return _find([os.path.join(f, name) for f in where])

        def packed(rel):
            return _find([os.path.join(d, rel)
                          for d in (BASE_DIR, basepack.base_dir())])

        self.colors = dict(COLORS)
        try:
            with open(named("colors.json") or "", encoding="utf-8") as f:
                data = json.load(f)
            for key, value in data.items():
                pygame.Color(value)             # raises on nonsense
                self.colors[key] = value
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        self.plate = _picture(named("plate.png"), (W, H))
        self.play = [_picture(named(n), PLAY.size)
                     for n in ("play.png", "play_hover.png")]
        self.background = None if self.plate else _picture(packed(
            os.path.join("assets", "shared", "backgrounds",
                         "main_menu.png")), (W, H))
        self.logo = None
        logo = packed(os.path.join("screens", "main_menu", "assets",
                                   "logo.png"))
        if logo:
            try:
                image = pygame.image.load(logo)
                scale = min(1100 / image.get_width(),
                            (HEADER.height - 44) / image.get_height())
                self.logo = pygame.transform.smoothscale(
                    image.convert_alpha(),
                    (round(image.get_width() * scale),
                     round(image.get_height() * scale)))
            except (pygame.error, OSError):
                pass
        self._font_path = packed(os.path.join("assets", "shared", "fonts",
                                              "Aldrich-Regular.ttf"))
        self._fonts = {}

    def color(self, name):
        return pygame.Color(self.colors[name])

    def font(self, size):
        if size not in self._fonts:
            self._fonts[size] = pygame.font.Font(self._font_path, size)
        return self._fonts[size]

    def base(self, canvas):
        """The window without a single control."""
        if self.plate:
            canvas.blit(self.plate, (0, 0))
        else:
            canvas.fill((4, 7, 14))
            if self.background:
                canvas.blit(self.background, (0, 0))
            for rect in (HEADER, *PANELS, BOTTOM):
                self.frame(canvas, rect)
            for rect in PANELS:
                pygame.draw.line(canvas, (70, 100, 140),
                                 (rect.x + 16, rect.y + TITLE_H),
                                 (rect.right - 16, rect.y + TITLE_H), 2)
        if self.logo:
            canvas.blit(self.logo, self.logo.get_rect(center=HEADER.center))
        else:
            self.text(canvas, "ORIONLAYER", 64, "title", center=HEADER.center)

    def frame(self, canvas, rect, fill=(8, 13, 24), edge=(96, 122, 150)):
        pygame.draw.rect(canvas, fill, rect, border_radius=10)
        pygame.draw.rect(canvas, edge, rect, 2, border_radius=10)

    def text(self, canvas, words, size, color="text", **where):
        """One line, placed by any `get_rect` keyword; its rect."""
        image = self.font(size).render(words, True, self.color(color))
        rect = image.get_rect(**where)
        canvas.blit(image, rect)
        return rect

    def wrap(self, words, size, width):
        lines, line = [], ""
        font = self.font(size)
        for word in words.split():
            trial = f"{line} {word}".strip()
            if line and font.size(trial)[0] > width:
                lines.append(line)
                line = word
            else:
                line = trial
        return lines + [line] if line else lines

    def paragraph(self, canvas, words, size, color, x, y, width, limit=6):
        """Wrapped text from (x, y) down; where it ended."""
        for line in self.wrap(words, size, width)[:limit]:
            self.text(canvas, self.clip(line, size, width), size, color,
                      topleft=(x, y))
            y += size + 8
        return y

    def clip(self, words, size, width):
        """`words`, cut with "..." to fit `width`."""
        font = self.font(size)
        if font.size(words)[0] <= width:
            return words
        while words and font.size(words + "...")[0] > width:
            words = words[:-1]
        return words + "..."
