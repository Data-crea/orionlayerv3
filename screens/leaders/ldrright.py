"""The Leaders screen's right half: the view box and the galaxy box.

THE GALAXY BOX — TRANSCRIPTION. `MOVEBOX::Draw_Galaxy_Map_Box_(…, 306,
235, 318, 169, …)` (officer.cpp:756): the stars through
`colonyfacts.galaxy_inset_stars` — the one transform all the inset maps
share, given this screen's box — with the black-hole index 10, because
this screen clears `_using_colony_screen_palette` (officer.cpp:866;
movebox.cpp:70), and each star the original's own sprite, OFFICER.LBX
`0x82 + colour` (officer.cpp:2206-2214) at frame 0, offset (-2, -2)
(movebox.cpp:84-85). The ship stacks: `Draw_Fltscrn_Small_Ship_Icons_`
(flt1.cpp:216-235) — OFFICER.LBX `0x73 + player colour` for a player,
`0x7B + (owner - 8)` for a monster, at `s_ship_icon.x/y`, which
`Set_Fltscrn_Small_Ship_Icon_XYs_(0x132, 0xEB, 0x13E, 0xA9)` has put in
this box's space on entry (officer.cpp:905). Last drawn first: the loop
runs from the last icon down.

THE STAR BOXES (movebox.cpp:292-294, :410-448): in the colony view an
11 x 12 box round `_officer_star_displayed` — colour 0x1E, or the flashing
0x6E ramp when it is also `_officer_star_chosen` (HD draws the ramp's
middle, unanimated) — and round the star under HD's pointer, 0x71. In the
ship view the stack on show is outlined (`Draw_Flashing_Small_Ship_Icon_`,
officer.cpp:765-767, likewise unanimated).

THE VIEW BOX — two views, on a glass panel (work order 175: the
original's box art OFFICER.LBX 1 / 2 is no longer drawn — DEVIATION
`view_box_glass`, decision 71 as for the buttons).

  colony view   the system display of `_officer_star_displayed`
                (`SYS::Draw_System_Display_Popup_` at (306, 17),
                officer.cpp:1928-1946). **OMISSION `system_pictures`**:
                the star picture and the orbits; HD writes the star's
                name and draws each planet in orbit order as the colony
                screens' planet disc with its name, the colonies marked.
                With Data's view picture in the mod folder the star and
                its orbits are drawn after all (`ldrsystem`, TRANSCRIPTION
                `system_orbits`, 16 Oct 2026).
  ship view     the big icons of `_small_ship_stack_ptr`, 5 x 3 at
                (302, 19) stepping 62 x 60 (`Get_Fltscrn_Big_Icon_XY_`,
                flt2.cpp:116-128), each the ship's picture out of the
                player's own SHIPS.LBX through `screens/fleets/fltart`
                — the Fleets screen's extraction, reused — and its name;
                the scroll bar on its track (officer.cpp:741-744,
                `ldrgeom.SCROLL_TRACK`).

Both come from open fix 30's block (applied, work order 175). An engine
without it sends none, and the box stays empty — nothing HD chose.
"""
import pygame

from core import shipstacks
from core.hud import blocks as hud
from core.hud import system

from core.structs import planet as planet_struct
from core.structs import ship as ship_struct
from core.structs import star as star_struct
from core import colonyfacts

from . import ldrdraw as draw
from core import lang
from core import nativedraw
from . import ldrgeom as geom
from . import ldrmap

#: `_using_colony_screen_palette ? 9 : 10` (movebox.cpp:70), cleared here.
BLACK_HOLE_INDEX = 10
#: The star sprite's offset from its point (movebox.cpp:85).
STAR_OFFSET = (-2, -2)
#: OFFICER.LBX small ship icons: eight player colours from 0x73, then
#: the seven monster owners from 0x7B (officer.cpp:2765-2793) — picture n
#: is `small_ship_n`, n from `core/shipstacks.picture_index`.

#: The star boxes' colours where the palette is not extracted — the
#: grey, the gold and the cyan those indices hold in the colony palette.
BOX_FALLBACK = {ldrmap.BOX_DISPLAYED: (150, 150, 150),
                ldrmap.BOX_CHOSEN: (236, 200, 90),
                ldrmap.BOX_SCANNED: (110, 190, 240)}


def _box_colour(art, index):
    rgb = art.palette_rgb(index) if art is not None else None
    return tuple(rgb) if rgb else BOX_FALLBACK.get(index, (200, 200, 200))


