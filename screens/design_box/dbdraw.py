"""Drawing the Ship Designer's three pickers in the HUD style (decision 71).

Every anchor is the original's offset from the box's base, which the wire
gives (`dbgeom`, `dbwire`); every word the game's own by its id; every
number open fix 45's "DSBX" row as the engine computed it. What is drawn
and where it comes from:

  TRANSCRIPTION  the positions; the headers (HESTRNGS by the original's
                 ids); "No Shield" / "No Computer" / "No Weapon" / "No
                 Special" for row 0; the computer bonus as "+%d" and row
                 0's "0" (`Print_Computer_Data_`); a weapon's name with
                 "(n)" where n is `0 / space`, raised to 1 for a row that
                 fits — the original's kept bug (desbox.cpp:2256-2266), so
                 it reads (1) or (0) and never a real count; the damage
                 string as the engine formatted it; the weapon note
                 (TECHDESC); a row that does not fit dimmed; the lit arc
                 as `Draw_Weapons_Arc_Box_` finds it (the first of
                 Forward Extended, Back Extended, Rear, 360 in its bits,
                 else Forward); the rack words' three frames (chosen,
                 offered, neither)
  ORIGINAL ART   the arc pictures, the arc and rack words and the four
                 filter buttons, DESIGN.LBX's own (`sdart`) — their words
                 exist in no string table (DEVIATION `filter_art`: the
                 filters keep the original's button art among HUD blocks)
  DEVIATION      `hud_frameless` — the boxes are HUD panels, not DESIGN.LBX's
                 box sprites; `button_words` — Cancel / Accept and the
                 scroll arrows in code
  HD EXTENSION   `box_titles` — the title plate; the original paints the
                 headline into its box art, and the shield / computer box
                 wears the special box's ("Select Special System")
  HD EXTENSION   `designer_pictures` — the four filter buttons and the arc
                 dial from the mod folder (`dbpics`), the original's art
                 without them (Data, 2 November 2026)
  HD EXTENSION   `picker_words` — the arc and rack words beside the dial in
                 the HUD font (their text in `layout.json`, German in
                 `de.json`), where the original draws DESIGN.LBX's pictures
                 of them (Data, 2 November 2026)
  HD EXTENSION   `picker_rows` — one text size for every word of a table
                 row (the notes were smaller than the names), each centred
                 between its row's edges, the chosen row's frame as wide as
                 the table's words and the two lower boxes ending on one line
                 (Data, 21 November 2026)
  HD EXTENSION   `solid_panel` — the picker's box is opaque: the designer's
                 page under it showed through the glass (Data, 2 November
                 2026)
  HD EXTENSION   `picker_mockup` — every picker's faint row rules, hover
                 bar and scroll track in the frame colour (`dbmock`, Data's
                 mockup, 25 November 2026)
  TRANSCRIPTION  `unlocked_colour` — the shield and computer rows the
                 engine has not unlocked are dull, the chosen one lit
                 (desbox.cpp:2380-2400, :2470-2490), the dull colour as
                 `fit_dim`
  INVENTION      `chosen_fill` — the chosen weapon row lit by a HUD fill
                 where the original draws an arrow sprite, and a
                 modification that is on, where it draws the lit frame
  TRANSCRIPTION  `fit_colour` — a special that does not fit the hull, or
                 that a special in the design excludes, is dim as in the
                 original (desbox.cpp:2800-2835; the space of the replaced
                 special read from its own row, UNVERIFIED
                 `fit_replaced_space`; the exclusions from techdata.cpp's
                 table, `dbfit`); the dim colour is 55 % of the row's own,
                 HD EXTENSION `fit_dim`: the original's dull palette index
                 has no RGB value
  OMISSION       `no_weapon_damage` — "No Weapon"'s damage "0" is
                 `_weapons[0]`'s, which DSBX does not carry (the writer
                 formats a damage string only for a weapon);
                 `flashing_hover`: the cycling colour of a hovered row (a
                 still bar stands in for it). The right clicks are
                 `dbright` (work order 200)
"""
from core import buttonfit
from core.hud import blocks as hud
from core.hud import hover as hud_hover
from core.hud import text as hudtext
from screens.colony import coldraw
from core import nativedraw as nd
from screens.ship_design import sdart

from screens.build_queue import bqfit
from . import dbconsole, dbfit, dbmock, dbpics, dbgeom as geom


