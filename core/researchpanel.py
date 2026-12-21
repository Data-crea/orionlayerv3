"""Drawing the research panel — the eight categories, their rows, the hover.

One implementation for both modes (work order 165 part B). Everything
is positioned through the `Geometry` the caller hands in, so the panel
that is 81 px further left is the same code with a different origin —
which is what `TECH::_Tech_Select_(changing_tech)` itself is.

DRAWING AND HIT-TESTING CANNOT DISAGREE: the screen resolves a click
back to a native pixel and tests it against `Entry.row_rect`, which is
the rectangle this module draws in (decision 5).

That guarantees agreement and NOT correctness — the stacked colony
figures agreed with themselves through 165 of 210 missed clicks
(decision 5's own amendment). So the smoke check for these screens
asserts against the DRAWN PIXELS, as work order 128 D did for the
Planets list: it renders, then picks the visible centre of each row and
requires the hit test to name that row.

THE ORIGINAL SQUEEZES, HD SHRINKS. `BILL::Squeeze_Print_`
(tech.cpp:700, :735) compresses the glyphs of a name to fit its width
rather than clipping it. An HD font cannot be squeezed, so the size
comes down until the string fits — the same intent, and the nearest
thing available. DEVIATION, in each screen's marked list.
"""
import contextlib

import pygame

from core.hud import blocks as hud
from core.hud import glyphs
from core.hud import style as hudstyle

from core import colourstate
from core import lang
from core import palette
from core import researchart
from core import researchband
from core import researchlist
from core import nativeview as geom_mod

#: The smallest the shrink may go before it gives up and clips.
MIN_FONT = 8

#: THE SECOND COLOUR, and which mode can reach it.
#:
#: The original has `TECH::_tech_color[0]` and `[2]`, and uses `[2]`
#: for the field the player is ALREADY researching and for its chosen
#: application (tech.cpp:686-696). In SELECT mode that is unreachable:
#: `Tech_Select_` zeroes `current_research_field` before the list is
#: built (tech.cpp:104-105), so nothing on the panel is the current
#: one and every row is drawn in the first colour. In CHANGE mode it
#: is the point — the field you are on is offered, and it is marked.
#:
#: Written down rather than discovered later: while only select mode
#: existed this module drew one colour and said the second was "not
#: missing, it has nothing to mark". Change mode is what gives it
#: something, and `current=(0, 0)` is how select mode keeps saying so.
#:
#: The palette section stays `research_select` for both, because there
#: is one panel and the original has one colour table for it; a second
#: section would be a second set of numbers to keep equal.
CURRENT = "field_current", "row_current"


def col(key, default):
    return palette.col("research_select", key, default)


def _ink(_r, _g, _b, r, g, b):
    """The soft ink: Data found the pure-white text too hard on the
    pictures (15 November 2026). The first three are the old values."""
    return (r, g, b)


#: THE INNER BOXES ARE DRAWN, NOT WORN — work order 166 part C, Data's
#: verdict on the live panel: the `inner_panel` ARTWORK does not fit
#: them. They are drawn the way `screens/planets/` draws its boxes, out
#: of the same two colours and through the same helper, so the two
#: screens read as one system rather than as two takes on it:
#:
#:   the fill     `colony_summary.panel_background`, which is what
#:                `planetdraw.PANEL_BG` fills its five windows with
#:   the outline  `panel.thin_border` through `Style.draw_plate`, the
#:                rounded 1 px plate of decision 51 — `planetdraw`
#:                draws its headings, controls and status with the
#:                same call
#:
#: Both are read from the section that owns them rather than copied
#: into this screen's own, because a second copy of a colour is the
#: copy that goes stale.
#: The margin between a box's edge and the content inside it, in the
#: original's own pixels. OURS, so Data's (decision 53): the original
#: paints its panels into the TECHSEL art and there is no edge to
#: transcribe.
#:
#: **2, AND THE UPPER BOUND IS WHAT SETS IT.** Entry 0's rows end at
#: native x 313 and entry 1 begins at 322 — a gap of 9 — so the two
#: margins and the space between the columns come out of those 9 px
#: together. 166 took 4, which leaves 1 px between the columns: legal,
#: and on screen the two boxes read as one wide box with a seam. Data's
#: Nachtrag to 166 asks for a VISIBLE gap and names the default —
#: less margin around the content rather than a wider box — so 2 it is,
#: and the columns stand 5 native px apart.
#:
#: It buys the button its clearance in the same move: change mode's
#: exit sits at `y = 452` (`EXIT_BUTTON_Y`, tech.cpp:198-200) and the
#: bottom row of boxes ended at 450 with a margin of 4. At 2 it ends at
#: 448, and CANCEL has 4 px of its own.
#:
#: Both bounds are asserted rather than trusted, in
#: `080k_core_the_research_text_fits_its_box` — with the text still
#: inside its box, which is the floor the margin cannot fall through.
BOX_MARGIN = 2

