"""The battle's scan view and board popup in HD — work order 199 C1.

Until 199 both were the "F12 to answer" notice (open fix 52 reports them as
66 and 67, but nothing said what they showed). Open fix 66's CPOP carries
it (`core/combatpopup.py`), and the scan view's contents are a unit's CMBT
record, which HD already holds.

THE BOARD POPUP (67) — `CMBTDRW1::Board_Popup_`, cmbtdrw1.cpp:1647-1732
(v2), drawn by `Draw_Board_Popup_` (:2818-2837): the game's message
(KENTEXT 41), the range's two ends and the marines chosen between them,
the bar, the two arrows that step the choice, RAID and CAPTURE, ESC to
cancel. TRANSCRIPTION
`board_popup`: HD shows the CHOICE FROM THE WIRE (`_g_var`), never one of its own, and an
arrow is the original's own button field (164, 253) / (406, 253) — the
next only after the last one's effect has arrived (decision 21) — and
steps as the original's do: down while the choice is above 0, up while it
is below the range's top (:1703-1709). RAID and CAPTURE are the button
fields at (163, 273) and (345, 273); ESC is the popup's own hotkey.
DEVIATION `board_popup_hud` (work order 315): original = COMBAT.LBX 36,
the popup drawn at (150, 100) (:2821-2822), and its buttons COMBAT.LBX 6,
40, 39, 41 (:1658-1661); HD = the HUD popup, its bar and HUD buttons
(`_draw_board`; decision 71, as the message box).

TRANSCRIPTION `board_slider` (work order 200, replacing 199's omission):
the bar is the original's scroll field (`Add_Scroll_Field_(0xBB, 0xF9, min,
max + 1, min, max, 0xCF, 0xD, &_g_var)`, :1602) and dragging it sets the
choice as `Find_Bar_Position_` does (fields.cpp:1720-1762): the pointer's
place along the field's 207 px, times the range (max + 1 - min), over the
width, plus min, held to min .. max. HD's bar is that field drawn wider;
while the pointer drags it the bar shows the choice the place gives, and on
release HD clicks the field at the place the original's arithmetic maps to
that choice — open fix 3 keeps an injected click's pointer until the game
has read it — and the choice on the wire is the one shown after.

THE SCAN VIEW (66) — `Detailed_View_Ship_` / `Combat_Draw_View_Ship_`
(cmbtdrw1.cpp:156-247, :3223-4007): one unit, large, its record; any click
closes it. Since work order 290 `cbscan` says what it shows (TRANSCRIPTION
`scan_contents`, HD EXTENSION `scan_detailed`; one view since work order
298) and `cbscanview` draws it (DEVIATION `scan_view`). A unit that
dies while HD's view of it is open closes it: the original scans only a
living unit (combat1.cpp:952). HD's SCAN button opens it LOCALLY and sends
nothing — the original's scan changes nothing in the game (it reads
`_combat_data[i]` into a copy, cmbtdrw1.cpp:1550) — HD EXTENSION
`scan_local`; when the ENGINE is in its scan view (only reachable under
F12), HD draws the unit CPOP names and a click activates the view's own
full-screen exit field.
"""
import time

import pygame

from core import combatpopup
from core import mouse
from core import msgbox
from core import textfit
from core.hud import blocks as hud
from core.hud import system
from core.hud import text as hudtext
from . import cbscan, cbscanview, cbtext

#: Board_Popup_'s four buttons, by their native top-left (cmbtdrw1.cpp:1603-1607).
BOARD_FIELDS = {"less": (0xA4, 0xFD), "more": (0x196, 0xFD),
                "raid": (0xA3, 0x111), "capture": (0x159, 0x111)}
ESC = 27
ARROW_WAIT = 3.0           # s: an arrow whose effect never arrives
#: the board popup's scroll field (cmbtdrw1.cpp:1602): x, y, width, height
SLIDER = (0xBB, 0xF9, 0xCF, 0xD)


