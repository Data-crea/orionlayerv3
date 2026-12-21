"""Drawing the build popup in the HUD style (decision 71).

Every text at the HD image of the position the original prints it at
(`bqwire`), the windows as the HUD's glass panels, the buttons as HUD
buttons. Marks — each in `layout.json` `marks`, the status document and
check 090q:

  TRANSCRIPTION  the lists in the game's order, a building row bright
                 while queued and dim otherwise (colbldg.cpp:753-769, `Draw_Buildings_List`), the
                 seven queue rows, the title, the summary's lines and their
                 numbers (BLDL: the engine's own `Draw_Cost_And_Time_Info_`
                 values)
  DEVIATION      `ship_row_dim` — narrowed by work order 208 B8: a design
                 LARGE or bigger is dimmed without a star base, star
                 fortress or battlestation, as the original does
                 (colbldg.cpp:714-721); `Colony_Can_Build_Product` is
                 transcribed too (work order 437, `design_cannot_build`, :726-729);
                 what `Auto_Design_Type` dims (:730-745) is not copied,
                 OMISSION `ship_row_special`
  TRANSCRIPTION  the selected product's picture in the grid room and its
                 information in the large box (work order 226 D, Data's
                 decision 3; `bqproduct`, `screens/colony/colroom`)
  DEVIATION      `button_words`, `hd_font` — the Leaders and Races rules
  DEVIATION      `one_edge` (work order 226 D): a list column is its shell
                 panel — the original's inner box round the list is not
                 drawn again inside it — and the picture, summary and
                 description boxes are cells of the middle panel (the
                 shell's field), not panels in a panel; the lists' words
                 stand at the shell's inset from the panel's inner line
  OMISSION       `delete_hint` — the "delete %s" the original prints over
                 its own pointer's queue row
  TRANSCRIPTION  the two modes (work order 228, Data's decision 3): while
                 DESIGN's mode is on every design row is bright and the
                 design under the pointer blinks (colbldg.cpp:722-725), and
                 the button that set a mode (DESIGN, REPEAT BUILD) is
                 "selected" (decision 92) until the mode ends
  OMISSION       `mode_pointer` — the original's mode shows as its pointer
                 picture (17 for DESIGN, 16 for REPEAT, colbldg.cpp:21-22);
                 HD has one pointer drawing (`core/cursor.py`)
"""
import pygame

from core import buttonfit, fontscale, prodname
from core.hud import system
from core.hestrings import printf
from core.hud import blocks as hud
from core.hud import hover as hud_hover
from core.hud import text as hudtext
from screens.colony.coldraw import font, text
from core import nativedraw as nd

from . import bqcolour as col
from . import bqfit
from . import bqgrid
from . import bqlist
from . import bqmiddle
from . import bqwire as w

E_TITLE, E_COST, E_MAINT, E_TIME, E_TURNS = 210, 242, 367, 211, 544


def draw(surface, screen, view, state, names, hover):
    # The shell's three panels (work order 225), then the original's boxes
    # inside them. The title stands on the plate now (`screen._title`).
    astra = bool(screen.ASTRA_AUTO and screen._astra_frame())
    _astra_colours(astra)
    for name in ("left_panel", "middle_panel", "right_panel"):
        r = screen.box_screen_rect(name)
        if r is not None:
            if screen.ASTRA_AUTO and screen._astra_frame():
                from core import shellconsole      # ASTRA EXTENSION
                shellconsole.glass(surface, r)
            else:
                hud.panel(surface, r, screen.ref_layout.scale)
    # ONE EDGE PER GROUP (DEVIATION `one_edge`): the two lists are their
    # panels; the middle panel's boxes are its cells. The queue's rows are
    # fields of their own (`_queue`).
    for box in (w.PICTURE_BOX, w.SUMMARY_BOX, w.DESCRIPTION_BOX):
        if astra:
            from core import shellconsole          # ASTRA EXTENSION
            shellconsole.glass(surface, nd.rect(screen.layout, box))
            continue
        hud.field(surface, nd.rect(screen.layout, box), screen.layout.scale)
    product = hover if hover is not None else view.items[0]
    _picture(surface, screen, view, state, names, product)
    _lists(surface, screen, view, state, names, hover)
    _queue(surface, screen, view, state, names)
    bqmiddle.queue_heading(surface, screen, view, queue_row)
    _summary(surface, screen, view, state, names, hover)
    _description(surface, screen, view, state, product)
    _buttons(surface, screen, state, view)