#: The box's fill is the HUD panel's since decision 71 (work order 169):
#: `draw_box` draws a HUD panel, and what lies inside it is this.
from core.hud import style as _hudstyle
from core.hud import system as _system
BOX_FILL = _hudstyle.get().colour("panel.fill")
BOX_OUTLINE = palette.col("panel", "thin_border", (55, 65, 85))


#: One set of relative positions for all eight cards (native px, from the
#: card's drawn left/top edge, `BOX_MARGIN` out from the entry origin):
#: the name and category stand NAME_PAD in, the rows ROW_INDENT in, the
#: cost ends NAME_PAD short of the right edge; the rows are pushed
#: ROW_SHIFT down to clear the name's new top gap, and the card grows
#: BOX_FOOT at its foot to hold them. Drawing only: the click rectangles
#: stay the transcribed ones.
NAME_PAD = 8
#: The opaque ground under the whole panel (see `render_content`).
GROUND = (9, 13, 18)
#: The option rows are one step smaller and lighter in stroke than the
#: technology names (half `BOLD`: one device px, where the names take two
#: at 4K), so the names stand out over them.
ROW_FONT = 18      # HD EXTENSION ui_final: +12 % (int px: 17 would be +6 %) over the system `secondary` 16 (px at 1080p); check 080k holds the band centring at it
#: HD EXTENSION ui_polish: the decision's words stand larger -- the
#: technology rows stay 14 (Data's band-centring rule, check 080k, fails at 15 and 16), the field name 19 -> 21, the cost
#: 14 -> 17 and in the lit cost colour, the category label stays 14.
NAME_FONT = _system.font_px("section")
COST_FONT = _system.font_px("secondary")
#: HD EXTENSION ui_system: the category's heading takes the `secondary` role
#: (it was 14: a small caption); the technology rows are `secondary` too, but
#: lighter in stroke and indented under a heavier `section` field name, which
#: is how a FIELD reads apart from a single TECHNOLOGY.
CAT_FONT = _system.font_px("secondary")
ROW_BOLD = 0.2
ROW_INDENT = 18
ROW_SHIFT = 2
ROW_PITCH_PLUS = 1      # native px added per row to the 15 px pitch
BOX_FOOT = 2
CAT_DY = 8
#: The dark shadow under a word: offset in device px, and its opacity.
SHADOW_ALPHA = 130


def name_anchor(entry):
    x, y, w = entry.field_name_anchor()
    return (entry.x - BOX_MARGIN + NAME_PAD, y - BOX_MARGIN + NAME_PAD,
            researchlist.ROW_X_SPAN - 2 * NAME_PAD + BOX_MARGIN)


def label_anchor(entry, row):
    x, y, w = entry.app_label_anchor(row)
    return (entry.x - BOX_MARGIN + ROW_INDENT,
            y + ROW_SHIFT + row * ROW_PITCH_PLUS,
            researchlist.ROW_X_SPAN - NAME_PAD - ROW_INDENT + BOX_MARGIN)


def panel_box(entry):
    """The card as drawn: the entry's box, a little longer at the foot."""
    x1, y1, x2, y2 = entry.panel_box(BOX_MARGIN)
    return (x1, y1, x2, y2 + BOX_FOOT)


#: How much heavier the letters are drawn, in device px per scale unit:
#: the display font's strokes are thin against a picture, so each word is
#: laid down again one step right and down (a synthetic bold that keeps
#: `render_text`'s per-character fallback).
BOLD = 0.4


def _bolden(surf, b):
    if not b:
        return surf
    out = pygame.Surface((surf.get_width() + b, surf.get_height() + b),
                         pygame.SRCALPHA)
    for dx, dy in ((0, 0), (b, 0), (0, b), (b, b)):
        out.blit(surf, (dx, dy))
    return out


