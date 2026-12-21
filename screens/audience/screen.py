"""The diplomacy audience (wire ids 57, 58) — work order 185, part 10.

The original's `DIP_SCRN::Diplomacy_Screen_` (the player's, from the
Races screen: 57) and `Npc_Diplomacy_Screen_` (an AI's — at turn start or
on a sneak attack: 58), one screen for both; the reading is
`dev:doc/audience_reading.md`, the brief `dev:doc/brief_audience.md`.

**IT CLAIMS THE IDS ONLY WITH OPEN FIX 47's "DIPL" BLOCK ON THE WIRE**
(`auwire.claims`), and the ids themselves exist only with open fix 46.
Both are applied since work order 186 (orion2re `8aea1a25`, `ba9b6bc6`)
and the player's audience (57) was walked live on that engine; on an
engine without them the audience runs under its caller's id and stays the
game's picture, as before.

**WHAT IT SENDS** — ACTIVATE_FIELD, the field found in the list on the
wire when the byte goes out (decision 20), nothing the player did not
choose (decision 65):

    a menu item          its field: the list's type-10 fields in y order,
                         the title first (the list returns the chosen
                         field, fields.cpp:1640-1688 — measured live in
                         part 9: Good Bye by activation left the audience)
    a statement          its one full-screen field, on any click
    the system picker    a star's own hidden field, only one the original
                         takes, or CANCEL's (`aupicker`, open fix 109)

Refused before it goes out (decision 33): a disabled item — the list
ignores it (fields.cpp:1647-1649). No keys are sent: the list's fields
carry no hotkey.

A right click is the original's help (TRANSCRIPTION `audience_help`, work
order 200): the audience builds its list per menu at run time
(`Setup_Diplomacy_Help_`, one row per item and the whole screen last,
dip_scrn_main.cpp:1966-1993; `Setup_Full_Screen_Diplomacy_Help_` on a
statement, :2028-2043), and open fix 69 puts that list on the wire
(`core/helplist`): HD walks it at the native point under the pointer, as
`Check_Help_List_` does. The HD menu stands where the original's does, so
the rows meet. Without the block nothing opens.
"""
import logging

from core import helplist
from core import nativeview as nat
from core.screen_base import ScreenBase
from core import nativedraw as nd

from . import audraw, auwire

log = logging.getLogger("audience")


