"""Empire Identity Screen — ruler name, banner colour, home system.

Merges MOO2's three small dialogs (Enter Ruler Name, Select Banner,
Enter Home Star Name) into one HD screen. Reached on both paths:
  - Custom Race → Accept (custom_race/screen.py, lock_ids 50+51)
  - Stock race portrait click in Select Race (lock_ids 51, race
    selection's synthetic id, which the game keeps reporting through
    the dialogs — measured, work order 128 B)
The dialogs are detected by field SHAPE (core/injection.py), so the
same chain serves both flows unchanged:

  Top panel:     RULER NAME input | BANNER grid (4x2) | HOME SYSTEM input
  Bottom panel:  EMPIRE PREVIEW — banner on a stand, empire name,
                 ruler + home system, and the homeworld artwork
  Frame:         default frame with CANCEL / ACCEPT

All rects come from boxes.json (F3). The homeworld artwork sits in
the "preview_image" box, whose style carries zoom/crop/fade_left —
pan and zoom it in the editor (scroll = zoom, Shift/Alt+scroll or
right-drag = pan) and save with Ctrl+S.

Wiring: Accept starts an InjectionChain (core/injection.py) that
feeds the three original dialogs — ruler name, banner tile, home star
name — while this screen stays on top and shows progress. The lock is
held via keep_lock() until the chain is done; the game then sits on
the Galaxy Map (ID 0) and the dispatcher releases.
"""
import logging
import time
import pygame
from core import banner as bn
from core import frameslot, shellconsole
from core.hud import system
from core.screen_base import ScreenBase
from core.widgets.text_input import TextInput
from core.injection import (InjectionChain, is_name_dialog,
                            is_banner_dialog, name_keys, paced_keys, click_banner,
                            game_accepts, LONG_STEP_TIMEOUT_S)
from screens.empire_identity import renderer
from screens.empire_identity.renderer import (
    draw_thin_box, draw_title_hint, draw_centered,
    render_banner_grid, banner_hit_test, render_image_box,
    draw_icon_ruler, draw_icon_star, render_preview_text,
)

log = logging.getLogger("empire_identity")


