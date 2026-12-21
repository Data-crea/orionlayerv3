"""The race report — `RACERPRT::Race_Report_Screen_` (racerprt.cpp:9-155).
Work order 223 Part 8 (Data's decision 6: "REPORT on the Races screen does
not work yet; it is to work").

HD STATE: **BUILT, NOT ACCEPTED.** Decision 61, and a smoke check fails if
this sentence leaves this docstring.

What it is, read in `dev:doc/race_report_reading.md`: the left column
(the race's portrait in its banner colours, its leader's name, personality
and objective, their spies in our empire, its alliances and wars) and, on
the right, Info's Tech Review of THAT race — the same subscreen at the
same places (`INFO::_Tech_Review_Subscreen_`, :140), so this screen is
Info's with another record and another left side.

**NO ID OF ITS OWN.** The game shows the report under Races' 6; the
dispatcher asks this screen first (`SHARES_GAME_SCREEN_ID`) and it takes
the snapshot only when the list is the report's (`rrgeom.is_report`) and
HD knows whose report it is.

**HD STATE `report_player`.** `player_idx` never crosses the wire. Races
remembers the race HD picked after REPORT (`races.report_player`); a report
opened some other way (a hotkey on F12) is not claimed, and the F12 notice
stands as before.

**WHAT HD MAY SEND**: RETURN / ESC — the report's own exit field. The tabs
and the list are local, as on Info (HD STATE `local_navigation`): the
report changes nothing in the game.
"""
import logging

from core.billtext import BillText
from core.estrings import EStrings
from screens.info import infodraw, infoview
from screens.info.screen import InfoScreen, TECH
from screens.info import infogeom as igeom
from core import nativedraw as nd
from screens.races import racesart

from . import rrdraw, rrgeom as geom

log = logging.getLogger("race_report")


class Words:
    """The game's words the column prints (BILLTEXT, ESTRINGS)."""

    def __init__(self, language):
        self._b, self._e = BillText(language), EStrings(language)

    def b(self, index):
        return self._b.message(index) or ""

    def e(self, index):
        return self._e.string(index) or ""


