"""Custom Race rendering — Race Picks and Special Abilities panels.

Layout follows the reference mockup:
  Race Picks   two sub-columns; each category is a small blue
               header above a bordered box holding its options
               (radio icon, label, pick value right-aligned)
  Specials     single checkbox column with values right-aligned,
               scrollbar, and a highlight on the trait currently
               shown in the description panel

Geometry lives in the *_layout() functions and is used by BOTH
the render and the hit-test paths, so clicks can never drift
from what is drawn.

All coordinates are 1080p reference space; L.pos()/L.size()
convert at draw time. Icons come from assets (radio_off,
radio_on, checkbox_off) and are cached per pixel size.
"""
import pygame
from core import palette
from core.hud import blocks as hud
from core.hud import system

# Bound once here; description.py imports this same _c instead of
# redefining it, so the whole screen shares one "custom_race"
# color lookup instead of three separate access patterns.
_c = palette.for_section("custom_race")

# HD EXTENSION ui_system: the colour roles. Category headings are the
# section role in text_secondary; an option is text_primary, the chosen one
# the selection colour; a cost is positive / negative by its sign; a blocked
# option is the one really disabled thing here.
COL_CAT_HEADER = _c("cat_header",     system.colour("text_secondary"))
COL_LABEL      = _c("label",          system.colour("text_secondary"))
COL_OPTION     = _c("option_label",   system.colour("text_primary"))
COL_OPTION_SEL = _c("option_selected", system.colour("selected"))
COL_VALUE_POS  = _c("pick_pos",       system.colour("positive"))
COL_VALUE_NEG  = _c("pick_neg",       system.colour("negative"))
COL_CHECK      = _c("check_mark",     system.colour("selected"))
COL_RULE       = _c("cat_rule",       system.colour("text_tertiary"))

COL_BLOCKED    = _c("blocked",         system.colour("disabled"))


# Reference-space metrics
# HD EXTENSION ui_polish: trait text 19 -> 22 and category headers 16 -> 19
# (rows and header band grown with them) so the traits read at a glance.
# HD EXTENSION ui_polish2: traits 22 -> 25, headings 19 -> 21, costs 25 ->
# 28 (own font, so a cost outweighs its name); rows and header band grow
# with them so nothing clips (the Special Abilities rows stay 34: all 24 traits
# must stay visible without a scroll, as in phase 1).
CAT_FONT      = system.font_px("section")
# SYSTEM EXCEPTION ui_system: the rows keep their phase-2 height (35 / 34 so
# all 24 Special Abilities stay visible without a scroll); 20 (`body`)
# looked too small against the 24 cost, so the option name takes the
# `panel_title` size 22 and the cost the `metric` role.
# HD EXTENSION ui_final: names 22 -> 24 and costs 24 -> 26 (about +9 %), the
# Race Picks row 35 -> 36; the Special Abilities row stays 34 (24 traits
# without a scroll) and the 24 px name still sits inside it.
OPT_FONT      = int(round(system.font_px("panel_title") * 1.09))
VAL_FONT      = int(round(system.font_px("metric") * 1.09))
CAT_HEADER_H  = 31
OPT_ROW_H     = 36
BOX_PAD_Y     = 7
BOX_PAD_X     = 9
CAT_GAP       = 11
SUB_GAP       = 16
PANEL_INSET   = 22
ICON_SIZE     = 18
LABEL_GAP     = 9
SPEC_ROW_H    = 34
SPEC_GAP_Y    = 2
SCROLLBAR_W   = 7
#: The most the two lists grow to fill their panels (see `fill_factor`).
FILL_CAP      = 1.3


def icon(icons, cache, name, size):
    """Scaled icon surface, cached per (name, pixel size)."""
    img = icons.get(name)
    if not img or size < 2:
        return None
    key = (name, size)
    if key not in cache:
        cache[key] = pygame.transform.smoothscale(img, (size, size))
    return cache[key]


def _leader(surface, x0, x1, y, scale, col):
    """Dotted leader from a trait's name to its cost.
    HD EXTENSION ui_polish: the cost sat a full panel width from its trait;
    the dots tie the two together without moving the value column."""
    step = max(4, int(6 * scale))
    r = max(1, int(1 * scale))
    for x in range(int(x0), int(x1), step):
        pygame.draw.circle(surface, col, (x, int(y)), r)


