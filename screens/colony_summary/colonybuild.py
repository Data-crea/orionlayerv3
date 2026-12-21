"""The building column: what a colony is producing, and its Buy button.

Its own module because the text-fitting behaviour is a transcription
with its own source, and because `colonylist.py` is already at the
~300 guideline (decision 6).

**The column is 190 reference px and that is a HARD width.**
Transcribed from the original, which prints the producing text with
`BILL::Squeeze_Print_Formatted_Paragraph_(0x200, y, 0x55, 0x16, ...)`
(colsum.cpp:621) — x 512, width 85, max height 22, of a 640 px
screen. 85/640 is 13.3 %, which is 190 of 1408.

**Why 190 is a reservation and not a squeeze target.**
`BILL::_Squeeze_Print_Paragraph_` (bill.cpp:147) passes `width`
straight to `get_height(width, text)` and then loops on
`max_height >= height`: the text is WRAPPED into the width, and what
must be made to fit is the HEIGHT. Width never moves. There is no
truncation branch anywhere in that function — when it runs out of
things to shrink it prints the whole paragraph regardless.

That is worth stating because measuring it the other way gives a
number nearly twice as large and looks just as authoritative: the
widest producing string, on ONE line, at FULL size, is 311 px at
small_font. The original never imposes any of those three
constraints. A requirement the original does not have is not a
measurement of the original.

**TRANSCRIBED: the behaviour, not the mechanism.** The original
squeezes in three steps — narrow the space glyph, then the leading,
then step down one font style. The first is a bitmap-font trick
(`font_style_widths[32]--`) with no Aldrich equivalent, and the third
steps between discrete bitmap faces. What carries over is the shape
of it: WRAP into the width, then REDUCE SIZE until it fits the
height, and NEVER TRUNCATE. `squeeze_lines` does exactly that.

**The width condition is a TRANSCRIPTION of the guarantee and a
DEVIATION in how it is kept.** `_Squeeze_Print_Paragraph_` loops on
height alone, and `fmtpara.cpp` offers
`Get_Formatted_Paragraph_Max_Width_` right beside the height function
without ever calling it — which raises the question of whether the
original lets an over-wide token overflow. It does not.
`_Print_Formatted_Paragraph_` places a character when
`char_x_end <= right_limit_x || line_started != 0` (fmtpara.cpp:567).
`line_started` is 1 at the start of a line and 0 after the first
character (:540, :572), so the first character goes down
unconditionally and every later one must fit. When one does not and
it is not a space, `Return_To_Last_Break_()` is tried — and break
positions are only recorded at spaces, tabs and soft hyphens (:723,
:731) — but `_para_p->str--` runs whether that succeeded or not, and
the line ends (:583-587). **A token with no break in it is therefore
broken mid-token**, and the paragraph never exceeds the width. Height
alone is sufficient BECAUSE the width can never be exceeded.

So the guarantee — no ink past the reserved width, and nothing
truncated — is transcribed. The means is not: the original character-
wraps the token, this reduces the size and keeps it whole. That is
visible, so it is marked. The reason is that the over-wide token here
is a ship design name, user-typed data whose exact form is the point;
at 640x480 in a five-pixel face a hyphen-less mid-word break reads as
wrapping, and at HD it reads as corruption of a name somebody chose.

**The Buy control is transcribed in POSITION and deviates TWICE in
form.** The original adds one per row at native x=599
(`colsum.cpp:302`, `_list_buy_fields[10]`, `buy_btn_y_coords`), right
of the producing text, as a `Locked_Button_Field_` or a hidden field
depending on `Colony_Can_Buy_Product_0_`. That much is transcribed.
Two things are not:

  1. The LABEL. `E_Strings_(12)` is empty, so "Buy" is a word this
     project chose. It lives in `layout.json` per decision 15.
  2. Drawing TEXT AT ALL. The original's control is a sprite —
     `_anims[i + 11]` supplies the artwork and the empty label is why
     it can be. A text button is a different object, not a
     translation of that one, and it is drawn this way because the
     sprite is in the player's LBX and is not shipped.

Both are deviations, and naming only the first would leave the larger
one unmarked. WHETHER it is drawn, and what a click sends, are the
game's own field list's (`colonybuy`, work order 322 B1); the rect
the click is tested against is `buy_rect`, the drawing's own (decision 5).
"""
import pygame

