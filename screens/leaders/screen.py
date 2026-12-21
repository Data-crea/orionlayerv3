"""Leaders — orion2re SCREEN_OFFICERS (29), `OFFICER::Officers_Screen_`
(officer.cpp:856-1195). Work order 167.

HD STATE: **BUILT, NOT ACCEPTED.** The live part of work order 167 is
parked in `dev:doc/briefs/167-parked-for-data.md` (item L) with its exact
steps. Decision 61, and a smoke check fails if this sentence leaves this
docstring.

Entered from the galaxy map's and the Fleets screen's LEADERS buttons
and from the colony screen. Two views — Colony Leaders and Ship
Officers — four rows of leaders, HIRE / POOL / DISMISS / RETURN, PREV /
NEXT, the view box and the galaxy box; the inventory is
`dev:doc/briefs/167-progress.md` Part A.

**NO OUTER FRAME** (the work order): OFFICER.LBX 0, the full-screen art
the original paints its rails and panels into, is not drawn. What stands
in its place are the inner boxes, drawn in code (DEVIATION
`inner_boxes_drawn`, `ldrdraw`), and everything the original draws ON
that art at its own native rectangle — `ldrgeom` holds every one with
its source line.

THE MODULES, one topic each:

  ldrgeom    the native geometry, sourced
  ldrwire    what one snapshot lets HD believe and send (the six states)
  ldrrows    what a row says: name, cost, status, skills
  ldrpopup   the hire popup: recognised, and its leader identified
  ldrdraw    the left half, the buttons, the strips
  ldrright   the view box and the galaxy box
  ldrdialog  the popup and the skill help box
  ldrinput   what a click, a right click, the pointer and a key do
  ldrart     the original's artwork, extracted by the player

  ldrmap     the galaxy box's and the grid's fields, HD's pointer, and
             what the two strips say

**WHAT HD MAY SEND** is `ldrwire.View.sendable`'s answer and nothing
else. With open fix 30 (`doc/ext_officer_screen_state.patch`, APPLIED in
work order 175) that is every control the original has: the tabs, HIRE,
CANCEL, POOL, DISMISS, PREV / NEXT, the scroll arrows, RETURN, a click on
any leader, a star, a stack or a big icon (`ldrmap`), the popup's two
answers and a native box's own buttons — the game answers in state HD
reads back. On an engine without the fix the list shrinks to what HD can
see the effect of without the block: the tabs, HIRE, CANCEL, RETURN, a
leader FOR HIRE, the popup and the boxes.
"""
import logging


from core import estrings, hestrings, lang, shipstacks, skildesc
from core.hud import blocks as hud
from core.hud import shell
from core.shipparts import ShipPartNames
from core.screen_base import ScreenBase
from core.structs import player as player_struct

from . import ldrart, ldrdialog, ldrdraw, ldrgeom, ldrinput, ldrmap
from core import nativedraw
from core import wheelforward
from . import ldrpics, ldrright, ldrrows, ldrwire
from . import ldrconsole

log = logging.getLogger("leaders")


#: THE SCREEN SHELL (work order 225, `shell_leaders.png`). The native
#: regions each panel carries (`core.panelmap`): the left column — the two
#: tabs and the four leader rows (officer.cpp:836-839, :1975-1991) — and the
#: right half — the view box, its strip with PREV / NEXT, the galaxy box and
#: its strip (officer.cpp:1197-1203, :756, :2102-2105). Hire mode's cost
#: panel (OFFICER.LBX 17 at (300, 441), officer.cpp:797-807) stands in the
#: button row, drawn only: its native rectangle overlaps POOL's and
#: DISMISS's fields, which are shell buttons now.
#:
#: EACH REGION IS WHAT IS DRAWN IN IT, edge to edge (work order 238), so
#: every box stands the shell's `panel_inset` inside its panel on all four
#: sides — the spacing every shell screen has (decision 89). Work order 225
#: took the original's halves (0-299 and 300-639 wide); the original sits
#: its boxes off-centre in them (rows 8 px from the left and 3 from the
#: right, the view box 0 and 10), and the panel's scale multiplied that
#: into 37 / 19 and 8 / 30 window px at 1920x1080. The left region spans
#: the rows' x and runs from the tabs' top to the last row's foot; the
#: right one is the view box's x, from its top to the map strip's foot.
_ROW_X1, _ROW_Y1, _ROW_X2, _ = ldrdraw.row_box(0)
_LEFT = (_ROW_X1, ldrgeom.TAB_DRAW["tab_colony"][1], _ROW_X2,
         ldrdraw.row_box(ldrgeom.ROWS - 1)[3])