def _drawn_span(style, size, scale, bold):
    """(top, bottom) of the capitals as `shadowed` draws them, relative
    to the label's anchor.

    HD EXTENSION ui_polish3: measured off the drawing (decision 5), not
    corrected by a formula. The outline's offset and the heavier stroke
    move the ink by amounts that round differently at every size; the
    old `_ink_drop` rounded half a pixel the wrong way, which broke the
    band's centring (check 080k) at row font 16.
    """
    box = shadowed(style, researchband.REFERENCE, size, (255, 255, 255),
                   scale, bold).get_bounding_rect()
    return box.top, box.bottom


def shadowed(style, text, size, color, scale, bold=BOLD):
    """`text` in a heavier stroke, with a thin dark outline and a soft
    shadow one device px down-right."""
    b = int(round(scale * bold)) if bold else 0
    b = max(1, b) if bold else 0
    surf = _bolden(style.render_text(text, size, color), b)
    shade = _bolden(style.render_text(text, size, (0, 0, 0)), b)
    shade.set_alpha(SHADOW_ALPHA)
    d = max(1, int(round(scale)))
    o = max(1, d // 2)
    out = pygame.Surface((surf.get_width() + d + o, surf.get_height() + d + o),
                         pygame.SRCALPHA)
    out.blit(shade, (d + o, d + o))
    for dx in (0, o, 2 * o):
        for dy in (0, o, 2 * o):
            if (dx, dy) != (o, o):
                out.blit(shade, (dx, dy))
    out.blit(surf, (o, o))
    return out


def draw_box(surface, layout, style, native_rect, popup=False):
    """One box of the panel: a fill and a rounded outline, in code.

    `native_rect` is a 640x480 rectangle — an entry's block or the list
    popup's window. Nothing here is a transcription: the original wears
    TECHSEL artwork in these places and HD has none of it, so the box
    is the tree's own panel look. DEVIATION, `inner_boxes_drawn`.
    """
    rect = pygame.Rect(*geom_mod.window_rect(native_rect, layout))
    # A HUD PANEL since decision 71 (work order 169): the tree's panel
    # look is the HUD's now, and this box is still that look.
    # `popup`: a dialog over the panel (the list popup) wears the HUD
    # popup block, lit, as every dialog does.
    if popup:
        hud.popup(surface, rect, layout.scale)
    else:
        from core import popupkit          # ASTRA EXTENSION: inside the steel
        if popupkit.armed() and popupkit.glass(surface, rect):   # window: sunk glass
            return rect
        # DENSE glass (work order 174): a research list's words dominate.
        hud.panel(surface, rect, layout.scale, dense=True)
    return rect


def _fit(style, text, max_w, size):
    """The largest size at or below `size` whose render fits `max_w`."""
    while size > MIN_FONT:
        if style.get_font(size).size(text)[0] <= max_w:
            return size
        size -= 1
    return MIN_FONT


def _game(engine=True):
    """The scope a game name is measured and drawn in: verbatim, so a field,
    application or category name that equals an HD word is not translated
    alone (WO 408). `engine` False is HD's own word (the placeholder)."""
    return lang.verbatim() if engine else contextlib.nullcontext()


def _blit_text(surface, style, text, pos, max_w, size, color, scale=None,
               bold=BOLD, engine=True):
    """One name, shrunk to fit, through Style.render_text (decision 30).

    Every string here can carry game data — a field name, an
    application name, a cost — so none of them goes through a bare
    `font.render`: `render_text` is what falls back per character on a
    glyph the display font cannot draw.
    """
    if not text:
        return None
    with _game(engine):
        size = _fit(style, text, max_w, size)
        surf = (style.render_text(text, size, color) if scale is None
                else shadowed(style, text, size, color, scale, bold))
    surface.blit(surf, pos)
    return surf


def marks_every_row(field, creative):
    """Whether EVERY application of the current field is marked.

    `Display_Entry_Text_` (tech.cpp:661-666): a Creative player gets
    every application of the field being researched, and so does any
    player researching one of the six `_starting_tech_field_ids`
    (techdata.cpp:548 — the same six the function tests inline). In
    both cases the original marks all of the entry's rows, not one.

    TRAIT_UNCREATIVE is NOT tested here, and its absence is the
    transcription: it changes what the player GETS, not what is
    marked, so an Uncreative player's entry is coloured like any other
    player's.
    """
    return bool(creative) or field in researchlist.ALL_APPLICATIONS_FIELDS


def marks_row(names, app, current_app):
    """Whether the original marks THIS row when only one is marked.

    **THE ORIGINAL COMPARES NAMES, NOT IDS** —
    `strcasecmp(item->app_names[i],
    _technology_applications[cur_app].name)`, tech.cpp:697-700 — so two
    applications that share a name are both marked. Transcribed; where
    the names are distinct it is the id comparison this was, and where
    a name is missing it falls back to the id rather than marking
    nothing.
    """
    if not current_app or not app:
        return False
    if names is None:
        return app == current_app
    mine, theirs = (names.application_name(app),
                    names.application_name(current_app))
    if not mine or not theirs:
        return app == current_app
    return mine.strip().casefold() == theirs.strip().casefold()


def draw_exit(surface, layout, style, native_rect, label, pressed=False):
    """The exit button, AT THE RECTANGLE THE WIRE REPORTS.

    `Add_Button_Field_(s + 0xBD, 0x1C4, "", TECHSEL 27, "\x1B", '(')`
    (tech.cpp:208-210; the art loaded at :176) takes its rectangle from
    that art (fields.cpp:366-367), so the SOURCE has the origin and
    nothing else — `dev:doc/tech_change_reading.md` §2 had the end as NOT
    SETTLED until the live list was read. The caller therefore hands in
    the rectangle it found in the list read NOW, and where there is no
    such field there is nothing to draw and nothing to click.

    DEVIATION, marked: the word is painted into the button art and
    `Add_Button_Field_` is passed an EMPTY label string, so there is no
    string tech.cpp prints for HD to transcribe. It is printed as text
    until the artwork is extracted — the same deviation the category
    labels carry, and marked the same way.
    """
    box = pygame.Rect(*geom_mod.window_rect(native_rect, layout))
    # The HUD's small button (decision 71), lit while pressed.
    # lit under the pointer, as the GAME menu's buttons are (Data, 15
    # November 2026): the original has no hover, HD gives the click's target
    from core.hud import hover as hud_hover
    state = hud_hover.pointer_state(box, "active" if pressed else "normal")
    from core import popupkit              # ASTRA EXTENSION: the steel cap with its
    if label and popupkit.armed() and popupkit.small_cap(   # symbol and word
            surface, box, state, label.upper(), "cancel"):
        return box
    hud.small_button(surface, box, layout.scale, state)
    if not label:
        return box
    size = _fit(style, label, int(box.width * 0.8),
                layout.font_size(_system.font_px("button")))
    # HD EXTENSION `ui_r3`: the `button` role (it was `secondary`, 16 px);
    # the word is the quiet one (CANCEL is never the primary action)
    text = style.render_text(label, size, _system.colour("text_primary"))
    # The button's glyph beside the word when both fit (work order 179).
    cx = hud.icon_beside(surface, box, glyphs.for_button("research", "exit"),
                         text.get_width(), state=state)
    surface.blit(text, (cx - text.get_width() // 2,
                        box.centery - text.get_height() // 2))
    return box


def row_label(layout, style, entry, row, text):
    """(size, max width, band) for one row's label.

    ONE computation of it, because three callers need the same answer:
    the drawing below, the live driver that hovers a row and asks where
    the band came out, and the checks. The band follows the SIZE, which
    follows the text through the shrink rule, so a caller that took the
    nominal size would get a band a pixel off on exactly the rows the
    shrink touches.
    """
    label_x, label_y, label_w = label_anchor(entry, row)
    width = geom_mod.window_width(label_x, label_y, label_w, layout)
    with _game(not entry.placeholder):
        size = _fit(style, text or "", width, layout.font_size(ROW_FONT))
    band = researchband.band(layout, style, size, (label_x, label_y),
                             *entry.band_span(),
                             span=_drawn_span(style, size, layout.scale,
                                              ROW_BOLD))
    return size, width, band


def _inks():
    """Every ink the words over a box can take (`_draw_entry`).

    HD EXTENSION ui_system: the roles of the design system, not the palette
    section's own greys: a field name and a technology are `text_primary`,
    the one being researched is `selected` (the active choice), the cost and
    the category are supplementary."""
    return (_system.colour("text_primary"), _system.colour("text_primary"),
            _system.colour("selected"), _system.colour("selected"))


def _box_fill():
    """The plain box the words' floor is measured against (decision 94:
    the player's fill)."""
    from core.hud import fill
    return fill.member("panel")


def word_rects(layout, style, entry, words, names):
    """The window rectangles the field name and the rows of an offered
    entry are drawn in — measured by the same fit and render as
    `_draw_entry`, so the picture under them is dimmed where they stand."""
    out = []
    name = names.field_name(entry.field) if names else None
    if name:
        name_x, name_y, name_w = name_anchor(entry)
        with _game():
            size = _fit(style, name, geom_mod.window_width(
                name_x, name_y, name_w, layout), layout.font_size(NAME_FONT))
            surf = style.render_text(name, size, (255, 255, 255))
        out.append(surf.get_rect(topleft=geom_mod.window_point(
            (name_x, name_y), layout)))
    for row in range(len(entry.apps)):
        text = row_text(entry, row, words, names)
        if not text:
            continue
        size, _width, _band = row_label(layout, style, entry, row, text)
        label_x, label_y, _w = label_anchor(entry, row)
        with _game(not entry.placeholder):
            surf = style.render_text(text, size, (255, 255, 255))
        out.append(surf.get_rect(topleft=geom_mod.window_point(
            (label_x, label_y), layout)))
    return tuple(out)


def row_text(entry, row, words, names):
    """What the panel prints on a row — the placeholder or the name."""
    if entry.placeholder:
        return words.get("placeholder")
    return names.application_name(entry.apps[row]) if names else None


def draw(surface, layout, style, entries, hover, words, names, wording,
         current=(0, 0), creative=False, choice=False, pointer=False,
         over_box=None):
    """Draw the eight entries. `hover` is (entry index, row) or None.

    `current` is `(current_research_field, current_research_application)`
    off the wire — see `CURRENT` above for what it colours and why
    select mode passes zeros. `creative` is the player's
    TRAIT_CREATIVE; see `marks_every_row`. `choice` (HD EXTENSION
    `graphics_mods`): the current research is the panel's choice, so only
    its box's picture is in colour (change mode); select mode has none.
    `pointer` (select mode): the box under the pointer (`hover`) is the
    choice, the other seven are grey, none when there is no pointer on a row.
    `over_box` (HD EXTENSION `graphics_mods`): the group of the box the
    pointer is on, rows or not; change mode shows that box in colour besides
    the current research, select mode follows it as it follows a row.
    """
    over = None
    if (pointer and not choice) or (choice and colourstate.enabled()):
        if hover is not None:
            over = next((e.group for e in entries if e.index == hover[0]),
                        None)
        over = over_box if over is None else over
    if pointer and not choice:
        if colourstate.enabled():
            colourstate.select(researchart.POINTER_SCOPE,
                               None if over is None
                               else researchart.cat_key(over))
    for entry in entries:
        # ALL EIGHT BOXES, offered or not: `Init_Entry_Data_` adds a
        # block field for every category and the original draws an
        # empty panel for one with nothing to offer (tech.cpp:225-231).
        # HD EXTENSION `field_pictures` (work order 326 E): the
        # category's picture from the mod folder fills the box, the words
        # keeping their floor over it (`core.researchart`); without one,
        # the panel as before.
        native = panel_box(entry)
        # the words are measured only for a box that has a picture
        if researchart.source(entry.group) is None or \
                not researchart.draw_box(
                surface, geom_mod.window_rect(native, layout), layout.scale,
                entry.group,
                word_rects(layout, style, entry, words, names)
                if entry.offered else (), _inks(), _box_fill(),
                col("hover", (70, 104, 168, 90)),
                ((entry.field == current[0] and entry.field != 0)
                 or entry.group == over) if choice else (entry.group == over) if pointer else None,
                researchart.POINTER_SCOPE if pointer and not choice
                else None):
            draw_box(surface, layout, style, native)
    for entry in entries:
        if entry.offered:
            _draw_entry(surface, layout, style, entry, hover, words,
                        names, wording, current, creative)


def _draw_entry(surface, layout, style, entry, hover, words, names, wording,
                current, creative=False):
    is_current = entry.field == current[0] and entry.field != 0
    every_row = is_current and marks_every_row(entry.field, creative)
    # The category's own name. The original paints it into the TECHSEL
    # art; HD prints it, and the WORD is still the game's own —
    # billtext 64 + group (tech.cpp:802-816). Marked in screen.py.
    label = wording.group_name(entry.group) if wording else None
    if label:
        _blit_text(surface, style, label,
                   geom_mod.window_point(
                       (entry.x - BOX_MARGIN + NAME_PAD, entry.y + CAT_DY),
                       layout),
                   geom_mod.window_width(entry.x, entry.y + CAT_DY, 150,
                                         layout),
                   layout.font_size(CAT_FONT), _system.colour("text_secondary"),
                   layout.scale)

    # The cost, right-aligned where Print_Right_ puts it (tech.cpp:703).
    # AND IN THE CURRENT FIELD'S COLOUR WHEN IT IS THE CURRENT FIELD.
    # `Display_Entry_Text_` picks one `color` and prints the field name
    # (style 4) AND the cost (style 3) in it (tech.cpp:648-657), so the
    # cost follows the name rather than having a colour of its own.
    cost_of = words.get("cost")
    cost = cost_of(entry) if cost_of else None
    if cost:
        size = layout.font_size(COST_FONT)
        surf = shadowed(
            style, cost, size,
            _system.colour("selected" if is_current else "text_primary"),
            layout.scale)
        cx, cy = geom_mod.window_point(
            (entry.x + researchlist.ROW_X_SPAN + BOX_MARGIN - NAME_PAD,
             entry.y + CAT_DY), layout)
        surface.blit(surf, (cx - surf.get_width(), cy))

    # The field name, on row 0's own first line (tech.cpp:700).
    name_x, name_y, name_w = name_anchor(entry)
    _blit_text(surface, style,
               names.field_name(entry.field) if names else None,
               geom_mod.window_point((name_x, name_y), layout),
               geom_mod.window_width(name_x, name_y, name_w, layout),
               layout.font_size(NAME_FONT),
               _system.colour("selected" if is_current else "text_primary"),
               layout.scale)

    for row, app in enumerate(entry.apps):
        label_x, label_y, label_w = label_anchor(entry, row)
        # THE SIZE IS DECIDED BEFORE THE BAND, because the band is
        # centred on the line this size renders — a name the shrink
        # rule had to bring down has a shorter line to be centred on.
        text = row_text(entry, row, words, names)
        size, width, band = row_label(layout, style, entry, row, text)
        if hover == (entry.index, row):
            # The original marks the hovered row with a cycling box and
            # a little arrow (`Draw_Little_Arrow_`, tech.cpp:740). HD
            # fills the row instead — INVENTION: MOO2 cycles a palette
            # index, which an RGB surface does not have.
            #
            # THE BAND IS NOT THE CLICK AREA, and it is not the label's
            # own top edge either: `researchband` centres it on the
            # capitals-to-baseline line, Data's rule after seeing the
            # words clinging to the ceiling of it. The click area stays
            # `row_rect`, transcribed, with the field-name line in it.
            shade = pygame.Surface(band.size, pygame.SRCALPHA)
            shade.fill(col("hover", (70, 104, 168, 90)))
            surface.blit(shade, band.topleft)
            # HD EXTENSION ui_polish: the hovered row also gets a lit
            # left bar and a thin rim, so it is told from a plain row
            # by shape and not by a faint fill alone
            lit = tuple(hudstyle.get().colour("field.on_edge"))[:3]
            bar = max(3, int(3 * layout.scale))
            pygame.draw.rect(surface, lit, (band.x, band.y, bar, band.h))
            pygame.draw.rect(surface, lit, band, max(1, int(layout.scale)),
                             border_radius=max(2, int(2 * layout.scale)))
        _blit_text(surface, style, text,
                   geom_mod.window_point((label_x, label_y), layout),
                   width, size,
                   _system.colour(
                       "selected" if is_current and (
                           every_row or marks_row(names, app, current[1]))
                       else "text_tertiary" if entry.placeholder
                       else "text_primary"), layout.scale,
                   ROW_BOLD, engine=not entry.placeholder)