from core import palette
from core.hud import system
from core import textfit

# HD EXTENSION ui_system: the production column wears the table roles.
BUILD_NAME = system.colour("text_primary")
BUILD_TURNS = system.colour("text_secondary")
BUY_TEXT = palette.col("colony_summary", "buy_text", (198, 214, 240))


#: EXTRACTED 5 September 2026 to `core/textfit.py`, which is where
#: the reasons now live — the wrap must measure by RENDERING because
#: `render_text` can mix two fonts in one string (decision 30), and
#: the shrink tests BOTH dimensions because a single word wider than
#: the column never triggers a height-only reduction. This module's
#: own docstring had already named the rule: the second copy was
#: here, the third would be the signal, and the colony summary's move
#: message was the third. Re-exported under the old names so the call
#: sites and the checks that use them keep working.
squeeze_lines = textfit.squeeze_lines
wrap_text = textfit.wrap_text


def draw(surface, row, x, y, width, row_h, cfg, style, layout):
    """The column for one row: production name, then turns and Buy.

    Two lines, and the ORIGINAL BUDGETS TWO IN THE SAME BOX: it
    passes max height 0x16 = 22 (colsum.cpp:621) into a row whose
    pitch is 31 — `buy_btn_y_coords` steps 35, 65, 96, 128, ... — so
    the box is two thirds of the row and holds more than one line of
    its own font. The two-line column is the same PLACE as the
    original's, not merely the same technique applied elsewhere. Our
    vertical reserve is the one that freed `tail_width`,
    `row_height` 58 against `bar_height` 30.

    Nothing here is squeezed horizontally into a narrower column; the
    width is the fixed side.
    """
    name = row.get("producing") or ""
    if not name:
        # ABSENT IS A STATE THE COLUMN EXPLAINS, and there are now
        # THREE of them, per row, from `Selection_Name_`'s own
        # branches (`core.prodname`):
        #
        #   "ok"         the original prints nothing here either —
        #                E_Strings_(0x00C) is the empty string, which
        #                is what NONE, SEPARATOR and 0 resolve to.
        #                Draw nothing. This is the common case and it
        #                is NOT a fault.
        #   "missing"    a name file is absent or stale. The user is
        #                missing a command; name it.
        #   "unsourced"  a queued ship or a ship design whose record
        #                the wire does not carry (the names themselves
        #                come through `prodname.ShipNames` since work
        #                order 196). NO COMMAND FIXES IT, so offering
        #                the extractor here would send the reader to
        #                run something that cannot help.
        #
        # The old code had two states and read the SCREEN-wide
        # loader state, so an ordinary empty row on a fully extracted
        # install and a ship whose name we cannot reach looked alike.
        state = row.get("producing_state", "ok")
        note = ""
        if state == "missing" and cfg.get("names_state") in (
                "missing", "stale"):
            note = cfg.get("names_missing", "")
        elif state == "unsourced":
            note = cfg.get("names_unsourced", "")
        if note:
            _blit_note(surface, note, x, y, width, row_h, style, layout, cfg)
        # BUY does not hang on the name: the game's field decides it
        # (`colonybuy`), whether HD can name the product or not.
        cell = _cell(row, x, y, width, row_h, cfg, style, layout)
        if cell["buy"] is not None:
            surface.blit(cell["buy"], cell["buy_rect"])
        return
    cell = _cell(row, x, y, width, row_h, cfg, style, layout)
    top, left = cell["top"], x + cell["pad"]
    for surf in cell["lines"]:
        surface.blit(surf, (left, top))
        top += surf.get_height()
    if cell["turns"] is not None:
        surface.blit(cell["turns"], (left, top))
    if cell["buy"] is not None:
        surface.blit(cell["buy"], cell["buy_rect"])


