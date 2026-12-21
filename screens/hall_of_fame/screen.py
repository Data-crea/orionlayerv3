"""The Hall of Fame (wire id 14) — work order 188, Part 6.

`SCORE::Hall_Of_Fame_Screen` (score.cpp, the function of that name): ten entries, score
descending, numbered 1-10 (the numbers are the picture's), four columns —
the player's name, the race's name, the difficulty's word, the score — drawn
from HOF.M2 as the engine loaded it; no header row (the picture has none).
Reached from the main menu's HALL OF FAME (its field resolved by hotkey,
`screens/main_menu`) and at the end of a game (the new entry flashes).
There is no empty state in the original: a missing or bad file is replaced
by the engine with ten default entries (`Hall_Of_Fame_Screen`'s load step, score.cpp `Create_Default_HOF_File`), so HD never
draws an empty table either — without HOFM it does not claim the id.

**IT CLAIMS 14 ONLY WITH OPEN FIX 50's "HOFM" BLOCK** (`core/hofblocks.py`):
the entries are the engine's, never read from a file of ours (decision 60's
reasoning — the engine may rewrite HOF.M2 on entry).

**WHAT IT SENDS**: one ACTIVATE_FIELD — the screen's full-screen field with
ESC as its hotkey (`Init_Hall_Of_Fame_Screen`, `screen_field_handle`), the
original's only way out — on a click anywhere or ESC. Every other key goes
through `core.keyfwd.forward` (work order 230 E), the one rule all screens
share; the engine's `Add_Multi_Hot_Key_Field("C")` field (`exit_hotkey_handle`)
is live, so Alt+C reaches the game, which then re-creates the default file
and the table (`Hall_Of_Fame_Screen`'s `Create_Default_HOF_File` branch) —
destructive and without a confirmation in the original too (TRANSCRIPTION,
parity). UNVERIFIED `reset_key`: never run live; whether Data wants the key
withheld is his decision (work order 437 F8).

WITH A PAINTED FRAME (work order 361, HD EXTENSION `plate_frame`): when a
mod's `frames/hall_of_fame.png` is drawn (`core.frameslot`) it fills the
whole window, and the title, the rank numbers and the ten rows' four
columns sit in the plate's own fields, `layout.json`'s `frame_fields`
(measured off the picture in the frame's 3840x2160 pixels); the picture
is empty there, so the words stay the player's language, and no HUD panel
is drawn.

Marks (`layout.json`): DEVIATION `hud_table`, DEVIATION `flash`, HD
EXTENSION `plate_frame`, UNVERIFIED `reset_key`. Work order 361 removed HD
EXTENSION `exit_button`: the original has no button either.
"""
import logging
import time

import pygame

from core import frameslot
from core import lang
from core import palette
from core.hud import blocks as hud
from core.hud import shell
from core.hud import system
from core.hud import tables
from core.hud import text as hudtext
from core.screen_base import ScreenBase

log = logging.getLogger("hall_of_fame")

#: The columns' native extents (score.cpp:407-437): name 164..281, race
#: 292..354, difficulty 364..449, score right-aligned at 500; the row's own
#: field starts at 139 (:542-547). HD keeps the proportions inside its
#: table: each column is a fraction of 139..500.
COLUMNS = (("name", 164, 281, "left"), ("race", 292, 354, "left"),
           ("difficulty", 364, 449, "left"), ("score", 458, 494, "right"))  # ui_system: clear of the lit row band
TABLE_X0, TABLE_X1 = 139, 500
#: The flash's pace: one step every 6 draw ticks of 55 ms (score.cpp:
#: 397-405) — the lit row blinks at twice that period.
FLASH_MS = 6 * 55
#: The words' size and the columns' margin inside the panel, reference px
#: (the shell's layout scales them).
REF_FONT, REF_PAD = 30, 28


def rank_colour(n):
    """The skin's colour of rank `n` (1-3), or None: HD EXTENSION
    `rank_colours` (Data's work order of 30 November 2026). A skin with
    colors.json [hall_of_fame] `tinted` true (the monochrome mod) names
    them `rank1`..`rank3`: gold, silver, bronze; otherwise nothing changes. Tied to
    the PLACE, never to a name or an entry."""
    if not 1 <= n <= 3:
        return None
    return skin_colour("rank%d" % n)


