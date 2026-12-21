"""The colony's buildings as sprites on the ground, and its satellites in
the sky — work order 326 (Data's decision, 23 October 2026: "the colony
screen must draw the buildings as the original does").

TRANSCRIPTION, what the original draws (the engine's own source):

  the cells      `Draw_Colony_Bldgs_` (colony_main.cpp:79-99) walks the 36
                 cells back to front (`Bldg_Back_To_Front_`, colony.cpp:
                 484-491: `BACK_TO_FRONT`); the building of cell (col, row)
                 is `_colony_bldgs[col].buildings[row]` — open fix 36's
                 grid, `grid[col][row]`
  the sprite     `Cache_Load_Bldg_` (colbcach.cpp:4-19): BLDG<n>.LBX entry
                 frame + ((id - 1) % 10) * 36, n = (id - 1) / 10, frame by
                 the cell (`Bldg_Coords_To_Effective_Frame_`, colony_main.
                 cpp:229-236; `colart.bldg_stem`). Every entry is a whole
                 640 x 480 picture with the building ALREADY where its
                 cell is, drawn at (0, 0) (`Draw_Colony_Bldg_`, colony_main.
                 cpp:47-77), so no cell is projected anywhere
  the roads      under all of it: `Draw_Road_List_` (colony_main.cpp:117-
                 119) is drawn before the cells (`colroads`, `colplace`)
  the layers     a cell's vegetation first (`Draw_Veggie_CR_`, coldraw.cpp:
                 718) — OMISSION `veggies`, COLVEGGI is not extracted — then
                 its building; a later cell is over an earlier one
  the glass      the pictures are glassed (flag 0x08): pixels 0xF0..0xFF
                 blend with what is under them (animate.cpp:252-292), the
                 shadows (`colart.glass`)
  the satellites `Draw_Colony_Satellites_` (colony.cpp:608-632): slot i of
                 ten, a picture at (295 + (i even ? i : -i) * 50, 162),
                 corner first (`animate::Draw`), COLONY.LBX 9 + the building's
                 picture (`Satellite_Anim_Pic_`, colony.cpp:196-211; the
                 slots' order is `Make_Bldg_Array_For_Colony_`'s). Neither a
                 building's nor a satellite's picture has a second frame
                 (`frame_count` is 1 in every entry), so nothing here moves

HD EXTENSION `building_sprites`: the picture is laid in the surface panel
at an INTEGER step (decision 28: sharp pixels, never a smooth scale) —
the original's 640-wide scene block from its satellites' row down to its
foot, as large a whole step as the panel holds, centred across the panel
and standing on its foot, so the city keeps the original's arrangement
and proportions and sits in the lower part of the picture, on the ground
(`block_rect`). The sprites are placed from the wire's grid and
satellites (open fix 36); `placement.py` of the work order's scratch is
only for offline renders. Without the extracted pictures nothing is drawn
and `coldraw` keeps the building list (DEVIATION `building_list`).

HD EXTENSION `satellite_lift` (Data, 26 October 2026: the Star Base stood
on the mountains and did not read as being in the air): the satellites
— Star Base, Battlestation, Star Fortress, Artemis System Net, Dimensional
Portal, all in the one row — are drawn higher than the original's row 162
wherever the panel is taller than the block it holds, so that their top
edge stands `SAT_TOP_SHARE` of the panel's height under its top at the
latest; never lower than the original puts them, and not at all where the
panel holds the block exactly (1920x1080, 3840x2160: they already stand at
the panel's top). Only the drawing moves: the wire's fields (`colright`)
keep the engine's own coordinates.

UNVERIFIED `building_grid_live`: the grid was compared with a native frame
of a live colony only through the offline transcription of the engine's
placement (work order 326's check); a live engine's CBLD block was not
read for this.
"""
import json
import logging

import pygame

from core import fontscale
from core import nativedraw as nd
from core import nativeview as nat

from . import colart
from . import colgeom as geom

log = logging.getLogger("colony")

