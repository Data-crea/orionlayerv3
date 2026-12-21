"""Select Race Screen — Portrait grid layout with info panel.

Normal mode (select_race):
  Left:   5x3 portrait grid (13 races + Custom Race as 14th cell)
  Right:  Race name, subtitle, description, Race Traits

Picture mode (select_picture):
  Full:   5x3 portrait grid only (no info panel)
  Bottom: Back / Accept buttons

Custom Race is the 14th grid entry (id=13) with its own portrait.
All positions come from boxes.json (editable with F3).
"""
import json
import math
import os
import logging
import pygame

from core import mouse as mouse_input
from core import estrings, lang, racestuf
from core.screen_base import ScreenBase

log = logging.getLogger("select_race")
TYPE_RADIO = 1          # FIELD_TYPE_RADIO, orion2_consts.h:206
from core import colourstate
from screens.select_race import racepanel, traittip, srconsole
from core import shellconsole
from screens.select_race.renderer import render_race_grid, grid_cell_rect
from screens.select_race.info_panel import (
    render_race_name, render_race_description, render_race_traits,
    description_extent, RACE_PAD,
)


#: Between the description's end and RACE TRAITS, reference px.
TRAITS_GAP = 10


class SelectRaceScreen(ScreenBase):
    SCREEN_NAME = "select_race"
    #: Its picture moves only with input, the game and the window: a frame
    #: that would draw it again is not drawn (work order 273, `core/drawgate`).
    STILL = True
    #: Synthetic, reported by `doc/ext_screen_id.patch` in
    #: `Race_Selection_Screen_`; see `core/screen_names.py`. It was 6
    #: (SCREEN_RACE) until work order 128, which is the Races screen.
    GAME_SCREEN_ID = 51
    USE_FRAME = True
    #: THE SCREEN SHELL (work order 225): the race grid and the info panel
    #: fill the content rectangle above the button row (`boxes.json`, the
    #: same rects at both resolutions), BACK the row's first slot, the
    #: title on the plate (`screenframe`).
    SHELL_WORN = True
    FRAME_TITLE = "Select Race"
    #: THE WAY BACK (work order 177; 174 found none). The original offers
    #: exactly one: ESC, a hot-key field `Add_Hot_Key_("\x1B")` added in a
    #: single-player game (racesel.cpp:195-199), which returns to the
    #: caller — New Game (:355-364). HD sends that live field on ESC and
    #: on this frame button (HD EXTENSION `back_button`: the original has
    #: no visible button, only the key). The field id is read off the list
    #: at the moment of the click (`_escape_field`), never stored.
    FRAME_BTN_LEFT = ("Back", None)
    #: NEXT (HD EXTENSION `race_panel_pictures`, Data's order of 25 Oct
    #: 2026): a click on a race only chooses it; NEXT sends the choice to
    #: the game (`_activate_race`), as ENTER always did. The original has
    #: no such button: its click on a race was the choice.
    FRAME_BTN_RIGHT = ("Next", None)

    MODE_SELECT_RACE = "select_race"
    MODE_SELECT_PICTURE = "select_picture"

    def __init__(self, app):
        super().__init__(app)
        self._races = []
        self._selected_id = 9   # default: Psilon
        self._portraits = {}
        self._banner_cache = {}      # racepanel: the wide pictures
        self._icon_cache = {}        # racepanel: the trait icons
        self._desc_scroll = 0
        self._mode = self.MODE_SELECT_RACE
        self._thumb_cache = {}
        self._pending_picture_mode = False  # deferred picture mode entry

    def enter(self, game_state=None):
        super().enter(game_state)
        self._load_races()
        self._load_portraits()
        self._thumb_cache.clear()
        self._mode = self.MODE_SELECT_RACE  # always start in normal mode
        self._pending_picture_mode = False
        self._apply_mode()

    def _load_races(self):
        """Race data, mod-overridable (screens/select_race/races.json)."""
        data = self.app.res.load_json("screens/select_race/races.json",
                                      shape=list)   # a mod's dict is refused (WO 427)
        if data:
            self._races = data

    def _race_traits(self, race):
        """The race's trait rows from the player's RACESTUF.LBX (work
        order 209 A2, decision 38): the game's own records, names and
        government words, never a hand-written list — `core/racestuf`
        transcribes what `Draw_Race_Selection_Screen_` prints
        (`Draw_Race_Selection_Screen`, race_display.cpp). Without the extracted file the box says
        how to get it. Read at draw time, so `save_races` never writes
        the player's game data into `races.json`."""
        traits = racestuf.for_app(self.app)
        if not traits.available:
            return [{"name": f"run: {racestuf.HOW}", "value": "",
                     "good": None}]
        language = (getattr(self.app, "settings", {}) or {}).get(
            "language", "en")
        if getattr(self, "_estrings", None) is None or \
                self._estrings.language != language:
            self._estrings = estrings.EStrings(language)
        return [dict(row, name=row["name"] if row.get("government")
                     else lang.Stored(row["name"]),
                     value=lang.Stored(row["value"]))
                for row in traits.traits(race.get("id", -1), self._estrings)]

    def _load_portraits(self):
        """Load portrait images. Uses 'key' field or lowercase name."""
        self._portraits.clear()
        for race in self._races:
            key = race.get("key", race["name"].lower())
            for ext in (".png", ".jpg", ".webp"):
                # Per-file mod resolution: a mod can replace a
                # single portrait without copying the others.
                path = self.asset_path("assets", "portraits", key + ext)
                if path:
                    try:
                        img = pygame.image.load(path).convert_alpha()
                        self._portraits[race["id"]] = img
                    except Exception as err:
                        log.warning("portrait %s not loaded: %s", path, err)
                    break

    def set_mode(self, mode):
        self._mode = mode
        self._apply_mode()

    def _apply_mode(self):
        if self._mode == self.MODE_SELECT_PICTURE:
            self.FRAME_TITLE = "Select Race Picture"
        else:
            self.FRAME_TITLE = "Select Race"

    @property
    def is_picture_mode(self):
        return self._mode == self.MODE_SELECT_PICTURE

    def update(self, game_state=None):
        """Handle deferred picture mode and timeout.

        Picture mode is NOT entered immediately on Custom Race click.
        Instead, _pending_picture_mode is set. On the next frame:
        - If the game is still on race selection (GAME_SCREEN_ID) → picture mode
          (game stayed in picture-select, case A)
        - If the game moved to screen 50 → dispatcher handles switch,
          pending flag is cleared in enter() on re-entry (case B)

        No timeout here: picture mode is only left via portrait
        click (game moves to 50) or ESC.
        """
        if game_state is not None and getattr(self.app, "connected", False):
            self._net_on = self._modal_net().check(
                game_state, self.GAME_SCREEN_ID,
                getattr(self.app, "client", None))
        if self._pending_picture_mode:
            screen = game_state.current_screen if game_state else -1
            if screen == self.GAME_SCREEN_ID:
                # Game stayed on race selection → picture mode confirmed
                self._pending_picture_mode = False
                self.set_mode(self.MODE_SELECT_PICTURE)
            elif screen == 50:
                # Game already entered Custom Race → dispatcher will switch
                self._pending_picture_mode = False


    def editor_note(self, box):
        """The selected race's portrait crop, for the F3 info bar.

        `core.editor.overlay.draw_info` used to reach in here by
        `hasattr(scr, "_race_by_id")` — generic editor code naming one
        screen. `ScreenBase.editor_note` is the hook; this is the same
        line, asked for rather than fished out.
        """
        if box.name != "race_grid":
            return None
        race = self._race_by_id(self._selected_id)
        if not race:
            return None
        crop = race.get("portrait_crop", [0.5, 0.5])
        return (f"[{race['name']}] zoom={race.get('portrait_zoom', 1.0):.2f}"
                f" crop=({crop[0]:.2f},{crop[1]:.2f})")

    def _race_by_id(self, rid):
        for r in self._races:
            if r["id"] == rid:
                return r
        return None

    def on_resize(self):
        super().on_resize()
        self._thumb_cache.clear()
        self._banner_cache.clear()
        self._icon_cache.clear()

    # ── Rendering ─────────────────────────────────────────

    def render(self, surface):
        self._render_background(surface)
        L = self.layout
        race = self._race_by_id(self._selected_id)
        pic = self.is_picture_mode
        # HD EXTENSION `graphics_mods`: the chosen race and its information
        # (picture, icons) are ONE group; idempotent, a no-op without the mod
        colourstate.select("select_race", self._selected_id,
                           (racepanel.info_key({"id": self._selected_id}),))

        # Panel skins. Picture mode hides the info panel and its three
        # content boxes; the grid stays and keeps its own frame.
        _skip_picture = {"info_panel", "race_name", "race_picture",
                         "race_description", "race_traits"}
        astra = srconsole.active()
        if astra:
            srconsole.under(self, surface, _skip_picture if pic else ())
        for box in self.boxes:
            if astra:
                break
            if box.style.get("skin") in ("inner_panel", "thin_border"):
                if pic and box.name in _skip_picture:
                    continue
                box.render(surface, self.layout, self.style)

        # Every text size below goes through `Layout.font_size`, which
        # applies the window scale; the boxes' STORED font scale, or the
        # scale is applied twice and the text at 2160p is twice its size
        # and overlaps (work order 179; `box_font_scale_stored`).
        # Portrait grid (14 entries: 13 races + Custom Race)
        gr = self.box_rect("race_grid")
        if gr:
            render_race_grid(surface, L, self.style, self._races,
                             self._selected_id, gr,
                             self._portraits, self._thumb_cache,
                             self.box_font_scale_stored("race_grid"),
                             picture_mode=pic)

        # Info panel content (normal mode only)
        if not pic and race:
            br = self.box_rect("race_picture")
            if br:
                art, own = racepanel.banner_picture(
                    self.asset_path, self._icon_cache, race,
                    self._portraits.get(race["id"]))
                racepanel.render_banner(surface, L, race, art, br,
                                        self._banner_cache, own=own)
            nr = self.box_rect("race_name")
            if nr:
                render_race_name(surface, L, self.style, race, nr,
                                 self.box_font_scale_stored("race_name"))

            # THE DESCRIPTION TAKES THE HEIGHT ITS TEXT NEEDS (HD EXTENSION
            # `race_panel_pictures`, Data's order of 25 Oct 2026), and the
            # traits and the government follow right under it, so a short
            # text leaves no gap in the middle; a text longer than the room
            # scrolls. The picture above does not move.
            dr0 = self.box_rect("race_description")
            tr0 = self.box_rect("race_traits")
            if dr0 and tr0:
                rows = self._race_traits(race)
                custom = race.get("key") == "custom" or race["id"] == 13
                cards = sum(1 for t in rows if not t.get("government"))
                # the Custom Race has no traits: its slogan and picture
                # stand where they would
                block = racepanel.CUSTOM_FOOT_MIN if custom \
                    else racepanel.block_height(cards)
                content, _view = description_extent(
                    L, self.style, race, dr0,
                    self.box_font_scale_stored("race_description"))
                want = content / L.scale + 2 * RACE_PAD
                room = tr0[1] + tr0[3] - dr0[1] - block - TRAITS_GAP
                h = math.ceil(max(2 * RACE_PAD, min(room, want)))
                dr = (dr0[0], dr0[1], dr0[2], h)
                top = dr0[1] + h + TRAITS_GAP
                self._desc_rect = dr
                self._desc_scroll = self._clamp_scroll(race, dr)
                render_race_description(surface, L, self.style, race,
                                        dr, self._desc_scroll,
                                        self.box_font_scale_stored("race_description"))
                if custom:
                    racepanel.render_custom_footer(
                        surface, L, self.style,
                        lang.tr(race.get("tagline", "")),
                        racepanel.custom_picture(self.asset_path,
                                                 self._icon_cache),
                        (tr0[0], top, tr0[2], tr0[1] + tr0[3] - top),
                        self._icon_cache)
                else:
                    tr = (tr0[0], top, tr0[2], block)
                    self._trait_hover = render_race_traits(
                        surface, L, self.style, dict(race, traits=rows), tr,
                        self._icon_cache, self.asset_path,
                        self.box_font_scale_stored("race_traits"),
                        mouse_input.pos())

        # Frame overlay
        if self.USE_FRAME and not astra:
            self._render_frame(surface)
        # the full text of the trait under the mouse, over everything
        if not pic and getattr(self, "_trait_hover", None):
            if srconsole.active():
                # ASTRA EXTENSION: the frame is drawn after this screen and
                # would cover the box: it is drawn in `render_over_frame`
                self._tip_over = self._trait_hover
            else:
                traittip.draw(surface, L, self.style, self._trait_hover)
        self._trait_hover = None

    # ── Input ─────────────────────────────────────────────

    def render_over_frame(self, surface):
        """ASTRA EXTENSION: the title and the caps over Astra's frame."""
        if srconsole.active():
            shellconsole.over_frame(self, surface)
            tip, self._tip_over = getattr(self, "_tip_over", None), None
            if tip:
                traittip.draw(surface, self.layout, self.style, tip)

    def _race_at_screen_pos(self, screen_x, screen_y):
        """Return race id under cursor in the grid, or None."""
        L = self.layout
        gr = self.box_rect("race_grid")
        if not gr:
            return None
        for i, race in enumerate(self._races):
            cell = grid_cell_rect(gr, i)
            if cell is None:
                continue
            cx, cy, cw, ch = cell
            sx, sy = L.pos(cx, cy)
            sw, sh = L.size(cw, ch)
            if pygame.Rect(sx, sy, sw, sh).collidepoint(screen_x, screen_y):
                return race["id"]
        return None

    def handle_mouse_motion(self, screen_x, screen_y):
        # No choosing by the mouse's way over the grid any more: with NEXT
        # at the far corner the pointer crosses other races on its way
        # there (HD EXTENSION `race_panel_pictures`).
        super().handle_mouse_motion(screen_x, screen_y)

    def _modal_net(self):
        """The safety net (work order 177 C, DEVIATION `modal_fallback`,
        `core/modalnet`). The race list and the picture list are radio
        buttons (`Add_Radio_Button_Field_`, racesel.cpp:223, :331, :362;
        v2); the ruler's name (`Naming_Popup_`, :811) and the banners
        (`Flag_Screen_`, :886 — hidden fields and an ESC) have none, and
        both are dialogs under screen 51 — found live: a client that
        connects during them drew the race grid over them. In the normal flow the race click hands to
        `empire_identity` first, so the net only catches what no HD screen
        was told about."""
        if getattr(self, "_net", None) is None:
            from core import modalnet
            self._net = modalnet.Net("select race", lambda f: any(
                x.field_type == TYPE_RADIO for x in f))
        return self._net

    def wants_original(self):
        return bool(getattr(self, "_net_on", False))

    def handover_is_modal(self):
        return True          # the net is this screen's only hand-over

    def _escape_field(self):
        """The live ESC hot-key field of `Race_Selection_Screen_`, or None
        (a multiplayer game has none, racesel.cpp:197)."""
        st = getattr(self.app.client, "state", None)
        return next((f for f in (getattr(st, "fields", None) or [])
                     if f.index != 0 and f.hotkey == 0x1B), None)

    def _go_back(self):
        f = self._escape_field()
        if f is None or not self.app.connected:
            log.info("select race: no ESC field on the wire — no way back "
                     "offered (a multiplayer game)")
            return False
        log.info("select race: back -> field %d (ESC)", f.index)
        self.app.client.activate_field(f.index)
        return True

    def _frame_button_hit(self, screen_x, screen_y):
        side = self._frame_button_side(screen_x, screen_y)
        if side == "left" and not self.is_picture_mode:
            f = self._escape_field()
            return f.index if f is not None else None
        if side == "right":
            return None           # NEXT has no field of its own
        return super()._frame_button_hit(screen_x, screen_y)

    def handle_click(self, screen_x, screen_y):
        if self._frame_button_side(screen_x, screen_y) == "left":
            if not self.is_picture_mode:
                self._go_back()
            else:
                self.handle_key(pygame.K_ESCAPE)
            return
        if self._frame_button_side(screen_x, screen_y) == "right":
            self._activate_race(self._selected_id)        # NEXT
            return
        rid = self._race_at_screen_pos(screen_x, screen_y)
        if rid is None:
            return
        if self.is_picture_mode:
            self._activate_race(rid)    # a portrait is its own answer
            return
        # HD EXTENSION `race_panel_pictures`: choose, nothing more
        if rid != self._selected_id:
            self._selected_id = rid
            self._desc_scroll = 0

    def _activate_race(self, rid):
        """Select + confirm a race. Shared by mouse click and ENTER
        so both paths keep the HD side in sync with the game."""
        self._selected_id = rid
        self._desc_scroll = 0

        if not self.app.connected:
            return

        if self.is_picture_mode:
            # Picture mode: only stock race portraits (0-12) are valid
            if rid == 13 or rid > 12:
                return
            log.info("Custom portrait selected: %d (%s)",
                     rid, self._race_by_id(rid)["name"])
            # The game is in ITS picture-select state (we sent the
            # Custom click on entering this mode). Clicking the
            # chosen portrait's radio confirms the picture and
            # opens Racial_Option_Screen_. The _current_screen patch
            # (screen 50) triggers auto-routing via the dispatcher.
            self._inject_race_click(rid)
            return

        if rid == 13:
            # Custom Race: send click on the Custom radio button.
            # Two outcomes depending on game state:
            # A) _custom_flag was 0 → game enters picture-select mode
            #    (stays on screen 51) → we enter picture mode next frame
            # B) _custom_flag was 1 → game enters Racial_Option_Screen_
            #    directly (screen 50) → dispatcher handles the switch
            # We defer picture mode to update() so we don't desync.
            self._inject_race_click(13)
            self._pending_picture_mode = True
            self._selected_id = 0
            return

        # Stock race: single click → inject click on radio button.
        # orion2re goes directly to Enter Ruler Name and keeps
        # reporting screen 51 through all three dialogs (measured, work
        # order 128 B). Show the
        # merged HD screen on top (same as after Custom Race Accept);
        # its Accept runs the injection chain (ruler → banner → home
        # star), then the game lands on the Galaxy Map (ID 0) and
        # the lock releases. Cancel sends ESC → back to screen 51 →
        # dispatcher returns here.
        log.info("Race selected: %d (%s)",
                 rid, self._race_by_id(rid)["name"])
        # UNVERIFIED `stock_click_unchecked` (work order 437 F4): the switch is
        # unconditional — the engine ignores a taken race (`race_flag`) and a
        # network game can refuse it (KEN 72), and neither is on the wire; the
        # chain's timeout and F12 are the failure path (see the state entry).
        self._inject_race_click(rid)
        self.app.dispatcher.switch_to("empire_identity", lock_ids=(self.GAME_SCREEN_ID,))

    def _inject_race_click(self, race_id):
        """Send INJECT_CLICK on the 640x480 radio button for a race."""
        if race_id < 7:
            col_x = (351 + 473) // 2
            row = race_id
        else:
            col_x = (477 + 599) // 2
            row = race_id - 7
        y = 90 + row * 48 + 24
        self.app.client.inject_click(col_x, y)

    def handle_key(self, key):
        if key == pygame.K_ESCAPE:
            if self.is_picture_mode:
                # Bring the GAME back out of its picture-select state as
                # well, by the list's own ESC field (`Add_Hot_Key_` of
                # `Race_Selection_Screen_`, which clears `custom_flag`;
                # work order 437 F5). A multiplayer game has no such field
                # (hotkey_field = -1000 for game type 2 and up), so the
                # engine offers no way out of picture mode there and HD
                # stays in it rather than showing a grid the engine does
                # not (TRANSCRIPTION; UNVERIFIED live in a network game).
                if self.app.connected:
                    f = self._escape_field()
                    if f is None:
                        log.info("select race: no ESC field in picture mode "
                                 "— staying (a multiplayer game)")
                        return
                    log.info("select race: picture mode back -> field %d "
                             "(ESC)", f.index)
                    self.app.client.activate_field(f.index)
                self.set_mode(self.MODE_SELECT_RACE)
            else:
                # The original's ESC field (174 found HD injecting a click
                # at (162, 445), where no field lies — no way back).
                self._go_back()
        elif key == pygame.K_RETURN:
            # Same path as a click: keeps HD and game in sync
            # (stock race → empire_identity, Custom → deferred
            # picture mode, picture mode → confirm portrait).
            self._activate_race(self._selected_id)
        else:
            super().handle_key(key)

    def handle_mousewheel(self, direction, mx, my):
        """Scroll description text."""
        if self.is_picture_mode:
            return
        dr = getattr(self, "_desc_rect", None) or \
            self.box_rect("race_description")
        if not dr:
            return
        L = self.layout
        dx, dy = L.pos(dr[0], dr[1])
        dw, dh = L.size(dr[2], dr[3])
        if pygame.Rect(dx, dy, dw, dh).collidepoint(mx, my):
            scroll_step = int(24 * L.scale)
            race = self._race_by_id(self._selected_id)
            content, view = description_extent(
                L, self.style, race or {}, dr,
                self.box_font_scale_stored("race_description"))
            self._desc_scroll -= direction * scroll_step
            self._desc_scroll = max(0, min(self._desc_scroll,
                                           max(0, content - view)))

    def _clamp_scroll(self, race, dr):
        """The scroll offset held inside the text's own length, after the
        box has taken the height this race's text needs."""
        content, view = description_extent(
            self.layout, self.style, race, dr,
            self.box_font_scale_stored("race_description"))
        return max(0, min(self._desc_scroll, max(0, content - view)))

    def save_races(self, folder=None):
        # `folder`: a mod's screen folder (a player's save, work order 334)
        path = os.path.join(folder or self._screen_dir, "races.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # written beside it and moved into place: a kill or a full disk in
        # the middle left a truncated races.json that the next start read
        # as damaged (WO 427)
        tmp = path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._races, f, indent=2)
                f.write("\n")      # the tree's JSON convention, as save_boxes
            os.replace(tmp, path)
        except BaseException:
            try:
                os.remove(tmp)          # no half-written file is left beside
            except OSError:
                pass
            raise