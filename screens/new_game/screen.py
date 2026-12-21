"""New Game Screen — the five game settings, the three switches, Cancel
and Accept, in the screen shell (work order 225).

No status line: the original prints none, and the one HD drew ("New Game
| Click settings to cycle | ESC -> Main Menu") was a leftover that Data
found on the multiplayer New Game (work order 196 B1).

Every rect is the shell's (`_shell_slot`, `_shell_toggle`), read by the
drawing, the click and the help (decision 5). The v2 drawing before the
shell — positions in 3440x1440 space mapped through the cut-out
background's cover scale — is gone (work order 272, the redundancy
audit's N20); layout.json keeps the value maps, the fields and each
slot's proportion, mod-overridable like every other data file.

Input routing:
  Settings (type=7 click-through) -> ACTIVATE_FIELD
  Toggles (type=1 radio buttons)  -> INJECT_CLICK (only exception)
  Accept/Cancel (type=0 buttons)  -> ACTIVATE_FIELD via frame bars
  ESC                             -> inject_key
"""
import logging
import pygame

from core.hud import blocks as hud
from core.hud import shell as hudshell
from core.hud import system, text as hudtext
from core import backgrounds
from core.screen_base import ScreenBase
from screens.new_game.toggleart import ToggleArt
from screens.new_game import newconsole
from core import shellconsole

log = logging.getLogger("new_game")

# HD EXTENSION ui_system: the screen's own three colours are gone; the five
# titles and the three switch words are text_primary, the values text_primary
# on a neutral field (the system's roles, `core.hud.system`).

# GameState attribute per category / toggle
STATE_ATTRS = {
    "difficulty": "ng_difficulty", "galaxy_size": "ng_galaxy_size",
    "galaxy_age": "ng_galaxy_age", "players": "ng_opponents",
    "tech_level": "ng_tech_level",
}
TOGGLE_ATTRS = {
    "tactical_combat": "ng_tactical_combat",
    "random_events": "ng_random_events",
    "antarans_attack": "ng_antarans",
}



def _values(info):
    """A category's values for the connected engine: orion2re v2 orders the
    civilisation levels anew and adds two values (`values_v2`, work order
    243; `core.structs.layout.generation`)."""
    from core.structs import layout
    if layout.generation() >= 2 and "values_v2" in info:
        return info["values_v2"]
    return info.get("values", {})