def draw_galaxy_box(surface, screen, game_state, art):
    """Stars and stacks in the galaxy box, clipped to it
    (`Set_Window_` + `Clip_On_`, movebox.cpp:57-59)."""
    if game_state is None:
        return
    layout = screen.layout
    box = nativedraw.rect(layout, geom.GALAXY_BOX)
    bx, by, bw, bh = geom.GALAXY_BOX_XYWH
    fx, fy = box.w / float(bw), box.h / float(bh)
    have_art = art is not None and art.available
    previous = surface.get_clip()
    surface.set_clip(box)
    dot = max(2, int(round(2 * layout.scale)))
    for sx, sy, colour in colonyfacts.galaxy_inset_stars(
            game_state, geom.GALAXY_BOX_XYWH, black_hole=BLACK_HOLE_INDEX):
        x, y = box.x + sx * fx, box.y + sy * fy
        sprite = art.star(colour) if have_art else None
        if sprite is not None:
            big = nativedraw.magnified(sprite, layout)
            step = big.get_width() // max(1, sprite.get_width())
            surface.blit(big, (int(x) + STAR_OFFSET[0] * step,
                               int(y) + STAR_OFFSET[1] * step))
        else:
            # LOOK EXCEPTION picture: the galaxy box's markers in the original's colours (officer.cpp)
            pygame.draw.rect(surface, draw.TEXT_FALLBACK["normal"],
                             (int(x), int(y), dot, dot))
    view = screen._view
    block = view.block if view is not None else None
    stack_head = (int(block.get("head_node", -1)) if block is not None
                  and view.view == geom.VIEW_SHIP
                  and int(block.get("stack", -1)) >= 0 else None)

    def picture(n):
        sprite = art.sprite(f"small_ship_{n}") if have_art else None
        return (nativedraw.magnified(sprite, layout)
                if sprite is not None else None)

    def fallback(at, _icon):
        # LOOK EXCEPTION picture: the galaxy box's markers in the original's colours (officer.cpp)
        pygame.draw.rect(surface, draw.TEXT_FALLBACK["selected"],
                         (at[0], at[1], dot * 2, dot * 2))
    # the stacks: `core/shipstacks` (work order 248, shared with Fleets)
    for _i, icon, _at, big in shipstacks.draw_stacks(
            surface, game_state, picture,
            lambda x, y: nativedraw.point(layout, x, y), fallback):
        if stack_head is not None and int(icon.node_idx) == stack_head:
            x, y = int(icon.x), int(icon.y)
            n = shipstacks.picture_index(game_state, icon)
            native = art.sprite(f"small_ship_{n}") if have_art and \
                n is not None else None
            size = native.get_size() if native is not None else (2, 2)
            r = nativedraw.rect(layout, (x - 1, y - 1, x + size[0],
                                         y + size[1]))
            # LOOK EXCEPTION picture: the shown stack's flashing box in the original's colour (officer.cpp:765-767)
            pygame.draw.rect(surface, _box_colour(art, ldrmap.BOX_CHOSEN + 2),
                             r, max(1, int(nativedraw.native_scale(layout))))
    _draw_star_boxes(surface, screen, game_state, art)
    surface.set_clip(previous)


def _draw_star_boxes(surface, screen, game_state, art):
    view = screen._view
    block = view.block if view is not None else None
    width = max(1, int(nativedraw.native_scale(screen.layout)))
    boxes = []
    if block is not None and view.view == geom.VIEW_COLONY:
        shown = int(block.get("star_displayed", -1))
        chosen = shown >= 0 and shown == int(block.get("star_chosen", -1))
        boxes.append((shown, ldrmap.BOX_CHOSEN + 2 if chosen
                      else ldrmap.BOX_DISPLAYED))
    scan = getattr(screen, "_scan", None)
    if scan is not None and scan[0] == "star":
        boxes.append((scan[1], ldrmap.BOX_SCANNED))
    for star, colour in boxes:
        r = ldrmap.star_box_rect(game_state, star)
        if r is not None:
            # LOOK EXCEPTION picture: the galaxy box's markers in the original's colours (officer.cpp)
            pygame.draw.rect(surface, _box_colour(art, colour),
                             nativedraw.rect(screen.layout, r), width)


def draw_view_box(surface, screen, view, game_state, art):
    """What is in the view box (the glass panel is `ldrdraw`'s)."""
    block = view.block
    if block is None:
        return
    if view.view == geom.VIEW_COLONY:
        from . import ldrsystem
        star = int(block.get("star_displayed", -1))
        if ldrsystem.shows(screen):
            ldrsystem.draw(surface, screen, game_state, art, star)
        else:
            _draw_system(surface, screen, view, game_state, art, star)
    else:
        _draw_grid(surface, screen, view, game_state, art, block)
        _draw_scroll(surface, screen, block)