def _signed(n):
    """HD EXTENSION ui_polish: an explicit + on a gain, so a cost's sign
    is not told by colour alone."""
    return "+%d" % n if n > 0 else str(n)


# -- Race Picks -------------------------------------------

def picks_layout(categories, rect, fs=1.0):
    """Geometry of the Race Picks panel in reference coords.

    Returns a list of dicts:
      {cat, header: (x,y,w,h), box: (x,y,w,h),
       rows: [(option, (x,y,w,h)), ...]}
    """
    rx, ry, rw, rh = rect
    n = len(categories)
    mid = (n + 1) // 2
    columns = [categories[:mid], categories[mid:]]

    inner_x = rx + PANEL_INSET
    inner_w = rw - 2 * PANEL_INSET
    sub_w = (inner_w - SUB_GAP) / 2
    row_h = OPT_ROW_H * fs
    hdr_h = CAT_HEADER_H * fs
    pad_y = BOX_PAD_Y * fs
    gap = CAT_GAP * fs

    out = []
    for col_idx, col_cats in enumerate(columns):
        cx = inner_x + col_idx * (sub_w + SUB_GAP)
        cy = ry
        for cat in col_cats:
            opts = cat.get("options", [])
            box_h = 2 * pad_y + len(opts) * row_h
            entry = {"cat": cat,
                     "header": (cx, cy, sub_w, hdr_h),
                     "box": (cx, cy + hdr_h, sub_w, box_h),
                     "rows": []}
            oy = cy + hdr_h + pad_y
            for opt in opts:
                entry["rows"].append((opt, (cx, oy, sub_w, row_h)))
                oy += row_h
            out.append(entry)
            cy += hdr_h + box_h + gap
    return out


def picks_content_height(categories, fs=1.0):
    """Height of the taller Race Picks column, reference coords."""
    mid = (len(categories) + 1) // 2
    tall = 0.0
    for col in (categories[:mid], categories[mid:]):
        h = sum(CAT_HEADER_H * fs + 2 * BOX_PAD_Y * fs
                + len(c.get("options", [])) * OPT_ROW_H * fs
                for c in col) + max(0, len(col) - 1) * CAT_GAP * fs
        tall = max(tall, h)
    return tall


def fill_factor(categories, specials, picks_h, specials_h,
                picks_fs=1.0, specials_fs=1.0):
    """One factor, 1.0 to FILL_CAP, that grows both lists' rows, icons and
    fonts together until the fuller one fills its panel. The row pitch is
    fixed, so a text-size setting only enlarged the glyphs inside the same
    rows and left a third of each panel empty (work order 391); one shared
    factor keeps the two lists' type the same size. Never below 1.0: a
    panel too short for the lists stays as it was (the specials scroll)."""
    fits = []
    for need, have in ((picks_content_height(categories, picks_fs), picks_h),
                       (specials_content_height(specials, specials_fs),
                        specials_h)):
        if need > 0 and have > 0:
            fits.append(have / need)
    return max(1.0, min([FILL_CAP] + fits))


