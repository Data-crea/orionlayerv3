"""Sizes for the battle's HD-drawn words, from the design system's roles.

HD EXTENSION `ui_r3`: the panel's rows used one size of their own (18 px
times the layout scale, then the text-size factor on top) in a row pitch the
original fixes (eight weapon rows in a 129-row band), so at a factor above 1
the words ran into the next row. A role gives the size a word should have;
`fit_ink` takes it down only as far as the row it stands in allows, and the
factor is part of the measurement (`StyleRenderer.render_text` multiplies by
it), so the result holds at every factor.
"""
from core import fontscale
from core.hud import system

_INK = {}


def px(role, scale):
    """The role's px at the layout `scale` (the factor is added by the
    renderer, not here)."""
    return max(8, int(round(system.font_px(role) * scale)))


def ink_h(style, size):
    """Height of the ink of a tall-and-deep line ("Hg|") at `size`, as the
    renderer draws it (factor included)."""
    key = (id(style), size, fontscale.factor())
    if key not in _INK:
        _INK[key] = style.render_text("Hg|", size,
                                      (255, 255, 255)).get_bounding_rect().h
    return _INK[key]


def fit_ink(style, size, max_h):
    """The largest size <= `size` whose line's ink is at most `max_h` px."""
    while size > 8 and ink_h(style, size) > max_h:
        size -= 1
    return size
