"""Slanted buttons at a ROLE's size, one size for a whole group.

HD EXTENSION `ui_r3` (28 Nov 2026): `blocks.slant_button` sizes its word from
the button's HEIGHT (a cap-height fraction), so a button 36 px tall printed
its word at ~12 px and a German word that did not fit was squeezed to its
own width, one size per button. The design system wants the `button` role
(20 px at 1080) for every button and ONE size for a group of buttons. Here
the group's size is chosen once from its longest word against its own button
(`groupfit.common_size`), then handed to `slant_button` as the `text_h` that
makes the block print exactly that size. The block itself is untouched.
"""
import pygame

from core import groupfit
from core.hud import blocks as hud
from core.hud import system
from core.hud import text as hudtext


def _room(rect, icon):
    """Width the word may take: between the slants, less a small margin and
    the icon's share (the block draws no icon that would push the word)."""
    r = pygame.Rect(rect)
    room = r.w - 2 * int(hud.slant_offset(r)) - max(4, r.h // 6)
    if icon:
        room -= int(r.h * 0.6) + int(r.h * 0.47)
    return max(1, room)


def group_size(style, layout, items, role="button"):
    """ONE font px for `items` [(rect, label, icon?)]: the role's size,
    cut down to the longest word against its own button, never below the
    `compact` role (below that the block's own squeeze takes over)."""
    cells = [(label.upper(), _room(rect, icon))
             for rect, label, icon in items if label]
    return groupfit.common_size(style, cells, system.font(layout, role),
                                system.font(layout, "compact"))


def draw(surface, rect, layout, style, label, size, state="normal",
         primary=False, icon=None):
    """One slanted button at exactly `size` px (from `group_size`)."""
    rect = pygame.Rect(rect)
    role = "action" if primary else "button"
    base = hudtext.size_for(style, role, rect.h)
    hud.slant_button(surface, rect, layout.scale, state, label.upper(),
                     icon=icon, style_renderer=style, primary=primary,
                     text_h=rect.h * float(size) / max(1, base))


def draw_small(surface, rect, layout, style, label, size, state="normal",
               icon=None):
    """The in-panel (chamfered) button with its word at exactly `size`: the
    block draws the shape, the word and the icon are placed here because
    `small_button` sizes its word from the rect's height only."""
    from core.hud import art
    rect = pygame.Rect(rect)
    hud.small_button(surface, rect, layout.scale, state, "")
    word = hudtext.colour("button")
    surf = style.render_text(label.upper(), size, word) if label else None
    hot = ("btn", icon, rect.x, rect.y, rect.w) if icon else None
    art.aim(hot, state in ("hover", "pressed"))      # graphics_mods colour
    ic = art.icon(icon, int(rect.h * 0.6), hot) if icon else None
    left = rect.x
    if ic is not None:
        ix = rect.x + int(rect.h * 0.35)
        after = ix + ic.get_width() + int(rect.h * 0.12)
        if surf is None or surf.get_width() <= rect.right - after:
            surface.blit(ic, (ix, rect.y + (rect.h - ic.get_height()) // 2))
            left = after
    if surf is not None:
        hudtext.blit(surface, surf, pygame.Rect(left, rect.y, rect.right - left,
                                                rect.h))