def render_race_picks_panel(surface, L, style, categories, trait_state,
                            rect, icons, cache, fs=1.0, active=None,
                            blocked=None):
    """Draw category boxes with radio options."""
    if blocked is None:
        blocked = set()
    cat_font = style.get_font(L.font_size(int(CAT_FONT * fs)))
    opt_font = style.get_prop_font(L.font_size(int(OPT_FONT * fs)))
    val_font = style.get_prop_font(L.font_size(int(VAL_FONT * fs)))
    isize = max(8, int(ICON_SIZE * fs * L.scale))
    pad_x = int(BOX_PAD_X * L.scale)

    for entry in picks_layout(categories, rect, fs):
        cat = entry["cat"]
        cat_blocked = (cat["trait_id"], "all") in blocked
        hx, hy = L.pos(entry["header"][0], entry["header"][1])
        hdr_col = COL_BLOCKED if cat_blocked else COL_CAT_HEADER
        hdr = cat_font.render(cat["name"].upper(), True, hdr_col)
        # HD EXTENSION ui_fit: the heading sits on its rule (bottom of its
        # band), not at the band's top, so at a text factor above 1.0 it
        # keeps clear of the panel title above (RACE PICKS touched
        # BEVOELKERUNG); a heading wider than the half column is squeezed
        # by the same group size below.
        hw0, hh0 = L.size(entry["header"][2], entry["header"][3])
        if hdr.get_width() > hw0:
            hdr = pygame.transform.smoothscale(
                hdr, (hw0, max(1, hdr.get_height() * hw0 // hdr.get_width())))
        surface.blit(hdr, (hx, max(hy, hy + hh0 - hdr.get_height()
                                   - max(2, int(2 * L.scale)))))
        # HD EXTENSION ui_polish: a rule after the category name makes a
        # category a header, distinct from the single traits below it.
        hw, hh = L.size(entry["header"][2], entry["header"][3])
        ry_ = hy + hh - max(2, int(3 * L.scale))
        pygame.draw.line(surface, COL_BLOCKED if cat_blocked else COL_RULE,
                         (hx, ry_), (hx + hw, ry_), max(1, int(L.scale)))

        bx, by = L.pos(entry["box"][0], entry["box"][1])
        bw, bh = L.size(entry["box"][2], entry["box"][3])
        box = pygame.Rect(bx, by, bw, bh)
        hud.outline(surface, box, L.scale)

        cur = trait_state.get(cat["trait_id"], 0)
        for opt, (orx, ory, orw, orh) in entry["rows"]:
            ox, oy = L.pos(orx, ory)
            ow, oh = L.size(orw, orh)
            selected = (cur == opt["value"])
            # one option alone may be dimmed too: what the evolutionary
            # mutation does not offer (`mutation.blocked`, work order 318)
            dimmed = cat_blocked or \
                (cat["trait_id"], opt["value"]) in blocked

            if selected and not dimmed:
                # HD EXTENSION ui_polish: the chosen option's row is lit.
                hud.field(surface, pygame.Rect(ox + 2, oy, ow - 4, oh),
                          L.scale, on=True)
            ic = icon(icons, cache,
                      "radio_on" if selected else "radio_off", isize)
            if ic:
                surface.blit(ic, (ox + pad_x, oy + (oh - isize) // 2))

            col = COL_BLOCKED if dimmed else (
                COL_OPTION_SEL if selected else COL_OPTION)
            lbl = opt_font.render(opt["label"], True, col)
            lx = ox + pad_x + isize + int(LABEL_GAP * L.scale)
            surface.blit(lbl, (lx, oy + (oh - lbl.get_height()) // 2))

            picks = opt["picks"]
            vcol = COL_BLOCKED if dimmed else (
                COL_VALUE_NEG if picks < 0 else COL_VALUE_POS)
            val = val_font.render(_signed(picks), True, vcol)
            vx = ox + ow - val.get_width() - pad_x
            surface.blit(val, (vx, oy + (oh - val.get_height()) // 2))
            _leader(surface, lx + lbl.get_width() + 8 * L.scale,
                    vx - 8 * L.scale, oy + oh * 0.68, L.scale,
                    COL_BLOCKED)


def picks_hit_test(L, categories, rect, fs, sx, sy):
    """Screen point -> (category, option) or None."""
    for entry in picks_layout(categories, rect, fs):
        for opt, (orx, ory, orw, orh) in entry["rows"]:
            ox, oy = L.pos(orx, ory)
            ow, oh = L.size(orw, orh)
            if pygame.Rect(ox, oy, ow, oh).collidepoint(sx, sy):
                return entry["cat"], opt
    return None


# -- Special Abilities ------------------------------------

def specials_layout(specials, rect, fs=1.0):
    """Row rects (reference coords) for the specials list."""
    rx, ry, rw, rh = rect
    inner_x = rx + PANEL_INSET
    inner_w = rw - 2 * PANEL_INSET - SCROLLBAR_W
    row_h = SPEC_ROW_H * fs
    rows = []
    y = ry
    for spec in specials:
        rows.append((spec, (inner_x, y, inner_w, row_h)))
        y += row_h + SPEC_GAP_Y * fs
    return rows


def specials_content_height(specials, fs=1.0):
    return len(specials) * (SPEC_ROW_H * fs + SPEC_GAP_Y * fs)


def render_specials_panel(surface, L, style, specials, trait_state,
                          rect, icons, cache, fs=1.0, scroll=0,
                          active=None, blocked=None):
    """Checkbox list with values, selection highlight and scrollbar."""
    if blocked is None:
        blocked = set()
    opt_font = style.get_prop_font(L.font_size(int(OPT_FONT * fs)))
    val_font = style.get_prop_font(L.font_size(int(VAL_FONT * fs)))
    isize = max(8, int(ICON_SIZE * fs * L.scale))
    pad_x = int(BOX_PAD_X * L.scale)
    rx, ry, rw, rh = rect
    clip_x, clip_y = L.pos(rx, ry)
    clip_w, clip_h = L.size(rw, rh)
    prev_clip = surface.get_clip()
    surface.set_clip(pygame.Rect(clip_x, clip_y, clip_w, clip_h))

    for spec, (orx, ory, orw, orh) in specials_layout(specials, rect, fs):
        ox, oy = L.pos(orx, ory - scroll)
        ow, oh = L.size(orw, orh)
        if oy + oh < clip_y or oy > clip_y + clip_h:
            continue
        checked = (trait_state.get(spec["trait_id"], 0)
                   == spec.get("value", 1))
        dimmed = (spec["trait_id"], spec.get("value", 1)) in blocked

        if active is spec:
            # The row whose description shows is 'on' (work order 223).
            hud.field(surface, pygame.Rect(ox, oy, ow, oh), L.scale,
                      on=True)

        ic = icon(icons, cache, "checkbox_off", isize)
        icon_x = ox + pad_x
        icon_y = oy + (oh - isize) // 2
        if ic:
            surface.blit(ic, (icon_x, icon_y))
        if checked:
            _draw_check(surface, icon_x, icon_y, isize, L.scale)

        label_col = COL_BLOCKED if dimmed else COL_OPTION
        lbl = opt_font.render(spec["name"], True, label_col)
        lx = icon_x + isize + int(LABEL_GAP * L.scale)
        surface.blit(lbl, (lx, oy + (oh - lbl.get_height()) // 2))

        picks = spec["picks"]
        vcol = COL_BLOCKED if dimmed else (
            COL_VALUE_NEG if picks < 0 else COL_VALUE_POS)
        val = val_font.render(_signed(picks), True, vcol)
        vx = ox + ow - val.get_width() - pad_x * 2
        surface.blit(val, (vx, oy + (oh - val.get_height()) // 2))
        _leader(surface, lx + lbl.get_width() + 8 * L.scale,
                vx - 8 * L.scale, oy + oh * 0.68, L.scale, COL_BLOCKED)

    surface.set_clip(prev_clip)

    total_h = specials_content_height(specials, fs)
    if total_h > rh:
        track = pygame.Rect(clip_x + clip_w - int(PANEL_INSET * L.scale),
                            clip_y, max(4, int(SCROLLBAR_W * L.scale)),
                            clip_h)
        hud.scrollbar(surface, track, L.scale, first=scroll, visible=rh,
                      total=total_h)


def _draw_check(surface, x, y, size, scale):
    """Green check mark inside a checkbox icon."""
    w = max(2, int(2 * scale))
    p1 = (x + size * 0.26, y + size * 0.52)
    p2 = (x + size * 0.44, y + size * 0.70)
    p3 = (x + size * 0.76, y + size * 0.30)
    pygame.draw.lines(surface, COL_CHECK, False, [p1, p2, p3], w)


def specials_hit_test(L, specials, rect, fs, scroll, sx, sy):
    """Screen point -> the special dict, or None.

    Returns the entry itself (not its trait_id) because Rich and
    Poor Home World share one trait_id and differ only by value.
    """
    rx, ry, rw, rh = rect
    px, py = L.pos(rx, ry)
    pw, ph = L.size(rw, rh)
    if not pygame.Rect(px, py, pw, ph).collidepoint(sx, sy):
        return None
    for spec, (orx, ory, orw, orh) in specials_layout(specials, rect, fs):
        ox, oy = L.pos(orx, ory - scroll)
        ow, oh = L.size(orw, orh)
        if pygame.Rect(ox, oy, ow, oh).collidepoint(sx, sy):
            return spec
    return None