def _cell(row, x, y, width, row_h, cfg, style, layout):
    """The column's pieces and where they go — ONE function for the
    drawing and the BUY hit test (decision 5, work order 322 B1)."""
    name = row.get("producing") or ""
    # HD EXTENSION ui_final: 18 -> 19 ref px, still squeezed to the cell
    small = layout.font_size(round(system.font_px("description") * 1.06))
    floor = layout.font_size(cfg.get("build_font_min", 10))
    sizes = list(range(small, floor - 1, -1)) or [small]

    turns = row.get("producing_turns")
    # "{turns}" from the player's E 0x27 (`list_cfg`), else layout.json's
    # copy (decision 15). DEVIATION `suffix_line`: the original prints
    # name and suffix as ONE paragraph squeezed into 85 x 22
    # (colsum.cpp:765, :783, the tree with open fix 110); here the
    # suffix is the second line under the name, beside BUY.
    turn_text = (cfg.get("turns", "- {turns}t").replace(
        "{turns}", str(turns)) if turns else "")
    # A small left pad, so a line's first glyph (the suffix's hyphen)
    # never touches the column's border (`build_pad`, reference px).
    pad = max(1, int(cfg.get("build_pad", 3) * getattr(layout, "scale",
                                                       1.0)))
    buy_surf = _buy_button(cfg, style, small, row.get("can_buy")) \
        if row.get("can_buy") else None

    # Line two's height is what line one may not take.
    second_h = max(
        buy_surf.get_height() if buy_surf else 0,
        style.render_text(turn_text or "0", small, BUILD_TURNS).get_height())
    lines = squeeze_lines(style, name, width - pad, row_h - second_h,
                          sizes, BUILD_NAME)[0] if name else []
    top = y + (row_h - sum(s.get_height() for s in lines) - second_h) // 2
    second_y = top + sum(s.get_height() for s in lines)
    # A small inset from the cell's right edge, so the button never
    # touches the plate's border (`buy_inset`, reference px).
    inset = max(1, int(cfg.get("buy_inset", 4) * getattr(layout, "scale",
                                                          1.0)))
    return {
        "lines": lines, "top": top, "pad": pad,
        "turns": (style.render_text(turn_text, small, BUILD_TURNS)
                  if turn_text else None),
        "buy": buy_surf,
        "buy_rect": (pygame.Rect(x + width - inset - buy_surf.get_width(),
                                 second_y, buy_surf.get_width(),
                                 buy_surf.get_height())
                     if buy_surf else None)}


def buy_rect(row, x, y, width, row_h, cfg, style, layout):
    """Where this row's BUY is drawn, or None: the rect the click is
    tested against is the one `draw` blits into (decision 5)."""
    if not row.get("can_buy"):
        return None
    return _cell(row, x, y, width, row_h, cfg, style, layout)["buy_rect"]