def _t(surface, screen, words, x, y, w, key="value", role="value",
       align="left", colour=None, size=None):
    """`x` is the anchor the original prints at; right / centre alignment
    are anchored there (`nativedraw.blit_text`), as its `Print_Right_` /
    `Print_Centered_` are; `w` is the width a word is fitted to."""
    return coldraw.text(surface, screen, words, x, y, w, key, role,
                        align=align, colour=colour, size=size)


def _head_px(screen):
    """HD EXTENSION `ui_fit`: a table's column heads wear the system's
    `table_header` role, one size for all, never above the rows' own."""
    from core.hud import system
    return system.font(screen.layout, "table_header")


def _rect(f):
    return (f.x, f.y, f.x_end, f.y_end)


def _row_h(screen, field):
    """A row's height in window px: its field's, else the original's 14."""
    if field is not None:
        return nd.rect(screen.layout, _rect(field)).h
    return int(round(geom.WEAPON_STEP * nd.native_scale(screen.layout)))


def _wpx(layout, x, w):
    """A native width in window px where it stands (each panel has its own
    scale), as `_row` and `coldraw.text` measure it."""
    return nd.rect(layout, (x, 0, x + w - 1, 0)).w


def _table_size(screen, cells, row_h):
    """HD EXTENSION `ui_fit`: ONE size for every word of a picker's table
    (role `table`): the longest word against its own column sets it, so no
    row (the highlighted one least of all) is smaller than another; below
    `compact` the words are cut with an ellipsis (`bqfit.draw`). `cells` are
    (text, window px width)."""
    from core import textfit
    from core.hud import system
    size = system.font(screen.layout, "table")
    if row_h:
        size = textfit.fit_height_size(screen.style, size, row_h - 2)
    return bqfit.common_size(screen.style, cells, size,
                             system.font(screen.layout, "compact"))