#: `Bldg_Back_To_Front_`'s table (colony.cpp:484-491): 36 (col, row).
BACK_TO_FRONT = tuple(zip(*[iter((
    5, 5, 5, 4, 4, 5, 5, 3, 3, 5, 4, 4, 5, 2, 2, 5, 4, 3, 3, 4, 5, 1, 1, 5,
    4, 2, 2, 4, 3, 3, 5, 0, 0, 5, 4, 1, 1, 4, 2, 3, 3, 2, 4, 0, 0, 4, 3, 1,
    1, 3, 2, 2, 3, 0, 0, 3, 2, 1, 1, 2, 2, 0, 0, 2, 1, 1, 1, 0, 0, 1, 0, 0
))] * 2))
#: `Satellite_Anim_Pic_` (colony.cpp:196-211): building id -> COLONY.LBX
#: picture 9 + p; the other ids are not satellites.
SATELLITE_PIC = {3: 7, 8: 1, 14: 3, 40: 2, 41: 0}
#: `Draw_Colony_Satellites_` (colony.cpp:608-632).
SAT_Y, SAT_SLOTS, SAT_CENTRE, SAT_STEP = 162, 10, 295, 50
#: The original's scene: 640 wide, its foot at 480 (colony_main.cpp:111-115).
NATIVE_W, NATIVE_H = nat.NATIVE_W, nat.NATIVE_H
#: The block laid in the panel runs from the satellites' row to the foot.
BLOCK_TOP = SAT_Y + 1
#: `satellite_lift`: the share of the panel's height under its top at which
#: the satellites' top edge stands at the latest. At 2560x1440 the original's
#: row put the Star Base at 25 % of the panel, on the ridge of the HD sky's
#: mountains (about 30 %); 10 % leaves it clear of them.
SAT_TOP_SHARE = 0.10


def sat_xy(slot):
    """Slot i's corner (colony.cpp:621-624)."""
    return (1 if slot % 2 == 0 else -1) * slot * SAT_STEP + SAT_CENTRE, SAT_Y


#: What a grid cell holds under these ids is NOT the building of that name:
#: housing is the houses' own ids 3, 14, 40, 41 (`Insert_Bldg_Into_Array_`,
#: colony_main.cpp:658-670) and 8 is rubble (:672-673) — the orbital
#: buildings are satellites and never enter the grid (:538-543).
GRID_NOT_BUILDING = (3, 8, 14, 40, 41)
#: HD EXTENSION `satellite_height` (Data, 28 October 2026): a satellite's
#: painting is drawn as tall as the original sprite's ink and as wide as its
#: own shape makes it, not fitted into the sprite's box: a painting wider
#: than the original's narrow tower would otherwise come out a half as tall
#: and read as another, smaller building (an earlier rule, `satellite_shape`,
#: handed such paintings back to the sprite; Data: the width does not matter).


def entries(art, placement, climate, bg, lift=0):
    """[(surface, (x, y), building id or None)] — `sprites`, with whose
    picture each is, so a painted building (`core.buildingart`) can stand
    where it. None for a grid cell of `GRID_NOT_BUILDING`: a house or rubble,
    which no building's painting is (work order 339: the Star Base's picture
    was standing on the ground as a house)."""
    out = []
    grid = placement["grid"]
    for col, row in BACK_TO_FRONT:
        stem = art_stem(grid[col][row], col, row)
        got = art.picture(stem, climate, bg) if stem else None
        if got is not None:
            bid = grid[col][row]
            out.append((got[0], got[1],
                        None if bid in GRID_NOT_BUILDING else bid))
    for slot, bid in enumerate(placement["satellites"][:SAT_SLOTS]):
        pic = SATELLITE_PIC.get(bid)
        got = art.picture(f"satellite_{pic}", climate, bg, glassed=False) \
            if pic is not None else None
        if got is not None:
            x, y = sat_xy(slot)
            out.append((got[0], (x + got[1][0], y - lift + got[1][1]), bid))
    return out


def sprites(art, placement, climate, bg, lift=0):
    """[(surface, (x, y))] in the original's 640 x 480 coordinates, in
    drawing order: the city back to front, then the satellites, `lift`
    native rows higher than the original's (`sat_lift`; 0 is the original's
    own place). Only what the pictures hold: a cell or a satellite the
    extraction lacks is skipped. `placement` is open fix 36's {"grid",
    "satellites"}."""
    return [(pic, at) for pic, at, _bid in
            entries(art, placement, climate, bg, lift)]