def _buy_button(cfg, style, px, state=True):
    """A small labelled button. The original's is a sprite with an
    empty label string (E_Strings_(12)), so the word is ours. A bought
    product's is drawn SELECTED (decision 92), as the original draws its
    locked button down while `bought_outright` is set (colsum.cpp:302,
    `_list_buy_data`; fields.cpp v2 :1825-1845) — `colonybuy`."""
    bought = state == "bought"
    # Bought: the selected fill and lit edge AND the label in that lit
    # edge's colour, so the state reads at 1920 without the edge alone.
    from core.hud import style as hudstyle
    colour = tuple(hudstyle.get().colour("button.active_edge"))[:3] \
        if bought else BUY_TEXT
    label = style.render_text(cfg.get("buy_label", "Buy"), px, colour)
    pad = max(2, px // 3)
    surf = pygame.Surface((label.get_width() + 2 * pad,
                           label.get_height() + pad), pygame.SRCALPHA)
    # The HUD's small button since work order 223 (proposal A): a
    # button is one block on every screen. Its scale is the label's
    # own (px at 1080p's 15).
    from core.hud import blocks as hud
    hud.small_button(surf, surf.get_rect(), px / 15.0,
                     state="active" if bought else "normal")
    surf.blit(label, (pad, pad // 2))
    return surf


def _blit_note(surface, text, x, y, width, row_h, style, layout, cfg):
    """The "not extracted yet" line, shrunk to fit like the name is.

    Drawn once per row rather than once per column because the column
    IS per row — there is no header cell to put it in, and a note that
    appears on every row is what makes it read as a state of the data
    rather than as one colony building nothing.
    """
    size = layout.font_size(cfg.get("build_font_min", 10))
    surf = style.render_text(text, size, BUILD_TURNS[:3])
    if surf.get_width() > width:
        return
    surface.blit(surf, (x, y + (row_h - surf.get_height()) // 2))


#: E 0x27, "%s - %dt" (colsum.cpp:765, the tree with open fix 110).
TURNS_STRING = 0x27


def turns_format(strings, fallback):
    """The suffix as "{turns}" text from the player's E 0x27 — the part
    after the name's "%s", its "%d" the count — or `fallback` (layout.json's
    copy, decision 15) when the entry is not extracted or not of that
    shape."""
    text = strings.string(TURNS_STRING) if strings is not None else None
    if not text or not text.startswith("%s"):
        return fallback
    tail = text[2:].strip()
    if tail.count("%d") != 1 or tail.replace("%d", "").count("%"):
        return fallback
    return tail.replace("%d", "{turns}")


def names_for(screen):
    """The production-name resolver for a screen, loaded once per App.

    TWO FILES BEHIND ONE OBJECT (`core.prodname.Resolver`), because
    `COLBLDG::Selection_Name_` reads two: building names out of
    techname.lbx and option strings out of estrings.lbx. Held on the
    app the way the help texts are — every screen that ever needs a
    production name reads one object, and both files are the user's
    own game data (decision 38).
    """
    from core import buildnames, estrings, prodname
    holder = getattr(screen.app, "production_names", None)
    if holder is None:
        # THE TOLERANT LOOKUP, and this is a deliberate behaviour
        # change — work order 159 part 2, D17. This was
        # `screen.app.settings.get(...)`, which raises AttributeError
        # on an app-shaped object with no `settings`: a harness, a mod
        # host, anything that is not the real App. Every other site in
        # the tree already used the form below and DEFAULTED; making
        # them agree meant choosing which way, and the answer is that
        # a missing setting is not a reason to crash a render path
        # (decision 22). The only behaviour that changes is that this
        # path now draws with "en" where it used to raise.
        lang = (getattr(screen.app, "settings", {}) or {}).get(
            "language", "en")
        holder = prodname.Resolver(buildnames.BuildingNames(lang),
                                   estrings.EStrings(lang))
        screen.app.production_names = holder
    return holder


def list_cfg(screen):
    """The `list` config block plus what this column needs from the
    name loader — its state, and the wording for an absent file.

    Assembled here rather than in the screen so the column's two
    extra keys travel with the column, and `colonylist` keeps taking
    one config dict.
    """
    cfg = dict(screen._data.get("list", {}))
    from . import sumconsole
    if sumconsole.active():             # ASTRA EXTENSION: ten bands, as the
        cfg["row_count"] = 10           # frame's glass and the original
    cfg["names_state"] = names_for(screen).state
    cfg["turns"] = turns_format(getattr(names_for(screen), "strings", None),
                                cfg.get("turns", "- {turns}t"))
    cfg["names_missing"] = screen._data.get("build", {}).get(
        "names_missing", "")
    cfg["names_unsourced"] = screen._data.get("build", {}).get(
        "names_unsourced", "")
    return cfg