#: ASTRA EXTENSION: under Astra's frame the words wear the other screens'
#: blue-white inks (Data's November mockup was orange and gold).
_ASTRA = dict(TITLE=(165, 234, 255), SELECTED=(103, 214, 236),
              INFO=(150, 215, 235), LABEL=(150, 185, 205),
              VALUE=(240, 244, 248), ITEM=(214, 226, 236),
              ROW=(222, 232, 240), QUEUE=(228, 236, 243), RULE=(70, 110, 140))
_ORIGINAL = {k: getattr(col, k) for k in _ASTRA}


def _astra_colours(on):
    for k, v in (_ASTRA if on else _ORIGINAL).items():
        setattr(col, k, v)


def _title(surface, screen, view, names):
    fmt = screen.e(E_TITLE)
    name = names.planet_name(view.colony)
    if fmt:
        x, y, width, h = w.TITLE
        # `printf`, never `%`: a template without the `%s` (a mod's, a
        # language's) must not raise in a render (decision 37; work order
        # 182 found it with the committed stand-in strings).
        text(surface, screen, printf(fmt, name), x + width // 2, y, width,
             "value", "title", align="center")


#: `BUILDING_STAR_BASE`, `_STAR_FORTRESS`, `_BATTLESTATION`
#: (orion2_consts.h:21, :53-54) and `SHIP_SIZE_LARGE` (:512).
BASES, SHIP_SIZE_LARGE = (40, 41, 8), 2


def design_needs_base(view, state, product):
    """TRANSCRIBED (work order 208 B8): a design row is dimmed when the
    colony has no star base, star fortress or battlestation and the design
    is LARGE or bigger (colbldg.cpp:714-721, `Draw_Militarys_List`). The
    third dim, `Colony_Can_Build_Product`, is `design_cannot_build`; the
    special ships' dimming by `Auto_Design_Type` (colbldg.cpp:730-745) is
    not transcribed — OMISSION `ship_row_special`."""
    from core import prodname
    from core.structs import player as player_struct
    if prodname.kind(product) != prodname.KIND_SHIP_DESIGN or \
            getattr(view, "colony", None) is None:
        return False
    raws = getattr(state, "player_raw", None) or []
    me = getattr(state, "player_num", 0) or 0
    if not 0 <= me < len(raws):
        return False
    size = player_struct.design_size(player_struct.parse(raws[me]),
                                     prodname.SHIP_DESIGN_BASE - product)
    built = list(view.colony.buildings)
    has_base = any(0 <= b < len(built) and built[b] for b in BASES)
    return size is not None and size >= SHIP_SIZE_LARGE and not has_base


def design_cannot_build(view, state, product):
    """TRANSCRIBED (work order 437, F4): the third dim of a design row,
    `!Colony_Can_Build_Product` (colbldg.cpp:726-729), off the wire by
    `core.shipbuildrule.can_build` — the owner's range, speed and tech,
    the design's type and size, the colony's bases and barracks. False
    where the record cannot say. OMISSION
    `config_minimum_orbital_base_ship_class`: the engine's config value
    is the default here (see the module)."""
    from core import prodname, shipbuildrule
    from core.structs import player as player_struct
    from core.structs import ship as ship_struct
    if prodname.kind(product) != prodname.KIND_SHIP_DESIGN or \
            getattr(view, "colony", None) is None or state is None:
        return False
    raws = getattr(state, "player_raw", None) or []
    me = getattr(state, "player_num", 0) or 0
    if not 0 <= me < len(raws):
        return False
    owner = player_struct.parse(raws[me])
    raw = player_struct.design_raw(owner, prodname.SHIP_DESIGN_BASE - product)
    if raw is None:
        return False
    design = ship_struct.from_design(raw)
    return shipbuildrule.can_build(
        owner, list(view.colony.buildings), design.ship_type,
        design.size) is False


