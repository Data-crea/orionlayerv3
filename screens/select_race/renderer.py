"""Select Race rendering — portrait grid.

Info panel rendering (name/description/traits) lives in
info_panel.py; both share the color constants defined here.

All positions come from box rects (1920x1080 reference).
"""
import pygame
from core import palette
from core.hud import system
from core.hud import blocks as hud
from core import gridlayout
from core import imagebox
from core import colourstate

# Colors — every value can be overridden in the skin's
# colors.json under the "select_race" section.
_c = palette.for_section("select_race")

# HD EXTENSION ui_system: the panel's words wear the system's colour roles
# (a skin's colors.json "select_race" section still overrides each key).
# ONE accent colour (gold) marks the highlighted terms and keywords of the
# descriptions (was green and blue); cyan is the selected race only.
COL_HEADING   = _c("heading",    system.colour("text_primary"))
COL_SECTION   = _c("section",    system.colour("text_secondary"))
COL_LABEL     = _c("label",      system.colour("text_secondary"))
COL_VALUE     = _c("value",      system.colour("text_primary"))
COL_GOOD      = _c("good",       system.colour("positive"))
COL_BAD       = _c("bad",        system.colour("negative"))
COL_NEUTRAL   = _c("neutral",    system.colour("text_secondary"))
COL_DESC      = _c("description", system.colour("text_primary"))
COL_RACE_TEXT = _c("race_text",   system.colour("text_primary"))
def _role(name):
    """The `highlight` role, which a style file written before graphics mods
    does not have: the gold it replaced."""
    try:
        return system.colour(name)
    except KeyError:
        return system.colour("gold")


COL_HIGHLIGHT = _c("highlight",  _role("highlight"))
COL_KEYWORD   = _c("keyword",    _role("highlight"))
COL_SUBTITLE  = _c("subtitle",   system.colour("text_secondary"))
COL_SEPARATOR = _c("separator",  (60, 80, 120))
COL_NAME_SEL  = _c("name_selected", system.colour("selected"))
COL_GOLD      = _c("gold",       system.colour("gold"))
COL_SELECTED  = _c("selected",   system.colour("selected"))

# Grid layout
GRID_COLS = 5
GRID_ROWS = 3
GRID_PAD = 16       # padding inside the grid panel
CELL_GAP = 12       # gap between cells
NAME_H = 32         # height reserved for name label below portrait
HEADER_H = 32       # "CHOOSE YOUR RACE" header height

# Font sizes, HD EXTENSION ui_system: roles (px at 1920x1080).
# SYSTEM EXCEPTION ui_system: TITLE_FONT stays 34, the race's name is a
# hero line over the banner picture, larger than any panel title.
TITLE_FONT = 34
SUBTITLE_FONT = system.font_px("description")
BODY_FONT = system.font_px("description")
HEADING_FONT = system.font_px("section")
TRAIT_FONT = system.font_px("body")
NAME_FONT = system.font_px("body")


def grid_cell_rect(grid_rect, index):
    """Calculate cell rect in reference coords for grid index 0-14.

    Returns (x, y, w, h) in reference coords or None if out of range.
    Thin wrapper around core.gridlayout.grid_cell_rect (shared with
    empire_identity's banner grid) so the arithmetic lives in one
    place.
    """
    return gridlayout.grid_cell_rect(
        grid_rect, index, GRID_COLS, GRID_ROWS,
        pad=GRID_PAD, gap=CELL_GAP, header=HEADER_H)


# ── Portrait grid ────────────────────────────────────────

