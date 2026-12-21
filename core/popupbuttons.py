"""The button row of a dialog or popup: one word size for the group, the
affirmative choice lit, the others quiet.

HD EXTENSION `ui_r3` (28 Nov 2026, the design system's button hierarchy):
the message box, the turn popups, the tax rate popup, the name box and the
dragon strip each drew their buttons through the TURN button's block
(`hud.action_button`) with the word sized by each button's own box, so YES
and NO, REJECT and HIRE were all lit alike and a long German word (UEBERNEHMEN,
ABLEHNEN) ran to the edge. A button is now the slanted block with its edge
lit only for the `primary` one; the word is drawn here at the `button` role
(`core.hud.system.font_px`), ONE size for the whole row chosen from its
longest word (`core.groupfit`), inside the slant's margin.
"""
import pygame

from core import groupfit, lang
from core.hud import blocks as hud
from core.hud import system

#: The share of a button's inner width its word may take.
PAD = 0.86

#: Words of buttons that answer "no" or leave (they stay quiet), by the
#: typed key of the labels files. Everything else is the affirmative one.
QUIET_KEYS = ("close", "prev", "reject", "no", "dragon_no", "inv_close",
              "slider_cancel", "slider_down", "slider_up", "cancel",
              "back", "return")


def inner(rect, s):
    """The part of `rect` a word may use: inside the slant's overhang."""
    off = int(hud.slant_offset(rect, s))
    return pygame.Rect(rect.x + off, rect.y, max(1, rect.w - 2 * off),
                       rect.h)


def row_size(style, items, s, base=None, pad=PAD):
    """One size for a row. `items` is `[(label, rect)]`; the size starts at
    the `button` role and shrinks to the longest word's rect (never under
    70 % of the role)."""
    base = base or max(10, int(system.font_px("button") * s))
    cells = [(lang.tr(label.upper()), int(inner(r, s).w * pad))
             for label, r in items if label]
    return groupfit.common_size(style, cells, base)


def draw(surface, style, items, s, size=None):
    """`items` is `[(rect, label, state, primary)]`. Draws each button and
    its word at one size; returns that size."""
    size = size or row_size(style, [(lab, r) for r, lab, _st, _p in items],
                            s)
    for rect, label, state, primary in items:
        from core import popupkit          # ASTRA EXTENSION: Astra's caps
        ink = popupkit.cap(surface, rect, state, primary, len(items)) \
            if popupkit.active() else None
        if ink is None:
            hud.slant_button(surface, rect, s, state, "", style_renderer=None,
                             primary=primary and state != "disabled")
        colour = ink or system.colour("disabled" if state == "disabled"
                                      else "text_primary")
        groupfit.draw(surface, style, lang.tr(label.upper()),
                      rect.inflate(-int(rect.w * 0.16), 0) if ink else inner(rect, s),
                      size, colour)
    return size