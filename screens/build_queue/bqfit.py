"""One size for a group of texts, and the ellipsis as the last resort.

HD EXTENSION `ui_fit` (28 Nov 2026): `nativedraw.blit_text` shrinks EVERY
call to its own width, so a list whose longest row is wider than its column
came out with one size per row (the highlighted row smaller, a German word
smaller than its neighbours). Here the size is chosen ONCE for the whole
group, from its longest member; only below `floor` is a text cut with an
ellipsis. The same two functions would belong in `core/textfit.py`; they are
kept local until the main agent takes them there.
"""
from core import nativedraw as nd


def common_size(style, cells, size, floor):
    """The largest size <= `size` at which every (text, max_w) of `cells`
    fits its width, but never below `floor` (the caller then cuts)."""
    best = size
    for text, max_w in cells:
        if text:
            best = min(best, nd.fit(style, text, max(1, max_w), best))
    return max(min(size, floor), best)


def ellipsize(style, text, size, max_w):
    """`text` cut with an ellipsis so its render is at most `max_w` wide."""
    if not text or nd.fit(style, text, max(1, max_w), size) == size:
        return text
    cut = text
    while len(cut) > 1 and style.render_text(
            cut + "...", size, (255, 255, 255)).get_width() > max_w:
        cut = cut[:-1].rstrip()
    return cut + "..."


def draw(surface, style, text, x, y, max_w, size, colour, align="left"):
    """One line at exactly `size`, ellipsized when it still does not fit."""
    if not text:
        return None
    text = ellipsize(style, text, size, max_w)
    surf = style.render_text(text, size, colour)
    if align == "right":
        x -= surf.get_width()
    elif align == "center":
        x -= surf.get_width() // 2
    surface.blit(surf, (x, y))
    return surf.get_rect(topleft=(x, y))
