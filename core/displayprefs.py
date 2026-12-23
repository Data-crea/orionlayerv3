"""The window the player asked for in the launcher — work order 457.

HD EXTENSION launcher. `window_size` ("1920x1080") and `window_mode`
("window" | "fullscreen") in the player's settings; None is settings.json's
`window` block. THEY COUNT ONLY FOR A PLAYER'S START (`play.py` sets
`PLAYER_ENV`): the live and picture tools start `main.py` themselves and must
get the size they measure at, whatever the player chose.

F7 and F11 in the game write the same two keys, so the next start is what the
player last saw.
"""
import os

PLAYER_ENV = "ORIONLAYER_PLAYER"
SIZE_KEY, MODE_KEY = "window_size", "window_mode"
SIZES = ((1280, 720), (1600, 900), (1920, 1080), (2560, 1440),
         (3440, 1440), (3840, 2160))


def for_player(environ=None):
    return (os.environ if environ is None else environ).get(PLAYER_ENV) == "1"


def parse(text):
    """(w, h) of "WxH", or None for anything that is not one of `SIZES`."""
    try:
        size = tuple(int(n) for n in str(text).split("x"))
    except ValueError:
        return None
    return size if size in SIZES else None


def fitting(desktop):
    """The sizes that fit a desktop; all of them when it is not known."""
    if not desktop:
        return SIZES
    fit = tuple(s for s in SIZES
                if s[0] <= desktop[0] and s[1] <= desktop[1])
    return fit or SIZES[:1]


def startup(window, settings, environ=None):
    """(w, h, fullscreen) the client starts with. `window` is settings.json's
    block, `settings` the player's."""
    w, h = window.get("width", 1920), window.get("height", 1080)
    full = bool(window.get("fullscreen", False))
    if for_player(environ):
        w, h = parse(settings.get(SIZE_KEY)) or (w, h)
        mode = settings.get(MODE_KEY)
        if mode in ("window", "fullscreen"):
            full = mode == "fullscreen"
    return w, h, full


def screen_size():
    """The desktop's (w, h), or None where there is none to ask (the dummy
    driver invents one)."""
    import pygame
    try:
        if pygame.display.get_driver() in ("dummy", "offscreen"):
            return None
        return pygame.display.get_desktop_sizes()[0]
    except (pygame.error, IndexError, AttributeError):
        return None


def on_screen(resolutions, desktop):
    """F7's list on a known desktop: no window larger than the screen, and
    the smaller sizes the launcher offers, so that a 1080p screen still has
    something to step through."""
    if not desktop:
        return resolutions
    known = {e[:2] for e in resolutions}
    more = [(w, h, f"{h}p") for w, h in SIZES[:2] if (w, h) not in known]
    return sorted(e for e in resolutions + more
                  if e[0] <= desktop[0] and e[1] <= desktop[1])


def preset(resolutions, w, h, desktop=None):
    """The F7 list with the start's size in it, and that size's index."""
    resolutions = on_screen(resolutions, desktop or screen_size())
    for i, entry in enumerate(resolutions):
        if entry[:2] == (w, h):
            return resolutions, i
    out = sorted(resolutions + [(w, h, f"{w}x{h}")])
    return out, out.index((w, h, f"{w}x{h}"))


def remember(app, environ=None):
    """After F7 or F11: keep what the player sees for the next start. The
    size is the F7 preset, not what the window manager granted."""
    if not for_player(environ):
        return
    w, h = app._resolutions[app._res_index][:2]
    app.user_settings.set(SIZE_KEY, f"{w}x{h}")
    app.user_settings.set(MODE_KEY,
                          "fullscreen" if app._fullscreen else "window")
    from core import usersettings
    usersettings.save(app.user_settings)
