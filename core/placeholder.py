"""One placeholder for an empty panel: the dashed outline of
`core.hud.empty` and a caption in the design system's caption role.

HD EXTENSION `ui_system` (Data, 28 Nov 2026): Fleets, Leaders, Refit and
Races each wrote their empty-state words at a size and colour of their
own (a nominal 80 px box, 'sub', a 1.12 boost). The words are still the
screens'; the look is one: `caption` size, `text_secondary` (readable, not
disabled-looking) or `text_tertiary` for the quietest state (NO CONTACT).
"""
import pygame

from core import nativedraw
from core.hud import empty as hud_empty
from core.hud import system


def draw(surface, rect, text, layout, style_renderer, quiet=False):
    """Dashed outline in `rect` plus `text` centred, one line shrunk to
    fit; returns the text's rect or None."""
    r = pygame.Rect(rect)
    hud_empty.empty_state(surface, r, " ", layout.scale, style_renderer)
    if not text or r.w < 24 or r.h < 16:
        return None
    # HD EXTENSION ui_final: the empty-state words were too small and dim
    # in large empty panels; caption role x1.2 (16 -> 19 ref px) and the
    # secondary colour lifted a third of the way to the primary. `quiet`
    # (NO CONTACT) keeps its place one step below, at the plain secondary.
    size = layout.font_size(round(system.font_px("caption") * 1.2))
    sec, pri = system.colour("text_secondary"), system.colour("text_primary")
    colour = sec if quiet else tuple(
        int(round(a + (b - a) * 0.33)) for a, b in zip(sec, pri))
    pad = max(8, int(16 * layout.scale))
    size = nativedraw.fit(style_renderer, text, max(1, r.w - 2 * pad), size)
    h = style_renderer.render_text(text, size, colour).get_height()
    return nativedraw.blit_text(surface, style_renderer, text, r.centerx,
                                r.centery - h // 2, r.w - 2 * pad, size,
                                colour, align="center")
