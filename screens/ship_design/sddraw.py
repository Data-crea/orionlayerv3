"""Drawing the Ship Designer's page in the HUD style (decision 71).

Every value sits at the HD image of the native anchor the original prints
it at (`sdgeom`, through `nativedraw` as the colony screen maps its own), in
the colony screen's text helper (`coldraw.text`: one line at a native
anchor, fitted to a native width). What is drawn and where it comes from:

  TRANSCRIPTION  every position; every label (HESTRNGS by the original's
                 own ids); every number off open fix 44's "DSGN" block as
                 the engine computed it; the damage and modification
                 strings as the engine formatted them; the per-weapon cost
                 and space divided as `Print_Current_Design_` divides them
                 (floor 1); the beam-defence sign as the original prints it
                 — a sign character before the signed number, so a negative
                 value reads "--n" there too; "(ammo)" after a rack weapon
                 (ammo > 0 exactly for those: `Update_Weapon_Replacement_`
                 writes 0 for every other weapon, desbox.cpp)
  DEVIATION      `hud_frameless` — HUD glass panels and buttons where the
                 original wears DESIGN.LBX's background and button art
  DEVIATION      `button_words` — the three bottom buttons', the icon
                 arrows' and the plus / minus words drawn in code; the
                 original paints them into DESIGN.LBX's button art
  HD EXTENSION   `title` — the title plate; no string table carries the
                 word the original paints into its background
  OMISSION       `hover_messages` — "Add New Weapon" / "NOT ENOUGH SPACE…"
                 over an empty row need `Space_For_Weapon_Replacement_`,
                 which is not on the wire; `flashing_hover` — the cycling
                 palette index of a hovered row
  HD EXTENSION   `designer_mockup` — Data's mockup of 25 November 2026
                 (`sdmockup`): the hull column in the frame colour with a
                 picture of each class (replaces `hull_blue`, his choice of
                 2 November 2026), glyphs on the table headers (level with
                 their words) and CANCEL, faint rules between rows, a
                 painted scene in two panels; every position as before
"""


import pygame

from core.hestrings import printf
from core.hud import blocks as hud
from core.hud import hover as hud_hover
from core.hud import system
from screens.colony import coldraw
from core import nativedraw as nd, textfit

from . import sdart, sdgeom as geom, sdmockup, sdwire

BULLET = "•"


def line(words):
    """HESTRNGS' `^` is the original font's bullet glyph."""
    return (words or "").replace("^", BULLET)


def draw(surface, screen, view, names):
    layout = screen.layout
    d = view.design
    # The title stands on the shell's plate (work order 225).
    for k, native in enumerate(geom.PANELS):
        r = nd.rect(layout, native)
        if k == geom.NAME_PANEL:
            hud.field(surface, r, layout.scale)
            continue
        nd.draw_box(surface, screen, native)
        if k == geom.HULL_PANEL or k in geom.FIELD_PANELS:
            hud.field(surface, hud.panel_inner(r, layout.scale),
                      layout.scale)
    hud.field(surface, nd.rect(layout, geom.PICTURE_BOX), layout.scale)
    for panel, scene_name in ((3, "design_scene_drive"),
                              (6, "design_scene_special")):
        sdmockup.scene(surface, scene_name, hud.panel_inner(
            nd.rect(layout, geom.PANELS[panel]), layout.scale))
    _ship(surface, screen, view, names)
    _hulls(surface, screen, view, names)
    _systems(surface, screen, d, names)
    _weapons(surface, screen, view, names)
    _specials(surface, screen, view, names)
    _bottom(surface, screen, view, names)
    # THE FRAMES' EDGES ONCE MORE, over every fill, list and field drawn in
    # the panels (Data, 21 November 2026: the corners of the frames were cut
    # on the whole screen, as on the Colonies screen): the panel block without
    # its fill, so no fill drawn after a panel can lie over its corner
    for k, native in enumerate(geom.PANELS):
        if k != geom.NAME_PANEL:
            hud.panel(surface, nd.rect(layout, native), layout.scale,
                      filled=False)


#: share of a native row pitch a line of text may fill above factor 1.0,
#: so two rows keep a gap.
ROW_FILL = 0.8


#: HD EXTENSION ui_polish: the system info's lines 12 % over the original's
#: native size; a line on a row pitch (the weapon matrix, Beam Defense) keeps
#: the pitch's fit, which stays under this, so rows never touch; the fit to
#: the native width still shrinks a long word.
TEXT_BOOST = 1.12