_RIGHT = (ldrgeom.VIEW_BOX[0], ldrgeom.VIEW_BOX[1], ldrgeom.VIEW_BOX[2],
          ldrgeom.MAP_STRIP[3])
REGIONS = (("left_panel", _LEFT, True),
           ("right_panel", _RIGHT, True),
           ("hire_panel", (300, 441, 536, 470), False))
#: The buttons of the row, in the original's order left to right
#: (officer.cpp:2831-2908); CANCEL stands where hire mode shows it.
ROW = (("hire", 0), ("pool", 1), ("dismiss", 2), ("cancel", 3),
       ("return", "action"))


class LeadersScreen(ScreenBase):
    SCREEN_NAME = "leaders"
    #: Its picture moves only with input, the game and the window: a frame
    #: that would draw it again is not drawn (work order 273, `core/drawgate`).
    STILL = True
    GAME_SCREEN_ID = ldrgeom.GAME_SCREEN_ID   # 29, orion2_consts.h:484
    USE_FRAME = False
    SHELL_WORN = True
    REGIONS = REGIONS

    def __init__(self, app):
        super().__init__(app)
        self._state = None
        self._view = None
        self._waited = 0
        self._last_view = None
        self._rows = []
        self._hover = None          # leader id under the pointer
        self._skill_help = None     # (title, body) of HD's help box
        self._scan = None           # HD's pointer in the map (ldrmap)
        self._big = None            # the big icon under it (ldrmap)
        self._parts = None
        self._data = {}
        self._shown = ({}, False, None)   # buttons, hire mode, mode
        self._words = None
        self._skills = None
        self._art = ldrart.load()
        self.shell = shell.Shell(
            title=self._title, row=True,
            buttons=[(k, ldrdraw.BUTTON_WORDS[k], slot) for k, slot in ROW],
            visible=self._row_visible, enabled=self._row_enabled,
            selected=self._row_selected)

    # ── The shell and the map ─────────────────────────────

    def _title(self):
        """The plate's word: the galaxy map's nav label that opens this
        screen (layout.json `title`; the original's is OFFICER.LBX art)."""
        return lang.tr(self._data.get("title", "Leaders"))

    def panel_rect(self, name):
        return self.box_screen_rect(name)

    def _row_visible(self, key):
        live, hire_mode, _mode = self._shown
        return key != "cancel" or "cancel" in live

    def _row_enabled(self, key):
        live = self._shown[0]
        return key == "return" or key in live

    def _row_selected(self, key):
        # The original's frame 1: POOL in mode 1, DISMISS in mode 2
        # (officer.cpp:778-839) — "selected" (decision 92).
        mode = self._shown[2]
        return (key, mode) in (("pool", 1), ("dismiss", 2))

    # ── Lifecycle ─────────────────────────────────────────

    def enter(self, game_state=None):
        super().enter(game_state)
        self._data = self.app.res.load_json(
            "screens/leaders/layout.json", {}) or {}
        language = (getattr(self.app, "settings", {}) or {}).get(
            "language", "en")
        self._words = ldrrows.Words(estrings.EStrings(language),
                                    hestrings.for_app(self.app), language)
        self._skills = skildesc.for_app(self.app)
        self._parts = ShipPartNames(language)
        self._waited, self._hover, self._skill_help = 0, None, None
        self._scan = self._big = None
        self._last_view = None
        self._shown = ({}, False, None)
        self._help_doc = self.app.res.load_json(
            "screens/leaders/help.json", {}) or {}
        self.update(game_state)

    def update(self, game_state=None):
        if game_state is None:
            return
        self._state = game_state
        own = ldrwire.is_officer_list(getattr(game_state, "fields", None))
        self._waited = 0 if own else \
            self._waited + self.new_snapshot(game_state)
        self._view = ldrwire.View(game_state, self._waited,
                                  self._warlord_of, self._last_view)
        if self._view.view_known:
            if self._last_view is not None and \
                    self._view.view != self._last_view:
                # TRANSCRIBED (work order 208 B6): `Change_Screen_Type_`
                # clears the scanned small and big ship on a tab change
                # (officer.cpp:1841-1846) — the map strip goes empty — and
                # leaves the scanned star alone.
                if self._scan is not None and self._scan[0] == "icon":
                    self._scan = None
                self._big = None
            self._last_view = self._view.view
        if self._view.state == ldrwire.READY:
            # What the buttons looked like the last time the list was
            # this screen's. A box or the popup REPLACES the list, and
            # the original keeps drawing the screen under it unchanged
            # (the auto function, mainpups.cpp:829-837), so HD draws the
            # buttons it last read rather than none.
            self._shown = (dict(self._view.buttons), self._view.hire_mode,
                           self._view.mode)
        self._rows = (ldrrows.build(self._view, game_state, self._words,
                                    self._warlord_of)
                      if self._view.draws and self._words else [])

    def _warlord_of(self, player):
        """`_player[player].traits[TRAIT_WARLORD]` (officer.cpp:93)."""
        raws = getattr(self._state, "player_raw", None) or []
        if not 0 <= int(player) < len(raws):
            return False
        traits = player_struct.traits(player_struct.parse(raws[player]))
        return bool(traits[30]) if len(traits) > 30 else False

    def wants_original(self):
        """Hand over only for the two refusals (decision 22). WAITING
        keeps HD's own picture up — the no-glimpse rule of work order
        166 A — and a native box or the popup is drawn over it."""
        return self._view is not None and not self._view.draws

    def fallback_reason(self):
        return self._view.reason if self._view else ""

    @property
    def problems(self):
        return [self._view.reason] if self.wants_original() else []

    # ── Drawing ───────────────────────────────────────────

    def render(self, surface):
        self._render_background(surface)
        art, view = self._art, self._view
        for name in ("left_panel", "right_panel"):
            r = self.panel_rect(name)
            if r is not None and not ldrconsole.active():   # (Astra's frame)
                hud.panel(surface, r, self.app.layout.scale)
        slots = self._slots()
        ldrpics.choose(self._lit())      # HD EXTENSION `graphics_mods`
        ldrdraw.draw_frame_boxes(surface, self, slots, art)
        ldrdraw.draw_empty(surface, self, slots)
        if view is not None and view.draws:
            ldrright.draw_view_box(surface, self, view, self._state, art)
        ldrright.draw_galaxy_box(surface, self, self._state, art)
        ldrdraw.draw_rows(surface, self, self._rows, art, self._lit())
        if ldrconsole.active():             # ASTRA EXTENSION: Astra's frame
            ldrconsole.corners(surface, self, ldrgeom.GALAXY_BOX)
            ldrconsole.row_edges(surface, self, *self._edge_slots())
        self._draw_buttons(surface)
        self._draw_strips(surface)
        if ldrconsole.active():
            ldrconsole.shell(surface, self)
            if not (self._shown and self._shown[1]):
                ldrconsole.cover(surface, self)
        else:
            self.render_shell(surface)
        with self.island():
            if view is not None and view.state == ldrwire.POPUP:
                ldrdialog.draw_popup(surface, self, view,
                                     self._popup_words(), art, self._state)
            if view is not None and view.state == ldrwire.IN_BOX:
                from screens.fleets import fltbox
                fltbox.draw(surface, self, self._state)
            if self._skill_help is not None:
                ldrdialog.draw_skill_help(surface, self, *self._skill_help,
                                          art)
        self.render_help(surface)

    def render_over_frame(self, surface):
        """Drawn after the painted frame (main.py): CANCEL stands on the
        frame's steel, where the field list has no window."""
        if ldrconsole.active():
            ldrconsole.over_frame(surface, self)

    def _edge_slots(self):
        """({selected slots}, {slots under the pointer}) for the rows' edges."""
        block = self._view.block if self._view else None
        sel_id = int(block.get("selected", -1)) if block is not None else -1
        selected = {r.slot for r in self._rows if r.index == sel_id and sel_id >= 0}
        hover = {r.slot for r in self._rows
                 if self._hover is not None and r.index == self._hover}
        return selected, hover

    def _slots(self):
        """{row: Row or None} for the row boxes' pictures (work order
        237), or None while the view is not drawn — then no row is
        called empty."""
        if self._view is None or not self._view.draws:
            return None
        return {i: next((r for r in self._rows if r.slot == i), None)
                for i in range(ldrgeom.ROWS)}

    def background_first(self):
        """The screen's own picture place (`ldrpics`, DEVIATION
        `own_background`)."""
        return ldrpics.path("screen")

    def _lit(self):
        """The leaders drawn in the selected colours: the one under the
        pointer (`_officer_scanned`, officer.cpp:1397) and, with the
        block, the selected one (:3608-3622)."""
        lit = set()
        if self._hover is not None:
            lit.add(self._hover)
        block = self._view.block if self._view else None
        if block is not None:
            for key in ("selected", "scanned"):
                if int(block.get(key, -1)) >= 0:
                    lit.add(int(block[key]))
        return lit

    def _draw_buttons(self, surface):
        """In the order `Draw_Officer_Screen_` draws them (officer.cpp:
        778-839), which is what lets hire mode's panel cover POOL and
        DISMISS as it does in the original."""
        view, art = self._view, self._art
        if view is None:
            return
        live, hire_mode, mode = self._shown
        colony = view.view == ldrgeom.VIEW_COLONY
        # HIRE, POOL, DISMISS, CANCEL and RETURN are the shell's row
        # (work order 225): drawn by `render_shell`, hit by `shell_click`.
        if hire_mode:
            self._draw_hire_panel(surface)
        for name in ("prev", "next"):
            if ldrconsole.active():         # ASTRA EXTENSION: Astra's frame
                ldrconsole.arrow(surface, self, name)
            else:
                ldrdraw.draw_button(surface, self, art, name)
        if not colony and not ldrconsole.active():
            ldrdraw.draw_button(surface, self, art, "scroll_up")
            ldrdraw.draw_button(surface, self, art, "scroll_down")
        tabs = ldrdraw.tab_rects(self)
        if ldrconsole.active():
            for key in ("tab_colony", "tab_ship"):
                on = colony if key == "tab_colony" else not colony
                ldrconsole.tab(surface, self, tabs[key], ldrdraw.BUTTON_WORDS[key], on)
            return
        ldrdraw.draw_button(surface, self, art, "tab_colony",
                            frame=1 if colony else 0,
                            window=tabs["tab_colony"])
        ldrdraw.draw_button(surface, self, art, "tab_ship",
                            frame=0 if colony else 1,
                            window=tabs["tab_ship"])

    def editor_dormant(self, box):
        """The hire panel shows only in hire mode."""
        if box.name == "hire_panel":
            return not (self._shown and self._shown[1])
        return super().editor_dormant(box)

    def _draw_hire_panel(self, surface):
        """OFFICER.LBX 17 at (300, 441) and the cost of the leader under
        the pointer — "%d bcs and %d bc/turn" or "%d bcs, no
        maintenance" (officer.cpp:796-808)."""
        art = self._art
        x, y = ldrgeom.HIRE_PANEL_AT
        w, h = ldrgeom.HIRE_PANEL_SIZE
        # A glass panel where the original draws OFFICER.LBX 17 (work
        # order 175, DEVIATION `view_box_glass`'s reason: decision 71).
        if ldrconsole.active():             # ASTRA EXTENSION: Astra's frame
            ldrconsole.box(surface, self, None, "hire",
                           rect=nativedraw.rect(self.layout, (x, y, x + w - 1, y + h - 1)))
        else:
            nativedraw.draw_box(surface, self, (x, y, x + w - 1, y + h - 1))
        if self._hover is None or self._view is None:
            return
        from core import leaderskills as ls
        view = self._view
        cost = ls.hire_cost(view.leaders, self._hover, view.player,
                            self._warlord_of)
        upkeep = ls.maintenance(view.leaders, self._hover, view.player,
                                self._warlord_of)
        template = self._words.hstring(0x129 if upkeep == 0 else 0x121)
        if not template:
            return
        text = hestrings.printf(template, cost) if upkeep == 0 else \
            hestrings.printf(template, cost, upkeep)
        tx, ty = ldrgeom.HIRE_COST_AT
        at = nativedraw.point(self.layout, tx, ty)
        fit_w = nativedraw.rect(self.layout,
                             (tx, ty, tx + ldrgeom.HIRE_COST_FIT_W - 1, ty)).w
        with lang.verbatim():       # the engine's HESTR line (WO 408)
            nativedraw.blit_text(surface, self.style, text, at[0], at[1],
                                 fit_w, nativedraw.font_px(self.layout, "cost"),
                                 ldrdraw.text_colour(art, "normal"))

    def _draw_strips(self, surface):
        """The strip under the view box — the displayed star (colony
        view) or the big icon under the pointer (ship view) — and the one
        under the map: the star or stack under the pointer (`ldrmap`)."""
        view, state = self._view, self._state
        if view is None or view.block is None or state is None \
                or self._words is None:
            return
        if view.view == ldrgeom.VIEW_COLONY:
            text = ldrmap.displayed_star_words(
                state, view, self._words,
                int(view.block.get("star_displayed", -1)))
        else:
            text = ldrmap.big_ship_words(state, view, self._words, self._big)
        ldrdraw.draw_strip(surface, self, ldrgeom.VIEW_STRIP, text, self._art)
        text = ""
        if self._scan is not None and self._scan[0] == "star":
            text = ldrmap.scanned_star_words(state, view, self._words,
                                             self._scan[1])
        elif self._scan is not None:
            icons = getattr(state, "ship_icons", None) or []
            if 0 <= self._scan[1] < len(icons):
                text = shipstacks.fleet_words(
                    state, icons[self._scan[1]], self._words.hstring,
                    self._parts)
        ldrdraw.draw_strip(surface, self, ldrgeom.MAP_STRIP, text, self._art)

    def _popup_words(self):
        """What `ldrdialog.draw_popup` needs to name a leader."""
        from core import leaderskills as ls

        def parts(rec, idx):
            level = ls.shown_level(rec, idx, self._warlord_of)
            title = self._words.estring(ls.level_name_estring(rec, level))
            return level, title, ldrrows.the_word(self._words, idx)
        return {"words": self._words, "name_parts": parts}

    # ── Input — `ldrinput` holds the rules; these only route ──

    def handle_click(self, screen_x, screen_y):
        if self.help_consumes_click(screen_x, screen_y):
            return None
        view = self._view
        modal = view is not None and view.state in (ldrwire.IN_BOX,
                                                    ldrwire.POPUP)
        if modal or self._skill_help is not None:
            with self.island():
                return ldrinput.click(self, screen_x, screen_y)
        key = self.shell_click(screen_x, screen_y)
        if key is not None:
            ldrinput.press(self, key)
            return None
        return ldrinput.click(self, screen_x, screen_y)

    def handle_mousewheel(self, direction, mx, my):
        """The wheel over the ship view's grid or its scroll track goes to
        the ENGINE (HD EXTENSION `wheel_forward`, `core/wheelforward`, open
        fix 132): `FLT2::Fleet_Screen_Big_Icon_Fields_` adds one vertical
        scroll field at `ldrgeom.SCROLL_TRACK` when there are more icons
        than a row holds (flt2.cpp:101, officer.cpp:2752), which
        `fields::Handle_Mouse_Wheel` takes wherever the pointer is
        (fields.cpp:2844-2870); the OFFS block's `first_row` then says where
        the grid went and HD draws that. Nothing moves here; with a box or
        popup up, a skill help open or no CAP_WHEEL, nothing is sent."""
        if self.help_consumes_wheel(direction):
            return True
        view = self._view
        if view is None or view.state != ldrwire.READY or \
                view.view != ldrgeom.VIEW_SHIP or \
                self._skill_help is not None or not any(
                    f.field_type == ldrgeom.TYPE_SCROLL
                    for f in view.fields):
            return False
        return wheelforward.forward(self.app, self.layout, direction, mx, my,
                                    [ldrgeom.GRID_RECT,
                                     ldrgeom.SCROLL_TRACK])

    def handle_right_button(self, down, screen_x, screen_y):
        return ldrinput.right_button(self, down, screen_x, screen_y)

    def open_help_at(self, screen_x, screen_y):
        # A shell button's help is its native field's (help.json keeps the
        # original's rectangles): asked at the field's centre.
        key = self.shell.key_at(self.app.layout, screen_x, screen_y)
        if key is not None:
            return ldrinput.open_help_native(
                self, ldrinput.centre(ldrgeom.button_rect(key)))
        return ldrinput.open_help(self, screen_x, screen_y)

    def handle_mouse_motion(self, screen_x, screen_y):
        ldrinput.hover(self, screen_x, screen_y)
        return super().handle_mouse_motion(screen_x, screen_y)

    def hotkeys_suspended(self):
        """A native box or the hire popup takes keys itself
        (`core.hotkeys`)."""
        return self._view is not None and self._view.state != ldrwire.READY

    def handle_key(self, key):
        if self.help_consumes_key(key):
            return
        if key == ldrinput.KEY_ESC:
            ldrinput.key(self, key)
        else:
            # D P H X S C - + . , (officer.cpp:2822-2990): the one rule
            # every screen shares (work order 230 E)
            super().handle_key(key)
