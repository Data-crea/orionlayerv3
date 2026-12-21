"""The HD message box — work order 188, Parts 4 and 5, on open fix 29.

**ONE BOX FOR EVERY GENERIC BOX THE GAME OPENS.** `TEXTBOX::Do_Text_Box_`
(with `Text_Box_`, `Timed_Text_Box_`, `GENDRAW::Message_Box_`, `Help_`,
`COMBAT::Message_Box_Titled_`, `MAINSCR::Mini_Main_Screen_Text_Box_` and
`HAROLD::User_Box_`'s text types), `GENDRAW::Message_Box_Exploding_` (and
`Warning_Box_`, `Message_Box_Exploding_Star_`) and
`GENDRAW::Confirmation_Box_` print a string their caller formatted, which
until open fix 29 reached a client only as pixels. "MSGB" puts the kind,
the title, the text (raw, FMTPARA codes and all) and the answer fields on
the wire while the box takes input; this draws it in HD wherever it opens,
over the screen that is open — an HD page, the galaxy map at turn start and
through turn processing, where no HD screen claims the id — or over the held
last HD frame under an HD popup (`core.overlays.backdrop`, work order 196 A).

WHAT IS TRANSCRIPTION: the text and title are the game's own, as the caller
formatted them; the answers are the box's own fields (Yes = "Y", No = "N",
the dismiss field ESC), activated by their id — which is what the box's own
input loop compares (gendraw.cpp:201-207, textbox.cpp `Text_Box_Get_Input_`).
The line breaks and columns follow FMTPARA (`core.helpformat`); the values
the text's item codes print come with the block (open fix 67, version 2) —
the boarding result's bonuses and marines.

**DEVIATION `hud_message_box`**: drawn in the HUD style (glass, the frame
colour, HD's font) instead of TEXTBOX.LBX / WARNING.LBX / CONFIRM.LBX art,
the warning box's animation not played, and — because the original's
message and text boxes are answered by a click ANYWHERE (one full-screen
hidden field) — HD draws the text box's CLOSE button on every box that is
not a confirmation (the warning box has none in the original), and takes
a click anywhere and Enter / ESC / Space.

TRANSCRIPTION `box_columns` (work order 213): a row whose runs sit at \\aX
columns is laid out at those columns, as shares of the paragraph width the
box formats at (339 px, textbox.cpp:200-208) — a left run from its column, a
right- or centre-justified one up to the column the next X names: the
boarding result's two sides side by side (cmbtfir2_boarding.cpp:504-520). The words on the buttons are artwork in the original
and typed in `assets/shared/msgbox/labels.json` (decision 15).
"""
import re

import pygame

from core import helpformat, lang, popupbuttons
from core.msgboxwire import (  # noqa: F401 — the names callers use
    KINDS, parse, build)
from core.hud import blocks as hud
from core.hud import text as hudtext

DEFAULT_WORDS = {"yes": "YES", "no": "NO", "close": "CLOSE"}
#: Reference geometry (1080 px tall), scaled by `win_h / 1080`.
REF_W = 900
REF_PAD = 34
#: The text's and the title's font px at 1080 — a paragraph, not a label in
#: a box, so sized directly and scaled once by `win_h / 1080` (090t).
REF_FONT, REF_TITLE_FONT = 30, 38
REF_BUTTON = (220, 60)
#: The held frame's dim under the box (as the F12 notice's).
DIM_ALPHA = 110


def answers(box, fields):
    """`[(key, field)]` for the box's answers, each resolved in the LIVE
    list by the id the box reported — or None for a field not in it (the
    box and the list come in two messages; a list from before the box has
    no such field and nothing is sent until it does)."""
    by_index = {getattr(f, "index", None): f for f in (fields or [])}
    if box["kind"] == "confirmation":
        keys = (("yes", box["field_a"]), ("no", box["field_b"]))
    else:
        keys = (("close", box["field_a"]),)
    return [(key, by_index.get(fid)) for key, fid in keys]


def lines_of(text):
    """The text's lines as FMTPARA lays them out: [(plain, paragraph)]."""
    return [(ln.plain(), ln.paragraph_break)
            for ln in helpformat.parse(text or "")]


#: The paragraph width `Do_Text_Box_` formats at (textbox.cpp:200-208).
TEXT_W = 339