def _mix(a, b):
    return tuple((x + y) // 2 for x, y in zip(a, b))


class EmpireIdentityScreen(ScreenBase):
    SCREEN_NAME = "empire_identity"
    GAME_SCREEN_ID = None     # sub-screen: reached by the dispatcher's lock (50/51), answers no id of its own
    USE_FRAME = True
    #: THE SCREEN SHELL (work order 225): the identity panel and the
    #: preview fill the content rectangle above the button row, every box
    #: inside them carried along in proportion (`boxes.json`); CANCEL and
    #: ACCEPT the shell's buttons, the title on the plate (`screenframe`).
    SHELL_WORN = True
    FRAME_TITLE = "Empire Identity"
    FRAME_BTN_LEFT = ("Cancel", None)    # the fields are looked up when sent (the chain)
    FRAME_BTN_RIGHT = ("Accept", None)

    def __init__(self, app):
        super().__init__(app)
        self._data = {}
        self._colors = []
        self._race = "elerian"
        self._color = "green"
        self._failed = None           # a failed chain step (188)
        self._hover_color = None
        self._ruler = None            # TextInput
        self._home = None             # TextInput
        self._focus = "ruler"         # which input owns the caret
        self._homeworld = None        # artwork surface
        self._img_cache = {}
        self._tiles = None           # BannerRenderer (grid tiles)
        self._stand = None            # BannerRenderer (preview stand)
        self._chain = None            # InjectionChain while accepting
        self._release = False         # True once the chain finished

    # ── Lifecycle ─────────────────────────────────────────

    def enter(self, game_state=None):
        super().enter(game_state)
        self._data = self.app.res.load_json(
            "screens/empire_identity/layout.json", {}) or {}
        self._colors = self._data.get("banner_colors", [])
        self._color = self._data.get("default_color", "green")
        self._race = self._race_from_selection()
        self._failed = None
        self._tiles = bn.get_renderer(bn.BANNER_TILE)
        self._stand = bn.get_renderer(bn.BANNER_STAND_HD,
                                      with_background=False)
        self._load_homeworld()
        self._img_cache = {}

        home_default = self._data.get("home_default", {}).get(
            self._race, "")
        # THE GAME'S OWN NAME WHEN THE FIELD STAYS EMPTY (work order 208
        # B5): the engine draws a ruler name from RACENAME.LBX at random
        # inside `Naming_Popup_` (racesel.cpp:796-803) and keeps it when
        # the input comes back empty (:822-826) — which is what HD's chain
        # sends for an empty field (`name_keys` clears, types nothing,
        # Enter). The name itself is in the engine's input buffer, on no
        # wire, so the field says that the game's proposal stands
        # (proposed open fix 73).
        self._ruler = TextInput(
            value="", max_len=self._data.get("ruler_max_len", 15),
            placeholder="The game's proposal",
            font_ref=system.font_px("metric"),
            allowed=game_accepts,
            on_submit=lambda v: self._accept(), on_cancel=self._cancel)
        self._home = TextInput(
            value=home_default, max_len=self._data.get("home_max_len", 12),
            placeholder="Home system",
            font_ref=system.font_px("metric"),
            allowed=game_accepts,
            on_submit=lambda v: self._accept(), on_cancel=self._cancel)
        # HD EXTENSION ui_system: both fields wear the system's colours;
        # cyan only for the focused one (focus = selection).
        field_cols = {"border": _mix(system.colour("text_tertiary"),
                                     system.colour("inset")),
                      "focus": system.colour("selected"),
                      "text": system.colour("text_primary"),
                      "placeholder": system.colour("text_tertiary"),
                      "caret": system.colour("selected")}
        self._ruler.colours = dict(field_cols)
        self._home.colours = dict(field_cols)
        self._ruler.display_font = self._home.display_font = True
        self._focus = "ruler"
        self._set_focus("ruler")
        self._chain = None
        self._release = False

    def _race_from_selection(self):
        """Race key for the emblem: taken from the Select Race screen
        when it holds a stock race, otherwise the layout default.
        (Custom Race → the picture choice is not on the wire; the default stands.)"""
        default = self._data.get("default_race", "elerian")
        sel = self.app.dispatcher.screens.get("select_race") \
            if hasattr(self.app, "dispatcher") else None
        rid = getattr(sel, "_selected_id", None)
        return self._data.get("race_by_select_id", {}).get(str(rid), default)

    def _load_homeworld(self):
        path = self.asset_path("assets", "homeworld.png")
        self._homeworld = (pygame.image.load(path).convert_alpha()
                           if path else None)

    def update(self, game_state=None):
        if self._chain:
            self._chain.update(game_state)
            if self._chain.failed:
                self._on_chain_failed(self._chain.failed_step)
            if self._chain.done or self._chain.failed:
                self._release = True
                self._chain = None

    def _on_chain_failed(self, step):
        """A failed chain leaves the game standing in an original
        dialog the HD screen cannot draw — the classic symptom is HD
        back on Custom Race while orion2re waits on "Enter home star
        name". The dialog is finished on F12 (the notice says so)."""
        log.error("Injection chain failed at '%s' — the game is still "
                  "in an original dialog; switching to original view",
                  step or "?")
        # NEVER THE ORIGINAL'S PICTURE BY ITSELF (work order 188: Data's
        # rule of 187 — the original only on F12). This used to switch the
        # App into F12's mode; now the screen keeps its id and hands over,
        # so the gate holds with the F12 notice naming the step, and the
        # player answers the dialog on F12.
        self._failed = step or "?"

    def wants_original(self):
        """Only after a failed chain (work order 188): the game waits in a
        dialog of its own, which the notice then names and F12 answers."""
        return bool(getattr(self, "_failed", None))

    def fallback_reason(self):
        step = getattr(self, "_failed", None)
        return (f"Empire Identity could not finish its '{step}' step; the "
                f"game waits in its own dialog") if step else ""

    def keep_lock(self, screen_id):
        """Dispatcher hook. True: hold regardless of the game's ID
        (chain running). False: release now (chain done / cancel).
        None: let the dispatcher's lock_ids decide (idle)."""
        if self._chain:
            return True
        if getattr(self, "_failed", None) and screen_id == 51:
            return True       # the game waits in its dialog: the notice
        if self._release:
            return False
        return None

    def answers_name_box(self, box):
        """`core.handover.name_box_for` asks: True while this screen
        stands for the game's name box itself. The ruler's dialog
        (`Naming_Popup_`, racesel.cpp:787-823) IS a name box
        (`namestar::Input_Box_Popup_Animated_`, open fix 87's INBX), at
        the screen-centre corner it shares with "Enter Star Name"
        (namestar.cpp:7-12), so only the screen can tell them apart.
        Work order 244 (N4): without this the generic box covered the
        screen and took every click — banner, inputs, CANCEL, ACCEPT.
        After a failed chain the game waits in that dialog, and the
        generic box answers it in HD."""
        return self._failed is None

    @property
    def busy(self):
        return self._chain is not None

    def on_resize(self):
        super().on_resize()
        self._img_cache = {}

    # ── Rendering ─────────────────────────────────────────

    def render(self, surface):
        self._render_background(surface)
        L = self.layout
        labels = self._data.get("labels", {})

        # -- Top panel: identity inputs + banner grid --
        r = self.box_rect("identity_panel")
        if r:
            draw_thin_box(surface, L, r)
        # Every font scale on this screen is the STORED one: each goes
        # through `L.font_size` or `L.scale`, which apply the window's
        # factor (work order 182; `box_font_scale` squared it at 2160p).
        for key in ("ruler", "banner", "home"):
            hr = self.box_rect(f"{key}_header")
            if hr:
                draw_title_hint(surface, L, self.style,
                                labels.get(f"{key}_title", key.title()),
                                labels.get(f"{key}_hint", ""), hr,
                                self.box_font_scale_stored(f"{key}_header"))
        gr = self.box_rect("banner_grid")
        if gr:
            draw_thin_box(surface, L, gr)
            render_banner_grid(surface, L, self._colors, self._race,
                               self._color, self._hover_color, gr,
                               self._tiles)
        for key, widget in (("ruler", self._ruler), ("home", self._home)):
            ir = self.box_rect(f"{key}_input")
            if ir and widget:
                widget.render(surface, pygame.Rect(L.rect(ir)),
                              self.style, L)

        # -- Bottom panel: preview (fill → artwork → border) --
        pr = self.box_rect("preview_panel")
        if pr:
            draw_thin_box(surface, L, pr)
        ir = self.box_rect("preview_image")
        if ir:
            style = self.box_style("preview_image")
            render_image_box(surface, L, self._homeworld, ir, style,
                             self._img_cache)
            self._tone_landscape(surface, pygame.Rect(L.rect(ir)))
        if pr:
            draw_thin_box(surface, L, pr, fill=False)
        hr = self.box_rect("preview_header")
        if hr:
            # HD EXTENSION ui_system: the same `section` role and colour
            # as the three headings of the top panel.
            font = system.font(L, "section")
            draw_centered(surface, self.style.get_font(font),
                          labels.get("preview_title", "Empire Preview").upper(),
                          system.colour("text_primary"), L.rect(hr))
        br = self.box_rect("preview_banner")
        if br and self._stand:
            px, py = L.pos(br[0], br[1])
            pw, ph = L.size(br[2], br[3])
            img = self._stand.get_scaled(self._color, self._race, ph)
            surface.blit(img, (px + (pw - img.get_width()) // 2, py))
        self._render_preview_text(surface, L, labels)
        if self._chain:
            self._render_busy(surface, L, labels)

        if self.USE_FRAME and not frameslot.active("empire_identity"):
            self._render_frame(surface)

    def render_over_frame(self, surface):
        """ASTRA EXTENSION: the title and the caps over Astra's frame."""
        if frameslot.active("empire_identity"):
            shellconsole.over_frame(self, surface)

    def editor_dormant(self, box):
        """The progress box shows only while the chain runs (INVENTION)."""
        if box.name in ("busy_panel", "busy_text"):
            return not self._chain
        return super().editor_dormant(box)

    def _render_busy(self, surface, L, labels):
        """Progress box while the injection chain runs (INVENTION —
        see the note in renderer.py). Wording per step comes from
        layout.json, so a translation never touches this file."""
        panel = self.box_rect("busy_panel") or renderer.FALLBACK_PANEL
        text_rect = (self.box_rect("busy_text")
                     or renderer.busy_text_rect(panel))
        steps = labels.get("busy_steps", {})
        step = self._chain.current
        renderer.render_busy_panel(
            surface, L, self.style, panel, text_rect,
            labels.get("busy", "Setting up your empire"),
            steps.get(step, step.title()),
            self._chain.step_number, self._chain.step_count,
            self._chain.waited,
            labels.get("busy_elapsed", "({s} s)"),
            backdrop=self._bg_scaled)

    #: HD EXTENSION ui_polish: the landscape's warm sunset fought the blue
    #: UI; a navy veil (draw-time only, the asset is untouched) darkens and
    #: pulls it toward the UI colours, ramping in from the left so the
    #: picture's own fade into the panel keeps no edge.
    TONE = ((12, 20, 42), 120)       # navy veil colour, peak alpha

    def _tone_landscape(self, surface, rect):
        key = (rect.w, rect.h)
        veil = getattr(self, "_tone_cache", None)
        if veil is None or veil[0] != key:
            surf = pygame.Surface(key, pygame.SRCALPHA)
            ramp = max(1, int(rect.w * 0.25))
            col, peak = self.TONE
            for x in range(rect.w):
                a = peak * min(1.0, x / ramp)
                pygame.draw.line(surf, (*col, int(a)), (x, 0), (x, rect.h))
            veil = self._tone_cache = (key, surf)
        surface.blit(veil[1], rect.topleft)

    def _render_preview_text(self, surface, L, labels):
        tr = self.box_rect("preview_text")
        if not tr:
            return
        empire = self._data.get("empire_name", {}).get(
            self._race, f"{self._race.title()} Empire")
        rows = (
            (draw_icon_ruler, labels.get("preview_ruler", "Ruler:"),
             self._ruler.value if self._ruler else ""),
            (draw_icon_star, labels.get("preview_home", "Home System:"),
             self._home.value if self._home else ""),
        )
        render_preview_text(surface, L, self.style,
                            self.box_font_scale_stored("preview_text"),
                            tr, empire, rows)

    # ── Input ─────────────────────────────────────────────

    def handle_click(self, screen_x, screen_y):
        if self.busy:
            return None
        side = self._frame_button_side(screen_x, screen_y)
        if side == "left":
            self._btn_flash = (side, time.monotonic())
            self._cancel()
            return None
        if side == "right":
            self._btn_flash = (side, time.monotonic())
            self._accept()
            return None

        gr = self.box_rect("banner_grid")
        if gr:
            hit = banner_hit_test(self.layout, self._colors, gr,
                                  screen_x, screen_y)
            if hit:
                self._color = hit
                log.info("Banner colour: %s", hit)
                return None

        # Text inputs: focus the one clicked; a click elsewhere keeps
        # the current focus (a caret is always somewhere on this screen)
        if self._ruler and self._home:
            r_hit = self._ruler.handle_click(screen_x, screen_y)
            h_hit = self._home.handle_click(screen_x, screen_y)
            if r_hit or h_hit:
                self._set_focus("home" if h_hit else "ruler")
                return None
            self._set_focus(self._focus)
        return super().handle_click(screen_x, screen_y)

    def _set_focus(self, which):
        self._focus = which
        self._ruler.focused = (which == "ruler")
        self._home.focused = (which == "home")

    def handle_mouse_motion(self, screen_x, screen_y):
        super().handle_mouse_motion(screen_x, screen_y)
        gr = self.box_rect("banner_grid")
        self._hover_color = (banner_hit_test(self.layout, self._colors, gr,
                                             screen_x, screen_y)
                             if gr else None)

    def handle_key_event(self, event):
        if event.type != pygame.KEYDOWN or self.busy:
            return
        if event.key == pygame.K_TAB and self._ruler and self._home:
            self._set_focus("home" if self._focus == "ruler" else "ruler")
            return
        for widget in (self._ruler, self._home):
            if widget and widget.focused and widget.handle_key_event(event):
                return
        self.handle_key(event.key)

    def handle_key(self, key):
        if key == pygame.K_ESCAPE:
            self._cancel()
        elif pygame.K_1 <= key < pygame.K_1 + len(self._colors):
            # TRANSCRIPTION (v2.0.3 racesel.cpp:848): "1".."8" pick the
            # banner tile of that place
            self._color = self._colors[key - pygame.K_1]
        # Nothing is forwarded to orion2re by a key: the engine's three
        # dialogs are fed by the injection chain on ACCEPT (work order 188).

    # ── Actions ───────────────────────────────────────────

    def _accept(self):
        r = self.result
        log.info("Accept: ruler='%s' banner=%s home='%s' race=%s",
                 r["ruler"], r["banner"], r["home"], r["race"])
        if not self.app.connected:
            self._release = True
            return
        if self.busy:
            return
        order = list(self._colors)
        ruler, home, color = r["ruler"], r["home"], r["banner"]
        # The home star step gets a long timeout: it is not asked by
        # racesel.cpp at all. Race selection returns first, the game
        # generates the galaxy, and only then does the naming popup
        # appear — silence in between, with no field list published.
        #
        # ONE KEY PER TICK (work order 324, UNVERIFIED live): a name is up
        # to 24 Backspaces + 15 characters + Enter, and the game's key ring
        # holds TEN (`key::g_last_key_pressed[10]`, key.cpp:5;
        # `Push_Key_Code_` overwrites without moving the read index,
        # key.cpp:67-72; `Pump_Game_Input_Queue_` drains the whole queue
        # into it in one call, platform.cpp:1482), so a burst wrapped.
        # Save dialog and ship name already pace; `paced_keys` with no
        # first send, since no strip needs activating here.
        self._chain = InjectionChain(self.app.client, [
            ("ruler name", is_name_dialog,
             lambda c, f: paced_keys(None, name_keys(ruler))),
            ("banner", is_banner_dialog,
             lambda c, f: click_banner(c, f, color, order)),
            ("home star", is_name_dialog,
             lambda c, f: paced_keys(None, name_keys(home)),
             LONG_STEP_TIMEOUT_S),
        ])

    def _cancel(self):
        """Back out: ESC closes the ruler dialog in the original and
        returns to race selection; release the lock so the dispatcher
        follows whatever ID the game reports next."""
        log.info("Cancel")
        if self.app.connected:
            self.app.client.inject_key(pygame.K_ESCAPE)
        self._chain = None
        self._release = True

    @property
    def result(self):
        """Current choices — what ACCEPT hands to the injection chain."""
        return {"ruler": self._ruler.value if self._ruler else "",
                "home": self._home.value if self._home else "",
                "banner": self._color, "race": self._race}