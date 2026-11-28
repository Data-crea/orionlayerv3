"""galaxy_inset — the original's small galaxy map, bottom right.

A TRANSCRIPTION. `COLSUM::Draw_Galaxy_Map_` (colsum.cpp:415) is one
call, `MOVEBOX::Draw_Galaxy_Map_Box_(nullptr, 0, 0x17c, 0x15d, 0x80,
0x5b, 0, 0, 0, 0, 3, 0)` — native (380, 349, 128, 91), view_mode 3 —
and under that mode the function draws one sprite per star and
nothing else. `COLSUM::Draw_Scan_Info_` then prints the scanned
star's name centred at native (444, 431) (colsum.cpp:86).

The positions and the colour rule are in `colonyrows`, with this
screen's seam: all struct reading lives there and this module is
handed plain tuples.

**TWO MARKINGS DECIDED ON 6 SEPTEMBER 2026, ahead of the geometry
they describe** — `dev:doc/colony_inset_geometry.md` Part 3, and
`layout.json`'s `inset._geometry_note` carries the same two:

**HD EXTENSION — the inset's scale is fixed and off the rung
ladder.** As a `map_scale` it sits at `2M`: 20, 30, 40, 60, 72 for
the five galaxy sizes, three of which `zoomtables.scale_rungs`
cannot stand on. The reason is not "between rungs" — **the inset
does not zoom at all**, so it never stands on one, and the two sizes
that land on a rung do so by arithmetic coincidence.

**DEVIATION — isotropic where the original is not.** The original
compresses y by a constant `3953 / 4395 = 0.89943`
(movebox.cpp:20-21). An isotropic HD inset is therefore not the
original's picture scaled but its COVERAGE re-projected without the
squash, and every constellation is 11.2 % taller relative to its
width. Chosen because a galaxy is a shape.

**Neither is implemented here yet.** The box already has the
coverage's aspect (248 x 196 reference px), but this module still
letterboxes the original's own 128:91 picture through `MapView`. That
is a debt with a date on it, not a second opinion about what the
right picture is.

**THE SPRITE IS MEASURED, because it cannot be shipped.** view_mode 3
draws `MOX::_colony_galaxy_star_seg[color_idx]` at (sx - 1, sy - 1)
(movebox.cpp:99-102), and those are gstar.lbx entries 23..32
(colony.cpp:329-338) — the player's own LBX, which this project does
not redistribute, the same wall the Buy button's artwork and the
morale sprites hit. So the shape was read off the original's own
framebuffer through the Extension API on 4 September 2026, which is
a measurement of the thing itself rather than an estimate:

    a star           a black hole
     .  D  .          d  B  d
     D  B  D          B  k  B
     .  D  .          d  B  d

Three by three, centred on (sx, sy) — which is exactly why the
original's draw call offsets by one. `B` is the bright shade, `D`/`d`
the dark one, `k` a near-black core. Two shades per colour, and the
pairs the reference save exposed, as palette RGB:

    idx 0  (148, 12,  4) / (236, 24, 12)      player colour 0
    idx 1  (168,140,  8) / (224,200, 56)      player colour 1
    idx 2  ( 24,120, 20) / ( 48,196, 36)      player colour 2
    idx 6  ( 68, 36, 92) / (140, 72,140)      player colour 6
    idx 7  (184, 96, 16) / (236,140, 48)      player colour 7
    idx 8  (104,132,156) / (172,212,240)      unowned, visited
    idx 9  ( 96, 56,128) / (152, 96,196)      black hole

**Colours 3, 4 and 5 have no witness**, and which index has been seen
is recorded at `INSET_COLORS` rather than only here — the same shape
`colonyfacts.drawn_production` uses for its four branches. Seven of
the ten indices were read off a live frame; three could not be,
because no player in the reference save carries those colours.

**DEVIATIONS, all three of them marked here and in layout.json:**

1. **The sprite is drawn, not blitted.** A 3x3 pattern scaled to the
   panel, rather than the original's artwork, because the artwork is
   in the user's LBX. Same trade as `list._buy_note`.
2. **The colours are the skin's, not the game's palette.** The eight
   owner colours already exist in `galaxy_map.renderer.OWNER_COLORS`,
   skin-overridable, and a second hardcoded table read off one
   savegame would be the third copy of a name table this project has
   already been bitten by twice. FIVE of those eight have since been
   compared against the original's own palette and agree in hue;
   three have not been comparable at all. The dark shade is the
   bright one dimmed by one factor, where the original has a
   hand-picked palette pair per colour — the measured ratios run 0.5
   to 0.78 and this uses one number for all of them.
3. **The map does not fill the hole.** See `map_rect`.

**HD EXTENSION `inset_scanned_box` — work order 196 C2, Data's decision
(item 8): the hovered colony's star is marked with the Planets screen's
scanned-star box**, its 9x9 native outline in the star's own bright
colour (`scanned_marker`). What the original does instead: view_mode 3
resets every star's animation frame EXCEPT the scanned one
(movebox.cpp:98-101), so that star alone would cycle its sprite —
GSTAR.LBX entries 23-32, eight 3x3 frames each (read from the player's
LBX, never shipped). Measured live on 30 September 2026 (SAVE4, the
Colonies screen, 120 presented frames over 8 s): **not one pixel of the
inset changed**, so the original's highlight could not be seen on the
wire, and its frames are in the unshipped LBX — Data's rule for item 8
then asks for the highlight anyway, marked. The box is the one the
Planets screen transcribes (plntsum.cpp:1370-1377), so the two insets
mark a star one way.

**NOT DRAWN, and recorded rather than left to be noticed:**

  the scanned star ANIMATES.  see `inset_scanned_box` above: the box
                              stands in for it, the animation is not
                              drawn.
  the stars are FIELDS.       `_galaxy_map_star_field[]`
                              (colsum.cpp:69-75): hovering a star in
                              the original's inset sets the scanned
                              star AND moves `_g_colony_n` to the
                              best colony there. Not drawn and not
                              wired; this screen's inset is display
                              only.
  the CONNECT line.           `Colsum_Connect_Galaxy_Map_Stars_`
                              (colsum.cpp:731) draws an animated
                              multi-coloured line between two stars,
                              and its caller (colsum.cpp:487-498)
                              fires only while `COLMOVE::
                              _cluster_colony_n != -1` — a population
                              transfer being dragged from one colony
                              to another. OrionLayer has no colonist
                              dragging, so there is no state in which
                              this line would be drawn. Written down
                              because "Connect" reads like a
                              permanent feature of the map and is not
                              one.
"""
import pygame

