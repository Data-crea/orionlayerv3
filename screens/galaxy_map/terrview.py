"""The galaxy map's territory view: what the screen asks, in one place.

the territory view (`terrfield`). `terrfield` computes, `terrdraw` draws,
`terrpanel` is the left panel; this module is the screen's one seam to
them, so `screen.py` only names three calls: `territory` (built again only
when an owner, a known star or a player colour changed), `render_under`
(glass and borders, before the wormholes and stars) and `nebula_tint`.
"""
import pygame

from core.hud import blocks as hud
from screens.galaxy_map import renderer as rnd
from screens.galaxy_map import terrdraw
from screens.galaxy_map import starnames
from screens.galaxy_map import terrfield


def colours():
    return [tuple(rnd.OWNER_COLORS[i][:3]) for i in range(8)]


def territory(screen):
    """The current Territory, or None; kept on the screen by its key."""
    state = screen._state
    if state is None:
        return None
    player_num = getattr(state, "player_num", 0)
    omni = screen._omniscient
    players = screen._players
    # the colonies decide who is in contact (work order 402,
    # `starnames`), as the names do
    facts = starnames.facts_of(screen)
    local = players[player_num] if 0 <= player_num < len(players) else None
    known = lambda o: omni or starnames._in_contact(local, player_num, o)
    emps = terrfield.empires(
        screen._stars, players, player_num, omni,
        lambda s: starnames.owner_known(s, player_num, players, omni, facts),
        facts, known)
    cols = colours()
    hard = terrdraw.is_on(screen.app, terrdraw.HARD, default="off")
    key = terrfield.state_key(emps, cols, hard)
    cur = getattr(screen, "_territory", None)
    if cur is not None and cur[0] == key:
        return cur[1]
    terr = terrfield.build(emps, cols, hard=hard)
    screen._territory = (key, terr)
    return terr


def legend(screen):
    """[(colour index, race name, rgb)] of the empires on the map."""
    terr = territory(screen)
    if terr is None:
        return []
    cols = colours()
    return [(c, terr.names.get(c) or "", cols[c % len(cols)])
            for c in sorted(terr.names)]


def render_gas(screen, surface, ctx):
    """The nebulas (switchable, tinted by their territory), then the
    glass and the borders over them — what `_render_map` draws first."""
    front = terrdraw.is_on(screen.app, terrdraw.NEBULA_FRONT, "off")
    if front:
        render_under(screen, surface, ctx)
    if terrdraw.is_on(screen.app, terrdraw.NEBULAE):
        # HD EXTENSION `nebula_paint_area` (Data, 24 November 2026: the
        # nebula near Zin cut flat at the map's foot while the territory
        # went on below): the gas is clipped to the territory's paint
        # area (`paint_area`, the frame picture's free window), not to
        # the original's map window; the picture's art, drawn after the
        # map, covers what lies under it.
        keep = surface.get_clip()
        surface.set_clip(paint_area(screen, ctx.view))
        rnd.render_nebulas(surface, ctx, screen._nebulas, screen._cache,
                           screen._data.get("nebula_forms", []),
                           tint=nebula_tint(screen, ctx))
        surface.set_clip(keep)
    if not front:
        render_under(screen, surface, ctx)


def area(view, scale):
    """Where glass and borders may be drawn: the whole map box, kept off its
    rim by a panel's glow width (the panels and the bar glow a few px past
    their rects, and nothing the map draws may lie under a HUD block, 011a).

    HD EXTENSION `territory_view`: NOT the original's map window. While HD
    mirrors the game the stars and the gas are clipped to that window
    (`map_window_clip`, screen.py), but a territory is a shape and not a
    sprite: a border cut flat at the window's side, where the box goes on,
    read as a fault until the first scroll or zoom (Data, 5 November 2026;
    seen live, work order 369: Mutatrix at x = 226)."""
    pad = hud.glow_pad(scale)
    return pygame.Rect(view.box).inflate(-2 * pad, -2 * pad)


def paint_area(screen, view):
    """Where a territory's fill and borders are drawn since work order 420:
    the frame picture's whole free window (`territory_window` of
    `galaxy_frame.json`), which holds the star box and goes on past it —
    a border was cut flat at the star box's top and bottom (Nazin,
    Draconis; Data, 18 November 2026) where the picture still left room,
    and the picture's own art, drawn after the map, covers what lies under
    it. Never smaller than `area`."""
    from screens.galaxy_map import hudview
    win = hudview.picture_rect(screen, hudview.geometry()["territory_window"])
    return win.union(area(view, screen.layout.scale))


class _PaintView:
    """The map view with another `box`: the territory's fill and borders
    read the rectangle they draw into from `view.box` (the part of the
    field to take, the border layer's size, the clip of a path), so the
    wider paint area (`paint_area`) goes in as the box and everything
    else — scale, offsets, the clicks' transform — is the view's own."""

    def __init__(self, view, box):
        self._view = view
        self.box = box

    def __getattr__(self, name):
        return getattr(self._view, name)


def render_under(screen, surface, ctx):
    app = screen.app
    terr = territory(screen)
    if terr is None:
        return
    view = ctx.view
    op = terrdraw.opacity(app)
    clip = surface.get_clip()
    paint = paint_area(screen, view)
    surface.set_clip(paint)
    try:
        _draw_under(screen, surface, _PaintView(view, paint), terr, op)
    finally:
        surface.set_clip(clip)


def _draw_under(screen, surface, view, terr, op):
    app = screen.app
    if terrdraw.is_on(app, terrdraw.SHOW):
        terrdraw.render_fill(surface, view, terr, op)
    if terrdraw.is_on(app, terrdraw.BORDERS):
        layer = getattr(screen, "_border_layer", None)
        if layer is None:
            layer = screen._border_layer = terrdraw.BorderLayer()
        terrdraw.render_borders(surface, view, terr, colours(),
                                screen.layout.scale, op, layer)


def nebula_tint(screen, ctx):
    """The tint callable `render_nebulas` takes, or None when territories
    are not shown (the gas is then the picture as it was)."""
    app = screen.app
    if not terrdraw.is_on(app, terrdraw.SHOW):
        return None
    terr = territory(screen)
    if terr is None:
        return None
    view = ctx.view
    return lambda img, n, xy: terrdraw.tint_nebula(img, n, view, xy, terr)
