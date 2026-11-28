"""The global design system's roles: one place a screen asks for a text size,
a colour or a spacing step by what it IS, not by a number of its own.

HD EXTENSION `ui_system` (Data, 28 Nov 2026): `assets/shared/hud/style.json`
`chosen.system` holds the roles; this module reads them. A screen draws a
table cell with `font_px("table")` and `colour("text_primary")` and so wears
the same size and colour as every other table. Sizes are px at the 1920x1080
reference, handed to `layout.font_size` like any other font (so the layout
scale and the player's text-size factor apply ONCE: `StyleRenderer.get_font`
multiplies by the factor, nothing here does). A mod's partial `style.json`
may change a role key by key (decision 72).

Not here, on purpose: player colours, race colours, diplomacy colours and the
game's own pictures. A role is for HD's own text and surfaces.
"""
import pygame

from core.hud import style as hudstyle


def font_px(role):
    """Reference px (1920x1080) of a typographic role."""
    return int(hudstyle.get().get(f"system.type.{role}"))


def font(layout, role):
    """Device px for `role` under `layout` (the layout scale, nothing else)."""
    return layout.font_size(font_px(role))


def colour(role):
    """An RGB tuple of a colour role (never tinted by the frame colour: words
    are not tinted, `core.hud.style.not_tinted`)."""
    v = hudstyle.get().get(f"system.colour.{role}")
    return tuple(int(c) for c in v[:3])


def space(step, scale=1.0):
    """A spacing step (`xs` .. `xxl`) in device px at `scale`."""
    return max(1, int(round(int(hudstyle.get().get(f"system.space.{step}"))
                            * scale)))


def scroll_arrow(surface, rect, up, scale=1.0, live=True):
    """The scroll arrow every list shares: a filled triangle in the system's
    secondary text colour, dimmed when there is nothing to scroll (the
    functional state), never a colour of its own (UI system: no green)."""
    r = pygame.Rect(rect)
    if r.w < 4 or r.h < 4:
        return
    col = colour("text_secondary" if live else "disabled")
    m = max(2, int(min(r.w, r.h) * 0.22))
    if up:
        pts = [(r.centerx, r.y + m), (r.right - m, r.bottom - m),
               (r.x + m, r.bottom - m)]
    else:
        pts = [(r.x + m, r.y + m), (r.right - m, r.y + m),
               (r.centerx, r.bottom - m)]
    pygame.draw.polygon(surface, col, pts)