def skin_colour(key):
    """[hall_of_fame] `title` / `title_fill` of the skin, or None."""
    sec = palette.section("hall_of_fame")
    v = sec.get(key) if sec.get("tinted") else None
    return tuple(int(c) for c in v[:3]) if v else None


def row_outline(surface, rect, colour, scale):
    """A thin line in the rank's colour round a whole row, softly
    translucent: the place is marked, the row's dark ground stays."""
    w = max(1, int(round(1.6 * scale)))
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(layer, (*colour, 170), layer.get_rect(), w,
                     border_radius=max(2, int(3 * scale)))
    surface.blit(layer, rect.topleft)


def exit_field(fields):
    """The full-screen field with ESC as its hotkey (`Init_Hall_Of_Fame_Screen`, `screen_field_handle`)."""
    return next((f for f in fields or [] if getattr(f, "index", 0) > 0
                 and f.hotkey == 0x1B and (f.x, f.y, f.x_end, f.y_end) ==
                 (0, 0, 639, 479)), None)


class HallOfFameScreen(ScreenBase):
    SCREEN_NAME = "hall_of_fame"
    GAME_SCREEN_ID = 14
    USE_FRAME = False
    SHELL_WORN = True
    ASTRA_AUTO = True

    def __init__(self, app):
        super().__init__(app)
        self._state = None
        self._data = {}
        # THE SHELL (work order 225): the title plate and the table in the
        # content rectangle. NO BUTTON (work order 361): the original has
        # none — a click anywhere or ESC leaves (`Init_Hall_Of_Fame_Screen`, `screen_field_handle`).
        self.shell = shell.Shell(title=lambda: self.words("title"))

    def enter(self, game_state=None):
        super().enter(game_state)
        self._data = self.app.res.load_json(
            "screens/hall_of_fame/layout.json", {}) or {}

    def claims(self, game_state):
        return getattr(game_state, "hall_of_fame", None) is not None

    def wants_original(self):
        return False

    def update(self, game_state=None):
        if game_state is not None:
            self._state = game_state

    def words(self, key):
        return ((self._data.get("words") or {}).get(key) or key.upper())

    # ── drawing ───────────────────────────────────────────────────────
    def render(self, surface):
        self._render_background(surface)
        hof = getattr(self._state, "hall_of_fame", None)
        if hof is None:
            return
        L = self.ref_layout
        s = L.scale
        # HD EXTENSION ui_system: names, races, difficulty and rank are the
        # `body` role, the score figure the `metric` role, the column words
        # the `table_header` role in text_secondary (was one 30 px size).
        size = system.font(L, "body")
        msize = system.font(L, "metric")
        rows = hof["rows"]
        if self._render_plate(surface, rows, hof):
            self.render_shell(surface)
            return
        # ONE PANEL, the shell's whole rectangle above the row (work order
        # 225): the `table` box — the screen's own box, so the mod frame
        # slot has a layout to paint for — and the ten rows share its
        # inner height.
        panel = self.box_screen_rect("table") or self.shell.panels(L)
        if self._astra_frame():
            from core import shellconsole
            shellconsole.glass(surface, panel)
        else:
            hud.panel(surface, panel, s, dense=True)
        inner = shell.inner(panel, L).inflate(-2 * int(REF_PAD * s), 0)
        row_h = inner.h // max(1, len(rows))

        def column_rect(x0, x1, y):
            span = TABLE_X1 - TABLE_X0
            a = inner.x + (x0 - TABLE_X0) * inner.w // span
            b = inner.x + (x1 - TABLE_X0) * inner.w // span
            return pygame.Rect(a, y, b - a, row_h)
        # The rank numbers 1-10 stand at the rows' own fields (x 139-155,
        # score.cpp:542-547). The original has NO header row; the one drawn
        # here is HD's (INVENTION `ui_polish_header`): column words above the rows.
        label = system.colour("text_secondary")
        gold = system.colour("gold")
        y = inner.y
        head_h = int(row_h * 0.6)
        head = pygame.Rect(inner.x - int(REF_PAD * s) // 2, y,
                           inner.w + int(REF_PAD * s), head_h)
        tables.table_header(surface, head, s)
        # HD EXTENSION ui_final: the header +7 % over its role, so it is not
        # weaker than the rows it heads (same colour, same band).
        hsize = int(system.font(L, "table_header") * 1.07)
        for key, x0, x1, align in (("rank", TABLE_X0, 157, "right"),) \
                + COLUMNS:
            r = column_rect(x0, x1, y)
            r.h = head_h
            if key == "rank":      # grows to the left, clear of the Name word
                r.x, r.w = r.right - max(r.w, int(70 * s)), max(r.w, int(70 * s))
            hudtext.blit(surface, self.style.render_text(
                self.words("col_" + key), hsize, label[:3]), r, align=align)
        y += head_h
        row_h = (inner.bottom - y) // max(1, len(rows))
        flash_on = (int(time.monotonic() * 1000) // FLASH_MS) % 2 == 0
        ink = system.colour("text_primary")
        for row in rows:
            n = rows.index(row) + 1
            top = n <= 3
            if row["record"] == hof["flash"] and hof["flash"] >= 0 and \
                    flash_on:
                hud.panel(surface, pygame.Rect(inner.x, y, inner.w, row_h),
                          s, lit=True, dense=True)
            rank_col = rank_colour(n) or gold
            if top:
                # HD EXTENSION ui_polish: ranks 1-3 wear a thin accent bar
                # and the brighter value colour, and a size step larger.
                # LOOK EXCEPTION marking: the top ranks' thin accent bar
                pygame.draw.rect(surface, rank_col[:3], pygame.Rect(
                    inner.x - int(REF_PAD * s) // 2, y + 4, max(3, int(4 * s)),
                    row_h - 8))
            rsize = int(size * 1.1) if top else size
            rank = self.style.render_text(str(n), rsize, (
                rank_col[:3] if top else label[:3]))
            hudtext.blit(surface, rank, column_rect(TABLE_X0, 157, y),
                         align="right", ink=False)
            values = {"name": row["name"], "race": row["race"],
                      "difficulty": row["difficulty_word"],
                      "score": str(row["score"])}
            for key, x0, x1, align in COLUMNS:
                r = column_rect(x0, x1, y)
                # the engine's own name, race word and figures: verbatim, so
                # a name that equals a translation key is not translated
                # (work order 407)
                with lang.verbatim():
                    fs = msize if key == "score" else size
                    t = self.style.render_text(
                        values[key], int(fs * 1.08) if top else fs,
                        rank_col[:3] if (top and (key == "score"
                                                  or rank_colour(n)))
                        else ink[:3])
                if t.get_width() > r.w + int(40 * s) and align == "left":
                    # the original fits race and difficulty to their
                    # windows (score.cpp:363-385); HD lets a long word run
                    # into the gap and no further
                    t = t.subsurface(pygame.Rect(0, 0, r.w + int(40 * s),
                                                 t.get_height()))
                # by the line box, not by the ink: a word with a descender
                # ("Ripping_Fang", "Easy") sat higher than its neighbours
                hudtext.blit(surface, t, r, align=align, ink=False)
            y += row_h
        self.render_shell(surface)

    def _plate(self, surface):
        """`frame_fields` and the window's rect when a frame is drawn this
        frame and the layout names its fields, else None."""
        spec = self._data.get("frame_fields")
        if frameslot.astra_boxes(self.app.res, self.SCREEN_NAME):
            return None               # ASTRA EXTENSION: Astra's frame has no bronze plate
        if not spec or frameslot.frame_for(
                self.app.res, self.SCREEN_NAME, *surface.get_size()) is None:
            return None
        return spec, surface.get_rect()

    def _render_plate(self, surface, rows, hof):
        """The painted plate fills the window (HD EXTENSION `plate_frame`):
        its fields are in the 3840x2160 frame's own pixels, and the rank
        numbers and the title, empty in the picture, are written here (a
        word the player's language can change). False without a plate."""
        plate = self._plate(surface)
        if plate is None:
            return False
        spec, box = plate
        pw, ph = spec["picture"]

        def at(x0, x1, y0, y1):
            return pygame.Rect(box.x + x0 * box.w // pw,
                               box.y + y0 * box.h // ph,
                               max(1, (x1 - x0) * box.w // pw),
                               max(1, (y1 - y0) * box.h // ph))
        ink = system.colour("text_primary")
        label = system.colour("text_secondary")
        tx0, ty0, tx1, ty1 = spec["title"]
        tr = at(tx0, tx1, ty0, ty1)
        # HD EXTENSION `rank_colours`: a skin may give the title box a flat,
        # neutral ground (`title_fill`) and the title its own colour
        # (`title`); the glass panel and the secondary text stay the default
        fill = skin_colour("title_fill")
        if fill:
            # LOOK EXCEPTION marking: the skin's own flat, neutral ground of the title box
            pygame.draw.rect(surface, fill, tr)
        else:
            hud.panel(surface, tr, self.ref_layout.scale, dense=True)
        hudtext.blit(surface, self.style.render_text(
            self.words("title"), max(10, int(tr.h * 0.5)),
            (skin_colour("title") or label)[:3]), tr, align="center")
        flash_on = (int(time.monotonic() * 1000) // FLASH_MS) % 2 == 0
        pad = int(spec.get("pad", 12) * box.w / pw)
        for n, (row, (y0, y1)) in enumerate(zip(rows, spec["rows"]), 1):
            field = at(spec["columns"][0][1], spec["columns"][-1][2], y0, y1)
            size = max(10, min(system.font(self.ref_layout, "body"),
                               int(field.h * spec.get("font", 0.62))))
            msize = max(10, min(system.font(self.ref_layout, "metric"),
                                int(field.h * spec.get("font", 0.62))))
            if row["record"] == hof["flash"] and hof["flash"] >= 0 and \
                    flash_on:
                hud.panel(surface, field, self.ref_layout.scale, lit=True,
                          dense=True)
            rank_col = rank_colour(n)
            if rank_col:
                whole = at(spec["rank"][0], spec["columns"][-1][2], y0, y1)
                row_outline(surface, whole.inflate(-int(10 * box.w / pw),
                                                   -int(12 * box.h / ph)),
                            rank_col, self.ref_layout.scale)
            hudtext.blit(surface, self.style.render_text(
                str(n), size, (rank_col or label)[:3]),
                at(spec["rank"][0], spec["rank"][1], y0, y1), align="center",
                ink=False)
            values = {"name": row["name"], "race": row["race"],
                      "difficulty": row["difficulty_word"],
                      "score": str(row["score"])}
            for (key, x0, x1, align) in spec["columns"]:
                r = at(x0, x1, y0, y1).inflate(-2 * pad, 0)
                # the engine's own name, race word and figures: verbatim, so
                # a name that equals a translation key is not translated
                # (work order 407)
                with lang.verbatim():
                    t = self.style.render_text(
                        values[key], msize if key == "score" else size,
                        (rank_col or ink)[:3])
                if t.get_width() > r.w and align == "left":
                    t = t.subsurface(pygame.Rect(0, 0, r.w, t.get_height()))
                # by the line box (see the panel path): one baseline a row
                hudtext.blit(surface, t, r, align=align, ink=False)
        return True

    # ── input: the one way out ─────────────────────────────────────────
    def _leave(self, why):
        state = getattr(self.app.client, "state", None)
        f = exit_field(getattr(state, "fields", None))
        if f is not None and self.app.connected:
            log.info("hall of fame: %s -> field %d", why, f.index)
            self.app.client.activate_field(f.index)

    def handle_click(self, screen_x, screen_y):
        if self.help_consumes_click(screen_x, screen_y):
            return None
        # A click anywhere, as the original (`Init_Hall_Of_Fame_Screen`, `screen_field_handle`)
        self._leave("click")
        return None

    def handle_key_event(self, event):
        if event.key == pygame.K_ESCAPE:
            self._leave("ESC")
        else:
            # Alt+C resets the hall of fame (`Init_Hall_Of_Fame_Screen`, `exit_hotkey_handle`, a multi-hotkey):
            # the one rule every screen shares (work order 230 E)
            from core import keyfwd
            keyfwd.forward(self, event)
        return True

    def handle_key(self, key):
        if key == pygame.K_ESCAPE:
            self._leave("ESC")