def design_blinks_dim(ticks):
    """`ERIC::Global_Cycler_(30, 2)` (eric.cpp:98-102): the half of the
    blink in which DESIGN's mode draws the design under the pointer dim
    (colbldg.cpp:722-725) — every other 30 ms of the clock."""
    return (int(ticks) // 30) % 2 != 0


def row_bright(view, state, product, building, hover, ticks):
    """Whether a list row is drawn bright. A building row while queued
    (colbldg.cpp:753-769, `Build_List_Product_Colors`). A ship row unless a design needs a base
    (`design_needs_base`, `design_cannot_build`); while DESIGN's mode is on
    (`_field_mode` 1) nothing is dimmed by those rules, and the design
    under the pointer blinks (colbldg.cpp:712-729)."""
    if building:
        return view.queued(product)
    if getattr(view, "field_mode", w.MODE_NONE) == w.MODE_DESIGN:
        return not (product == hover and
                    prodname.kind(product) == prodname.KIND_SHIP_DESIGN and
                    design_blinks_dim(ticks))
    return not (design_needs_base(view, state, product) or
                design_cannot_build(view, state, product))


def _lists(surface, screen, view, state, names, hover=None):
    """The two lists as the mockup draws them (`bqlist`, HD EXTENSION
    `build_lists_mockup`, work order 432)."""
    ticks = pygame.time.get_ticks()
    screen.remember_height(surface.get_height())
    from screens.colony import colroom
    from . import bqproduct
    climate, bg, race = _world(view, state)

    def spec_of(product):
        pic, ship = _ship_parts(view, state, product)
        return bqproduct.picture(product, race, pic, ship)
    bqlist.draw(surface, screen, view, state, names, hover,
                screen.list_geometry(),
                lambda product, building: row_bright(
                    view, state, product, building, hover, ticks),
                bqlist.Context(spec_of, (climate, bg),
                               colroom.owner_colour(
                                   state, getattr(state, "player_num", 0)
                                   or 0), screen.app, state))


def _world(view, state):
    """(climate, ground type, race) the popup's pictures are drawn in."""
    from core.structs import planet as planet_struct
    from core.structs import player as player_struct
    col = view.colony
    pls = getattr(state, "planets_raw", None) or []
    bg = planet_struct.parse(pls[col.planet]).climate_bg_type \
        if 0 <= col.planet < len(pls) else 0
    raws = getattr(state, "player_raw", None) or []
    me = getattr(state, "player_num", 0) or 0
    race = player_struct.parse(raws[me]).race if 0 <= me < len(raws) else 0
    return int(col.climate), int(bg), int(race)


def _ship_parts(view, state, product):
    """(design picture, queued ship view) for a ship product, else Nones."""
    from core.structs import player as player_struct
    from core.structs import ship as ship_struct
    from screens.refit import refwords
    kind = prodname.kind(product)
    raws = getattr(state, "player_raw", None) or []
    me = getattr(state, "player_num", 0) or 0
    if kind == prodname.KIND_SHIP_DESIGN and 0 <= me < len(raws):
        d = refwords.design_view(player_struct.parse(raws[me]),
                                 prodname.SHIP_DESIGN_BASE - product)
        return d.picture_num, d
    if kind == prodname.KIND_QUEUED_SHIP:
        ships = getattr(state, "ships_raw", None) or []
        i = prodname.QUEUED_SHIP_BASE - product
        if 0 <= i < len(ships):
            return None, ship_struct.parse(ships[i])
    return None, None


def _picture(surface, screen, view, state, names, product):
    """The picture box: the grid room with the product in it, at a whole
    step (`colroom`), or the word the original centres there."""
    from screens.colony import colroom
    from . import bqproduct
    if product in (w.NONE, w.SEPARATOR, None):
        return
    box = nd.rect(screen.layout, w.PICTURE_BOX)
    inner = box.inflate(-2, -2)
    climate, bg, race = _world(view, state)
    pic, ship = _ship_parts(view, state, product)
    spec = bqproduct.picture(product, race, pic, ship)
    owner = getattr(ship, "previous_owner", None)
    if owner is None:
        owner = getattr(state, "player_num", 0) or 0
    colour = colroom.owner_colour(state, owner)
    if bqgrid.draw(surface, screen.app.res, inner):
        # HD EXTENSION `build_grid_room`: Data's grid, the product alone
        # stood in it
        colroom.draw_product(surface, inner, spec or ("room",), climate, bg,
                             colour=colour, app=screen.app)
    else:
        colroom.draw(surface, inner, spec or ("room",), climate, bg,
                     colour=colour, app=screen.app)
    if spec is None:
        word = (screen.e(bqproduct.WORD_IN_BOX[product])
                if product in bqproduct.WORD_IN_BOX
                else names.product(product, state)[0])
        cx, cy = nd.point(screen.layout, *colroom.CENTRE)
        nd.blit_text(surface, screen.style, word, cx, cy, inner.w,
                     font(screen.layout, "value"), hudtext.colour("value"),
                     align="center")


def _description(surface, screen, view, state, product):
    """The large box: the product's help record or setting description,
    or a design's table, wrapped to the box in the shell's text.

    HD EXTENSION `build_colours` (Data's mockup): a design's table has its
    labels in orange over white values, its section heads in orange and its
    weapons and specials in light grey, two to a line; a help text is white."""
    from core import helpformat
    from core.hud import shell
    from core.textfit import wrap_text
    from . import bqproduct
    if product in (w.NONE, w.SEPARATOR, None):
        return
    box = nd.rect(screen.layout, w.DESCRIPTION_BOX)
    # HD EXTENSION `ui_fit`: the `body` role (was 11 native px scaled, 28 px
    # at 1440); a line's height grows with the text-size factor, so the pitch
    # does too
    size = system.font(screen.layout, "body")
    pitch = int(size * ROW_PITCH * max(1.0, fontscale.factor()))
    # the table's margin: 2.5 % of the box's width at the sides, half a line
    # at the top (Data's mockup: the words do not touch the box's edge)
    pad_x = max(shell.inset(screen.ref_layout), int(box.w * PAD_X))
    pad_y = max(shell.inset(screen.ref_layout), size // 2)
    inner = box.inflate(-2 * pad_x, -2 * pad_y)
    _pic, ship = _ship_parts(view, state, product)
    if ship is not None:
        from screens.refit import refwords
        _design_table(surface, screen, inner, size, pitch,
                      refwords.design_lines(ship, screen.e, screen.parts()))
        return
    bqmiddle.scene(surface, screen, box)
    lines = []
    got = bqproduct.text(product, getattr(screen, "helptext", None),
                         screen.maintext())
    if got is not None:
        for ln in helpformat.parse(got[1] or ""):
            lines.extend(wrap_text(screen.style, ln.plain(), size,
                                   inner.w) or [""])
    y = inner.y
    for ln in lines:
        if y + pitch > inner.bottom:
            break
        nd.blit_text(surface, screen.style, ln, inner.x, y, inner.w, size,
                     col.VALUE)
        y += pitch


#: Where a table's value and its second item column start, of the box's
#: width (the mockup: 35 % and 50 %), and the indent of the items.
VALUE_AT, SECOND_AT, ITEM_INDENT = 0.37, 0.50, 0.025
#: A row's pitch in line heights, the margin at the sides in box widths, and
#: the extra gap before a section head in rows (measured off the mockup:
#: rows 27.5 px, head gap 10-13 px, margin 20 px of 780).
ROW_PITCH, PAD_X, HEAD_GAP = 1.4, 0.025, 0.42


def _design_table(surface, screen, inner, size, pitch, rows):
    """`refwords.design_lines`' rows: (label, value) pairs first, then
    (head,) rows (the format ends in a colon) each followed by item rows
    of one or two words.

    HD EXTENSION `ui_fit`: ONE size for every cell of the table, chosen from
    the longest against ITS column (labels, values, both item columns), the
    first item column ending where the second begins (the two columns of
    weapons overlapped in German); the labels in the system's
    `text_secondary`; below `compact` a word is cut with an ellipsis."""
    st = screen.style
    gap = max(6, size // 2)
    col1 = int(inner.w * (SECOND_AT - ITEM_INDENT)) - gap
    cells, heads = [], False
    for row in rows:
        if len(row) == 1 and row[0].endswith(":"):
            heads = True
            cells.append((row[0], inner.w))
        elif heads or len(row) == 1:
            for i, word in enumerate(row):
                cells.append((word, col1 if i == 0 and len(row) > 1 else
                              inner.w - int(inner.w * (
                                  ITEM_INDENT if i == 0 else SECOND_AT))))
        else:
            label, value = row
            cells.append((label, int(inner.w * VALUE_AT) - gap))
            cells.append((value, inner.w - (int(inner.w * VALUE_AT)
                                            if label else 0)))
    size = bqfit.common_size(st, cells, size,
                             system.font(screen.layout, "compact"))
    label_ink = system.colour("text_secondary")
    y = inner.y
    heads = False
    for row in rows:
        if y + pitch > inner.bottom:
            break
        if len(row) == 1 and row[0].endswith(":"):     # a section head
            heads = True
            if y > inner.y:
                y += int(pitch * HEAD_GAP)
            if y + pitch > inner.bottom:
                break
            bqfit.draw(surface, st, row[0], inner.x, y, inner.w, size,
                       label_ink)
        elif heads or len(row) == 1:            # one or two items
            for i, word in enumerate(row):
                at = inner.x + int(inner.w * (ITEM_INDENT if i == 0
                                              else SECOND_AT))
                end = at + col1 if i == 0 and len(row) > 1 else inner.right
                bqfit.draw(surface, st, word, at, y, end - at, size,
                           col.ITEM)
        else:                                   # label and value
            label, value = row
            if label:
                bqfit.draw(surface, st, label, inner.x, y,
                           int(inner.w * VALUE_AT) - gap, size, label_ink)
            at = inner.x + int(inner.w * VALUE_AT) if label else inner.x
            bqfit.draw(surface, st, value, at, y, inner.right - at, size,
                       col.VALUE)
        y += pitch


#: The queue's rows as the game lays its fields out (colbldg.cpp, the
#: seven type-7 fields at 207, 329 + 20 i — (458, 350 + 20 i), read off the
#: live list in work order 223): one row's field where the list has none.
QUEUE_ROW = (207, 329, 458, 350)


def queue_row(view, i):
    """Row i's native rect: the live field's, else the game's pattern;
    one px short at top and bottom, so the rows stand apart (the fields
    overlap by a px)."""
    if i < len(view.queue):
        f = view.queue[i]
        x0, y0, x1, y1 = f.x, f.y, f.x_end, f.y_end
    else:
        x0, y0, x1, y1 = QUEUE_ROW
        y0, y1 = y0 + i * w.QUEUE_PITCH, y1 + i * w.QUEUE_PITCH
    return (x0, y0 + 1, x1, y1 - 1)


def _queue(surface, screen, view, state, names):
    """The seven queue rows — the original's striped rows — as the shared
    field (work order 223), the row being edited 'on'."""
    active = view.active_queue_row()
    items = list(view.items[:7]) + [w.NONE] * (7 - len(view.items[:7]))
    # HD EXTENSION `ui_fit`: the entries wear the `body` role, ONE size for
    # all seven (chosen from the longest name), never one per row
    qx, qy = nd.point(screen.layout, w.QUEUE_TEXT_X - w.QUEUE_W // 2, 0)
    qw = nd.rect(screen.layout, (w.QUEUE_TEXT_X - w.QUEUE_W // 2, 0,
                                 w.QUEUE_TEXT_X + w.QUEUE_W // 2, 0)).w
    qsize = bqfit.common_size(
        screen.style, [(names.product(p, state)[0], qw) for p in items
                       if p != w.NONE],
        system.font(screen.layout, "body"),
        system.font(screen.layout, "compact"))
    for i, product in enumerate(items):
        row = nd.rect(screen.layout, queue_row(view, i))
        if product == w.NONE:
            # HD EXTENSION `ui_r3`: an EMPTY queue row is a quiet outline in
            # the system's disabled colour, not a full field: six heavy
            # empty boxes under one filled row outweighed the content
            pygame.draw.rect(surface, system.colour("disabled"),
                             row, width=1, border_radius=3)
        else:
            hud.field(surface, row, screen.layout.scale,
                      on=(i == active and i < len(view.queue)))
        name, _st = names.product(product, state) if product != w.NONE \
            else ("", "ok")
        y = w.QUEUE_TEXT_Y + i * w.QUEUE_PITCH
        px, py = nd.point(screen.layout, w.QUEUE_TEXT_X, y)
        bqfit.draw(surface, screen.style, name, px, py, qw, qsize, col.QUEUE,
                   align="center")


def _summary(surface, screen, view, state, names, hover):
    """`Draw_Current_Selection_` (colbldg.cpp:822-986): the item under HD's
    pointer, else the queue's first; its name, then the numbers
    (`bqmiddle`)."""
    product = hover if hover is not None else view.items[0]
    if product in (w.NONE, w.SEPARATOR, None):
        return
    bqmiddle.summary(surface, screen, view, state, names, product)


#: The buttons that set a mode, and the `field_mode` each sets.
MODE_BUTTONS = {"design": w.MODE_DESIGN, "repeat": w.MODE_REPEAT}


def _buttons(surface, screen, state, view):
    fields = getattr(state, "fields", None)
    # HD EXTENSION `ui_r3`: the six buttons wear the `button` role at ONE
    # size (it was each button's own, 10-14 px, and German ABBRECHEN /
    # UMRUESTEN smaller than WIEDERHOLEN); OK is the primary action, CANCEL
    # stays quiet.
    placed = []
    for key, ident in (("cancel", w.CANCEL), ("ok", w.OK),
                       ("refit", w.REFIT), ("design", w.DESIGN),
                       ("repeat", w.REPEAT), ("auto", w.AUTO_BUILD)):
        f = w.live_field(fields, ident)
        if f is not None:
            placed.append((key, nd.rect(screen.layout,
                                        (f.x, f.y, f.x_end, f.y_end))))
    size = buttonfit.group_size(
        screen.style, screen.layout,
        [(r, screen.word(k), bqmiddle.BUTTONS.get(k)) for k, r in placed])
    astra = bool(screen.ASTRA_AUTO and screen._astra_frame())
    for key, r in placed:
        icon = bqmiddle.BUTTONS.get(key)
        if astra:
            # ASTRA EXTENSION: the silver caps of the other screens
            from core import shellconsole
            lit = view.auto_building != 0 if key == "auto" else (
                key in MODE_BUTTONS and MODE_BUTTONS[key] ==
                getattr(view, "field_mode", w.MODE_NONE))
            if shellconsole.cap(surface, r, screen.word(key).upper(),
                                hud_hover.pointer_state(
                                    r, "active" if lit else "normal"),
                                key == "ok"):
                continue
        if key == "auto":
            # A TOGGLE inside a panel: rectangular, "selected" while on
            # (work order 225, decisions 88 and 92).
            lit = view.auto_building != 0
            buttonfit.draw_small(surface, r, screen.layout, screen.style,
                                 screen.word(key), size,
                                 hud_hover.pointer_state(
                                     r, "active" if lit else "normal"),
                                 icon=icon)
            continue
        # A mode's button is "selected" while its mode is on (work order
        # 228, Data's decision 3; decision 92) — the original shows the
        # mode by its pointer picture only (OMISSION `mode_pointer`).
        on = key in MODE_BUTTONS and \
            MODE_BUTTONS[key] == getattr(view, "field_mode", w.MODE_NONE)
        buttonfit.draw(surface, r, screen.layout, screen.style,
                       screen.word(key), size,
                       hud_hover.pointer_state(r, "active" if on else "normal"),
                       primary=(key == "ok"), icon=icon)