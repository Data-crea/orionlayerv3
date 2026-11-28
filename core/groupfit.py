"""One text size for a GROUP of labels, the ellipsis as the last resort.

HD EXTENSION `ui_fit` (28 Nov 2026): `core.hud.text.blit` squeezes every
over-wide word to its own box, so a row of buttons or a table header came
out with one size per member (BEVOELKERUNG smaller than NAHRUNG, the
highlighted row smaller than the rest). The group rule of the design system
is: choose the size ONCE for the whole group from its longest member, and
only below `floor` cut a text with an ellipsis. Measured as rendered
(`core.textfit.measure`, decision 30), never by one font's `size()`.
"""
import pygame

from core import textfit
from core.hud import text as hudtext


def common_size(style, cells, size, floor=None):
    """The largest size <= `size` at which every (text, max_w) of `cells`
    fits its width; never below `floor` (default 70 % of `size`, min 8)."""
    floor = max(8, int(size * 0.7)) if floor is None else floor
    best = size
    for text, max_w in cells:
        if not text:
            continue
        s = best
        while s > floor and textfit.measure(style, text, s) > max(1, max_w):
            s -= 1
        best = min(best, s)
    return max(min(size, floor), best)


def ellipsize(style, text, size, max_w):
    """`text` cut with an ellipsis so its render is at most `max_w` wide."""
    if not text or textfit.measure(style, text, size) <= max_w:
        return text
    cut = text
    while len(cut) > 1 and textfit.measure(style, cut + "...", size) > max_w:
        cut = cut[:-1].rstrip()
    return cut + "..."


def label_size(style, role, box_h, items, pad=0.9, floor=None):
    """Common size of a row of buttons: `role`'s size for a box `box_h`
    tall, shrunk so the longest of `items` [(text, box_w)] fits `pad` of
    its box."""
    base = hudtext.size_for(style, role, box_h)
    return common_size(style, [(t, int(w * pad)) for t, w in items], base,
                       floor)


def draw(surface, style, text, rect, size, colour, role_pad=0.94):
    """`text` centred in `rect` at exactly `size` (cut with an ellipsis when
    it still does not fit); the drawn surface's rect or None."""
    if not text:
        return None
    rect = pygame.Rect(rect)
    text = ellipsize(style, text, size, int(rect.w * role_pad))
    surf = style.render_text(text, size, colour)
    hudtext.blit(surface, surf, rect)
    return surf.get_rect(center=rect.center)