def column_runs(line, measure=None):
    """`[(text, align, x0, x1)]` in the original's px for a line with a
    column (an X function), else None: where each run sits — a left run from
    its column, a right or centred one within its column and the next.

    `measure(text)` is the width of a run's text in the original's px (the
    renderer has the font). With it a RELATIVE column (`\\aX+25.`) sits that
    many px right of the pen — where the text before it ended — as
    `FN_Set_X_Pos` places it (fmtpara.cpp:1552-1568: `flag` true adds to
    `line_p->x`); a result outside the paragraph is ignored, as the original
    ignores it. TRANSCRIPTION `pen` (work order 398): the pen is the line's
    start for the first run, the left run's start plus its text's width
    WITH its trailing spaces (they advance `line_p->x`, :579-589), and for a
    right or centred run its column's end. UNVERIFIED `pen_centre`: that a
    centred run leaves the pen at its column's end is not read in the source.
    Without `measure` such a run follows the run before it, as before work
    order 398; a text with no relative column lays out as it always did."""
    runs = [r for r in line.runs if r.text.strip()]
    if not any(r.x is not None or r.end_x is not None for r in runs):
        return None
    out, at, pen = [], 0, 0
    for k, r in enumerate(runs):
        x0 = r.x if r.x is not None else at
        if r.x is None and r.dx is not None and measure is not None \
                and 0 <= pen + r.dx <= TEXT_W:
            x0 = pen + r.dx
        x1 = r.end_x if r.end_x is not None else (
            runs[k + 1].x if k + 1 < len(runs) and runs[k + 1].x is not None
            else TEXT_W)
        align = r.align or "left"
        out.append((r.text.strip(), align, x0, x1))
        at = x1
        if measure is not None:
            pen = x1 if align in ("right", "center") \
                else x0 + measure(r.text)
    return out


def split_right(line):
    """`(left, right)` for a line whose last run is right-justified (a
    table row: "Food per farmer" … "0"), else None."""
    runs = [r for r in line.runs if r.text]
    if len(runs) >= 2 and runs[-1].align == "right":
        return (" ".join(r.text.strip() for r in runs[:-1]),
                runs[-1].text.strip())
    return None


class View:
    """The box over the held frame, for one App: drawing and input."""

    def __init__(self):
        self._base = None
        self._key = None
        self.rects = {}           # key -> window rect of its button
        self.panel = None

    def reset(self):
        self._base = None
        self._key = None
        self.rects = {}
        self.panel = None

    def render(self, surface, style, labels, box, backdrop=None):
        """Draw `box` over the screen behind it; returns the panel rect.

        `backdrop(surface)` draws the screen that is open and returns True,
        or False when there is none to draw — then the box stands over the
        held surface, dimmed once (`core.overlays`, work order 196 A)."""
        self._base = dimmed_base(surface, self._base, DIM_ALPHA, backdrop)
        surface.blit(self._base, (0, 0))
        self.panel, self.rects = draw(surface, style, labels, box)
        return self.panel

    def answer_at(self, box, fields, x, y):
        """The field a click at (x, y) answers, or None. A text / message
        box takes a click anywhere (its one full-screen field)."""
        live = dict(answers(box, fields))
        for key, rect in self.rects.items():
            if rect.collidepoint(x, y):
                return live.get(key)
        if box["kind"] != "confirmation":
            return live.get("close")
        return None

    @staticmethod
    def answer_key(box, fields, event):
        """The field a key answers: Y / N on a confirmation (the box's own
        hotkeys), Enter / ESC / Space on the others."""
        live = dict(answers(box, fields))
        ch = (getattr(event, "unicode", "") or "").lower()
        if box["kind"] == "confirmation":
            return live.get({"y": "yes", "n": "no"}.get(ch, ""))
        if event.key in (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_SPACE,
                         pygame.K_KP_ENTER):
            return live.get("close")
        return None