def _row(surface, screen, words, x, y, w, role="value", align="left",
         row_h=0, size=None):
    """One line of a table row at a native anchor, ONE SIZE for every row
    word (Data, 21 November 2026: the notes were smaller than the names and
    the words sat on the top edge of their row, under the chosen row's
    frame), centred between the row's top and bottom (HD EXTENSION
    `picker_rows`). `x` is the anchor, `w` the native width the word is
    fitted to, as `_t`'s."""
    if not words:
        return None
    layout = screen.layout
    size = size or coldraw.font(layout, "value")
    px, py = nd.point(layout, x, y)
    x0 = x - (w if align == "right" else w // 2 if align == "center" else 0)
    wpx = nd.rect(layout, (x0, y, x0 + w - 1, y)).w
    colour = tuple(role) if isinstance(role, tuple) else \
        hudtext.colour(role)
    h = screen.style.render_text("Wg", size, colour[:3]).get_height()
    return bqfit.draw(surface, screen.style, words, px,
                      py + max(0, (row_h - h) // 2), wpx, size, colour,
                      align=align)


def draw(surface, screen, box, names):
    layout = screen.layout
    # HD EXTENSION `solid_panel` (Data, 2 November 2026): the picker's box
    # is opaque — the designer's page under it showed through the glass
    r = nd.rect(layout, _rect(box.base))
    if dbconsole.available():           # HD EXTENSION `picker_steel`
        dbconsole.window(surface, r, screen.word(f"box_{box.kind}"))
        _table_box(surface, screen, box, r)
    else:
        hud.panel(surface, r, layout.scale, solid=True)
        hud.title_plate(surface, r.centerx, r.top, layout.scale,
                        screen.word(f"box_{box.kind}"),
                        style_renderer=screen.style)
    {"generic": _generic, "weapon": _weapon,
     "special": _special}[box.kind](surface, screen, box, names)
    _buttons(surface, screen, box)


def _table_box(surface, screen, box, r):
    """The table's inset box, its head strip and (weapon) the two rules
    round the filter band."""
    kk = dbconsole.k(surface)
    rows = [(y, nd.rect(screen.layout, _rect(f)))
            for y, _row_, f in box.rows() if f is not None]
    if not rows:
        return
    bx, by = box.origin
    head = {"weapon": rows and box.rows()[0][0] - geom.WEAPON_ROW_DY
            + geom.WEAPON_HEAD_DY,
            "special": by + geom.SPECIAL_HEAD_DY,
            "generic": by + geom.GENERIC_HEAD_Y}[box.kind]
    head_y = nd.point(screen.layout, 0, head)[1] - round(20 * kk)
    left = min(f.x for _y, f in rows) - round(48 * kk)
    right = max(f.right for _y, f in rows) + round(47 * kk)
    left, right = max(left, r.x + round(30 * kk)), \
        min(right, r.right - round(30 * kk))
    bottom = max(f.bottom for _y, f in rows) + round(40 * kk)
    if box.cancel is not None:      # the frame never runs under a button
        cancel = button_rect(screen.layout, box.cancel)
        if cancel.x < right and cancel.y < bottom < cancel.bottom:
            bottom = max(cancel.y - round(6 * kk),
                         max(f.bottom for _y, f in rows) + 2)
    dbconsole.nine(surface, "kasten", (left, head_y - round(12 * kk),
                                       right - left,
                                       bottom - head_y + round(12 * kk)))
    dbconsole.head_strip(surface, (left + round(12 * kk), head_y,
                                   right - left - round(24 * kk),
                                   round(72 * kk)))
    filters = [f for f in box.filter_fields() if f is not None] \
        if box.kind == "weapon" else []
    if filters:
        top = nd.point(screen.layout, 0, filters[0].y)[1]
        for y in (top - round(77 * kk), top + round(192 * kk)):
            dbconsole.rule(surface, left, y, right - left)


def _inner_box(surface, screen, rect):
    """A box inside the picker: the steel inlay, else the HUD's box."""
    if dbconsole.available():
        dbconsole.nine(surface, "kasten", nd.rect(screen.layout, rect))
    else:
        nd.draw_box(surface, screen, rect)


def _lit(surface, screen, rect):
    """The chosen row or switched-on modification."""
    if dbconsole.available():
        dbconsole.nine(surface, "zeile_gewaehlt", rect)
    else:
        hud.panel(surface, rect, screen.layout.scale, lit=True, dense=True)


def _generic(surface, screen, box, names):
    bx, by = box.origin
    x0 = bx + geom.GENERIC_X
    shield = box.box["replacement_type"] == geom.REPLACEMENT_SHIELD
    cols = geom.SHIELD_COLS if shield else geom.COMPUTER_COLS
    heads = [_t(surface, screen, names.h(sid), x0 + dx,
                by + geom.GENERIC_HEAD_Y, 0xC0, "value", "label",
                size=_head_px(screen))
             for sid, dx in cols]
    size = coldraw.font(screen.layout, "value")
    allrows = box.box["rows"]
    chosen = box.box["chosen"]
    for y, row, _field in box.rows():
        item = row["item"]
        # TRANSCRIPTION `unlocked_colour` (desbox.cpp:2380-2400, :2470-2490):
        # a row the engine has not unlocked is dull, the chosen one lit; the
        # dull colour is 55 % of the row's own, HD EXTENSION `fit_dim`
        idx = next((i for i, r in enumerate(allrows) if r is row), -1)
        ink = hudtext.colour("title" if idx == chosen and row["unlocked"]
                             else "value")[:3]
        if not row["unlocked"]:
            ink = tuple(int(c * 0.55) for c in ink)
        if _field is not None:
            # the row as its TEXT stands: the engine's field starts a little
            # below the line it is for (`Add_Generic_Replacement_Fields`)
            # the steel's bar is lower than the HUD's: 2 base px down,
            # so it stands round the words
            off = 2 if dbconsole.available() else 0
            fr = nd.rect(screen.layout, (_field.x, y - 5 + off, _field.x_end,
                                         y + geom.GENERIC_STEP - 6 + off))
            if idx == chosen and row["unlocked"]:
                # the lit row (the original's white one), as the weapon
                # picker's chosen row
                _lit(surface, screen, fr.inflate(-2, -2))
            elif row["unlocked"] and dbmock.hovered(fr):
                dbmock.hover_bar(surface, fr.inflate(-2, -2))
            dbmock.row_rule(surface, fr)
        if shield:
            name = names.part("shields", item) if item else \
                names.h(geom.NO_SHIELD)
            values = (str(row["cost"]), str(row["space"]))
        else:
            name = names.part("computers", item) if item else \
                names.h(geom.NO_COMPUTER)
            values = (f"+{row['extra']}" if item else "0", str(row["cost"]))
        _t(surface, screen, name, x0 + cols[0][1], y, 0xD0, colour=ink)
        # Centred under the column's header, as `Print_Integer_Centered_`
        # centres on the header's width (less the shield table's swapped
        # widths, desbox.cpp:2387/2398 — DEVIATION `centring_swap`).
        wy = nd.point(screen.layout, 0, y)[1]
        for head, value in zip(heads[1:], values):
            if head is not None:
                nd.blit_text(surface, screen.style, value, head.centerx, wy,
                             head.w * 2, size, ink, align="center")
    dbmock.track(surface, screen, box.scroll_buttons(),
                 max(0, box.box["first_row"]), 10, len(allrows))


def _weapon(surface, screen, box, names):
    bx, by = box.origin
    x0 = bx + geom.WEAPON_X
    rows = box.rows()
    art = sdart.load()
    if rows:
        head_y = rows[0][0] - geom.WEAPON_ROW_DY + geom.WEAPON_HEAD_DY
        for sid, dx, align in geom.WEAPON_HEADS:
            w = 0x50
            _t(surface, screen, names.h(sid), x0 + dx, head_y, w, "value",
               "label", align, size=_head_px(screen))
    chosen = box.box["chosen"]
    first = max(0, box.box["first_row"])
    cols = geom.WEAPON_COLS
    # THE CHOSEN ROW'S FRAME ends where the table's words end (the widest
    # note drawn), not at the row field's far edge
    cells = []
    for y, row, field in rows:
        wp = row["extra"]
        nm = names.h(geom.NO_WEAPON) if wp <= 0 else \
            f"{names.part('weapons', wp) or ''} (1)"
        cells += [(nm, _wpx(screen.layout, x0 + cols["name"], 0xA8)),
                  (row["text"], _wpx(screen.layout, x0 + cols["damage"] - 0x30,
                                     0x30))]
        if wp > 0:
            cells.append((names.weapon_note(wp),
                          _wpx(screen.layout, x0 + cols["note"], 0x120)))
    size = _table_size(screen, cells, min(
        (_row_h(screen, f) for _y, _r, f in rows), default=0))
    note_end = 0
    for y, row, field in rows:
        if row["extra"] > 0:
            note = names.weapon_note(row["extra"])
            if note:
                nx, ny = nd.point(screen.layout, x0 + cols["note"], y)
                wpx = nd.rect(screen.layout, (x0 + cols["note"], y,
                                              x0 + cols["note"] + 0x11F,
                                              y)).w
                shown = bqfit.ellipsize(screen.style, note, size, wpx)
                note_end = max(note_end, nx + screen.style.render_text(
                    shown, size, (255, 255, 255)).get_width())
    for k, (y, row, field) in enumerate(rows):
        weapon = row["extra"]
        role = "value" if row["unlocked"] or weapon <= 0 else "sub"
        rh = _row_h(screen, field)
        if field is not None:
            fr0 = nd.rect(screen.layout, _rect(field))
            if (row["unlocked"] or weapon <= 0) and first + k != chosen \
                    and dbmock.hovered(fr0):
                dbmock.hover_bar(surface, fr0.inflate(-2, -2))
            dbmock.row_rule(surface, fr0)
        if first + k == chosen and chosen > 0 and field is not None:
            fr = nd.rect(screen.layout, _rect(field))
            pad = max(4, fr.h // 4)
            if note_end:
                fr.w = max(8, min(fr.w, note_end + pad - fr.x))
            _lit(surface, screen, fr)
        if weapon <= 0:
            name = names.h(geom.NO_WEAPON)
        else:
            n = 1 if row["space"] > 0 and row["unlocked"] else 0
            name = f"{names.part('weapons', weapon) or ''} ({n})"
        _row(surface, screen, name, x0 + cols["name"], y, 0xA8, role,
             row_h=rh, size=size)
        _row(surface, screen, row["text"], x0 + cols["damage"], y, 0x30,
             role, "right", rh, size)
        for col in ("cost", "space"):
            _row(surface, screen, str(row[col]), x0 + cols[col], y, 0x20,
                 role, "right", rh, size)
        if weapon > 0:
            _row(surface, screen, names.weapon_note(weapon),
                 x0 + cols["note"], y, 0x120, "sub", row_h=rh, size=size)
    dbmock.track(surface, screen, box.scroll_buttons(), first, 10,
                 len(box.box["rows"]))
    _arc_box(surface, screen, box, art)
    _mods(surface, screen, box, names)
    for i, (f, status) in enumerate(zip(box.filter_fields(),
                                        box.box["filters"])):
        if f is None:
            continue
        # HD EXTENSION `designer_pictures`: the mod folder's button where
        # it has one, in the footprint of the original's own sprite
        sprite = art.label("filter", i, status)
        w = sprite.get_width() if sprite is not None else f.x_end - f.x
        if not dbpics.draw_filter(surface, screen.app.res, nd.rect(
                screen.layout, (f.x, f.y, f.x + w, f.y + 24)), i,
                status >= 1):
            _sprite(surface, screen, sprite, (f.x, f.y))


def _sprite(surface, screen, sprite, native_xy):
    if sprite is None:
        return
    x, y = nd.point(screen.layout, *native_xy)
    surface.blit(nd.magnified(sprite, screen.layout), (x, y))


def _arc_box(surface, screen, box, art):
    field = box.arc_box_field()
    if field is None:
        return
    bx = box.base.x
    b = field.y - geom.ARC_BOX_DY
    _inner_box(surface, screen, _rect(field))
    racks = box.rack_fields()
    ax, ay = bx + geom.ARC_PICT[0], b + geom.ARC_PICT[1]
    if racks:
        _dial(surface, screen, art, 4, ax, ay)
        for i in range(5):
            frame = 2 if box.box["rack"] == i else 1 if i < len(racks) else 0
            _pick_word(surface, screen, f"rack_{i}", frame,
                       bx + geom.RACK_TEXT[0],
                       b + geom.RACK_TEXT[1] + i * geom.RACK_STEP)
        return
    lit = lit_arc(box.box["arcs"])
    _dial(surface, screen, art, lit, ax, ay)
    for i in range(5):
        _pick_word(surface, screen, f"arc_{i}", 1 if i == lit else 0,
                   bx + geom.ARC_TEXT[0],
                   b + geom.ARC_TEXT[1] + i * geom.ARC_STEP)


def _pick_word(surface, screen, key, frame, native_x, native_y):
    """An arc or rack word in OrionLayer's own font where the original
    prints DESIGN.LBX's picture of it (HD EXTENSION `picker_words`): the
    chosen one lit, an offered one plain, one not offered dim — the
    original's three frames (2, 1, 0)."""
    from core.hud import system
    # HD EXTENSION `ui_r3`: the `body` role (the list was 24 px)
    _t(surface, screen, screen.word(key), native_x, native_y, 0x60, "value",
       {2: "title", 1: "value", 0: "sub"}[frame] if key.startswith("rack_")
       else "title" if frame else "value",
       size=system.font(screen.layout, "body"))


def _dial(surface, screen, art, arc, native_x, native_y):
    """The arc dial: the mod folder's compass lit for `arc` where it has
    one (HD EXTENSION `designer_pictures`), else the original's picture."""
    sprite = art.arc(arc)
    w, h = sprite.get_size() if sprite is not None else (83, 89)
    if not dbpics.draw_compass(surface, screen.app.res, nd.rect(
            screen.layout, (native_x, native_y, native_x + w,
                            native_y + h)), arc):
        _sprite(surface, screen, sprite, (native_x, native_y))


def lit_arc(arcs):
    """`Draw_Weapons_Arc_Box_`'s choice (desbox.cpp:1140-1152)."""
    for i in (1, 2, 3, 4):
        if arcs & geom.ARC_BITS[i]:
            return i
    return 0


def _mods(surface, screen, box, names):
    field = box.arc_box_field()
    if field is None:
        return
    bx = box.base.x
    b = field.y - geom.ARC_BOX_DY
    x1, y1, x2, y2 = geom.MOD_BOX
    # the two lower boxes end on one line: the arc box's own bottom (the
    # modification box was 3 px longer, `MOD_BOX`'s extent of the sprite)
    y2 = min(y2, field.y_end - b) if field.y_end > b + y1 else y2
    _inner_box(surface, screen, (bx + x1, b + y1, bx + x2, b + y2))
    # HD EXTENSION ui_fit: ONE size for every modification word, fitted to
    # the SHORTEST field (the words stood larger than their frames and ran
    # over the frame lines): the table role, cut down to the field's height
    # and to the longest word against its own width, centred in its field.
    items = list(box.mods())
    from core import textfit
    from core.hud import system
    if items:
        rh = min(nd.rect(screen.layout, _rect(f)).h for _i, f, _on in items)
        size = textfit.fit_height_size(
            screen.style, system.font(screen.layout, "table"),
            max(8, rh - 6))
        size = bqfit.common_size(
            screen.style,
            [(names.part("weapon_mods", i) or "",
              nd.rect(screen.layout, _rect(f)).w - 6)
             for i, f, _on in items],
            size, system.font(screen.layout, "compact"))
    for i, f, on in items:
        if on:
            # A modification switched on: lit like the chosen row (the
            # original draws its word in the lit frame, frame 2).
            _lit(surface, screen, nd.rect(screen.layout, _rect(f)))
        _row(surface, screen, names.part("weapon_mods", i), f.x, f.y,
             f.x_end - f.x, "title" if on else "value", "left", rh, size)


def _special(surface, screen, box, names):
    bx, by = box.origin
    for sid, dx in geom.SPECIAL_HEADS:
        _t(surface, screen, names.h(sid), bx + dx, by + geom.SPECIAL_HEAD_DY,
           0x70, "value", "label", size=_head_px(screen))
    cols = geom.SPECIAL_COLS
    rows = box.box["rows"]
    slot = box.box["slot"]
    cells = []
    for _y, row, _f in box.rows():
        it = row["item"]
        cells.append((names.part("specials", it) if it else
                      names.h(geom.NO_SPECIAL),
                      _wpx(screen.layout, bx + cols["name"], 0xA0)))
        if it:
            cells.append((names.description(it),
                          _wpx(screen.layout, bx + cols["description"],
                               0x130)))
    size = _table_size(screen, cells, min(
        (_row_h(screen, f) for _y, _r, f in box.rows()), default=0))
    for y, row, _field in box.rows():
        item = row["item"]
        name = names.part("specials", item) if item else \
            names.h(geom.NO_SPECIAL)
        rh = _row_h(screen, _field)
        # TRANSCRIPTION `fit_colour` (desbox.cpp:2800-2835): a row that does
        # not fit, or that a special in the design excludes, is dim
        fit = dbfit.fits(row, rows, box.design, slot)
        # the original's dull colour (`Font_Colors2(2, 'U', 'W')`) as 55 %
        # of the row's own
        role = "value" if fit else tuple(
            int(c * 0.55) for c in hudtext.colour("value")[:3])
        if _field is not None:
            fr = nd.rect(screen.layout, _rect(_field))
            if fit and dbmock.hovered(fr):
                dbmock.hover_bar(surface, fr.inflate(-2, -2))
            dbmock.row_rule(surface, fr)
        _row(surface, screen, name, bx + cols["name"], y, 0xA0, role,
             row_h=rh, size=size)
        for col in ("space", "cost"):
            _row(surface, screen, str(row[col]), bx + cols[col], y, 0x28,
                 role, align="right", row_h=rh, size=size)
        if item:
            _row(surface, screen, names.description(item),
                 bx + cols["description"], y, 0x130,
                 "sub" if fit else role, row_h=rh, size=size)
    dbmock.track(surface, screen, box.scroll_buttons(),
                 max(0, box.box["first_row"]), 10, len(rows))


def button_rect(layout, f):
    """HD EXTENSION `ui_r3`: CANCEL / ACCEPT are drawn AND hit 30 % wider
    than the engine's field (the 160 px field forced the words down to
    ~12 px; the room beside it is empty). Drawn rect = hit rect."""
    r = nd.rect(layout, _rect(f))
    return r.inflate(int(r.w * 0.30), 0)


def _buttons(surface, screen, box):
    # HD EXTENSION `ui_r3`: CANCEL and ACCEPT wear the `button` role at one
    # size in both languages (they were ~8-14 px, German smaller than
    # English); ACCEPT is the primary action, CANCEL stays quiet.
    placed = [(key, button_rect(screen.layout, f), f)
              for key, f in (("cancel", box.cancel), ("accept", box.accept()))
              if f is not None]
    size = buttonfit.group_size(screen.style, screen.layout,
                                [(r, screen.word(k), None)
                                 for k, r, _f in placed])
    for key, r, f in placed:
        state = "disabled" if f.field_type != geom.TYPE_BUTTON else \
            hud_hover.pointer_state(r)
        if dbconsole.available():
            dbconsole.button(surface, r, screen.word(key), state,
                             key == "accept")
        else:
            buttonfit.draw(surface, r, screen.layout, screen.style,
                           screen.word(key), size, state,
                           primary=(key == "accept"))
    for f in box.scroll_buttons():
        r = nd.rect(screen.layout, _rect(f))
        word = chr(f.hotkey) if 32 < f.hotkey < 127 else ""
        hud.small_button(surface, r, screen.layout.scale,
                         hud_hover.pointer_state(r), word,
                         style_renderer=screen.style)