from core.hud import system

from core import lang
from core import palette
from screens.galaxy_map.renderer import OWNER_COLORS

#: Colour index -> the BRIGHT shade. 0..7 are player colours and come
#: from the galaxy map's table, which is the one home for them
#: (decision 15, and the name-table lesson in the fundament). 8 and 9
#: are this panel's own and are skin-overridable beside them.
#:
#: **WHICH INDEX HAS A LIVE WITNESS**, in the shape
#: `colonyfacts.drawn_production` uses for its branches. Read off the
#: original's own framebuffer on 4 September 2026, reference save,
#: 99 stars over 8 players — the pair is (dark, bright) as palette
#: RGB, and the HD colour beside it is what this table draws:
#:
#:   0 red     (148, 12,  4)/(236, 24, 12)   SEEN, 9 stars
#:   1 yellow  (168,140,  8)/(224,200, 56)   SEEN, 9 stars
#:   2 green   ( 24,120, 20)/( 48,196, 36)   SEEN, 10 stars
#:   3 silver  NO WITNESS
#:   4 blue    NO WITNESS
#:   5 brown   NO WITNESS
#:   6 purple  ( 68, 36, 92)/(140, 72,140)   SEEN, 11 stars
#:   7 orange  (184, 96, 16)/(236,140, 48)   SEEN, 8 stars
#:   8 neutral (104,132,156)/(172,212,240)   SEEN, 47 stars
#:   9 b.hole  ( 96, 56,128)/(152, 96,196)   SEEN, 5 stars
#:
#: Five of the eight player colours are unreachable in that save
#: because no player carries them: the five owners present hold
#: colours 2, 7, 0, 1 and 6. The five that WERE seen agree in hue
#: with this table's entries, which is the only check the HD colours
#: have; 3, 4 and 5 are drawn from entries nothing has compared
#: against the original.
#:
#: **The obvious way to recover them does not work, and that is
#: written down so nobody spends the afternoon on it twice.**
#: `MOX::_main_palette_player_colors[8] = {73, 98, 110, 32, 62, 148,
#: 45, 85}` (mox.cpp:903) maps a player colour to a palette index,
#: and it is where the names above come from — the order red,
#: yellow, green, silver, blue, brown, purple, orange, the same one
#: `galaxy_map.ships.SHIP_COLORS` cites. But those indices are into
#: the MAIN screen's palette. Resolved against the colony screen's
#: live palette they give black, grey, near-white and dark grey for
#: the five whose true colours are known from the sprites above, so
#: the table does not transfer: this screen runs its own palette
#: (`COLONY::_using_colony_screen_palette`). A save with a silver,
#: blue or brown player is what would settle those three.
INSET_COLORS = dict(OWNER_COLORS)