def dimmed_base(surface, base, alpha, backdrop=None):
    """What a box or popup stands on, dimmed by `alpha`: the screen that is
    open, drawn NOW by `backdrop` (a live screen, so every frame), or — when
    `backdrop` draws nothing — the held surface, copied once and kept
    (`base`), because after the first frame the surface holds the box too.
    Shared by the message box and the turn popups (work order 196 A)."""
    size = surface.get_size()
    live = backdrop is not None and backdrop(surface)
    if not live and base is not None and base.get_size() == size:
        return base
    # HD EXTENSION `glass_backdrop` (Data, 15 November 2026): what a popup
    # that dims stands on is blurred and darkened (`core.glassfx`); a live
    # screen is blurred again four times a second at most. A popup that asks
    # for no dim (`alpha` 0: the star choice, the windows the original draws
    # over the map as it stands) keeps the picture sharp and clickable.
    from core import glassfx
    if alpha > 0:
        return glassfx.live(base, surface) if live else \
            glassfx.glassed(surface)
    return surface.copy()


#: A line of nothing but these, at least five of them, is a rule the game
#: typed out in dashes ("--------------------"); HD draws it as a line.
RULE_CHARS = "-_=~"
#: A line that starts with a number and goes on in words ("13 from 13
#: Frigates"); three of them make a table of numbers and words.
NUMBER_LINE = re.compile(r"^\s*(\d[\d,.]*%?)\s+(.*\S)\s*$")
NUMBER_LINES_FOR_TABLE = 3
#: The smallest the text is stepped down to when a box would not fit the
#: window, as a share of its size (a clipped list lost its last lines).
FIT_FLOOR = 0.6


def is_rule(plain):
    t = plain.strip()
    return len(t) >= 5 and not t.strip(RULE_CHARS)


def build_rows(style, box, size, inner, colour, emphasis):
    """The box's text as rows at font `size`: None a gap, a surface a
    centred line, a list its columns, a tuple a label and its right-hand
    value, `{"num": (number, words)}` a row of the numbers-and-words table
    and `{"rule": True}` a line. TRANSCRIPTION of the text itself; the
    table and the rules are HD EXTENSION `box_table` (below)."""
    from core.textfit import wrap_rendered
    parsed = list(helpformat.parse(box["text"] or "", box.get("items")))
    numbered = sum(1 for ln in parsed if NUMBER_LINE.match(ln.plain()))
    table = numbered >= NUMBER_LINES_FOR_TABLE
    rows = []
    for i, ln in enumerate(parsed):
        plain = ln.plain()
        if not plain.strip():
            rows.append(None)
            continue
        cols = column_runs(ln, lambda t: style.render_text(
            t, size, colour[:3]).get_width() * TEXT_W / max(1, inner))
        pair = split_right(ln)
        hit = NUMBER_LINE.match(plain) if table else None
        nxt = parsed[i + 1].plain() if i + 1 < len(parsed) else ""
        if is_rule(plain):
            rows.append({"rule": True})
        elif cols is not None:
            rows.append([(style.render_text(t, size, colour[:3]), a, x0, x1)
                         for t, a, x0, x1 in cols])
        elif pair is not None:
            # a table row: the label left and the value right, in a column
            # of the box's text width (FMTPARA's justification codes)
            rows.append((style.render_text(pair[0], size, colour[:3]),
                         style.render_text(pair[1], size, colour[:3])))
        elif hit is not None:
            # the row a rule closes is the sum: set in the title's tone
            tone = emphasis if is_rule(nxt) else colour
            rows.append({"num": (style.render_text(hit.group(1), size,
                                                   tone[:3]),
                                 style.render_text(hit.group(2), size,
                                                   tone[:3]))})
        else:
            rows.extend(wrap_rendered(style, plain, size, inner, colour))
        if ln.paragraph_break:
            rows.append(None)
    while rows and rows[-1] is None:
        rows.pop()
    return rows