def slider_value(native_x, low, high):
    """`Find_Bar_Position_` for the popup's field (range max + 1)."""
    x, _y, w, _h = SLIDER
    if native_x >= x + w:
        v = high + 1
    elif native_x <= x:
        v = low
    else:
        v = (native_x - x) * (high + 1 - low) // w + low
    return max(low, min(high, v))


def slider_point(value, low, high):
    """The native point inside the field whose bar position is `value`:
    the middle of the pixels that map to it."""
    x, y, w, h = SLIDER
    span = high + 1 - low
    return x + int((value - low + 0.5) * w / span), y + h // 2


def board_field(fields, key):
    """The board popup's own field for `key`, by its native position."""
    x, y = BOARD_FIELDS[key]
    return next((f for f in fields or [] if f.index and f.x == x and
                 f.y == y and f.field_type == 0), None)


def exit_field(fields):
    """The scan view's exit: one hidden field over the whole screen
    (cmbtdrw1.cpp:221, `Add_Hidden_Field_(0, 0, 0x27F, 0x1DF)`)."""
    return next((f for f in fields or [] if f.index and
                 (f.x, f.y, f.x_end, f.y_end) == (0, 0, 0x27F, 0x1DF)), None)


def engine_popup(state):
    """CPOP while the engine is IN the scan view or the board popup of the
    battle on the wire, else None."""
    cp = getattr(state, "combat_popup", None)
    combat = getattr(state, "combat", None)
    if cp is None or combat is None or cp["serial"] != combat["serial"] or \
            getattr(state, "current_screen", None) != cp["screen"]:
        return None
    return cp


