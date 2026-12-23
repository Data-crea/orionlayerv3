"""Drawing the race report's left column (racerprt.cpp:96-133) — the right
half is Info's Tech Review page (`screens/info/infoview.tech`) for the
race the report is about.

  TRANSCRIPTION  the portrait in its banner-colour frame, the name, the
                 personality and objective, their spies and the count
                 line, the alliances and wars — every word the game's own
                 (BILLTEXT, ESTRINGS), every place the source's
  DEVIATION      `hud_parts`: RACERPRT.LBX 0's painted boxes are the
                 shared field (work order 223, decision 71 as amended);
                 the font is the HD font (`hd_font`, the Races screen's)
  HD EXTENSION   `hd_leaders` — Data's painting of the race's leader from
                 the mod folder in the portrait cell, the original's
                 portrait only without one; DEVIATION `leader_cover`, the
                 painting covers the cell by the same one rule. Both are
                 the Races screen's (`screens/races/racesleaders`, work
                 order 315 B), reused here, never copied (work order
                 316 D)
"""
import pygame

from core.hud import blocks as hud
from screens.info import infodraw
from screens.info import infopages as pages
from core import fontscale
from core import nativedraw as nd
from screens.races import racesdraw, racesleaders

from . import rrgeom as geom


def lines(view, words):
    """What the column says, as data: (name, text lines, spy count, spy
    line, treaty lines)."""
    p = view["player"]
    pers = words.e(geom.E_PERSONALITY + int(p.personality)) or ""
    text = [pers]
    if int(p.objectives) != geom.OBJECTIVE_HUMAN:
        text.append(words.e(geom.E_OBJECTIVE + int(p.objectives)) or "")
    spies = view["spies"]
    if spies == 0:
        spy_line = words.b(geom.B_NO_SPIES)
    elif spies == 1:
        spy_line = words.b(geom.B_ONE_SPY)
    else:
        spy_line = pages.stat(words.b(geom.B_SPIES), spies)
    treaty = [words.b(geom.B_ALLIES)] + (view["allies"] or
                                         [words.b(geom.B_NO_ALLIES)])
    treaty += [""] + [words.b(geom.B_WARS)] + (view["wars"] or
                                               [words.b(geom.B_NO_WARS)])
    return p.name, text, spies, spy_line, treaty