def draw(surface, style, labels, box):
    """The panel: title, the text, the buttons. `(panel, {key: rect})`.

    HD EXTENSION `box_table` (Data, 30 October 2026, on the Command Summary):
    three or more lines that start with a number are set as a table — the
    numbers right-aligned in one column, the words left-aligned beside it,
    the row a rule closes in the title's tone — and a line of dashes is
    drawn as a line. A box too tall for the window steps its text down to
    `FIT_FLOOR` instead of clipping its last lines (the Command Summary's
    maintenance sum was cut off)."""
    win_w, win_h = surface.get_size()
    s = win_h / 1080
    words = dict(DEFAULT_WORDS, **{k: v for k, v in (labels or {}).items()
                                   if k in DEFAULT_WORDS and v})
    pad = int(REF_PAD * s)
    w = int(REF_W * s)
    inner = w - 2 * pad
    full = max(10, int(REF_FONT * s))
    colour = hudtext.colour("value")
    emphasis = hudtext.colour("title")
    bw, bh = int(REF_BUTTON[0] * s), int(REF_BUTTON[1] * s)
    # the box's text and title are the game's: no word of them is
    # OrionLayer's to translate (work order 200 C, `core/lang.verbatim`)
    with lang.verbatim():
        title = style.render_text(box["title"], max(12, int(REF_TITLE_FONT * s)),
                                  tuple(emphasis[:3])) \
            if box.get("title") else None
        room = win_h - 2 * pad
        size = full
        while True:
            rows = build_rows(style, box, size, inner, colour, emphasis)
            step = int(size * 1.3)
            text_h = sum(step if r is not None else step // 2 for r in rows)
            h = pad + (title.get_height() + pad // 2 if title else 0) + \
                text_h + pad + bh + pad
            # a table's block (number + gap + the widest words) must fit the
            # text width too, as the height must fit the window
            nums = [r["num"] for r in rows
                    if isinstance(r, dict) and "num" in r]
            wide = bool(nums) and max(n.get_width() for n, _t in nums) + \
                max(6, int(size * 0.7)) + max(
                    t.get_width() for _n, t in nums) > inner
            if (h <= room and not wide) or size <= max(
                    10, int(full * FIT_FLOOR)):
                break
            size -= 1
    h = min(h, room)
    panel = pygame.Rect((win_w - w) // 2, (win_h - h) // 2, w, h)
    hud.popup(surface, panel, s)
    y = panel.y + pad
    if title:
        from core import popupkit          # ASTRA EXTENSION: Astra's title bar
        popupkit.title_bar(surface, panel,
                           title.get_rect(midtop=(panel.centerx, y)))
        surface.blit(title, title.get_rect(midtop=(panel.centerx, y)))
        y += title.get_height() + pad // 2
    col = pygame.Rect(0, 0, int(inner * 0.72), 1)
    col.centerx = panel.centerx
    # the numbers-and-words table: one block, centred, its two columns
    nums = [r["num"] for r in rows if isinstance(r, dict) and "num" in r]
    block = None
    if nums:
        num_w = max(n.get_width() for n, _t in nums)
        gap = max(6, int(size * 0.7))
        text_w = max(t.get_width() for _n, t in nums)
        left = max(panel.x + pad, panel.centerx - (num_w + gap + text_w) // 2)
        block = (left, left + num_w, left + num_w + gap,
                 num_w + gap + text_w)
    for r in rows:
        if r is None:
            y += step // 2
            continue
        if y + step > panel.bottom - pad - bh:
            break                   # the original clips at its window too
        if isinstance(r, dict) and "num" in r:
            num, text = r["num"]
            surface.blit(num, num.get_rect(topright=(block[1], y)))
            surface.blit(text, (block[2], y))
        elif isinstance(r, dict):
            x0, width = (block[0], block[3]) if block else (col.x, col.w)
            hud.separator(surface, x0, x0 + width, y + step // 2, s)
        elif isinstance(r, list):
            left = panel.x + pad
            for img, a, x0, x1 in r:
                p0, p1 = (left + inner * v // TEXT_W for v in (x0, x1))
                at = {"right": "topright", "center": "midtop"}.get(a,
                                                                  "topleft")
                px = {"right": p1, "center": (p0 + p1) // 2}.get(a, p0)
                surface.blit(img, img.get_rect(**{at: (px, y)}))
        elif isinstance(r, tuple):
            surface.blit(r[0], (col.x, y))
            surface.blit(r[1], r[1].get_rect(topright=(col.right, y)))
        else:
            surface.blit(r, r.get_rect(midtop=(panel.centerx, y)))
        y += step
    keys = ("yes", "no") if box["kind"] == "confirmation" else ("close",)
    gap = pad
    total = len(keys) * bw + (len(keys) - 1) * gap
    x = panel.centerx - total // 2
    rects = {}
    # HD EXTENSION `ui_r3`: the row's words at one `button`-role size, the
    # affirmative choice (YES, or the one CLOSE) lit and NO quiet
    items = []
    for key in keys:
        r = pygame.Rect(x, panel.bottom - pad - bh, bw, bh)
        items.append((r, words[key], "normal", key != "no"))
        rects[key] = r
        x += bw + gap
    popupbuttons.draw(surface, style, items, s)
    return panel, rects