class Popups:
    def __init__(self):
        self.scan_mode = False       # SCAN lit: the next unit clicked is scanned
        self.local_unit = None       # HD's own scan view of this unit
        self.notice = None           # the original's message box, HD's own
        self.rects = {}
        self._pending = None         # (marines before, time) after an arrow
        self._drag = None            # (low, high, value) while the bar is held
        self.view = cbscanview.View()

    def reset(self):
        self.scan_mode, self.local_unit, self._pending = False, None, None
        self.notice = None
        self._drag = None
        # a closed popup's last card must not answer the next click
        self.view.card = None
        self.view.rects = {}

    def showing(self, state):
        """'board', 'scan' (the engine's), 'notice', 'local' or None."""
        cp = engine_popup(state)
        if cp is not None:
            return "board" if cp["screen"] == combatpopup.BOARD else "scan"
        if self.notice is not None:
            return "notice"
        return "local" if self.local_unit is not None else None

    # ── drawing ────────────────────────────────────────────────────
    def draw(self, surface, style, scale, state, shown, sources):
        """Over the battle as it is drawn this frame, dimmed as every box
        (`msgbox.dimmed_base`, work order 196 A: the screen stays visible).
        `sources` is the screen's `cbscansources.Sources`."""
        kind = self.showing(state)
        self.rects = {}
        if sources is not None and shown:
            sources.note_round(shown)       # every frame, the scan up or not
        if kind == "local" and shown and not (
                0 <= self.local_unit < len(shown["units"]) and
                int(shown["units"][self.local_unit]["unit_status"]) == 0):
            self.local_unit = None              # it died: nothing to scan
            kind = None
        if kind is None:
            return
        surface.blit(msgbox.dimmed_base(surface, None, msgbox.DIM_ALPHA),
                     (0, 0))
        if kind == "notice":
            self._draw_notice(surface, style, scale)
        elif kind == "board":
            self._draw_board(surface, style, scale, engine_popup(state))
        else:
            cp = engine_popup(state)
            i = cp["unit"] if kind == "scan" else self.local_unit
            if shown and 0 <= i < len(shown["units"]):
                unit = shown["units"][i]
                model = cbscan.build_for(i, shown, state, sources.words(),
                                         sources.round_start(shown))
                self.view.draw(surface, style, scale, model,
                               int(shown.get("turn", 0)) + 1,
                               sources.pictures(unit),
                               pointer=mouse.pos())
                self.rects.update(self.view.rects)

    @staticmethod
    def _k(surface):
        w, h = surface.get_size()
        return min(w / 1920, h / 1080)

    def _box(self, surface, scale, w_ref, inner_h):
        """A popup `w_ref` reference px wide round content `inner_h` device
        px high — the content is measured first, so the box fits it."""
        w, h = surface.get_size()
        k = self._k(surface)
        rect = pygame.Rect(0, 0, int(w_ref * k), inner_h + int(40 * k))
        rect.center = (w // 2, int(h * 0.42))
        hud.popup(surface, rect, scale)
        return rect.inflate(-int(48 * k), -int(40 * k)), k

    def _draw_notice(self, surface, style, scale):
        """HD EXTENSION `local_notice` (work order 393): a message the
        original opens as `GENDRAW::Message_Box_` over the battle, here when
        HD refuses a gesture itself and sends nothing; its text only, closed
        by any click or key as the original's one full-screen field
        (gendraw.cpp:201-207)."""
        k = self._k(surface)
        size = cbtext.px("body", k)         # HD EXTENSION ui_r3: the role
        lines = textfit.wrap_rendered(style, self.notice, size,
                                      int((720 - 48) * k),
                                      system.colour("text_primary"))
        inner, k = self._box(surface, scale, 720, sum(
            ln.get_height() + 4 for ln in lines) + int(10 * k))
        y = inner.y
        for line in lines:
            hudtext.blit(surface, line, pygame.Rect(inner.x, y, inner.w,
                                                    line.get_height()))
            y += line.get_height() + 4

    def _draw_board(self, surface, style, scale, cp):
        k = self._k(surface)
        # HD EXTENSION `ui_r3`: the question in the body role, the choice
        # in the metric role between the range's ends in the secondary
        # colour (they were 26 px beside buttons of 20)
        size = cbtext.px("body", k)
        big = cbtext.px("metric", k)
        lines = textfit.wrap_rendered(style, cp["message"], size,
                                      int((820 - 48) * k),
                                      system.colour("text_primary"))
        bh = max(size + 10, int(46 * k))
        inner, k = self._box(surface, scale, 820, sum(
            ln.get_height() + 4 for ln in lines) + int(18 * k) + big +
            int(14 * k) + bh // 2 + int(34 * k) + bh + int(8 * k))
        y = inner.y
        for line in lines:
            hudtext.blit(surface, line, pygame.Rect(inner.x, y, inner.w,
                                                    line.get_height()))
            y += line.get_height() + 4
        # the range and the choice (Draw_Board_Popup_, :2750-2762)
        y += int(18 * k)
        cols = (inner.x + inner.w // 6, inner.centerx, inner.right - inner.w // 6)
        for i, (x, v) in enumerate(zip(cols, (cp["min"], cp["marines"],
                                              cp["max"]))):
            mid = i == 1
            t = style.render_text(
                str(v), big if mid else size,
                system.colour("text_primary" if mid else "text_secondary"))
            surface.blit(t, t.get_rect(midtop=(x, y)))
        y += big + int(14 * k)
        bar = pygame.Rect(cols[0], y, cols[2] - cols[0], max(6, int(16 * k)))
        hud.field(surface, bar, scale)
        self.rects["bar"] = bar
        span = max(1, cp["max"] - cp["min"])
        shown = self._drag[2] if self._drag else cp["marines"]
        fill = bar.copy()
        fill.w = int(bar.w * (shown - cp["min"]) / span)
        pygame.draw.rect(surface, hudtext.colour("value")[:3], fill)
        less = pygame.Rect(bar.x - bh - 8, bar.centery - bh // 2, bh, bh)
        more = pygame.Rect(bar.right + 8, bar.centery - bh // 2, bh, bh)
        busy = self._pending is not None
        for key, r, word in (("less", less, "<"), ("more", more, ">")):
            hud.small_button(surface, r, scale, "disabled" if busy else
                             "normal", word, style_renderer=style)
            self.rects[key] = r
        y = bar.bottom + int(34 * k)
        bw = (inner.w - int(40 * k)) // 2
        for n, (key, word) in enumerate((("raid", "RAID"),
                                         ("capture", "CAPTURE"))):
            r = pygame.Rect(inner.x + n * (bw + int(40 * k)), y, bw, bh)
            hud.small_button(surface, r, scale, "normal", word,
                             style_renderer=style)
            self.rects[key] = r

    # ── input ──────────────────────────────────────────────────────
    def click(self, x, y, state, client, sources=None):
        """True when a popup took the click."""
        kind = self.showing(state)
        if kind is None:
            return False
        if kind == "notice":
            self.notice = None              # a click anywhere closes it
            return True
        if kind in ("local", "scan") and self.view.card_at(x, y):
            # DEVIATION `scan_card_click` (Data, work order 297): a click
            # on a row with a card keeps the scan open
            # — the original's view closes on any click (cmbtdrw1.cpp:156-247);
            # every other click still closes it
            return True
        if kind == "local":
            self.local_unit = None          # any click closes it (:221)
            return True
        fields = getattr(state, "fields", None)
        if kind == "scan":
            f = exit_field(fields)
            if f is not None:
                client.activate_field(f.index)
            return True
        cp = engine_popup(state)
        if self._pending and (cp["marines"] != self._pending[0] or
                              time.monotonic() - self._pending[1] > ARROW_WAIT):
            self._pending = None
        key = next((k for k, r in self.rects.items()
                    if r.collidepoint(x, y)), None)
        if key is None or (key in ("less", "more", "bar") and self._pending):
            return True
        if key == "bar":                    # the scroll field, held
            self._drag = (cp["min"], cp["max"], None)
            self.motion(x)
            return True
        if key == "less" and cp["marines"] <= 0 or \
                key == "more" and cp["marines"] >= cp["max"]:
            return True                     # the original's own guards (:1638-1644)
        f = board_field(fields, key)
        if f is not None:
            client.activate_field(f.index)
            if key in ("less", "more"):
                self._pending = (cp["marines"], time.monotonic())
        return True

    def _native_x(self, x):
        bar = self.rects["bar"]
        return SLIDER[0] + (x - bar.x) * SLIDER[2] / max(1, bar.w)

    def motion(self, x):
        """The bar under the pointer shows the choice its place gives."""
        if self._drag and "bar" in self.rects:
            low, high, _v = self._drag
            self._drag = (low, high, slider_value(int(self._native_x(x)),
                                                  low, high))

    def release(self, state, client):
        """Letting go of the bar clicks the scroll field at the place that
        gives the shown choice; the wire's choice is shown after."""
        drag, self._drag = self._drag, None
        cp = engine_popup(state)
        if not drag or drag[2] is None or cp is None or \
                drag[2] == cp["marines"]:
            return
        f = next((f for f in getattr(state, "fields", None) or []
                  if f.index and (f.x, f.y) == SLIDER[:2]), None)
        if f is not None:
            client.inject_click(*slider_point(drag[2], cp["min"], cp["max"]))
            self._pending = (cp["marines"], time.monotonic())

    def cancel(self):
        """The bar let go while HD holds its frame or shows the game's
        picture (work order 226 A, D13): the drag ends, nothing is sent."""
        self._drag = None

    def key(self, key, state, client):
        """ESC: the board popup's own hotkey; closes HD's scan view."""
        kind = self.showing(state)
        if kind == "notice":
            self.notice = None              # any key closes the box
            return True
        if kind is None or key != pygame.K_ESCAPE:
            return kind is not None
        if kind == "local":
            self.local_unit = None
        elif kind == "board":
            f = next((f for f in getattr(state, "fields", None) or []
                      if f.index and f.hotkey == ESC), None)
            if f is not None:
                client.activate_field(f.index)
        else:
            f = exit_field(getattr(state, "fields", None))
            if f is not None:
                client.activate_field(f.index)
        return True

    def update(self, state):
        """Clear the arrow's wait once its effect is on the wire."""
        cp = engine_popup(state)
        if self._pending and (cp is None or cp["marines"] != self._pending[0]):
            self._pending = None