class RaceReportScreen(InfoScreen):
    SCREEN_NAME = "race_report"
    GAME_SCREEN_ID = None
    SHARES_GAME_SCREEN_ID = geom.SHARED_SCREEN_ID
    USE_FRAME = False
    ASTRA_AUTO = True       # ASTRA EXTENSION: Astra's frame, title + caps over it
    SHELL_WORN = True       # work order 225: Info's shell and regions
    #: Info's regions without the tabs' band (work order 239): the report's
    #: left column has no tabs, and its portrait and name stand where
    #: Info's tabs do.
    REGIONS = tuple(r for r in InfoScreen.REGIONS if r[0] != "left_tabs")

    def __init__(self, app):
        super().__init__(app)
        self._player = None
        self._words = None
        self._race_art = racesart.load()

    # ── Which report ──────────────────────────────────────

    def _picked(self):
        races = self.app.dispatcher.screens.get("races") \
            if getattr(self.app, "dispatcher", None) else None
        return getattr(races, "report_player", None)

    def claims(self, game_state):
        if getattr(game_state, "current_screen", None) != \
                geom.SHARED_SCREEN_ID:
            return False
        if not geom.is_report(getattr(game_state, "fields", None)):
            return False
        idx = self._picked()
        raws = getattr(game_state, "player_raw", None) or []
        return idx is not None and 0 <= idx < len(raws)

    def enter(self, game_state=None):
        super().enter(game_state)
        lang = (getattr(self.app, "settings", {}) or {}).get("language", "en")
        self._words = Words(lang)
        self.page, self.tech_tab, self.tech_app = TECH, 0, None
        self._entered = True

    def update(self, game_state=None):
        if game_state is None:
            return
        self._entered = True            # Info's saved tab is not the report's
        super().update(game_state)
        live = [f for f in (getattr(game_state, "fields", None) or [])
                if f.index != 0]
        self._exit = next((f for f in live if (f.x, f.y, f.x_end, f.y_end)
                           == geom.EXIT and f.field_type == geom.TYPE_BUTTON),
                          None)
        self._waited = 0
        picked = self._picked()
        if picked is not None:
            self._player = picked
        self.page = TECH

    def _me(self):
        """The record the Tech Review shows: the report's race."""
        p = self._player
        return self._players[p] if p is not None and \
            0 <= p < len(self._players) else None

    def wants_original(self):
        return False

    def view(self):
        """What the left column draws, from the snapshot alone."""
        me_idx = int(getattr(self._state, "player_num", 0) or 0)
        them = self._me()
        if them is None:
            return None
        n = int(getattr(self._state, "num_players", 0) or 0) or len(
            self._players)
        allies, wars = [], []
        for k in range(min(n, len(self._players))):
            if k == self._player:
                continue
            t = int(them.treaty[k])
            if t == geom.TREATY_ALLIANCE:
                allies.append(self._players[k].race_name)
            elif t >= geom.TREATY_WAR:
                wars.append(self._players[k].race_name)
        spies = int(them.spies[me_idx]) & 0x3F if \
            0 <= me_idx < len(them.spies) else 0
        return {"player": them, "spies": spies, "allies": allies,
                "wars": wars}

    # ── Drawing ───────────────────────────────────────────

    def render(self, surface):
        self._render_background(surface)
        self._boxes, self._hits, self._drawn = {}, {}, []
        layout = self.layout
        from core.hud import blocks as hud
        from core.hud import shell
        # The content panel is the screen's own box (work order 225); the
        # Tech Review's title stands on the shell's plate, as on Info.
        panel = self.box_screen_rect("content_panel")
        hud.panel(surface, panel if panel is not None else
                  nd.rect(layout, geom.CONTENT), self.ref_layout.scale)
        view = self.view()
        if view is None or self._words is None:
            # The left panel stands before the column's data comes, as on
            # Info: the shell's rectangle is never half drawn (225).
            nd.draw_box(surface, self, geom.LEFT_PANEL)
        if view is not None and self._words is not None:
            rrdraw.draw_column(surface, self, view, self._words,
                               self._race_art)
            infoview.tech(self, surface, view["player"])
        if self._astra_frame():     # ASTRA EXTENSION: Info's slanted steel RETURN
            from screens.info import infoconsole
            infoconsole.exit_(surface, self.exit_rect(),
                              infodraw.T("info.exit", "RETURN"), fill=False)
        else:
            shell.draw_button(surface, self.exit_rect(), self.ref_layout,
                              infodraw.T("info.exit", "RETURN"), self.style)
        self.render_shell(surface)
        self.render_help(surface)

    def _title(self):
        """The Tech Review's title, as the report shows only that page."""
        return infodraw.T("info.title.tech", "") or ""

    # ── Input ─────────────────────────────────────────────

    def handle_click(self, screen_x, screen_y):
        if self.help_consumes_click(screen_x, screen_y):
            return None
        p = self._native(screen_x, screen_y)
        from core.hud import shell
        if shell.hit(self.exit_rect(), screen_x, screen_y):
            self._send_exit("RETURN")
            return None
        # the page draws Info's search row and its group folds, so it takes
        # their clicks as Info's Tech Review does (WO 426)
        if self.search.handle_click(screen_x, screen_y):
            return None
        for k in range(4):
            if self._in(p, igeom.tech_tab_rect(k)):
                self.tech_tab, self.tech_app = k, None
                return None
        hit = self._hit(screen_x, screen_y)
        if isinstance(hit, tuple) and hit[0] == "group":
            self.tech_closed ^= {hit[1]}
        elif isinstance(hit, int):
            self.tech_app = hit
        return None

    def open_help_at(self, screen_x, screen_y):
        """`_report_help_list`: entry 263 over the whole screen
        (billhelp.cpp:85-87)."""
        entry = self.helptext.entry(geom.HELP_ID) or \
            self.helptext.missing_entry(geom.HELP_ID)
        self.help.open(geom.HELP_ID, *entry)
        return True

    def _send_exit(self, why):
        if self._exit is None or not self.app.connected:
            return
        log.info("race report: %s -> field %d", why, self._exit.index)
        self.app.client.activate_field(self._exit.index)