@palette.on_preset
def _follow_owner_colours():
    """The owner entries again after a preset applied while the program
    runs (HD EXTENSION `preset_at_once`); the renderer's hook ran first,
    imported first."""
    INSET_COLORS.update(OWNER_COLORS)


INSET_COLORS[8] = palette.col("colony_summary", "inset_star",
                              (172, 212, 240))
INSET_COLORS[9] = palette.col("colony_summary", "inset_black_hole",
                              (152, 96, 196))

#: The dark shade, as a fraction of the bright one. The original has
#: a hand-picked palette pair per colour and the measured ratios run
#: 0.5 to 0.78; one number for all of them is the deviation, and 0.62
#: is the middle of what was measured rather than a taste.
DARK_FACTOR = 0.62

LABEL_COLOR = palette.col("colony_summary", "inset_label",
                          (150, 160, 184))

#: The scanned star's name, native (444, 431) — colsum.cpp:86 —
#: expressed against the inset box's own origin (380, 349) so it
#: moves with the box rather than with the screen.
LABEL_NATIVE = (444 - 380, 431 - 349)


def _dark(colour):
    return tuple(int(c * DARK_FACTOR) for c in colour[:3])


def map_rect(area, native=(128, 91)):
    """Where the original's 128x91 box lands inside the cutout.

    **UNIFORM SCALE, CENTRED, LETTERBOXED** — the same rule
    `core.mapcoords.MapView` already applies when it puts the
    original's map into an HD box, and for the same reason: a galaxy
    is a shape, and the box it goes in does not have to be the shape
    the original's box was.

    It matters here because the box is NOT the original's box.
    `galaxy_inset` is 248 x 196 reference px (`layout_reference.json`),
    1.265 wide — the aspect of the original's COVERAGE
    (`dev:doc/colony_inset_geometry.md` Part 3); the original's map is
    128 x 91 native, 1.407 wide. Width therefore binds: 248/128 = 1.94,
    giving 248 x 176 with about 10 px of panel above and below. **That
    margin is the deviation and it is visible**, until the isotropic
    re-projection in the module docstring replaces the letterbox.

    The alternative that fills the box by stretching was built and
    rejected on the side-by-side when the box was still 451 x 203: it
    stretched the galaxy 33 % horizontally, and the constellation
    stopped matching the original's even though every star was at its
    own correct fraction of the box.

    `REF_W`/`REF_H` are not used for the scale for exactly that
    reason, and are kept out of this function rather than being
    available to reach for.
    """
    nw, nh = native
    scale = min(area.w / float(nw), area.h / float(nh))
    w, h = int(round(nw * scale)), int(round(nh * scale))
    return pygame.Rect(area.x + (area.w - w) // 2,
                       area.y + (area.h - h) // 2, w, h)


def star_points(stars, rect, native=(128, 91)):
    """(x, y, colour index, cell_w, cell_h) in screen pixels.

    `stars` is `colonyfacts.galaxy_inset_stars` output — native
    offsets inside the 128x91 box. One function makes this and both
    the drawing and any future hit-test call it (decision 5).
    """
    nw, nh = native
    cw = max(1, int(round(rect.w / float(nw))))
    ch = max(1, int(round(rect.h / float(nh))))
    out = []
    for nx, ny, cidx in stars:
        out.append((rect.x + int(nx * rect.w / float(nw)),
                    rect.y + int(ny * rect.h / float(nh)), cidx, cw, ch))
    return out


def _blit_sprite(surface, x, y, cidx, cw, ch):
    """The measured 3x3, one native pixel per (cw, ch) cell.

    Centred on (x, y) rather than drawn from (x - 1, y - 1) scaled:
    the original's offset IS a centring on a 3x3 sprite, and saying
    so in the code keeps the intent when the cell stops being 1 px.
    """
    bright = INSET_COLORS.get(cidx, INSET_COLORS[8])[:3]
    dark = _dark(bright)
    left, top = x - cw, y - ch
    if cidx == 9:
        # A ring: bright edges, dim corners, near-black core.
        for col in range(3):
            for row in range(3):
                if col == 1 and row == 1:
                    continue
                shade = bright if (col == 1 or row == 1) else dark
                # LOOK EXCEPTION picture: the galaxy inset's stars in the original's palette (movebox.cpp)
                surface.fill(shade, (left + col * cw, top + row * ch,
                                     cw, ch))
        surface.fill(_dark(dark), (left + cw, top + ch, cw, ch))
        return
    surface.fill(dark, (left + cw, top, cw, ch))
    surface.fill(dark, (left, top + ch, cw, ch))
    surface.fill(bright, (left + cw, top + ch, cw, ch))
    surface.fill(dark, (left + 2 * cw, top + ch, cw, ch))
    surface.fill(dark, (left + cw, top + 2 * ch, cw, ch))


def scanned_marker(stars, star_index):
    """`(star_index, colour)` for `render`'s box on the scanned star — its
    own bright shade — or None. HD EXTENSION `inset_scanned_box` (above)."""
    if star_index is None or not 0 <= star_index < len(stars or ()):
        return None
    cidx = stars[star_index][2]
    return star_index, INSET_COLORS.get(cidx, INSET_COLORS[8])[:3]


def render(surface, stars, label, area, cfg, layout, style,
           native=(128, 91), marker=None, strong=None):
    """Draw the inset into `area`, the `galaxy_inset` cutout.

    `stars` is `colonyfacts.galaxy_inset_stars` output and `label` is
    `galaxy_inset_label`'s — plain data, no structs.

    **NOTHING IS DRAWN BEHIND THE STARS, and that is the original's
    own behaviour rather than an omission.** `Draw_Galaxy_Map_Box_`
    fills its box with black only when
    `_using_colony_screen_palette == 0` (movebox.cpp:36-38), and this
    screen sets that flag — so the original leaves whatever the
    screen background put there showing through, and the panel fill
    `screen._render_panels` laid down plays that part here.

    **MEASURED 6 September 2026, correcting the sentence that used to
    stand here.** It said the original shows "the faint star texture
    of `_anims[0]`". It does not: sampling the native frame over the
    inset's own rect (380, 349, 128, 91) gives (0, 8, 0) in 2475 of
    about 2700 samples — black, to within a hair. Ours was PANEL_BG
    (8, 11, 20), a dark blue. The skin's `galaxy_inset_fill` (in
    `layout.json` until 13 September 2026, `colors.json` since, and
    named by `panels.galaxy_inset`) says black, which is a move TOWARD
    the original and not away from
    it, and it is a per-box fill because this function still draws no
    background of its own.
    """
    if not stars:
        return
    rect = map_rect(area, native)
    points = star_points(stars, rect, native)
    for x, y, cidx, cw, ch in points:
        _blit_sprite(surface, x, y, cidx, cw, ch)
    # THE PLANETS SCREEN'S SCANNED-STAR BOX (brief 101): `marker` is
    # (star index, colour), a 9x9 native outline centred on the star —
    # graphics::Box_(star_x - 1, star_y - 1, 9, 9) over
    # Get_Galaxy_Map_Star_XY_'s mode-2 offset of 3 (plntsum.cpp:1370-1377,
    # movebox.cpp:374). The colony summary passes the hovered colony's
    # star since work order 196 (HD EXTENSION `inset_scanned_box`).
    if marker is not None and 0 <= marker[0] < len(points):
        mx, my, _c, cw, ch = points[marker[0]]
        box = pygame.Rect(mx - 4 * cw, my - 4 * ch, 9 * cw, 9 * ch)
        if strong is not None:
            # HD EXTENSION `inset_scanned_glow` (Planets, 25 Oct 2026): in
            # a galaxy of a hundred coloured dots the owner-coloured line
            # of two pixels was lost, so the box is a light colour, three
            # cells thick, with a soft glow outside it
            reach = 3 * cw
            glow = pygame.Surface((box.w + 2 * reach, box.h + 2 * reach),
                                  pygame.SRCALPHA)
            for i in range(reach, 0, -1):
                a = int(90 * (1 - i / (reach + 1)) ** 1.5)
                pygame.draw.rect(glow, (*tuple(strong)[:3], a),
                                 (reach - i, reach - i, box.w + 2 * i,
                                  box.h + 2 * i), 1)
            surface.blit(glow, (box.x - reach, box.y - reach))
            # LOOK EXCEPTION marking: the scanned star's box in a light colour (HD EXTENSION inset_scanned_glow)
            pygame.draw.rect(surface, tuple(strong)[:3], box, max(2, cw + 1))
        else:
            # LOOK EXCEPTION picture: a stack marker in its owner's colour
            pygame.draw.rect(surface, tuple(marker[1])[:3], box, max(1, cw))
    if not label:
        return
    size = system.font(layout, "caption")   # HD EXTENSION ui_system
    with lang.verbatim():       # the scanned star's name is the game's (408)
        text = style.render_text(str(label), size, LABEL_COLOR[:3])
    lx = rect.x + int(LABEL_NATIVE[0] * rect.w / 128.0)
    ly = rect.y + int(LABEL_NATIVE[1] * rect.h / 91.0)
    surface.blit(text, (lx - text.get_width() // 2,
                        min(ly, area.bottom - text.get_height())))