#: HD EXTENSION ui_polish2: the pitched lines (weapon and special rows, Beam
#: Defense) 12 % over the original's native size, for readable table
#: figures. The engine's field rows fix the 13 px pitch (hit rects), so the
#: row pitch itself stays; 12 % still leaves a gap of over a third of the
#: ink height (smoke 090zzzzzzzzj).
PITCH_BOOST = 1.12


#: HD EXTENSION ui_system: a pitched line's size is its type role's, so the
#: weapon table reads as every other table (`table` 20 px) and a special's
#: description as every other description (`description` 18 px); the row
#: pitch itself, and so every hit rect, stays the engine's. A line on a
#: pitch is still fitted to its pitch (`ROW_FILL`) when the text-size
#: factor grows the words.
PITCH_ROLE = {"value": "table", "line": "description", "small": "secondary"}

#: HD EXTENSION ui_system: the page's colour role (`hudtext` role -> system
#: colour): a name or value is primary, a label, a sub-line and a column
#: head are secondary; the frame-tinted `label` / `title` accents are gone.
TONE = {"value": "text_primary", "title": "text_primary",
        "label": "text_secondary", "sub": "text_secondary"}


#: HD EXTENSION ui_final: the pitched lines (weapon matrix, specials'
#: descriptions) 9 % over their type role. The pitch (13 native px, so every
#: hit rect) is untouched; the line's size is still fitted to ROW_FILL of it
#: above factor 1.0, so rows cannot collide (check 090zzzzzzzzj).
PITCH_UP = 1.09


def pitch_font(layout, key):
    """Window size of `key` on a row pitch: its type role's, PITCH_UP over."""
    return int(system.font(layout, PITCH_ROLE[key]) * PITCH_UP)


