"""The system display of the single-colony screen: the planets of the
colony's star, each with its two lines.

Split from `coldraw` at the seam of one window of the band (decision 6);
TRANSCRIPTION `system_pictures` and DEVIATION `painted_planets`, named
where they happen.
"""
from core import nativedraw as nd
from core.structs import colony as colony_struct
from screens.colony_summary.colonyplanets import painted as painted_planet
from screens.colony_summary.colonyplanets import set_for as planet_set_for

from . import colart
from . import colconsole
from . import coldraw
from . import colgeom as geom

#: `PLANET_TYPE` (orion2_consts.h:400-405).
ASTEROID, GAS_GIANT, PLANET = 1, 2, 3


def _shown_climate(planet, state):
    """The climate the system display shows for a planet: the colony's where
    it has one (a terraformed world shows its new climate)."""
    ci = getattr(planet, "colony_index", -1)
    raws = getattr(state, "colonies_raw", None) or []
    if ci is not None and 0 <= ci < len(raws):
        return colony_struct.parse(raws[ci]).climate
    return planet.climate


def system_picture(art, planet, state, view):
    """The system display's drawing of one orbit's planet: COLSYSDI by the
    COLONY'S climate where the planet has one (a terraformed world shows
    its new climate) and its size; a gas giant, an asteroid belt
    (colsysdi.cpp:15-33). In the palette of the world shown."""
    climate = planet.climate
    ci = getattr(planet, "colony_index", -1)
    raws = getattr(state, "colonies_raw", None) or []
    if ci is not None and 0 <= ci < len(raws):
        climate = colony_struct.parse(raws[ci]).climate
    stem = {GAS_GIANT: "gas_giant", ASTEROID: "asteroids"}.get(
        planet.planet_type) or colart.planet_stem(climate, planet.size)
    return None if stem is None else art.sprite(
        stem, view.colony.climate, coldraw.bg_type(view))


def draw(surface, screen, view, state, words):
    """`Draw_Col_Sys_Disp_` (colsysdi.cpp:8-48): each orbit's marker and
    its planet's own drawing, magnified to the window (decision 28)
    (TRANSCRIPTION `system_pictures`, work order 223). Without the
    extracted pictures, decision 58's climate disc for a planet."""
    art = colart.load()
    size = max(1, int(20 * nd.native_scale(screen.layout)))
    # WO 331: a planet is a turning sphere here too, at the sprite's own
    # size, whether or not the original's pictures are extracted
    psize = coldraw.common_lines_size(screen, [words.summary(p, state)
                                        for p in view.system if p is not None],
                              geom.SYS_TEXT_W, "line")
    for i, planet in enumerate(view.system):
        (cx, cy), (tx, ty) = geom.sys_row(i)
        if art.available:
            mark = art.sprite("marker", view.colony.climate, coldraw.bg_type(view))
            if mark is not None:
                _centred(surface, screen, nd.magnified(mark, screen.layout),
                         geom.SYS_X + 2, geom.SYS_Y + i * geom.SYS_ROW + 12)
        if planet is None:
            continue
        pic = None
        if art.available:
            pic = system_picture(art, planet, state, view)
            pic = nd.magnified(pic, screen.layout) if pic is not None \
                else None
            # Data's painted planet at the drawing's own size, where the
            # mod folder has one (DEVIATION `painted_planets`).
            if pic is not None and planet.planet_type == PLANET:
                pic = painted_planet(screen.app.res, planet.climate,
                                     getattr(planet, "size", None),
                                     max(pic.get_size())) or pic
        if planet.planet_type == PLANET:
            disc = planet_set_for(screen, max(pic.get_size()) if pic
                                  is not None else size)
            turning = disc.get(_shown_climate(planet, state),
                               view.system_ids[i]) if disc is not None \
                else None
            if turning is not None:
                pic = turning
        if pic is not None:
            x, y = nd.point(screen.layout, cx, cy)
            surface.blit(pic, (x - pic.get_width() // 2,
                               y - pic.get_height() // 2))
        if colconsole.active():     # ASTRA EXTENSION: the two lines centred on the row
            ty -= 3
        coldraw.lines(surface, screen, words.summary(planet, state), tx, ty,
              geom.SYS_TEXT_W, "line", "label", 8, size=psize)


def _centred(surface, screen, pic, native_x, native_y):
    """`ERIC::Draw_Centered_` at a native point."""
    x, y = nd.point(screen.layout, native_x, native_y)
    surface.blit(pic, (x - pic.get_width() // 2, y - pic.get_height() // 2))