def render_race_grid(surface, L, style, races, selected_id, rect,
                     portraits, thumb_cache, fs_scale=1.0,
                     picture_mode=False):
    """Render 5x3 portrait grid with race names."""
    gx, gy, gw, gh = rect

    # Header
    hfs = L.font_size(int(HEADING_FONT * fs_scale))
    hfont = style.get_font(hfs)
    hx, hy = L.pos(gx + GRID_PAD, gy + GRID_PAD)
    hw = int((gw - GRID_PAD * 2) * L.scale)
    header = "SELECT RACE PICTURE" if picture_mode else "CHOOSE YOUR RACE"
    h_surf = hfont.render(header, True, COL_SECTION)
    surface.blit(h_surf, (hx + (hw - h_surf.get_width()) // 2, hy))

    nfs = L.font_size(int(NAME_FONT * fs_scale))
    name_font = style.get_font(nfs)

    for i, race in enumerate(races):
        # Hide Custom Race cell in picture mode
        if picture_mode and race.get("id") == 13:
            continue
        cell = grid_cell_rect(rect, i)
        if cell is None:
            continue
        cx, cy, cw, ch = cell
        sx, sy = L.pos(cx, cy)
        sw, sh = L.size(cw, ch)
        selected = (race["id"] == selected_id)

        # Portrait area (cell minus name label)
        name_sh = int(NAME_H * L.scale)
        port_h = sh - name_sh

        # The cell is a field of the box fill's family (decision 94), the
        # chosen race's the family's "selected" (decision 92) — work order
        # 272, the audit's N24: a fill and a selection colour of its own
        # until then. The portrait covers it; a missing one shows it.
        cell_r = pygame.Rect(sx, sy, sw, port_h)
        hud.field(surface, cell_r, L.scale, on=selected)

        # Portrait thumbnail
        img = portraits.get(race["id"])
        crop = race.get("portrait_crop", [0.5, 0.5])
        zoom = race.get("portrait_zoom", 1.0)
        if img:
            cache_key = (race["id"], sw, port_h)
            if cache_key not in thumb_cache:
                # the one cover-fill (work order 272, the audit's G3:
                # this was its names-only copy)
                thumb_cache[cache_key] = imagebox.cover(
                    img, sw, port_h, crop, zoom)
            # HD EXTENSION `graphics_mods`: grey unless chosen, when the
            # active mod asks for selective colour (else the same picture)
            surface.blit(colourstate.mix(thumb_cache[cache_key],
                                         "select_race", race["id"]),
                         (sx, sy))
        else:
            render_portrait_placeholder(surface, sx, sy, sw, port_h,
                                        (100, 120, 180), style)

        # The HUD outline over the portrait (work order 223, proposal A),
        # lit on the chosen race: the field's own edge, which the portrait
        # covers.
        hud.outline(surface, cell_r, L.scale, lit=selected)
        if selected:
            _gold_frame(surface, cell_r, L.scale)

        # Race name below portrait
        is_custom = (race.get("key") == "custom" or race["id"] == 13)
        if is_custom:
            col = COL_GOLD
        elif selected:
            col = COL_NAME_SEL
        else:
            col = COL_HEADING
        n_surf = name_font.render(race["name"].upper(), True, col)
        nx = sx + (sw - n_surf.get_width()) // 2
        ny = sy + port_h + (name_sh - n_surf.get_height()) // 2
        surface.blit(n_surf, (nx, ny))
        if selected and not is_custom:
            _name_underline(surface, n_surf, nx, ny, L.scale)


def _name_underline(surface, name_surf, x, y, scale):
    """HD EXTENSION ui_polish: the chosen race's name is underlined in the
    frame's gold, so the choice reads without the frame."""
    uy = y + name_surf.get_height() + max(1, int(scale))
    # LOOK EXCEPTION marking: the chosen race's selection colour, as its frame
    pygame.draw.line(surface, COL_SELECTED, (x, uy), (x + name_surf.get_width(), uy),
                     max(2, int(2 * scale)))


def _gold_frame(surface, rect, scale):
    """The chosen race's cell: a thin frame in the selection colour and a soft glow outside
    it (HD EXTENSION `race_panel_pictures`, Data's mockup). The glow is
    a few lines of falling alpha, drawn once per frame on one cell."""
    reach = max(3, int(7 * scale))
    glow = pygame.Surface((rect.w + 2 * reach, rect.h + 2 * reach),
                          pygame.SRCALPHA)
    for i in range(reach, 0, -1):
        a = int(70 * (1 - i / (reach + 1)) ** 1.6)
        pygame.draw.rect(glow, (*COL_SELECTED[:3], a),
                         (reach - i, reach - i, rect.w + 2 * i,
                          rect.h + 2 * i), 1, border_radius=3)
    surface.blit(glow, (rect.x - reach, rect.y - reach))
    # LOOK EXCEPTION marking: the chosen race's frame (ui_system: selection colour) (Data's mockup, race_panel_pictures)
    pygame.draw.rect(surface, COL_SELECTED, rect, max(2, round(2 * scale)),
                     border_radius=2)


# ── Portrait helpers ─────────────────────────────────────

def render_portrait_placeholder(surface, px, py, pw, ph, col, style=None):
    """Dark placeholder with ? symbol."""
    bg = pygame.Surface((pw, ph), pygame.SRCALPHA)
    bg.fill((20, 18, 35, 180))
    pygame.draw.rect(bg, (*col, 40), (0, 0, pw, ph), 1, border_radius=4)
    surface.blit(bg, (px, py))
    fs = max(8, ph // 4)
    sym_font = (style.get_prop_font(fs)
                if style else pygame.font.Font(None, fs))
    sym = sym_font.render("?", True, (*col, 80))
    surface.blit(sym, (px + (pw - sym.get_width()) // 2,
                       py + (ph - sym.get_height()) // 2))