def art_stem(bid, col, row):
    return colart.bldg_stem(bid, col, row)


def road_sprites(art, roads, climate, bg):
    """TRANSCRIPTION `roads` (`colroads`): [(surface, (x, y))] of the road
    pictures `roads` names, in drawing order, in the original's 640 x 480
    coordinates; a picture the extraction lacks is skipped."""
    out = []
    for n in roads:
        got = art.picture(f"road_{n}", climate, bg)
        if got is not None:
            out.append((got[0], got[1]))
    return out


def native_layer(art, placement, climate, bg, lift=0, *, roads=()):
    """The whole scene's roads, buildings and satellites at the original's
    size, over nothing (alpha): 640 x 480 — what the check lays over the
    original's own frame (`lift` 0), and what `layer` scales. The roads go
    first: `Draw_Road_List_` runs before `Draw_Colony_Bldgs_`
    (colony_main.cpp:117-119)."""
    surf = pygame.Surface((NATIVE_W, NATIVE_H), pygame.SRCALPHA)
    for pic, at in road_sprites(art, roads, climate, bg):
        surf.blit(pic, at)
    for pic, at in sprites(art, placement, climate, bg, lift):
        surf.blit(pic, at)
    return surf


def step_for(rect_size):
    """The largest whole step the native block (640 wide, from
    `BLOCK_TOP` to the foot) fits `rect_size` at — `BLOCK_TOP` is 163, one
    row under the satellites' corner row: the Battlestation's and the Star
    Base's drawings ink that row, and a panel that holds the block exactly
    cuts it (`draw` clips) rather than halve the city; 1 when it fits at none
    (a window too small for the original's own size: the block then reaches
    past the panel and `draw` cuts it at the panel)."""
    w, h = rect_size
    return max(1, min(w // NATIVE_W, h // (NATIVE_H - BLOCK_TOP)))


def block_rect(rect):
    """(step, destination rect of the whole 640 x 480 canvas) for a panel
    `rect`: centred across it, the canvas's foot on the panel's foot."""
    k = step_for(rect.size)
    w, h = NATIVE_W * k, NATIVE_H * k
    return k, pygame.Rect(rect.x + (rect.w - w) // 2, rect.bottom - h, w, h)


def sat_lift(rect, step):
    """HD EXTENSION `satellite_lift`: how many native rows higher than the
    original's row the satellites are drawn in a panel `rect` at `step`: the
    rows that bring their top edge to `SAT_TOP_SHARE` of the panel's height
    under its top, 0 when the original's row is already that high."""
    natural_top = rect.bottom - (NATIVE_H - SAT_Y) * step
    want_top = rect.y + round(SAT_TOP_SHARE * rect.h)
    return max(0, (natural_top - want_top) // step)


_cache = {}


def _ink_box(pic):
    """The solid part of a native picture (alpha 255 — not the glass of its
    shadow): (x, y, w, h) in the picture, or None."""
    import numpy as np
    ys, xs = np.nonzero(pygame.surfarray.pixels_alpha(pic).T == 255)
    if not len(xs):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), \
        int(ys.max() - ys.min() + 1)


#: HD EXTENSION `footprint_fit` (Data, 31 October 2026: the farm's green
#: field lay higher than the road beside it): the least average gap, in
#: shares of the drawing's height, between the lower edges of the original's
#: silhouette and of the painting that is worth a move, and the most a
#: painting is moved down or up.
FOOT_DEAD, FOOT_MAX = 0.025, 0.12
_drops = {}


def foot_drop(bid, pic, ink, hd, step):
    """HD EXTENSION `footprint_fit`: rows (at `step`) to move the painting
    `hd` of building `bid` down — negative: up — so that its lower edge
    stands on the original drawing's lower edge on average, column by
    column, and not only the bottom of its box on the foot of the original's
    ink. The original's roads and neighbours were laid to its footprint; a
    painting whose ground (a farm's field) is drawn higher in its box lay
    off the road. 0 where the two already agree (`FOOT_DEAD`)."""
    import numpy as np
    x, y, w, h = ink
    key = (int(bid), w, h, hd.get_size())
    if key not in _drops:
        try:
            o = pygame.surfarray.pixels_alpha(
                pic.subsurface((x, y, w, h))) == 255
        except (ValueError, pygame.error):
            return 0                           # no drawing to measure
        p = pygame.surfarray.pixels_alpha(hd) >= 128
        hw, hh = p.shape
        px, top = (w * step - hw) // 2, h * step - hh
        gaps = []
        for c in range(hw):
            col = px + c
            if not 0 <= col < w * step or not p[c].any():
                continue
            ys = np.nonzero(o[col // step])[0]
            if not len(ys):
                continue
            gaps.append((ys.max() + 1) * step
                        - (top + np.nonzero(p[c])[0].max() + 1))
        d = float(np.mean(gaps)) if gaps else 0.0
        full = h * step
        _drops[key] = 0 if abs(d) < FOOT_DEAD * full else \
            int(round(max(-FOOT_MAX * full, min(FOOT_MAX * full, d))))
    return _drops[key]


#: HD EXTENSION `building_shadows` (Data, 31 October 2026: "fake shadows so the
#: city looks believable", then "stronger"): the shadow's darkness, how far it
#: falls to the side per height at the picture's edge (the sun stands at the
#: horizon's middle, so a shadow falls away from it) and toward the viewer, the
#: blur in steps, and the contact shadow under the foot (width and height in
#: shares of the drawing's ink, darkness 0..255).
SHADOW_ALPHA, SHADOW_LATERAL, SHADOW_FORWARD, SHADOW_BLUR = 0.95, 1.0, 0.6, 1.3
CONTACT_W, CONTACT_H, CONTACT_DARK = 1.0, 0.42, 215
#: a shadow fades out over this many native columns at the layer's sides, where
#: the picture ends (no hard edge in the ground).
SHADOW_FADE = 40


def _paste(dst, src, x, y):
    """`src` (PIL RGBA) composited onto `dst` at (x, y), clipped to it."""
    x0, y0 = max(0, -x), max(0, -y)
    x1, y1 = min(src.width, dst.width - x), min(src.height, dst.height - y)
    if x1 > x0 and y1 > y0:
        dst.alpha_composite(src.crop((x0, y0, x1, y1)), (x + x0, y + y0))


def shadow_of(hd, foot_x, foot_y, ink_w, ink_h, step, width):
    """HD EXTENSION `building_shadows`: (PIL RGBA, x, y) pieces of the
    shadow of the painting `hd` standing at `foot_x`/`foot_y` (the middle of
    its foot, in the layer): its silhouette laid flat on the ground
    (a point at height z lands `lateral` * z to the side and `forward` * z
    toward the viewer), blurred; and a contact shadow under its foot."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    hw, hh = hd.get_size()
    a = SHADOW_LATERAL * (foot_x - width / 2.0) / (width / 2.0)
    b = SHADOW_FORWARD
    pad = int(abs(a) * hh) + 40
    sil = Image.fromarray(np.where(
        pygame.surfarray.pixels_alpha(hd).T > 100, 255, 0).astype(np.uint8))
    flat = sil.transform((hw + 2 * pad, int(b * hh) + 40), Image.AFFINE,
                         (1, -a / b, -pad, 0, -1 / b, hh),
                         resample=Image.BILINEAR)
    flat = flat.filter(ImageFilter.GaussianBlur(max(2, step * SHADOW_BLUR)))
    cast = Image.new("RGBA", flat.size, (0, 0, 0, 0))
    cast.putalpha(flat.point(lambda v: int(v * SHADOW_ALPHA)))
    ew, eh = int(ink_w * step * CONTACT_W), int(ink_h * step * CONTACT_H)
    disc = Image.new("L", (ew + 40, eh + 40), 0)
    ImageDraw.Draw(disc).ellipse((20, 20, 20 + ew, 20 + eh), fill=CONTACT_DARK)
    disc = disc.filter(ImageFilter.GaussianBlur(max(2, step * 1.4)))
    contact = Image.new("RGBA", disc.size, (0, 0, 0, 0))
    contact.putalpha(disc)
    return [(contact, foot_x - disc.width // 2,
             foot_y - disc.height // 2 - eh // 6),
            (cast, foot_x - hw // 2 - pad, foot_y)]


def painted_layer(art, placement, climate, bg, step, lift=0, *, roads=()):
    """HD EXTENSION `building_pictures`: the layer at `step` times the
    original's size with the buildings the player painted (`core.
    buildingart`) in place of the original's drawings. A painted building
    stands on the foot of the ink of the drawing it replaces, centred on it,
    and is fitted into that ink's size at this step (a satellite: as tall as
    that ink, `satellite_height`) and moved by `foot_drop`; every other
    drawing is scaled by the whole step as before. HD EXTENSION
    `building_shadows`: under the buildings and over the roads every painted
    ground building casts a shadow (`shadow_of`)."""
    from core import buildingart
    surf = pygame.Surface((NATIVE_W * step, NATIVE_H * step),
                          pygame.SRCALPHA)
    for pic, (x, y) in road_sprites(art, roads, climate, bg):
        surf.blit(pygame.transform.scale(
            pic, (pic.get_width() * step, pic.get_height() * step)),
            (x * step, y * step))
    items = []                       # (hd, left, top, foot, ink) | (pic, x, y)
    for pic, (x, y), bid in entries(art, placement, climate, bg, lift):
        ink = _ink_box(pic) if bid is not None \
            and buildingart.picture(bid) is not None else None
        if ink and bid in SATELLITE_PIC:
            hd = buildingart.fit_height(bid, ink[3] * step)
        else:
            hd = buildingart.fit(bid, ink[2] * step, ink[3] * step) \
                if ink else None
        if hd is None:
            items.append((pic, x, y, None, None))
            continue
        foot_x = (x + ink[0]) * step + ink[2] * step // 2
        foot_y = (y + ink[1] + ink[3]) * step
        drop = 0 if bid in SATELLITE_PIC \
            else foot_drop(bid, pic, ink, hd, step)
        items.append((hd, foot_x - hd.get_width() // 2,
                      foot_y - hd.get_height() + drop,
                      None if bid in SATELLITE_PIC else (foot_x, foot_y + drop),
                      ink))
    try:
        from PIL import Image
        canvas = Image.new("RGBA", surf.get_size(), (0, 0, 0, 0))
        for hd, left, top, foot, ink in items:
            if foot is not None:
                for piece, px, py in shadow_of(hd, foot[0], foot[1], ink[2],
                                               ink[3], step, canvas.width):
                    _paste(canvas, piece, px, py)
        from PIL import ImageChops
        m = max(1, SHADOW_FADE * step)
        ramp = Image.new("L", (canvas.width, 1))
        ramp.putdata([int(255 * min(1.0, (x + 1) / m,
                                    (canvas.width - x) / m))
                      for x in range(canvas.width)])
        alpha = ImageChops.multiply(canvas.getchannel("A"),
                                    ramp.resize(canvas.size))
        canvas.putalpha(alpha)
        import numpy as np
        arr = np.asarray(canvas)
        shade = pygame.Surface(canvas.size, pygame.SRCALPHA)
        pygame.surfarray.pixels3d(shade)[:] = arr[..., :3].transpose(1, 0, 2)
        pygame.surfarray.pixels_alpha(shade)[:] = arr[..., 3].T
        surf.blit(shade, (0, 0))
    except (ImportError, ValueError, pygame.error) as err:
        log.warning("building shadows are not drawn (%s)", err)
    for hd, left, top, foot, ink in items:
        if ink is None:
            surf.blit(pygame.transform.scale(
                hd, (hd.get_width() * step, hd.get_height() * step)),
                (left * step, top * step))
        else:
            surf.blit(hd, (left, top))
    return surf


def layer(art, placement, climate, bg, step, lift=0, *, roads=()):
    """The native layer scaled by a whole `step`, kept per what it shows
    (grid, satellites, world, step, lift, the painted buildings) — one scale
    per snapshot and size, not one a frame (check 090zzzzzp)."""
    from core import buildingart
    painted = buildingart.present()
    key = (tuple(map(tuple, placement["grid"])),
           tuple(placement["satellites"]), climate, bg, step, lift, painted,
           tuple(roads))
    got = _cache.get(key)
    if got is None:
        if len(_cache) >= 4:
            _cache.clear()
        got = painted_layer(art, placement, climate, bg, step, lift,
                            roads=roads) \
            if painted else pygame.transform.scale(
                native_layer(art, placement, climate, bg, lift, roads=roads),
                (NATIVE_W * step, NATIVE_H * step))
        _cache[key] = got
    return got


def draw(surface, rect, art, placement, climate, bg, *, roads=()):
    """Lay the roads, the city and the satellites in `rect` (the surface
    panel's inside; `roads` are `colroads.roads_for`'s); False, and nothing drawn, without the pictures or the grid."""
    if rect is None or placement is None or not art.available or \
            art.glass() is None or not art.has("bldgcell_1_0"):
        return False
    k, dest = block_rect(rect)
    pic = layer(art, placement, climate, bg, k, sat_lift(rect, k),
                roads=roads)
    prev = surface.get_clip()
    surface.set_clip(rect.clip(prev))
    surface.blit(pic, dest.topleft)
    surface.set_clip(prev)
    return True


def shown(state):
    """Open fix 36's placement when the sprites can be drawn from it — the
    pictures are extracted, the glass table is there, and the wire has the
    grid — else None, and the building list is the colony's buildings."""
    placement = getattr(state, "colony_placement", None)
    art = colart.load()
    if placement is None or not art.available or art.glass() is None \
            or not art.has("bldgcell_1_0"):
        return None
    return placement


def panel_rect(screen):
    from . import coldraw
    return coldraw.scene_rect(screen)


#: HD EXTENSION `building_list_box` (work order 341): the building list is a
#: box of the screen's own, `col_buildings`, so the F3 editor moves and
#: resizes it and a mod's or the player's saved rect applies. Its default,
#: in reference pixels (1920x1080), is the surface panel's inner top-left
#: corner (28, 417: the panel's (20, 409) plus the shell's inset of 8), as wide as the longest of the 48 building names needs at the list's
#: full font plus the row's padding in either language (the German
#: "Verschmutzungsprozessor", 220 px at 1080p, 255 px with its padding,
#: measured at 1080p, 1440p and 2160p by check 090pl) — the old margin the
#: centred city leaves was 292 px — and as tall as the panel's inner height
#: less the units' strip (635 - 71 = 564 at 1080p), so the rows are
#: squeezed exactly as before. It stands in `boxes.json`; the entry here is
#: the same box for a file that lacks it (a mod written before this box
#: existed replaces the whole file), and check 090pl holds the two equal.
# HD EXTENSION ui_polish3: width 180 -> 205 (+14 %) so the one-size list can
# grow ~14 % (14 -> 16 px at 1080p); the width, not the row, was the limit.
LIST_BOX = "col_buildings"
LIST_ENTRY = {"name": LIST_BOX, "rect": [28, 417, 245, 564],
              "anchor_v": "top"}


def seat_default(screen):
    """Give the screen its `col_buildings` when the file it loaded has
    none. A mod's boxes.json replaces the base file whole, so one saved
    before work order 341 (or a hand-written one) names five boxes only."""
    from core.box import Box
    if not any(b.name == LIST_BOX for b in screen.boxes):
        screen.boxes.append(Box(json.loads(json.dumps(LIST_ENTRY))))


def list_geometry(screen, n, placement):
    """DEVIATION `building_list`, ONE geometry for its drawing and its
    clicks (`coldraw._buildings`, `colright.row_at`): (box, [row rects]) in
    window pixels, recomputed from the layout each time (P809).

    Without sprites (`placement` None) the original's own native rows
    (`colgeom.building_row`). With them the list stands in the box
    `col_buildings` (HD EXTENSION `building_list_box`): the rows from its
    top, each as tall as the original's row or, when `n` of them would run
    past the box's foot (37 of them can), squeezed to it. The returned box
    is the panel round the rows, never larger than the box; a box too small
    for a row at all (below one pixel a row) lists the rows that fit and no
    more, so nothing is drawn or hit outside it."""
    layout = screen.layout
    box = screen.box_screen_rect(LIST_BOX) if placement is not None else None
    if box is not None and fontscale.factor() > 1.0:
        # the words grow with the text size, so the box does (Data, 15
        # November 2026: the names were drawn small even at the largest
        # size, shrunk to a box that stayed as it was)
        box = pygame.Rect(box.x, box.y, int(box.w * fontscale.factor()),
                          box.h)
    if box is not None and n > 0:
        pad = max(2, nd.rect(layout, (0, 0, 2, 0)).w)
        nat = nd.rect(layout, geom.building_row(0)).h
        # HD EXTENSION `ui_fit`: the native pitch was 1.15 x the words (they
        # touched, and more with the text-size factor); 1.4 x the row's font,
        # the box's room still bounds it
        from . import coldraw
        nat = max(nat, int(coldraw.font(layout, "small_hd")
                           * max(1.0, fontscale.factor()) * 1.4))
        room = box.h - 2 * pad
        if box.w > 2 * pad and room > 0:
            pitch = max(1, min(nat, room // n))
            shown = min(n, room // pitch)
            x0, w = box.x + pad, box.w - 2 * pad
            rows = [pygame.Rect(x0, box.y + pad + i * pitch, w, pitch)
                    for i in range(shown)]
            return pygame.Rect(box.x, box.y, box.w,
                               shown * pitch + 2 * pad), rows
        return box, []
    rows = [nd.rect(layout, geom.building_row(i)) for i in range(n)]
    return nd.rect(layout, geom.building_box(n)), rows


def row_size(layout, row):
    """The font of a row: the panel's small size, less when the row is
    squeezed (a row as tall as the panel makes it: the words fit it)."""
    from . import coldraw
    # HD EXTENSION ui_polish3: "small_hd" (9 native, was 8) and the row's
    # own height as the squeeze bound (was 0.9 of it) so the names grow
    # ~12 % where the row has the room; a squeezed row still shrinks them.
    return min(max(nd.MIN_FONT, int(row.h * 0.95)),
               coldraw.font(layout, "small_hd"))


def label(style, text, size, max_w, colour):
    """The row's words as one surface at most `max_w` wide: the largest
    size at or below `size` that fits (`nd.fit`), and when even the
    smallest font is too wide the end cut off and replaced by dots —
    HD EXTENSION `building_list_box`, since a box the player narrows must
    not let a name spill out of it."""
    size = nd.fit(style, text, max(1, max_w), size)
    surf = style.render_text(text, size, colour)
    if surf.get_width() <= max_w:
        return surf
    cut = text
    while len(cut) > 1:
        cut = cut[:-1]
        surf = style.render_text(cut.rstrip() + "...", size, colour)
        if surf.get_width() <= max_w:
            return surf
    return surf


def draw_list(surface, screen, names, rows, colour):
    """The names, one per row, each clipped to its row (a squeezed row is
    shorter than a font of the smallest size, which would run into the
    next one). `names` are the words, in the rows' order."""
    dx = max(2, nd.rect(screen.layout, (0, 0, geom.BUILDING_TEXT_DX, 0)).w)
    prev = surface.get_clip()
    # ONE SIZE FOR THE WHOLE LIST (Data, 15 November 2026: a long name was
    # shrunk alone and the rows read in three sizes): the smallest size any
    # row's name needs.
    drawn = [(w, r) for w, r in zip(names, rows) if r.w > dx]
    size = min((nd.fit(screen.style, w, max(1, r.w - dx),
                       row_size(screen.layout, r)) for w, r in drawn),
               default=None)
    from . import colconsole
    astra = colconsole.active()
    if astra:
        # ASTRA EXTENSION: the words stand clear of the frame's edge, one
        # size smaller than the row, centred in it by their ink
        dx += int(22 * colconsole.k(screen))
        size = min(size, max(nd.MIN_FONT, int(min(r.h for _w, r in drawn) * 0.62))) \
            if size and drawn else size
    for words, row in drawn:
        surf = label(screen.style, words, size, row.w - dx - (int(14 * colconsole.k(screen)) if astra else 0), colour)
        surface.set_clip(row.clip(prev))
        y = row.y
        if astra:
            ink = surf.get_bounding_rect()
            y = row.y + (row.h - ink.h) // 2 - ink.y
        surface.blit(surf, (row.x + dx, y))
    surface.set_clip(prev)