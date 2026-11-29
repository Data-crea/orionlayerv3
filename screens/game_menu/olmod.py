"""The graphics-mod info field and the restart offer — HD EXTENSION `mod_choice`.

The SYSTEM tab's "Graphics mod" row is a drop-down (`oldrop`, the values
come from `core.graphicsmods`); this module draws the row below it: the
chosen mod's name, version and author, its description wrapped, and how many
of its files are in use. All of it is the modder's own text, so it is drawn
as it is and never translated (only the labels are, as the mod folder's path
is in `olwin.notes`).

The choice is read at start (decision 18). While the stored choice differs
from the one in force the row offers "Restart now": a first click says what
will happen (as the F3 editor's Reload does), a second one within five
seconds saves and restarts the program in place (`core.modreload`).
UNVERIFIED live: the suite watches the calls with a stand-in `execv`; nobody
has seen the window restart from this button.
"""
import logging
import time

import pygame

from core import graphicsmods, groupfit, modreload, textfit

log = logging.getLogger("game_menu")

#: The second click must come within this many seconds.
CONFIRM_S = 5.0


def shown(screen):
    """The drop-down's value the info field describes."""
    from . import oldrop
    return oldrop.current(screen, "mod_choice")


def pending(screen):
    from . import gmorion
    settings = gmorion._settings(screen)
    return settings is not None and graphicsmods.pending(settings)


def parts(screen, out):
    """The restart button's rect in the info row, only while a choice waits
    for the next start (geometry: the bottom third of the row, right)."""
    out.pop("mod_restart_button", None)
    if not pending(screen):
        return
    r = out["mod_info"]
    strip = max(8, r.h // 3)
    w = int(r.w * 0.30)
    out["mod_restart_button"] = pygame.Rect(r.right - w, r.bottom - strip,
                                            w, strip - 1)


def lines(screen, size, width, max_lines):
    """The info field's text lines (plain strings, the modder's own words):
    name line, then the wrapped description, cut with an ellipsis where the
    room ends."""
    data = graphicsmods.info(shown(screen))
    style = screen.style
    head = data["name"]
    if data["version"]:
        head += "  " + data["version"]
    if data["author"]:
        head += "  -  " + data["author"]
    out = [head] if head else []
    words, current = (data["description"] or "").split(), ""
    wrapped = []
    for word in words:
        trial = f"{current} {word}".strip()
        if current and textfit.measure(style, trial, size) > width:
            wrapped.append(current)
            current = word
        else:
            current = trial
    if current:
        wrapped.append(current)
    room = max(0, max_lines - len(out))
    if len(wrapped) > room:
        wrapped = wrapped[:room]
        if wrapped:
            wrapped[-1] += " ..."
    return [groupfit.ellipsize(style, ln, size, width)
            for ln in out + wrapped]


def render(screen, surface, geo, words, size):
    from . import gmorion
    row = geo["mod_info"]
    x = row.x + int(row.w * gmorion.ROW_VALUE_X)
    width = row.right - x
    style = screen.style
    lh = max(1, style.render_text("Ag", size, (255, 255, 255)).get_height())
    strip = max(8, row.h // 3)
    data = graphicsmods.info(shown(screen))
    for i, text in enumerate(lines(screen, size, width,
                                   max(1, (row.h - strip) // lh))):
        img = style.render_text(text, size, tuple(
            (gmorion.col_option() if i == 0 else gmorion.col_state())[:3]))
        surface.blit(img, (x, row.y + i * lh))
    foot = data["error"] or (words.get("mod_files", "{n} files").format(
        n=data["files"]) if data["files"] is not None else "")
    btn = geo.get("mod_restart_button")
    room = (btn.x - x - 8) if btn else width
    if foot:
        # an error text is the folder's, a count is ours: both plain
        img = style.render_text(groupfit.ellipsize(style, foot, size, room),
                                size, tuple(gmorion.col_state()[:3]))
        surface.blit(img, (x, row.bottom - strip + (strip - img.get_height())
                           // 2))
    if btn is not None:
        armed = time.monotonic() - _state["armed"] <= CONFIRM_S
        word = words.get("mod_restart_again" if armed else "mod_restart",
                         "Click again" if armed else "Restart now")
        gmorion._render_button(screen, surface, btn, word, size)


_state = {"armed": -10.0}


def restart(screen, execv=None, quit_=None):
    """The button: the first click arms, the second (within `CONFIRM_S`)
    saves the settings and restarts in place. Returns True when it
    restarted (only a stand-in `execv` ever returns)."""
    from . import gmorion
    now = time.monotonic()
    if now - _state["armed"] > CONFIRM_S:
        _state["armed"] = now
        return False
    _state["armed"] = -10.0
    gmorion.save(screen)
    log.info("game menu: graphics mod %r chosen — restarting in place",
             graphicsmods.resolve(gmorion._settings(screen))[0])
    kwargs = {}
    if execv is not None:
        kwargs["execv"] = execv
    if quit_ is not None:
        kwargs["quit_"] = quit_
    modreload.restart(screen.app, **kwargs)
    return True
