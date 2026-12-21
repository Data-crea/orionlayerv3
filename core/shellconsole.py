"""What every Astra-framed shell screen draws OVER its frame: the title on
the empty plate and the two caps in the foot - ASTRA EXTENSION, 20 Dez 2026.
(`over_frame(screen, surface)` is the whole `render_over_frame` of a screen.)
"""
import pygame

from core import astragfx, popupkit
from core.hud import screenframe


def title(surface, word):
    if not word:
        return
    kk = surface.get_height() / 2160.0
    ink = (232, 240, 252)
    # the plate's dark inlay is y 42..131 at 4K (middle 86): the word's INK is
    # centred there, 70 px high letters leave ~15 px above and below
    cx, cy = surface.get_width() // 2, int(87 * kk)
    s = astragfx.text(word.upper(), 70 * kk, ink, 10 * kk, int(2300 * kk))
    sh = astragfx.text(word.upper(), 70 * kk, (0, 0, 0), 10 * kk, int(2300 * kk))
    b = s.get_bounding_rect()
    ox = cx - s.get_width() // 2
    oy = cy - (b.y + b.h // 2)
    surface.blit(sh, (ox, oy + int(4 * kk)))
    surface.blit(s, (ox, oy))


def cap(surface, rect, word, state, primary):
    ink = popupkit.cap(surface, rect, state, primary=primary, row=2)
    if ink is None:
        return False
    kk = rect.h / 124.0
    s = astragfx.text(word.upper(), 48 * kk, ink, 2 * kk, rect.w - int(120 * kk))
    astragfx.put(surface, s, rect.centerx, rect.centery + (3 * kk if state in ("pressed", "active") else 0))
    return True


def over_frame(screen, surface):
    title(surface, screen.FRAME_TITLE)
    for side in ("left", "right"):
        r = screenframe.button_rect(screen, side)
        spec = screen.FRAME_BTN_LEFT if side == "left" else screen.FRAME_BTN_RIGHT
        if r is None or not spec:
            continue
        flash = getattr(screen, "_btn_flash", None)
        state = "pressed" if flash and flash[0] == side else "normal"
        cap(surface, r, spec[0], state, side == "right")


def shell_over_frame(screen, surface):
    """The same for a screen that declares a `core.hud.shell.Shell`: its
    title and its shown buttons (the closing action is the primary cap)."""
    from core.hud import shell as hshell
    sh = screen.shell
    if sh is None:
        return
    if sh.title is not None:
        title(surface, (sh.title() if callable(sh.title) else sh.title) or "")
    L = screen.ref_layout
    for key, label, slot in sh.shown():
        r = hshell.button_rect(L, slot)
        word = label() if callable(label) else label
        cap(surface, pygame.Rect(r), word, sh.state(key), slot == "action")


def glass(surface, rect, top=(23, 43, 64), bottom=(7, 15, 28)):
    """The dark glass of a framed panel (what an opening shows)."""
    astragfx.gradient_fill(surface, pygame.Rect(rect), top, bottom)