class AudienceScreen(ScreenBase):
    SCREEN_NAME = "audience"
    #: Its picture moves only with input, the game and the window, except
    #: while the ambassador's clip (or the glow loop held after it) runs
    #: (`auvideo`, work order 359): the draw gate asks the INSTANCE
    #: (`core/drawgate.still`), so a player without clips, or with one that
    #: has ended and has no glow, is gated like every still screen and one
    #: with a moving clip draws every frame (work orders 273, 415).
    @property
    def STILL(self):
        from . import auvideo
        return not auvideo.PLAYER.moving

    # Literal, as every screen's is (the id check reads them off the
    # source); `augeom` names the same, and the smoke group holds the two.
    GAME_SCREEN_ID = 57
    #: 85: the system picker over the audience (open fix 109, work order
    #: 322 E, `aupicker`).
    EXTRA_SCREEN_IDS = (58, 85)
    SHELL_WORN = True
    #: THE SCREEN SHELL (work order 225): the audience has no title in the
    #: game (no plate) and is ONE picture — the room, the ambassador, the
    #: statement and the menu over them — so its 640x480 stage is fitted,
    #: in proportion, into the rectangle's full height, centred (the
    #: `stage` box, `core.panelmap`).
    REGIONS = (("stage", (0, 0, 639, 479), True, True),)
    SHELL_STAGE = "stage"
    USE_FRAME = False
    ASTRA_AUTO = True       # ASTRA EXTENSION: Astra's frame, title + caps over it
    ASTRA_GLASS = False

    def __init__(self, app):
        super().__init__(app)
        self._state = None
        self._view = None
        #: the gold menu's rows as drawn over a film, else None (`audraw`)
        self.film_rows = self.film_box = None

    # ── The dispatcher's and the gate's questions ────────────────────

    def exit(self):
        from . import aumood, auvideo
        auvideo.PLAYER.stop()
        aumood.leave()
        super().exit()

    def claims(self, game_state):
        return auwire.claims(game_state)

    def wants_original(self):
        return self._view is not None and not self._view.draws

    def handover_is_modal(self):
        return self._view is not None and \
            self._view.state == auwire.GAME_BOX

    def modal_is_box(self):
        # GAME_BOX with DIPL on the wire (not "no DIPL block").
        return self.handover_is_modal() and self._view.audience is not None

    def fallback_reason(self):
        if self._view is not None and not self._view.draws:
            return self._view.reason
        return ""

    # ── Per frame ─────────────────────────────────────────────────────

    def update(self, game_state=None):
        if game_state is not None and game_state is not self._state:
            self._state = game_state
            self._view = auwire.View(game_state)

    def hovered(self, rect):
        from core import mouse as mouse_input
        return rect.collidepoint(*mouse_input.pos())

    def native_at(self, screen_x, screen_y):
        """The 640x480 point under window (x, y), or None."""
        return nat.from_hd_point(self.layout.to_ref(screen_x, screen_y),
                                 self.layout)

    def pointer_native(self):
        from core import mouse as mouse_input
        return self.native_at(*mouse_input.pos())

    def render(self, surface):
        self._render_background(surface)
        if self._view is not None and self._view.draws:
            audraw.draw(surface, self, self._view)
        # last, as on every screen: a right click opens it (HLPL), and an
        # open popup takes the next click or key (work order 224, D2)
        self.render_help(surface)

    # ── Sending ──────────────────────────────────────────────────────

    def send(self, field, label):
        if field is None or not self.app.connected:
            return False
        log.info("audience: %s -> field %d", label, field.index)
        self.app.client.activate_field(field.index)
        return True

    def open_help_at(self, screen_x, screen_y):
        state = getattr(self.app.client, "state", None)
        p = nat.from_hd_point(self.layout.to_ref(screen_x, screen_y),
                              self.layout)
        row = self._film_row(screen_x, screen_y)
        if row is not None and self._view is not None and \
                row < len(self._view.items()):
            # over a film the rows stand elsewhere: help at the field's own
            # (the last frame's row may be gone from a smaller menu: WO 426)
            f = self._view.items()[row][1]
            p = ((f.x + f.x_end) // 2, (f.y + f.y_end) // 2)
        hid = helplist.help_at(getattr(state, "help_list", None), *p) \
            if p is not None else None
        if hid is None:
            return False
        self.help.open(hid, *(self.helptext.entry(hid) or
                              self.helptext.missing_entry(hid)))
        return True

    def _film_row(self, x, y):
        """The index of the gold menu's row under (x, y), or None."""
        for n, r in enumerate(self.film_rows or ()):
            if r.collidepoint(x, y):
                return n
        return None

    def handle_click(self, screen_x, screen_y):
        if self.help_consumes_click(screen_x, screen_y):
            return None
        state = getattr(self.app.client, "state", None)
        live = auwire.View(state) if state is not None else None
        if live is None or not live.draws:
            return None
        if live.state == auwire.STATEMENT:
            self.send(live.fields[0], "statement")
            return None
        if live.state == auwire.PICKER:
            from . import aupicker
            got = aupicker.click(self, state, live.picker, screen_x,
                                 screen_y, self.native_at(screen_x, screen_y))
            if got is not None:
                self.send(*got)
            return None
        for n, (item, f) in enumerate(live.items()):
            where = self.film_rows[n] if self.film_rows and \
                n < len(self.film_rows) else \
                nd.rect(self.layout, (f.x, f.y, f.x_end, f.y_end))
            if where.collidepoint(screen_x, screen_y):
                if item["enabled"]:
                    self.send(f, f"item {item['text'].strip()!r}")
                return None           # a disabled item: refused
        return None