class NewGameScreen(ScreenBase):
    SCREEN_NAME = "new_game"
    #: Its picture moves only with input, the game and the window: a frame
    #: that would draw it again is not drawn (work order 273, `core/drawgate`).
    STILL = True
    GAME_SCREEN_ID = 13     # SCREEN_NEW_GAME
    USE_FRAME = True
    FRAME_TITLE = "New Game"
    FRAME_BTN_LEFT = ("Cancel", 14)
    FRAME_BTN_RIGHT = ("Accept", 15)
    #: THE FRAME BUTTONS' FIELDS ARE FOUND BY THEIR HOTKEYS, not by the
    #: numbers above: a network game (`Show_Net_Game_Name`, newgame.cpp)
    #: puts the game name's input in front of the two buttons, so their
    #: numbers are 15 and 16 there and CANCEL sent 14 — the input — while
    #: ACCEPT's 15 was the game's CANCEL (Data, 21 November 2026: the
    #: setup's START NEW GAME, then CANCEL). The hot keys stay put: ESC is
    #: CANCEL's second field and SPACE ACCEPT's (newgame.cpp, the two
    #: `Add_Hot_Key`s). The numbers stay as the answer for a list that has
    #: neither (no game, a stand-in).
    FRAME_HOTKEYS = {"left": 27, "right": 32}
    #: THE SCREEN SHELL (work order 225): six panels, three by two, fill
    #: the content rectangle above the button row — the five settings
    #: (title, picture, value) and the three switches; the title on the
    #: plate, CANCEL and ACCEPT the shell's buttons (`screenframe`). Every
    #: rect comes from `_shell_slot` / `_shell_toggle`, which the drawing,
    #: the click and the help all read (decision 5).
    SHELL_WORN = True
    #: The panels in reading order; the last holds the switches.
    SHELL_PANELS = ("difficulty", "galaxy_size", "galaxy_age", "players",
                    "tech_level", "toggles")
    #: Word sizes in reference px — what the v2 sizes (36, 38, 32) came
    #: to at 1920x1080 through the cover scale.
    # HD EXTENSION ui_system: the five titles ONE role (`panel_title`), the
    # chosen value `metric`, the switch words `body` (see `_px`).
    TITLE_ROLE, LABEL_ROLE, TOGGLE_ROLE = "panel_title", "metric", "body"
    #: The switch's box (the v2 icon_size 80 at 1920x1080); 60 -> 48 so the
    #: box and the 20 px word share one visual weight (ui_system).
    TOGGLE_BOX_PX = 48
    #: A value field's width as a share of its picture: it was 0.5 of it,
    #: now 0.575 (+15 %), so the field reads as the card's own caption.
    FIELD_SHARE = 0.575

    def __init__(self, app):
        super().__init__(app)
        self._cfg = {}           # layout.json contents
        self._setting_imgs = {}
        self._current = {}       # category -> image filename
        self._labels = {}        # category -> display label
        self._toggle_states = {}
        self._scaled_cache = {}
        self._hover = None       # ("slot", cat) / ("toggle", i) / None
        self._art = ToggleArt()  # the switches' picture (toggle_art)

    def enter(self, game_state=None):
        self._load_layout_cfg()
        super().enter(game_state)   # boxes, layout, background override
        self._preload_setting_images()
        self._current = {}
        self._labels = {}
        self._toggle_states = {}
        self._scaled_cache.clear()

    def exit(self):
        super().exit()
        self._setting_imgs.clear()
        self._scaled_cache.clear()

    # ── Config / loading ─────────────────────────────────────

    def _load_layout_cfg(self):
        self._cfg = self.app.res.load_json(
            "screens/new_game/layout.json", {})

    def picture_rect(self, category):
        """Where `category`'s picture is drawn: the shell's picture rect
        (work order 225)."""
        return self._shell_slot(category)[1]

    def setting_picture(self, category):
        """The picture for `category`'s current setting, scaled to
        `picture_rect`, or None. One function for the drawing and the
        check that holds the picture to its source (work order 172)."""
        filename = self._current.get(category)
        img = self._get_setting_image(category, filename) if filename else None
        if img is None:
            return None
        inner = self.picture_rect(category)
        return self._get_scaled(img, inner.w, inner.h)

    def _preload_setting_images(self):
        """Load ALL setting images up front so render never blocks on disk I/O."""
        cats = self._cfg.get("categories", {})
        for cat, info in cats.items():
            for val_key, entry in _values(info).items():
                filename = entry.get("image")
                if filename:
                    self._get_setting_image(cat, filename)

    def _get_setting_image(self, category, filename):
        key = f"{category}/{filename}"
        if key not in self._setting_imgs:
            path = self.asset_path("assets", category, f"{filename}.png")
            img = None
            if path:
                try:
                    img = pygame.image.load(path).convert()
                except pygame.error as err:  # a corrupt mod file (audit pass 2)
                    log.warning("%s not loaded: %s", path, err)
            self._setting_imgs[key] = img
        return self._setting_imgs[key]

    def _get_scaled(self, surf, w, h):
        key = (id(surf), w, h)
        if key not in self._scaled_cache:
            self._scaled_cache[key] = (
                pygame.transform.smoothscale(surf, (w, h)))
        return self._scaled_cache[key]

    # ── The shell's geometry (work order 225) ────────────────

    def _shell_panel(self, name):
        from core.hud import shell
        L = self.ref_layout
        area = shell.panels(L, row=True)
        cols = shell.split(area, L, [1.0, 1.0, 1.0])
        rows = shell.split(area, L, [1.0, 1.0], vertical=True)
        i = self.SHELL_PANELS.index(name)
        c, r = cols[i % 3], rows[i // 3]
        return pygame.Rect(c.x, r.y, c.w, r.h)

    def _shell_slot(self, cat):
        """(panel, picture rect, title y, label y) of setting `cat`: the
        title at the inner top, the value at the inner bottom, the
        picture between them in its slot's own proportion, centred."""
        from core.hud import shell
        L = self.ref_layout
        panel = self._shell_panel(cat)
        inner = shell.inner(panel, L)
        g = shell.element_gap(L)
        # HD EXTENSION ui_system: the header band is the title's cap line
        # plus 1.5 gaps (was the font px + gap, which left the word riding
        # the band's top); the value band likewise.
        th = system.font(L, self.TITLE_ROLE) + g + g // 2
        lh = int(system.font(L, self.LABEL_ROLE) * 1.0) + 2 * g
        slot = self._cfg.get("setting_slots", {}).get(cat, {})
        sw, sh = (slot.get("rect") or (0, 0, 600, 306))[2:]
        room = pygame.Rect(inner.x, inner.y + th, inner.w,
                           inner.h - th - lh)
        k = min(room.w / sw, room.h / sh)
        pic = pygame.Rect(0, 0, int(sw * k), int(sh * k))
        pic.center = room.center
        return panel, pic, inner.y, inner.bottom - lh

    def _shell_toggle(self, i):
        """(row rect, box rect) of switch `i`: the rows share the panel's
        inner height, the box a square at the row's left."""
        from core.hud import shell
        L = self.ref_layout
        inner = shell.inner(self._shell_panel("toggles"), L)
        n = max(1, len(self._cfg.get("toggles", {}).get("order", [])))
        # HD EXTENSION ui_system: the rows keep ONE pitch and the block
        # (n rows) is centred in the panel, so the first and last gaps to
        # the panel's edge are equal (they were h/2 less the box, uneven
        # by a rounding of inner.h // n).
        h = inner.h // n
        top = inner.y + (inner.h - n * h) // 2
        row = pygame.Rect(inner.x, top + i * h, inner.w, h)
        size = int(self.TOGGLE_BOX_PX * L.scale)
        box = pygame.Rect(row.x + shell.element_gap(L) * 2, 0, size, size)
        box.centery = row.centery
        return row, box

    # ── Update ───────────────────────────────────────────────

    def update(self, game_state=None):
        if not game_state:
            return
        cats = self._cfg.get("categories", {})
        self._current = {}
        self._labels = {}
        for cat, attr in STATE_ATTRS.items():
            value = getattr(game_state, attr, None)
            entry = _values(cats.get(cat, {})).get(str(value))
            if entry:
                self._current[cat] = entry.get("image")
                self._labels[cat] = entry.get("label", "")
        # Toggle states: non-zero = ON (blue), 0 = OFF (dark).
        # Polarity verified by live test 24 Aug 2026 (previous
        # assumption "0 = ON" was inverted).
        self._toggle_states = {
            name: getattr(game_state, attr, 0) != 0
            for name, attr in TOGGLE_ATTRS.items()
        }

    # ── Render ───────────────────────────────────────────────

    def render(self, surface):
        # THE HUD STYLE, decision 71 (work order 169): the universal
        # background (work order 173), the shell's panels with each
        # picture on its own, the plate and the buttons, the help.
        backgrounds.draw(surface, self.SCREEN_NAME)
        self._render_shell_panels(surface)
        if not newconsole.active():
            self._render_frame(surface)     # the plate and the buttons
        self.render_help(surface)

    def render_over_frame(self, surface):
        """ASTRA EXTENSION: the title and the two caps over Astra's frame."""
        if not newconsole.active():
            return
        shellconsole.over_frame(self, surface)

    def _render_shell_panels(self, surface):
        """The six panels, the settings' words and pictures, the switches."""
        L = self.ref_layout
        cats = self._cfg.get("categories", {})
        g = hudshell.element_gap(L)
        hov = self._hover
        for name in self.SHELL_PANELS:
            if newconsole.active():
                r = self._shell_panel(name)
                if name == "toggles":
                    if not self._render_toggle_art(surface, edge=False):
                        newconsole.toggles_glass(surface, r)
                else:
                    newconsole.card_back(surface, r)
            elif not (name == "toggles" and self._render_toggle_art(surface)):
                hud.panel(surface, self._shell_panel(name), L.scale)
            # HD EXTENSION ui_system: the hover is the REAL click rect (the
            # whole panel of a setting, `handle_click`), a calm wash.
            if hov == ("slot", name):
                self._wash(surface, self._shell_panel(name))
        tfont = self.style.get_font(system.font(L, self.TITLE_ROLE))
        lfont = self.style.get_font(system.font(L, self.LABEL_ROLE))
        for cat in self._cfg.get("setting_slots", {}):
            panel, pic, ty, ly = self._shell_slot(cat)
            if newconsole.active():
                self._render_card(surface, cat, panel, cats)
                continue
            # The outline UNDER the picture, just outside it: the picture
            # stays its source pixel for pixel (172's rule, check 006f).
            # HD EXTENSION ui_polish: the shown picture IS the chosen
            # value, so its edge is the lit (selected) one.
            hud.outline(surface, pic.inflate(4, 4), L.scale, lit=True)
            img = self.setting_picture(cat)
            if img is not None:
                surface.blit(img, pic)
            title = cats.get(cat, {}).get("title", "")
            if title:
                t = tfont.render(title.upper(), True,
                                 system.colour("text_primary"))
                # optically centred in its header band, by ink both ways
                # (a FIXED band height, so the five titles share one y)
                band = pygame.Rect(panel.x, ty, panel.w,
                                   system.font(L, self.TITLE_ROLE) + g + g // 2)
                hudtext.blit(surface, t, band)
            label = self._labels.get(cat, "")
            if label:
                t = lfont.render(label, True, system.colour("text_primary"))
                # HD EXTENSION ui_system: the value sits on a NEUTRAL field
                # (cyan is selection only; the value is a shown fact), 15 %
                # wider than before and set against its picture's foot so
                # it reads as the card's caption; the word centred by ink.
                plate = pygame.Rect(0, 0, max(int(t.get_width() * 1.5),
                                              int(pic.w * self.FIELD_SHARE)),
                                    int(t.get_height() * 1.45))
                plate.centerx = panel.centerx
                plate.centery = ly + (system.font(L, self.LABEL_ROLE) + 2 * g) // 2
                hud.field(surface, plate, L.scale, on=False)
                # HD EXTENSION `value_cap_centre` (Data, 29 November 2026,
                # "Riesig" measured: 7 px above the capital, 13 below its
                # baseline): the word's CAP HEIGHT is centred in the field,
                # one y for every value, whatever its letters (a descender
                # or no capital must not move it) - the line box sat high.
                cap = lfont.render("H", True, (255, 255, 255)
                                   ).get_bounding_rect()
                surface.blit(t, (plate.x + (plate.w - t.get_width()) // 2,
                                 plate.y + (plate.h - cap.h) // 2 - cap.y))
        t = self._cfg.get("toggles", {})
        font = self.style.get_font(system.font(L, self.TOGGLE_ROLE))
        for i, name in enumerate(t.get("order", [])):
            row, box = self._shell_toggle(i)
            if hov == ("toggle", i):
                self._wash(surface, row)    # the real click rect
            hud.checkbox(surface, box, L.scale,
                         self._toggle_states.get(name, False),
                         hover=hov == ("toggle", i))
            # HD EXTENSION ui_system: an UNTICKED switch is an available
            # option, not a disabled one: every word text_primary, only the
            # box tells the state. The word shares the box's horizontal
            # axis (ink-centred on the box).
            w = font.render(t.get("labels", {}).get(name, name).upper(),
                            True, system.colour("text_primary"))
            hudtext.blit(surface, w, pygame.Rect(
                box.right + box.w // 2, box.y, row.right - box.right,
                box.h), align="left")

    def _render_card(self, surface, cat, panel, cats):
        """ASTRA EXTENSION: one card in Astra's layout (local to its opening,
        in 1226-wide units): head band, picture trough, value field."""
        kk = newconsole.k(panel)
        newconsole.head(surface, panel, cats.get(cat, {}).get("title", ""))
        slot = self._cfg.get("setting_slots", {}).get(cat, {})
        sw, sh = (slot.get("rect") or (0, 0, 600, 306))[2:]
        room = pygame.Rect(panel.x + int(16 * kk), panel.y + int(126 * kk),
                           panel.w - int(32 * kk), int(610 * kk))
        f = min(room.w / sw, room.h / sh)
        pic = pygame.Rect(0, 0, int(sw * f), int(sh * f))
        pic.center = room.center
        newconsole.trough(surface, pic, kk)
        img = self.setting_picture(cat)
        if img is not None:
            surface.blit(img, pic)
        label = self._labels.get(cat, "")
        if label:
            plate = pygame.Rect(0, 0, int(720 * kk), int(100 * kk))
            plate.midtop = (panel.centerx, panel.y + int(755 * kk))
            newconsole.value(surface, panel, plate, label)

    def _render_toggle_art(self, surface, edge=True):
        """HD EXTENSION toggle_art: the picture fills the switches' panel,
        clipped to its outline, the panel's edge drawn over it, its parts
        lit or dim by the switches (`toggleart`). False — no picture, the
        plain panel is drawn instead."""
        cfg = self._cfg.get("toggle_art")
        if not cfg:
            return False
        cat, _, name = cfg.get("file", "toggles/switches.png").partition("/")
        self._art.set_source(
            self._get_setting_image(cat, name.rsplit(".", 1)[0]))
        rect = self._shell_panel("toggles")
        img = self._art.surface(rect.size, self._toggle_states, cfg,
                                self.ref_layout.scale)
        if img is None:
            return False
        surface.blit(img, rect)
        if edge:
            hud.panel(surface, rect, self.ref_layout.scale, filled=False)
        return True

    def _wash(self, surface, rect):
        """HD EXTENSION ui_system: the hover wash, a few per cent of white
        over exactly `rect` (the click rect), no frame change."""
        w = pygame.Surface(rect.size, pygame.SRCALPHA)
        w.fill((255, 255, 255, 14))
        surface.blit(w, rect.topleft)

    def handle_mouse_motion(self, screen_x, screen_y):
        super().handle_mouse_motion(screen_x, screen_y)
        new = None
        if self.app.connected:
            for cat in self._cfg.get("setting_slots", {}):
                if self._shell_slot(cat)[0].collidepoint(screen_x, screen_y):
                    new = ("slot", cat)
            for i, _n in enumerate(self._cfg.get("toggles", {})
                                   .get("order", [])):
                if self._shell_toggle(i)[0].collidepoint(screen_x, screen_y):
                    new = ("toggle", i)
        self._hover = new

    # ── Input ────────────────────────────────────────────────

    def help_extra_rect(self, spec):
        """Region kinds only this screen has.

        `slot` and `toggle` are the shell's panel and switch row — the
        same rects the drawing and the click use (decision 5).
        """
        cat = spec.get("slot")
        if cat:
            slot = self._cfg.get("setting_slots", {}).get(cat)
            return self._shell_slot(cat)[0] if slot else None

        name = spec.get("toggle")
        if name:
            t = self._cfg.get("toggles", {})
            order = t.get("order", [])
            if name not in order:
                return None
            return self._shell_toggle(order.index(name))[0]
        return None

    def handle_click(self, screen_x, screen_y):
        if self.help_consumes_click(screen_x, screen_y):
            return
        if not self.app.connected:
            return
        # Settings: ACTIVATE_FIELD
        for cat, slot in self._cfg.get("setting_slots", {}).items():
            # The whole panel answers under the shell, as the slot did.
            if self._shell_slot(cat)[0].collidepoint(screen_x, screen_y):
                self.app.client.activate_field(slot["field_id"])
                return
        # Toggles: type=1 radio buttons — must use INJECT_CLICK.
        # INJECT_CLICK pushes SDL mouse events; orion2re must also
        # push SDL_MOUSEMOTION before the button events so
        # Interpret_Mouse_Input_() reads the correct position.
        # Use field rects from FIELD_LIST when available (dynamic)
        # rather than hardcoded click_640 coordinates (static).
        t = self._cfg.get("toggles", {})
        for i, name in enumerate(t.get("order", [])):
            if self._shell_toggle(i)[0].collidepoint(screen_x, screen_y):
                fid = t.get("field_ids", {}).get(name)
                cx, cy = self._toggle_click_pos(name, fid)
                if cx:
                    self.app.client.inject_click(cx, cy)
                return
        # Accept/Cancel via frame button bars + boxes
        super().handle_click(screen_x, screen_y)

    def _frame_button_hit(self, screen_x, screen_y):
        """The frame button's field, resolved in the live list by hotkey."""
        side = self._frame_button_side(screen_x, screen_y)
        if side is None:
            return None
        state = getattr(self.app.client, "state", None)
        want = self.FRAME_HOTKEYS[side]
        for f in getattr(state, "fields", None) or []:
            if getattr(f, "hotkey", None) == want and f.index > 0:
                return f.index
        return super()._frame_button_hit(screen_x, screen_y)

    def _toggle_click_pos(self, name, field_id):
        """Get 640x480 click position for a toggle button.

        Prefers live field rects from FIELD_LIST (adapts to game
        changes). Falls back to hardcoded click_640 from layout.json.
        """
        if field_id and self.app.client.state:
            for f in self.app.client.state.fields:
                if f.index == field_id and f.x >= 0:
                    cx = (f.x + f.x_end) // 2
                    cy = (f.y + f.y_end) // 2
                    return (cx, cy)
        t = self._cfg.get("toggles", {})
        return t.get("click_640", {}).get(name, (0, 0))

    def handle_key(self, key):
        if self.help_consumes_key(key):
            return
        if key == pygame.K_ESCAPE:
            if self.app.connected:
                self.app.client.inject_key(pygame.K_ESCAPE)
            else:
                self.app.dispatcher.switch_to("main_menu")
        else:
            super().handle_key(key)

    def on_resize(self):
        super().on_resize()
        self._scaled_cache.clear()