def draw_column(surface, screen, view, words, art):
    layout = screen.layout
    hud.panel(surface, nd.rect(layout, geom.LEFT_PANEL), layout.scale)
    for box in geom.FIELDS:
        hud.field(surface, nd.rect(layout, box), layout.scale)
    p = view["player"]
    px, py = geom.PORTRAIT
    w, h = geom.PORTRAIT_SIZE
    cell = nd.rect(layout, (px, py, px + w - 1, py + h - 1))
    hud.field(surface, cell, layout.scale)
    # HD EXTENSION `hd_leaders` and DEVIATION `leader_cover`, the Races
    # screen's (work order 316 D; [races.panels]): Data's painting of the
    # race's leader from the mod folder covers the cell by the Races
    # screen's one rule (`racesleaders.picture`); without one, the
    # original's portrait (racerprt.cpp:104-107) as before.
    hd = racesleaders.picture(int(p.race), cell.size)
    pic = art.portrait(int(p.race)) if hd is None and art is not None \
        else None
    if hd is not None:
        surface.blit(hd, cell.topleft)
    elif pic is not None:
        big = nd.magnified(pic, layout)
        surface.blit(big, big.get_rect(center=cell.center))
    racesdraw.banner_frame(surface, layout, cell, int(p.color), art)
    name, text, spies, spy_line, treaty = lines(view, words)
    x, y, bw, bh = geom.NAME
    _centred(surface, screen, [name], (x, y, bw, bh), "name",
             infodraw.HIGH)
    _centred(surface, screen, text, geom.TEXT, "skill", infodraw.READ)
    if spies:
        # DEVIATION `report_spies_large`: original = the icons at their own
        # size in the strip (`Draw_Icon_Group_`) ; HD = drawn half again as
        # large, standing on the strip's lower edge as on the Races screen,
        # in its left 74 columns so the count's words stay clear
        x0, y0, _x1, y1 = geom.SPY_GROUP
        racesdraw.draw_icons(surface, screen, (x0, y0, x0 + 74, y1), spies,
                             int(p.race), art, field=geom.FIELDS[2],
                             grow=1.5)
    sx, sy, sw = geom.SPY_LINE
    # HD EXTENSION ui_fit: the count stands in the right 60 % of its line,
    # clear of the spy figures (it was centred over the third one)
    if spies:
        sx, sw = sx + sw * 2 // 5, sw * 3 // 5       # no figures: the line stays centred
    if spies:
        _backing(surface, screen, spy_line, (sx, sy, sw, 12), "status",
                 DETAIL_UP)
    _centred(surface, screen, [spy_line], (sx, sy, sw, 12), "status",
             infodraw.NORMAL, up=DETAIL_UP)
    # HD EXTENSION ui_polish: the two treaty headings (ALLIANCES, WARS) in
    # the highlight colour over the race names, so the lists read as two
    # groups; the names keep the normal colour
    heads = {t for t in (words.b(geom.B_ALLIES), words.b(geom.B_WARS)) if t}
    # HD EXTENSION ui_polish2: the race names in the brighter reading tone
    _centred(surface, screen, treaty, geom.TREATIES, "skill",
             infodraw.READ, top=True, heads=heads, up=DETAIL_UP)


#: HD EXTENSION ui_final: the spy count and the ALLIANCES/WARS block +6 %
#: (pitch follows); the panel is wide and tall enough for both.
DETAIL_UP = 1.06


def _backing(surface, screen, text, box, key, up=1.0):
    """HD EXTENSION ui_polish: the spy count's words stand over the spy
    icons (the original's own overlap, racerprt.cpp:109-114); a dark pill
    under them keeps them readable instead of crossing the figures."""
    layout = screen.layout
    x, y, w, h = box
    r = nd.rect(layout, (x, y, x + w - 1, y + h - 1))
    size = int(infodraw.px(screen, key) * up)
    surf = screen.style.render_text(text, size, infodraw.NORMAL)
    pill = pygame.Surface((surf.get_width() + size, surf.get_height() + 4),
                          pygame.SRCALPHA)
    pill.fill((6, 12, 22, 200))
    surface.blit(pill, pill.get_rect(center=(r.centerx, r.centery)))


def _centred(surface, screen, rows, box, key, colour, top=False,
             heads=(), up=1.0):
    """`Squeeze_Paragraph_Centered_`: each row centred in the box's width,
    the block centred in its height (or from its top)."""
    layout = screen.layout
    x, y, w, h = box
    r = nd.rect(layout, (x, y, x + w - 1, y + h - 1))
    size = int(infodraw.px(screen, key) * up)
    # HD EXTENSION `font_scale` (WO 356): the row pitch follows the text
    # size; the factor 1.0 leaves the pitch as it was.
    # HD EXTENSION ui_polish: pitch 1.15 -> 1.32 x size; ui_system: the
    # size is the key's role size (the 10 % ui_polish added is in the
    # roles: `table` 20 px, was 18 x 1.1)
    step = max(1, int(size * fontscale.factor() * 1.32))
    rows = [t for t in rows if t is not None]
    total = step * len(rows)
    ty = r.y if top else r.y + max(0, (r.h - total) // 2)
    for t in rows:
        if t:
            nd.blit_text(surface, screen.style, t, r.centerx, ty, r.w, size,
                         # HD EXTENSION ui_system: a group heading
                         # (ALLIANCES, WARS) is text_secondary
                         infodraw.system.colour("text_secondary")
                         if t in heads else colour, "center")
        ty += step