def _t(surface, screen, words, x, y, w, key="value", role="value",
       align="left", pitch=None, boost=True, type_role=None,
       tone=None):
    """`pitch`: the native row pitch this line sits on. HD EXTENSION
    `font_scale` (WO 356): the rows do not move with the text size, so
    above 1.0 the size is fitted to `ROW_FILL` of the pitch
    (`core.textfit.fit_height_size`); at 1.0 and below it is the key's own
    size, as before."""
    size = None
    tone = system.colour(tone or TONE[role])
    if pitch is not None:
        base = pitch_font(screen.layout, key)
        size = textfit.fit_height_size(
            screen.style, base,
            int(pitch * nd.native_scale(screen.layout) * ROW_FILL))
    if not boost:
        # HD EXTENSION ui_system: a head or label states its type role's
        # size (never above the width it is fitted to)
        return coldraw.text(surface, screen, words, x, y, w, key, role,
                            align=align, colour=tone, size=size or (
                                system.font(screen.layout, type_role)
                                if type_role else None))
    # HD EXTENSION ui_polish: `coldraw.text` caps the size at the key's
    # native font; the same line, cap raised by TEXT_BOOST
    if not words:
        return None
    px, py = nd.point(screen.layout, x, y)
    x0 = x - (w if align == "right" else w // 2 if align == "center" else 0)
    wpx = nd.rect(screen.layout, (x0, y, x0 + w - 1, y)).w
    # a line on a row pitch keeps the key's own size: the boost would eat
    # the gap between rows (the pitch's gap rule, smoke 090zzzzzzzzj)
    cap = (pitch_font(screen.layout, key) if pitch is not None else
           system.font(screen.layout, type_role) if type_role else
           int(round(coldraw.font(screen.layout, key) * TEXT_BOOST)))
    return nd.blit_text(surface, screen.style, words, px, py, wpx,
                        min(size or 10 ** 6, cap), tone, align=align)


def _num(surface, screen, words, right, y, w, pitch=geom.ROW_STEP):
    """HD EXTENSION ui_polish: a number of the weapon matrix, right aligned
    on a native edge so the digits of a column stand under each other (sized
    by the page's own `_t`, right aligned, so the digits match the row's
    names)."""
    _t(surface, screen, words, right, y, w, align="right", pitch=pitch)


def _name(surface, screen, name):
    """The design's name in its box: the title size, centred between the
    box's top and bottom (HD EXTENSION `name_box`)."""
    if not name:
        return
    layout = screen.layout
    nb = nd.rect(layout, geom.NAME_BOX)
    pad = max(6, nb.h // 4)
    colour = system.colour("text_primary")
    size = nd.fit(screen.style, name, max(1, nb.w - 2 * pad),
                  system.font(layout, "panel_title"))
    surf = screen.style.render_text(name, size, colour[:3])
    surface.blit(surf, (nb.x + pad, nb.centery - surf.get_height() // 2))


def _ship(surface, screen, view, names):
    d = view.design
    _name(surface, screen, d["name"])
    art = sdart.load()
    pic = art.ship(d["picture"], view.colour) \
        if view.colour is not None else None
    box = nd.rect(screen.layout, geom.PICTURE_BOX)
    sdmockup.choose(d.get("size"))
    if pic is not None:
        # HD EXTENSION `graphics_mods`: the chosen hull's detail picture
        big = nd.magnified(sdmockup.tone(pic, d.get("size")), screen.layout)
        at = (box.centerx - big.get_width() // 2,
              box.centery - big.get_height() // 2)
        # HD EXTENSION `painted_lists` (work order 239, `core/shippicture`):
        # the painted ship in the player's colour and livery where the mod
        # folder holds one, fitted into the sprite's own drawn pixels
        from core import shippicture
        hd = shippicture.fitted(
            screen.app, view.colour, d["picture"],
            shippicture.footprint(pic, at, big.get_width() // max(
                1, pic.get_width())),
            own=view.colour, size=d.get("size"))
        if hd is not None:
            hd = (sdmockup.tone(hd[0], d.get("size")), hd[1])
        surface.blit(*(hd if hd is not None else (big, at)))
    for ident, word in ((geom.PICTURE_LEFT, "<"), (geom.PICTURE_RIGHT, ">")):
        f = sdwire.live_field(view.fields, ident)
        if f is not None:
            r = nd.rect(screen.layout, (f.x, f.y, f.x_end, f.y_end))
            hud.small_button(surface, r, screen.layout.scale,
                             hud_hover.pointer_state(r), word,
                             style_renderer=screen.style)
    _t(surface, screen, names.h(0x30), *geom.SPACE_LABEL, 0x40, "value",
       "label", type_role="body")
    _t(surface, screen, str(d["hull_space"]), geom.SPACE_RIGHT,
       geom.SPACE_LABEL[1], 0x40, align="right", type_role="metric")


def _hulls(surface, screen, view, names):
    d = view.design
    layout = screen.layout
    for size, (y1, y2) in enumerate(geom.HULL_ROWS):
        r = nd.rect(layout, (geom.HULL_X[0], y1, geom.HULL_X[1], y2))
        sdmockup.hull_row(surface, screen, view, names, size, r,
                          size == d["size"], view.hull_offered(size))


def _systems(surface, screen, d, names):
    h = names.h
    _t(surface, screen, names.part("drives", d["ftl"]), *geom.DRIVE_NAME,
       0xB0, "value", "title",
           type_role="section")
    for (x, y), text in zip(geom.DRIVE_LINES,
                            (printf(h(0x17E) or "", d["warp_speed"]),
                             printf(h(0x54) or "", d["combat_speed"]))):
        _t(surface, screen, line(text), x, y, 0xA0, "line", "sub",
           type_role="description")
    _t(surface, screen, names.part("armor", d["armor"]), *geom.ARMOR_NAME,
       0xB0, "value", "title",
           type_role="section")
    for (x, y), text in zip(geom.ARMOR_LINES,
                            (printf(h(0x55) or "", d["structure"]),
                             printf(h(0x56) or "", d["armor_points"]))):
        _t(surface, screen, line(text), x, y, 0xA0, "line", "sub",
           type_role="description")
    if d["shield"] == 0:
        texts = (h(0x36), h(0x57), h(0x58))
    else:
        texts = (names.part("shields", d["shield"]),
                 printf(h(0x59) or "", d["shield_strength"]),
                 printf(h(0x5A) or "", d["shield_blocked"]))
    _t(surface, screen, texts[0], *geom.SHIELD_NAME, 0xB0, "value", "title",
           type_role="section")
    for (x, y), text in zip(geom.SHIELD_LINES, texts[1:]):
        _t(surface, screen, line(text), x, y, 0xA0, "line", "sub",
           type_role="description")
    _t(surface, screen, names.part("computers", d["computer"]),
       *geom.COMPUTER_NAME, 0xB0, "value", "title",
           type_role="section")
    _t(surface, screen, line(printf(h(0x5B) or "", d["beam_attack"])),
       *geom.COMPUTER_LINE, 0xA0, "line", "sub",
           type_role="description")
    sign = "+" if d["beam_defense"] >= 0 else "-"
    for (x, y), label, value in (
            (geom.BEAM_DEFENSE, h(0x5C), f"{sign}{d['beam_defense']}"),
            (geom.MISSILE_EVASION, h(0x5D), f"{d['missile_evasion']}%")):
        pitch = geom.MISSILE_EVASION[1] - geom.BEAM_DEFENSE[1]
        _t(surface, screen, label, x, y, 0x80, "value", "label",
           pitch=pitch)
        _t(surface, screen, value, geom.VALUE_RIGHT, y, 0x30, align="right",
           pitch=pitch)


#: HD EXTENSION ui_polish: a plus / minus button's height in native px,
#: up from the field's 8 (a row is 13): a larger target, drawn AND hit as
#: this one rect (`pm_rect`, used by `screen.handle_click` as well).
PM_HEIGHT = 12


def pm_rect(layout, native):
    """The window rect of a plus / minus button: the field's native
    rectangle grown to `PM_HEIGHT` about its middle."""
    x0, y0, x1, y1 = native
    mid = (y0 + y1) / 2
    return nd.rect(layout, (x0, int(round(mid - PM_HEIGHT / 2)), x1,
                            int(round(mid + PM_HEIGHT / 2))))


def _pm_sign(surface, screen, r, word, state):
    """HD EXTENSION ui_polish: the sign in a plus / minus button, drawn as
    two bars (no font glyph is as wide as the button) in the label colour,
    dimmed when the button is dull; it is the drawn rect `r` that is hit."""
    # HD EXTENSION ui_system: the sign is text_primary (a live control),
    # the system's disabled grey where the button is dull
    col = system.colour("disabled" if state == "disabled"
                        else "text_primary")
    # ui_polish2: bars a little longer and thicker, one stroke for both
    arm = max(3, int(r.h * 0.28))
    t = max(2, int(r.h * 0.15))
    cx, cy = r.center
    # LOOK EXCEPTION marking: the plus and minus glyph bars, drawn in the label colour (not a panel or field)
    pygame.draw.rect(surface, col, (cx - arm, cy - t // 2, 2 * arm, t))
    if word == "+":
        pygame.draw.rect(surface, col, (cx - t // 2, cy - arm, t, 2 * arm))


def _weapons(surface, screen, view, names):
    h = names.h
    head_h = max(14, int(nd.rect(screen.layout, (0, 0, 0, 12)).h))
    for k, ((sid, x), key) in enumerate(zip(geom.WEAPON_HEADS,
                                           sdmockup.WEAPON_GLYPHS)):
        if k == len(geom.WEAPON_HEADS) - 1:
            # MODIFICATIONS stands over the middle of its column (Data, 25
            # November 2026: over "no modifications" below it), glyph and
            # word as one group
            x = sdmockup.group_left(screen, h(sid), key, head_h, 0x50,
                                    geom.WEAPON_COLS["mods"])
        sdmockup.blit_glyph(surface, screen, key, h(sid), x,
                            geom.WEAPON_HEAD_Y, 0x50, head_h)
        _t(surface, screen, h(sid), x, geom.WEAPON_HEAD_Y, 0x50, "value",
           "label", boost=False, type_role="table_header")
    cols = geom.WEAPON_COLS
    for row, (slot, w) in enumerate(view.weapon_rows()):
        y = geom.WEAPON_TEXT_Y0 + row * geom.ROW_STEP
        name = names.part("weapons" if w["count"] < 2 else "weapon_plurals",
                          w["type"]) or ""
        if w["ammo"] > 0:
            name = f"{name} ({w['ammo']})"
        per = lambda v: str(max(1, v // w["count"] if w["count"] else 0))  # noqa: E731
        _t(surface, screen, str(w["count"]), cols["count"], y, 0x20,
           align="right", pitch=geom.ROW_STEP)
        _t(surface, screen, name, cols["name"], y, 0x90,
           pitch=geom.ROW_STEP)
        # HD EXTENSION ui_polish: the four numeric columns right aligned
        # on one edge each, 0x14 right of the original's centre anchor
        _num(surface, screen, w["damage"], cols["damage"] + 0x18, y, 0x40)
        _num(surface, screen, names.arc(w["arc"]), cols["arc"] + 0x14, y,
             0x2E)
        _num(surface, screen, per(w["cost"]), cols["cost"] + 0x10, y, 0x28)
        _num(surface, screen, per(w["space"]), cols["space"] + 0x10, y,
             0x28)
        # HD EXTENSION ui_system: a fitted modification is an advantage
        # (positive); "no modifications" is supplementary (secondary)
        _t(surface, screen, w["mods_text"], cols["mods"], y, 0x90,
           align="center", pitch=geom.ROW_STEP,
           tone="positive" if w["mods"] else "text_secondary")
    for row in range(len(view.weapon_rows())):
        sdmockup.rule(surface, screen, geom.WEAPON_ROW_Y0 + (row + 1)
                      * geom.ROW_STEP - 1, geom.PANELS[5])
    # plus / minus: the live button where the list has one, and DULL where
    # a loaded row has none — `Draw_Down_Buttons_` draws the dull minus
    # and plus for every row that holds a weapon but has no active button.
    loaded = len(view.weapon_rows())
    for i in range(8):
        y = geom.WEAPON_ROW_Y0 + i * geom.ROW_STEP
        for x, word in ((geom.MINUS_X, "-"), (geom.PLUS_X, "+")):
            f = sdwire.at_origin(view.fields, x, y, (geom.TYPE_BUTTON,))
            if f is None and i >= loaded:
                continue
            native = (f.x, f.y, f.x_end, f.y_end) if f is not None else \
                (x, y, x + 10, y + 8)
            r = pm_rect(screen.layout, native)
            state = hud_hover.pointer_state(r) if f is not None \
                else "disabled"
            hud.small_button(surface, r, screen.layout.scale, state)
            _pm_sign(surface, screen, r, word, state)


def _specials(surface, screen, view, names):
    head_h = max(14, int(nd.rect(screen.layout, (0, 0, 0, 12)).h))
    for (sid, x), key in zip(geom.SPECIAL_HEADS, sdmockup.SPECIAL_GLYPHS):
        sdmockup.blit_glyph(surface, screen, key, names.h(sid), x,
                            geom.SPECIAL_HEAD_Y, 0x90, head_h)
        _t(surface, screen, names.h(sid), x, geom.SPECIAL_HEAD_Y, 0x90,
           "value", "label", boost=False, type_role="table_header")
    for row, (_slot, sp) in enumerate(view.specials()):
        y = geom.SPECIAL_TEXT_Y0 + row * geom.ROW_STEP
        sdmockup.rule(surface, screen, geom.SPECIAL_ROW_Y0 + (row + 1)
                      * geom.ROW_STEP - 1, geom.PANELS[6])
        _t(surface, screen, names.part("specials", sp),
           geom.SPECIAL_COLS["name"], y, 0xE0, pitch=geom.ROW_STEP)
        _t(surface, screen, names.description(sp),
           geom.SPECIAL_COLS["description"], y, 0x160, "line", "sub",
           pitch=geom.ROW_STEP)


def _bottom(surface, screen, view, names):
    d = view.design
    y = geom.BOTTOM_BAND[0] + 6
    for label_x, right, label, value in (
            (geom.COST_LABEL_X, geom.COST_RIGHT, names.h(0x185),
             d["printed_cost"]),
            (geom.AVAIL_LABEL_X, geom.AVAIL_RIGHT, names.h(0x63),
             d["printed_space_available"])):
        # HD EXTENSION ui_polish2: the two figures a design is judged by
        # stand at the number size (20 native, up from the title's 12) in
        # the bright value colour, the words beside them as quiet labels
        # at the key's own size (no boost)
        # HD EXTENSION ui_system: the label is a field label (`body`,
        # secondary); the figure keeps its `number` size, a SYSTEM EXCEPTION
        # (`metric` 24 px would shrink the two figures a design is judged by
        # to half their emphasis), in the primary tone
        _t(surface, screen, label, label_x, y + 3, 0x80, "value", "label",
           boost=False, type_role="body")
        _t(surface, screen, str(value), right, y - 4, 0x40, "number",
           "value", align="right", boost=False)
    screen._astra_buttons = []
    cancel = sdwire.live_field(view.fields, geom.CANCEL)
    size = (cancel.x_end - cancel.x, cancel.y_end - cancel.y) \
        if cancel is not None else (69, 22)
    for key, ident in (("clear", geom.CLEAR), ("cancel", geom.CANCEL),
                       ("build", geom.BUILD)):
        f = sdwire.live_field(view.fields, ident)
        native = (f.x, f.y, f.x_end, f.y_end) if f is not None else \
            (ident[1], ident[2], ident[1] + size[0], ident[2] + size[1])
        r = nd.rect(screen.layout, native)
        if screen.ASTRA_AUTO and screen._astra_frame():
            # ASTRA EXTENSION: the frame's steel covers this strip; the
            # silver caps are drawn over it (`render_over_frame`)
            screen._astra_buttons.append(
                (key, r, "disabled" if f is None else hud_hover.pointer_state(r)))
            continue
        hud.slant_button(surface, r, screen.layout.scale,
                         "disabled" if f is None else
                         hud_hover.pointer_state(r),
                         screen.word(key),
                         icon=sdmockup.BUTTON_GLYPHS.get(key),
                         style_renderer=screen.style,
                         # HD EXTENSION ui_polish: BUILD is the page's
                         # primary action
                         primary=key == "build")