def _draw_scroll(surface, screen, block):
    """`Draw_Generic_Vertical_Scroll_Bar_` on its track: the thumb at the
    block's first row of the stack's rows (flt2.cpp:84-107)."""
    ships = block.get("ship_idx") or []
    rows = -(-len(ships) // geom.GRID_COLUMNS)
    from . import ldrconsole
    if ldrconsole.active():             # ASTRA EXTENSION: Astra's frame
        return ldrconsole.scroll(surface, screen, max(0, int(block.get("first_row", 0))),
                                 geom.GRID_ROWS, rows)
    if rows <= geom.GRID_ROWS:
        return
    hud.scrollbar(surface, nativedraw.rect(screen.layout, geom.SCROLL_TRACK),
                  screen.layout.scale, max(0, int(block.get("first_row", 0))),
                  geom.GRID_ROWS, rows)


def _draw_system(surface, screen, view, game_state, art, star):
    """The star's name, then each planet in orbit order as a disc with its
    name under it, a colony's name in the selected ink (OMISSION
    `system_pictures`). The leader stationed there is the strip's, under
    the box (officer.cpp:810-826)."""
    stars = getattr(game_state, "stars", None) or []
    if not 0 <= star < len(stars):
        return
    from core import colonyfacts
    from screens.colony_summary import colonyplanets
    layout = screen.layout
    r = nativedraw.rect(layout, (geom.SYSTEM_AT[0], geom.SYSTEM_AT[1],
                           geom.VIEW_BOX[2] - 8, geom.VIEW_BOX[3] - 8))
    size = nativedraw.font_px(layout, "strip")
    with lang.verbatim():           # the star's name is the game's (WO 408)
        nativedraw.blit_text(surface, screen.style, stars[star].name,
                             r.centerx, r.y + size // 2, r.w - 8,
                             system.font(layout, "panel_title"),
                             system.colour("text_primary"), "center")
    raws = getattr(game_state, "planets_raw", None) or []
    planets = [(i, planet_struct.parse(raws[i]))
               for i in star_struct.planet_indices(stars[star])
               if 0 <= i < len(raws)]
    if not planets:
        return
    # HD EXTENSION ui_system: planet labels `description` (18), the star's
    # name `panel_title`; a colonised planet text_primary, a bare one
    # text_secondary (cyan is for selection only)
    note = system.font(layout, "description")
    cell = r.w // max(5, len(planets))
    top = r.y + size * 2
    disc_max = min(cell - 6, r.bottom - top - 3 * note)
    left = r.centerx - cell * len(planets) // 2
    for k, (index, p) in enumerate(planets):
        side = max(6, disc_max * (6 + min(4, int(p.size))) // 10)
        centre = (left + cell * k + cell // 2, top + disc_max // 2)
        disc = None
        if int(p.planet_type) != 2:        # not a gas giant
            discs = colonyplanets.set_for(screen, side, int(p.size))
            disc = (discs.get(int(p.climate), index)
                    if discs is not None else None)
        if disc is not None:
            surface.blit(disc, disc.get_rect(center=centre))
        else:
            pygame.draw.circle(surface, system.colour("text_secondary"),
                               centre, side // 2, max(1, side // 12))
        ink = system.colour("text_primary" if p.colony_index >= 0
                            else "text_secondary")
        with lang.verbatim():       # the planet's name is the game's (WO 408)
            nativedraw.blit_text(surface, screen.style,
                           colonyfacts.star_planet_name(stars[star], index),
                           centre[0], top + disc_max + note // 2, cell - 4,
                           note, ink, "center")


def _draw_grid(surface, screen, view, game_state, art, block):
    """The ship view's big icons, from the block, in its display order.

    INVENTION `grid_names`: each icon's ship name in a band at the foot of
    its cell, the picture fitted into the cell above the band (work order
    277: drawn over the picture before, which Data saw as names written
    into the ships). The original draws the picture and the damage bars
    only (flt1.cpp:67-114) and names a ship in the strip while it is
    under the pointer."""
    ships = block.get("ship_idx") or []
    first = max(0, int(block.get("first_row", 0))) * geom.GRID_COLUMNS
    raws = getattr(game_state, "ships_raw", None) or []
    layout = screen.layout
    size = system.font(layout, "description")      # HD EXTENSION ui_system
    ink = system.colour("text_primary")
    from . import ldrconsole
    if ldrconsole.active():             # ASTRA EXTENSION: the cells' glass
        ldrconsole.grid_cells(surface, screen)
    for slot in range(geom.GRID_COLUMNS * geom.GRID_ROWS):
        k = first + slot
        if k >= len(ships):
            break
        idx = ships[k]
        if not 0 <= idx < len(raws):
            continue
        rec = ship_struct.SPEC.parse(raws[idx])
        cell = nativedraw.rect(layout, geom.grid_cell(slot))
        band = name_band(size)
        _draw_ship_picture(surface, screen, cell, rec, game_state,
                           picture_area(cell, band))
        with lang.verbatim():       # the ship's name is the game's (WO 408)
            nativedraw.blit_text(surface, screen.style, rec.name,
                                 cell.centerx, cell.bottom - size - 2,
                                 cell.w - 4, size, ink, "center")
        if int(block.get("picked_icon", -1)) == k:
            # LOOK EXCEPTION picture: the galaxy box's markers in the original's colours (officer.cpp)
            pygame.draw.rect(surface, draw.text_colour(art, "selected"),
                             cell, max(1, int(layout.scale * 2)))


def name_band(size):
    """The height of the name band at a cell's foot (`grid_names`): the
    name's size and 2 px above and below it."""
    return size + 4


def picture_area(cell, band):
    """The part of a grid cell above its name band (`grid_names`)."""
    return pygame.Rect(cell.x, cell.y, cell.w, max(1, cell.h - band))


def _draw_ship_picture(surface, screen, cell, rec, game_state, area=None):
    """The ship's own picture, the Fleets screen's way: the SPRITE set by
    `previous_owner`, the colour RAMP by `owner` (ken.cpp:451-466,
    `screens/fleets/fltrows.cells`), centred in the 0x39 cell by the
    original's own rounding (`fltart.cell_offset`, flt1.cpp:81-86), at
    an integer magnification (HD EXTENSION `sprite_scale`). Absent art
    draws nothing and the name below still stands.

    HD EXTENSION `painted_lists` (work order 239, `core/shippicture`): with
    the mod folder on and a painted picture for this ship, the painted ship
    in the owner's colour and the player's livery, fitted into the sprite's
    own drawn pixels.

    `area` (the cell above its name band, INVENTION `grid_names`): the
    drawn pixels are centred in it instead of the original's cell offset:
    a painted ship at its footprint's size, scaled down smoothly where that
    is larger than the area; the sprite at the largest integer step up to
    the screen's at which it fits."""
    from core import shippicture
    from screens.fleets import fltart, fltrows
    layout = screen.layout
    art = fltart.load()
    if not art.available:
        return
    built = fltrows.player_colour(game_state, getattr(rec, "previous_owner",
                                                      None))
    held = fltrows.player_colour(game_state, getattr(rec, "owner", None))
    sprite = art.ship(int(rec.picture_num),
                      fltrows.MONSTER_SET if built is None else built,
                      owner=fltrows.MONSTER_SET if held is None else held)
    if sprite is None:
        return
    step = max(1, int(nativedraw.native_scale(layout)))
    if area is None:
        ox, oy = fltart.cell_offset(sprite.get_width(), sprite.get_height(),
                                    cell=geom.GRID_CELL)
        at = (cell.x + ox * step, cell.y + oy * step)
        box = shippicture.footprint(sprite, at, step)
    else:
        # the painted ship: the footprint at the screen's step, centred in
        # the area and scaled down smoothly where it is larger
        drawn = sprite.get_bounding_rect(min_alpha=1)
        box = pygame.Rect(0, 0, max(1, drawn.w * step),
                          max(1, drawn.h * step))
        k = min(1.0, area.w / box.w, area.h / box.h)
        box.size = (max(1, int(box.w * k)), max(1, int(box.h * k)))
        box.center = area.center
        # the sprite: the largest integer step at which it fits (HD
        # EXTENSION `sprite_scale`), centred the same way
        while step > 1 and (drawn.w * step > area.w
                            or drawn.h * step > area.h):
            step -= 1
        at = (int(round(area.centerx - (drawn.x + drawn.w / 2) * step)),
              int(round(area.centery - (drawn.y + drawn.h / 2) * step)))
    hd = shippicture.fitted(screen.app, held, int(rec.picture_num), box,
                            state=game_state,
                            size=getattr(rec, "size", None))
    if hd is not None:
        surface.blit(*hd)
        return
    surface.blit(fltart.magnified(sprite, step), at)
