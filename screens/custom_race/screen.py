"""Custom Race Screen — three-panel layout matching MOO2 reference.

Layout (three inner panels + bottom bars):
  Left:   "RACE PICKS" — categories in 2 sub-columns (5 each)
  Center: "SPECIAL ABILITIES" — single column checkbox list
  Right:  "DESCRIPTION" — name + text of the selected trait
  Bottom: combined Race Picks / Score bar (one movable box)
  Frame:  default frame (same as New Game) with CLEAR / ACCEPT
          in the button bars
"""
import logging
import time
import pygame

from core.hud import blocks as hud
from core.hud import system
from core.screen_base import ScreenBase
from core import frameslot, shellconsole
from screens.custom_race.renderer import (
    render_race_picks_panel, render_specials_panel,
    picks_hit_test, specials_hit_test, specials_content_height, _c,
    fill_factor,
)
from screens.custom_race.description import (
    render_description_panel, description_height,
)
from screens.custom_race.popup import (
    MessagePopup, FALLBACK_PANEL, fallback_text_rect,
)
from screens.custom_race import governments, mutation, pickcap, racename

log = logging.getLogger("custom_race")

COL_PANEL_HEADER = _c("panel_header", system.colour("text_secondary"))

# Fallback wording; the shipped string lives in traits.json under
# "messages" so a mod or a translation can replace it.
MSG_PICKS_NEGATIVE = ("Picks remaining must be greater than or "
                      "equal to zero.")
# INVENTION `picks_cap_text`: the original's refusal is KENTEXT 0x4A in the
# game's language (racesel.cpp:568-569); without the extracted word this is
# OrionLayer's own English, because the text is not known without the
# player's own file.
MSG_PICKS_CAP = "Negative picks may not total more than 10."


#: The two traits the engine ties together (racesel.cpp:523, :624-626): the
#: Food group is `button_variable[1]` (trait 2, "Farming"), Lithovore is
#: trait 18. `blocked_traits` dims the Farming rows; these two rules keep
#: HD's state in step with the engine's.
FARMING_TRAIT, LITHOVORE_TRAIT = 2, 18


class CustomRaceScreen(ScreenBase):
    SCREEN_NAME = "custom_race"
    GAME_SCREEN_ID = 50     # Custom Race sub-screen (patched in racesel.cpp)
    #: The evolutionary mutation (open fix 107, work order 318): this
    #: screen in its mutation mode, `screens/custom_race/mutation.py`.
    EXTRA_SCREEN_IDS = (83,)
    USE_FRAME = True
    #: THE SCREEN SHELL (work order 225): the three columns fill the content
    #: rectangle above the button row in their old proportion, the headers
    #: at the inset; the picks and score bar stands in the row between CLEAR
    #: (the row's first slot) and ACCEPT (the closing action); both
    #: resolution lists hold the same rects (`boxes.json`).
    SHELL_WORN = True
    FRAME_TITLE = "Custom Race"
    FRAME_BTN_LEFT = ("Clear", 4)     # field 4 = Default/Clear (hotkey C)
    FRAME_BTN_RIGHT = ("Accept", 3)   # field 3 = Accept (hotkey A)
    # The three columns reach 22 ref px from the bottom and CLEAR and
    # ACCEPT sit inside them: no band to close (work order 170), so the
    # buttons stay at the old frame's bars rather than on the edge.
    FRAME_BTN_AT_BOTTOM = False

    def __init__(self, app):
        super().__init__(app)
        self._traits_data = {}
        self._categories = []
        self._specials = []
        self._trait_state = {}
        self._starting_picks = 10
        self._icons = {}          # radio/checkbox images
        self._icon_cache = {}     # scaled icons per pixel size
        self._active = None       # entry shown in the description panel
        self._spec_scroll = 0     # specials list scroll (reference units)
        self._desc_scroll = 0     # description scroll (reference units)
        self._panels = {}         # inner content rects (hit tests)
        self._panel_outer = {}    # outer box rects (headers/skins)
        self._panel_fs = {}       # font scale per panel (from boxes)
        self._popup = MessagePopup()   # blocks Accept on negative picks
        #: The evolutionary mutation's TPOP, while this screen is its view
        #: (the last one seen, so a frame between two snapshots keeps it).
        self._mutation = None
        self._mutation_sender = mutation.Sender()

    def enter(self, game_state=None):
        super().enter(game_state)
        self._load_traits()
        self._load_icons()
        self._reset_traits()
        self._active = None
        self._spec_scroll = 0
        self._desc_scroll = 0
        self._popup.close()
        self._mutation = mutation.popup_of(
            game_state if game_state is not None else self.app.client.state)
        self._mutation_sender = mutation.Sender()
        # the mutation mode's shell: its title, ACCEPT alone (no CLEAR,
        # raceopt.cpp:1189-1191); the class's own outside it
        for name, value in (("FRAME_TITLE", mutation.TITLE),
                            ("FRAME_BTN_LEFT", None)):
            if self._mutation is not None:
                setattr(self, name, value)
            else:
                self.__dict__.pop(name, None)
        if self._mutation is not None:
            # nothing is sent on entry: field 4 is a pick in this list
            return
        # Sync game to zero: the game loads stock traits on entry,
        # HD starts clean — sending Clear aligns both sides.
        # DEVIATION `custom_start_blank` (work order 437 F3): the original
        # enters `Racial_Option_Screen` with the picked portrait race's
        # traits (`Race_Selection_Screen`: `Copy_Structure(plr->traits,
        # race_specials[i])`, racesel.cpp), so its start is not blank.
        # DEVIATION `custom_cancel_wipes`: every entry resets, so CANCEL out
        # of Empire Identity (lock released, screen 50 re-entered, this runs
        # again) wipes a finished race where the original keeps it. Neither
        # is changed: the wire carries no trait state to read back (the open
        # item of [custom_race.screen]), so HD cannot tell a re-entry from a
        # first entry without inventing one.
        if self.app.connected:
            self.app.client.activate_field(4)

    def claims(self, game_state):
        """83 only with open fix 107's TPOP (else the F12 notice stands);
        50 always."""
        if getattr(game_state, "current_screen", -1) == \
                mutation.GAME_SCREEN_ID:
            return mutation.active(game_state)
        return True

    def _mutation_now(self):
        """The mutation's TPOP while this screen is its view, else None;
        the newest one the engine sent, or the last seen."""
        if self._mutation is None:
            return None
        got = mutation.popup_of(self.app.client.state)
        if got is not None:
            self._mutation = got
        return self._mutation

    def _load_traits(self):
        """Trait data, mod-overridable (screens/custom_race/traits.json)."""
        data = self.app.res.load_json("screens/custom_race/traits.json",
                                      shape=dict)   # a mod's list is refused (WO 427)
        if not data:
            return
        self._traits_data = data
        self._categories = self._traits_data.get("categories", [])
        # The government options take the engine's numbers whatever the
        # file says (work order 206: Democracy was 3, the engine's IMPERIUM).
        governments.normalize(self._categories)
        self._specials = self._traits_data.get("specials", [])
        self._starting_picks = self._traits_data.get("starting_picks", 10)

    def _load_icons(self):
        """Radio and checkbox icons (mod-overridable assets).

        The unselected outline icons ship in a warm metal tone that
        disappears against the dark panels, so their RGB is recolored
        to the skin's "icon_outline" while the original alpha (and
        therefore the shape and antialiasing) is kept. radio_on keeps
        its own colors — it is the glowing selected marker.
        """
        tint = _c("icon_outline", (168, 186, 214))
        for name in ("radio_off", "radio_on", "checkbox_off"):
            path = self.asset_path("assets", f"{name}.png")
            if not path:
                continue
            try:
                img = pygame.image.load(path).convert_alpha()
            except pygame.error as err:      # a corrupt mod file (audit pass 2)
                log.warning("%s not loaded: %s", path, err)
                continue
            if name != "radio_on":
                img = self._tint(img, tint)
            self._icons[name] = img
        self._icon_cache.clear()

    @staticmethod
    def _tint(surface, color):
        """Replace RGB with `color`, preserving the alpha channel."""
        out = surface.copy()
        rgb = pygame.surfarray.pixels3d(out)
        rgb[:, :, 0] = color[0]
        rgb[:, :, 1] = color[1]
        rgb[:, :, 2] = color[2]
        del rgb
        return out

    def _reset_traits(self):
        """All traits off; government falls back to its default.

        There is no "Normal" row (the original has none either) —
        0 simply means "nothing selected" for a category.
        """
        self._trait_state = {}
        for cat in self._categories:
            self._trait_state[cat["trait_id"]] = 0
        for spec in self._specials:
            self._trait_state[spec["trait_id"]] = 0
        self._trait_state[0] = self._traits_data.get(
            "default_government", 2)

    @property
    def picks_used(self):
        total = 0
        for cat in self._categories:
            val = self._trait_state.get(cat["trait_id"], 0)
            for opt in cat["options"]:
                if opt["value"] == val:
                    total += opt["picks"]
                    break
        for spec in self._specials:
            if (self._trait_state.get(spec["trait_id"], 0)
                    == spec.get("value", 1)):
                total += spec["picks"]
        return total

    def _negative_picks(self):
        """`negative_picks` of the engine's `Calculate_Picks`
        (raceopt.cpp:649-675): the costs below zero of what is chosen now,
        primary options and the government (both are categories here) and
        the specials."""
        costs = []
        for cat in self._categories:
            val = self._trait_state.get(cat["trait_id"], 0)
            for opt in cat["options"]:
                if opt["value"] == val:
                    costs.append(opt["picks"])
                    break
        for spec in self._specials:
            if (self._trait_state.get(spec["trait_id"], 0)
                    == spec.get("value", 1)):
                costs.append(spec["picks"])
        return pickcap.negative_picks(costs)

    def _refuse_over_cap(self):
        """The choice is neither set nor sent: the engine would refuse it
        with a box of its own that this screen cannot see (see
        `pickcap.py`)."""
        self._popup.open(self._picks_cap())
        log.info("Choice refused: negative picks would pass %d",
                 pickcap.NEGATIVE_LIMIT)

    def hotkeys_suspended(self):
        """A box, the mutation list, or a name being typed (the engine's
        flag comes a snapshot after the click, so the click counts too)."""
        return (self._popup.visible or self._mutation is not None
                or racename.editing(self)
                or time.monotonic() - getattr(self, "_name_click_t", -9.0)
                < 1.0)

    @property
    def picks_remaining(self):
        pop = self._mutation_now()
        if pop is not None:
            return pop["mutation"]["picks"]     # the engine's, every snapshot
        return self._starting_picks - self.picks_used

    @property
    def blocked_traits(self):
        """Set of (trait_id, value) pairs blocked by exclusive groups.

        A special is blocked when its exclusive partner is active.
        Farming (trait 2) is blocked when Lithovore (trait 18) is on.
        """
        blocked = set()
        # Specials: exclusive groups
        active_groups = {}
        for spec in self._specials:
            group = spec.get("group")
            if not group:
                continue
            val = spec.get("value", 1)
            if self._trait_state.get(spec["trait_id"], 0) == val:
                active_groups[group] = (spec["trait_id"], val)
        for spec in self._specials:
            group = spec.get("group")
            if not group:
                continue
            val = spec.get("value", 1)
            active = active_groups.get(group)
            if active and active != (spec["trait_id"], val):
                blocked.add((spec["trait_id"], val))
        # Lithovore (trait 18) blocks Farming (trait 2)
        if self._trait_state.get(18, 0) == 1:
            blocked.add((2, "all"))
        return blocked

    def _content_rect(self):
        """Content area inside frame in reference coords."""
        frame = self._get_active_frame()
        L = self.layout
        if frame and frame.available:
            ci = frame.content_inset
            ww, wh = self.app.win_w, self.app.win_h
            sx = ci[0] * ww / frame.source_w
            sy = ci[2] * wh / frame.source_h
            sw = ww - (ci[0] + ci[1]) * ww / frame.source_w
            sh = wh - (ci[2] + ci[3]) * wh / frame.source_h
            return (sx / L.scale, sy / L.scale,
                    sw / L.scale, sh / L.scale)
        return (60, 80, 1800, 920)

    def _fallback_rect(self, key):
        """Three-column split of the frame content area.

        Used only when the corresponding box is missing from
        boxes.json, so a broken edit cannot blank the screen.
        """
        rx, ry, rw, rh = self._content_rect()
        gap = 12
        left_w = rw * 0.40 - gap
        mid_w = rw * 0.29 - gap
        right_w = rw * 0.31
        if key == "picks":
            return (rx, ry, left_w, rh)
        if key == "specials":
            return (rx + left_w + gap, ry, mid_w, rh)
        return (rx + left_w + gap + mid_w + gap, ry, right_w, rh)

    # ── Rendering ─────────────────────────────────────────

    def render(self, surface):
        self._render_background(surface)
        L = self.layout
        # The REFERENCE-space scale every consumer below multiplies into
        # `L.font_size`, `L.scale` or reference coordinates — which apply
        # the window's factor themselves. Work order 182: this was
        # `win_h / 1080` and every `box_font_scale` (already x win_h/1080)
        # below, so the factor was applied twice: 4x at 2160p where 2x is
        # proportional (179's star-name fault, fundament "Scaling twice").
        fs = 1.0

        rx, ry, rw, rh = self._content_rect()

        # Panels come from boxes.json (F3: move, resize, font_scale).
        # Falls back to a computed three-column split if a box is
        # missing, so the screen still renders after a bad edit.
        head_h = 34
        pad = 10
        self._panels = {}
        self._panel_fs = {}

        for key, box_name in (("picks", "race_picks_panel"),
                              ("specials", "specials_panel"),
                              ("description", "description_panel")):
            rect = self.box_rect(box_name) or self._fallback_rect(key)
            self._panels[key] = (rect[0] + pad, rect[1] + head_h,
                                 rect[2] - pad * 2,
                                 rect[3] - head_h - pad)
            self._panel_fs[key] = (self.box_font_scale_stored(box_name)
                                   if self.box_rect(box_name) else fs)
            self._panel_outer = getattr(self, "_panel_outer", {})
            self._panel_outer[key] = rect
        # the two lists grow into their panels' spare height, together
        fill = fill_factor(
            self._categories, self._specials, self._panels["picks"][3],
            self._panels["specials"][3], self._panel_fs["picks"],
            self._panel_fs["specials"])
        for key in ("picks", "specials"):
            self._panel_fs[key] *= fill

        # Panel skins are drawn by the box itself: inner_panel is the
        # NineSlice art, thin_border the rounded outline. Both live in
        # core/style.py, so this screen no longer carries its own copy
        # of the border arithmetic.
        astra = frameslot.active("custom_race")
        if astra:
            for name in ("race_picks_panel", "specials_panel",
                         "description_panel", "picks_score_bar"):
                r = self.box_screen_rect(name)
                if r is not None:
                    shellconsole.glass(surface, r)
        for box in self.boxes:
            if astra:
                break
            if box.style.get("skin") in ("inner_panel", "thin_border"):
                box.render(surface, self.layout, self.style)

        # -- Left panel: RACE PICKS --
        pr = self._panel_outer["picks"]
        self._draw_panel_header(surface, L, "RACE PICKS",
                                "picks_header", pr)
        pop = self._mutation_now()
        if pop is not None:
            # every selection and offer the engine's (work order 318)
            self._trait_state = mutation.trait_state(
                pop, self._categories, self._specials)
            blocked = mutation.blocked(pop, self._categories,
                                       self._specials, self._trait_state)
        else:
            blocked = self.blocked_traits
        render_race_picks_panel(surface, L, self.style,
            self._categories, self._trait_state,
            self._panels["picks"], self._icons, self._icon_cache,
            self._panel_fs["picks"], self._active, blocked)

        # -- Center panel: SPECIAL ABILITIES --
        sr = self._panel_outer["specials"]
        self._draw_panel_header(surface, L, "SPECIAL ABILITIES",
                                "specials_header", sr)
        render_specials_panel(surface, L, self.style,
            self._specials, self._trait_state,
            self._panels["specials"], self._icons, self._icon_cache,
            self._panel_fs["specials"], self._spec_scroll,
            self._active, blocked)

        # -- Right panel: DESCRIPTION --
        dr = self._panel_outer["description"]
        self._draw_panel_header(surface, L, "DESCRIPTION",
                                "description_header", dr)
        desc = self._panels["description"]
        lab_ref = self.box_rect("race_name_label")
        if lab_ref:
            # the race's name stands at the column's foot (work order 230
            # E); the description ends above it (reference units, as the
            # panel)
            desc = (desc[0], desc[1], desc[2],
                    max(0, min(desc[3], lab_ref[1] - desc[1] - 8)))
        render_description_panel(surface, L, self.style,
            self._active_entry(), desc,
            self._panel_fs["description"], self._desc_scroll)
        if pop is None:      # the mutation screen has no name field
            racename.render(self, surface,
                            self._message("race_name", racename.LABEL))

        # Frame overlay
        if self.USE_FRAME and not astra:
            self._render_frame(surface)

        # ── Bottom bar (ONE F3-movable box, on top of frame) ──
        self._render_bar(surface, L,
                         self.box_font_scale_stored("picks_score_bar"))

        # ── Message box, above everything it interrupts ──
        self._render_popup(surface, L)

    def render_over_frame(self, surface):
        """ASTRA EXTENSION: the title and the caps over Astra's frame."""
        if frameslot.active("custom_race"):
            shellconsole.over_frame(self, surface)

    def _render_popup(self, surface, L):
        """Draw the message box; also previewed while the editor runs.

        The preview is what makes the two boxes tunable at all — an
        empty panel gives no clue whether the font scale fits the
        string it will have to hold.
        """
        editor = getattr(self.app, "editor", None)
        preview = bool(editor and editor.active)
        if not self._popup.visible and not preview:
            return
        panel = self.box_rect("picks_popup") or FALLBACK_PANEL
        text_rect = (self.box_rect("picks_popup_text")
                     or fallback_text_rect(panel))
        message = self._popup.message or self._picks_negative()
        self._popup.render(surface, L, self.style, panel, text_rect,
                           self.box_font_scale_stored("picks_popup_text"),
                           message, self._bg_scaled)

    def _message(self, key, fallback):
        """Screen text from traits.json (mod- and translation-ready)."""
        return self._traits_data.get("messages", {}).get(key, fallback)

    def _picks_negative(self):
        """TRANSCRIPTION `picks_negative_text` (work order 315): the
        original's refusal is KENTEXT 0x4B in the game's language
        (racesel.cpp:686-687, `core.kentext.PANEL_MESSAGES`); without the
        extracted word (or from a file extracted before 315) traits.json's
        message, else the English literal."""
        ken = getattr(self, "_kentext", None)
        if ken is None:
            from core import kentext, lang
            ken = self._kentext = kentext.ArcWords(lang.current())
        return ken.panel_word("picks_negative") or self._message(
            "picks_negative", MSG_PICKS_NEGATIVE)

    def _picks_cap(self):
        """The refusal over the cap: KENTEXT 0x4A in the game's language
        when it was extracted, else traits.json's message, else the
        English literal (INVENTION `picks_cap_text`, see `MSG_PICKS_CAP`)."""
        ken = getattr(self, "_kentext", None)
        if ken is None:
            from core import kentext, lang
            ken = self._kentext = kentext.ArcWords(lang.current())
        return ken.panel_word("picks_cap") or self._message(
            "picks_cap", MSG_PICKS_CAP)

    def _render_bar(self, surface, L, fs):
        """Combined Race Picks + Score bar.

        Two HUD panels (decision 71); label+value pairs are positioned
        via F3-movable boxes 'picks_text' and 'score_text'.
        """
        rect = self.box_rect("picks_score_bar")
        if not rect:
            return
        rx, ry, rw, rh = rect
        sx, sy = L.pos(rx, ry)
        sw, sh = L.size(rw, rh)

        # TWO HUD PANELS, one per half, since decision 71 (work order
        # 169): the metal bar image (picks_score_bar.png) was the
        # cockpit look; work order 189 removed it and its loader.
        half = sw // 2
        gap = max(2, int(8 * L.scale))
        for x0 in (sx, sx + half + gap // 2):
            if not frameslot.active("custom_race"):
                hud.panel(surface, pygame.Rect(x0, sy, half - gap // 2, sh),
                          L.scale)

        from screens.custom_race.renderer import (
            COL_LABEL, COL_VALUE_POS, COL_VALUE_NEG)

        picks_ok = self.picks_remaining >= 0
        entries = [
            ("picks_text", "Race Picks",
             str(self.picks_remaining),
             COL_VALUE_POS if picks_ok else COL_VALUE_NEG),
            ("score_text", "Score",
             f"{max(0, 100 + self.picks_remaining * 10)}%",
             COL_VALUE_POS),
        ]
        for box_name, label, value, vcol in entries:
            tr = self.box_rect(box_name)
            tfs = self.box_font_scale_stored(box_name) if tr else fs
            # HD EXTENSION ui_system: the label the `secondary` role, the
            # number the `metric` role (Race Picks and Score stand out)
            lfont = self.style.get_font(
                L.font_size(int(system.font_px("secondary") * tfs)))
            vfont = self.style.get_prop_font(
                L.font_size(int(system.font_px("metric") * tfs)))
            lbl = lfont.render(label, True, COL_LABEL)
            val = vfont.render(value, True, vcol)
            if tr:
                bx, by = L.pos(tr[0], tr[1])
                bw, bh = L.size(tr[2], tr[3])
            else:
                # Fallback: centered in bar halves
                bx = sx
                by, bh = sy, sh
                bw = sw
            # Label left, value right, both baseline-aligned
            pair_h = max(lbl.get_height(), val.get_height())
            base_y = by + (bh - pair_h) // 2
            lbl_y = base_y + (pair_h - lbl.get_height())
            val_y = base_y + (pair_h - val.get_height())
            surface.blit(lbl, (bx + int(bw * 0.06), lbl_y))
            surface.blit(val, (bx + int(bw * 0.55), val_y))

    def _draw_panel_header(self, surface, L, text, box_name, panel_rect):
        """Draw a centered header, positioned via its own F3 box."""
        hr = self.box_rect(box_name)
        hfs = self.box_font_scale_stored(box_name) if hr else 1.0
        if hr:
            rx, ry, rw, rh = hr
        else:
            # Fallback: top of the panel
            rx, ry, rw = panel_rect[0], panel_rect[1] + 4, panel_rect[2]
            rh = 30
        font = self.style.get_font(L.font_size(
            int(system.font_px("section") * hfs)))
        hx, hy = L.pos(rx, ry)
        hw, hh = L.size(rw, rh)
        h_surf = font.render(text, True, COL_PANEL_HEADER)
        surface.blit(h_surf, (hx + (hw - h_surf.get_width()) // 2,
                               hy + (hh - h_surf.get_height()) // 2))

    #: The original's help records for the trait texts (HELP.LBX order,
    #: checked against help_en.json): the nine categories, the specials in
    #: traits.json order, the four governments.
    _HELP_CATEGORY0, _HELP_SPECIAL0, _HELP_GOVERNMENT0 = 443, 452, 474

    def _help_id(self, entry):
        """The original's help record of the shown entry, or None."""
        for n, cat in enumerate(self._categories):
            if entry is cat:
                return self._HELP_CATEGORY0 + n if n < 9 else None
            for m, opt in enumerate(cat.get("options", [])):
                if opt.get("description") and \
                        opt.get("label") == entry.get("name"):
                    return self._HELP_GOVERNMENT0 + m
        for n, spec in enumerate(self._specials):
            if entry is spec:
                return self._HELP_SPECIAL0 + n
        return None

    def _german_entry(self, entry):
        """The entry with the help text of the language (`help_<lang>.json`,
        German from the player's own GER_HELP, nothing shipped): the English
        text in traits.json stays the fallback when there is none."""
        import re
        from core import lang
        if lang.current() == lang.DEFAULT or not entry:
            return entry
        help_id = self._help_id(entry)
        got = self.helptext.entry(help_id) if help_id else None
        if not got or not got[1]:
            return entry
        body = got[1].replace("\x08", "").replace("­", "")
        body = re.sub(r"^(Kosten|Coût|Coste|Costo) \([^)]*\):\s*", "", body)
        body = re.sub(r"\n\s*\^\s*\t?", "\n- ", body).replace("\t", "")
        body = re.sub(r" {2,}", " ", body)
        return {"name": lang.tr(entry.get("name", "")), "description": body}

    def _active_entry(self):
        return self._german_entry(self._active)

    # ── Input ─────────────────────────────────────────────

    def handle_click(self, screen_x, screen_y):
        """Click routing: frame buttons, category radios, specials."""
        # Modal: while the message box is up it swallows every click,
        # including the frame buttons underneath it.
        if self._popup.visible:
            self._popup.close()
            return None
        if self._mutation is not None:
            return self._mutation_click(screen_x, screen_y)

        if racename.click(self, screen_x, screen_y):
            return None
        side = self._frame_button_side(screen_x, screen_y)
        if side == "left":
            self._btn_flash = (side, time.monotonic())
            self._reset_traits()
            self._active = None
            self._spec_scroll = 0
            self._desc_scroll = 0
            if self.app.connected:
                self.app.client.activate_field(self.FRAME_BTN_LEFT[1])
            log.info("Clear: all picks reset")
            return None
        if side == "right":
            self._btn_flash = (side, time.monotonic())
            # The game refuses an overspent race and answers with its
            # own error box. Testing here means orion2re never sees the
            # invalid Accept, so no framebuffer popup has to be
            # dismissed and the HD screen is never left behind.
            if self.picks_remaining < 0:
                self._popup.open(self._picks_negative())
                log.info("Accept blocked: %d picks remaining",
                         self.picks_remaining)
                return None
            if self.app.connected:
                self.app.client.activate_field(self.FRAME_BTN_RIGHT[1])
            log.info("Accept")
            # The name and banner dialogs report no ID of their own.
            # MEASURED live on 17 September 2026 (work order 128 B): after
            # Accept the game keeps reporting 50 until galaxy generation
            # (39), then 0. Held for 50 and for race selection's synthetic
            # 51, which the cancel path restores; NOT for 6 any more, which
            # is the Races screen (open fix 22). 39 or 0 releases it.
            self.app.dispatcher.switch_to("empire_identity",
                                          lock_ids=(50, 51))
            return None

        L = self.layout

        # Race Picks: select an option within its category
        hit = picks_hit_test(L, self._categories,
                             self._panels.get("picks", (0, 0, 0, 0)),
                             self._panel_fs.get("picks", 1.0),
                             screen_x, screen_y)
        if hit:
            cat, opt = hit
            trait_id, value = cat["trait_id"], opt["value"]
            if trait_id == FARMING_TRAIT and \
                    self._trait_state.get(LITHOVORE_TRAIT, 0) == 1:
                # racesel.cpp:523-532: with Lithovore on the engine refuses
                # a Farming pick (its warning box 0x49) and keeps it 0, so
                # HD keeps its own state as it is and still sends the click:
                # the engine's box says why (WO 426; HD set the pick and
                # went over budget).
                fid = opt.get("field_id")
                if fid is not None and self.app.connected:
                    self.app.client.activate_field(fid)
                self._set_active(cat)
                return None
            if (self._trait_state.get(trait_id) != value
                    and pickcap.refuses_choice(opt["picks"],
                                               self._negative_picks())):
                self._refuse_over_cap()
                return None
            # No "Normal" row: clicking the active option clears it.
            # Government always keeps a selection (as in the original).
            if self._trait_state.get(trait_id) == value:
                if trait_id != 0:
                    self._trait_state[trait_id] = 0
            else:
                self._trait_state[trait_id] = value
            # Send to the game (all Custom Race fields are type=7,
            # so ACTIVATE_FIELD works — no INJECT_CLICK needed)
            fid = opt.get("field_id")
            if fid is not None and self.app.connected:
                self.app.client.activate_field(fid)
            # Options may carry their own text (governments do);
            # otherwise the category text is shown.
            if opt.get("description"):
                self._set_active({"name": opt["label"],
                                  "description": opt["description"]})
            else:
                self._set_active(cat)
            return None

        # Special Abilities: toggle the checkbox
        spec = specials_hit_test(L, self._specials,
                                self._panels.get("specials", (0, 0, 0, 0)),
                                 self._panel_fs.get("specials", 1.0),
                                 self._spec_scroll,
                                 screen_x, screen_y)
        if spec is not None:
            if (self._trait_state.get(spec["trait_id"], 0)
                    != spec.get("value", 1)
                    and pickcap.refuses_special(spec["picks"],
                                                self._negative_picks())):
                self._refuse_over_cap()
                return None
            self._toggle_special(spec)
            self._set_active(spec)
            fid = spec.get("field_id")
            if fid is not None and self.app.connected:
                self.app.client.activate_field(fid)
            return None

        return super().handle_click(screen_x, screen_y)

    def _mutation_click(self, screen_x, screen_y):
        """The mutation mode's click: the field the original takes for
        what is under the pointer, from the list of now — or nothing
        (`mutation.py`; the engine answers, HD keeps no selection)."""
        pop = self._mutation_now()
        state = self.app.client.state
        if mutation.popup_of(state) is None:
            return None          # not the list of the mutation: no send
        if self._frame_button_side(screen_x, screen_y) == "right":
            self._btn_flash = ("right", time.monotonic())
            self._mutation_sender.send(self.app, pop, mutation.accept_field(
                state, pop), "ACCEPT")
            return None
        L = self.layout
        hit = picks_hit_test(L, self._categories,
                             self._panels.get("picks", (0, 0, 0, 0)),
                             self._panel_fs.get("picks", 1.0),
                             screen_x, screen_y)
        if hit:
            cat, opt = hit
            self._set_active(
                {"name": opt["label"], "description": opt["description"]}
                if opt.get("description") else cat)
            self._mutation_sender.send(
                self.app, pop, mutation.pick_field(state, pop, cat, opt),
                f"{cat['name']} {opt['label']}")
            return None
        spec = specials_hit_test(L, self._specials,
                                 self._panels.get("specials", (0, 0, 0, 0)),
                                 self._panel_fs.get("specials", 1.0),
                                 self._spec_scroll, screen_x, screen_y)
        if spec is not None:
            self._set_active(spec)
            self._mutation_sender.send(
                self.app, pop, mutation.special_field(state, pop, spec),
                spec["name"])
        return None

    def _toggle_special(self, spec):
        """Toggle a special ability, honouring exclusive groups.

        Traits in the same group (Low-G/High-G, Rich/Poor Home
        World, Creative/Uncreative, Repulsive/Charismatic) cannot
        be active at the same time. Rich and Poor Home World share
        one trait_id and differ by their signed value.
        """
        trait_id = spec["trait_id"]
        value = spec.get("value", 1)
        if self._trait_state.get(trait_id, 0) == value:
            self._trait_state[trait_id] = 0
            return
        group = spec.get("group")
        if group:
            for other in self._specials:
                if other.get("group") == group and other is not spec:
                    self._trait_state[other["trait_id"]] = 0
        self._trait_state[trait_id] = value
        if trait_id == LITHOVORE_TRAIT:
            # racesel.cpp:624-626: Lithovore on clears Cybernetic (its group
            # `diet`, above) AND Farming (`button_variable[1] = 0`), WO 426
            self._trait_state[FARMING_TRAIT] = 0

    def _set_active(self, entry):
        """Show a trait (category or special) in the description."""
        if entry is not self._active:
            self._desc_scroll = 0
        self._active = entry

    def handle_mousewheel(self, direction, mx, my):
        """Scroll the specials list or the description text."""
        if self._popup.visible:
            return
        L = self.layout
        step = 40
        spec_fs = self._panel_fs.get("specials", 1.0)
        desc_fs = self._panel_fs.get("description", 1.0)

        for key, content_h in (
                ("specials",
                 specials_content_height(self._specials, spec_fs)),
                ("description",
                 description_height(self._active_entry(), L, self.style,
                                    self._panels.get("description",
                                                     (0, 0, 0, 0)),
                                    desc_fs))):
            rect = self._panels.get(key)
            if not rect:
                continue
            px, py = L.pos(rect[0], rect[1])
            pw, ph = L.size(rect[2], rect[3])
            if not pygame.Rect(px, py, pw, ph).collidepoint(mx, my):
                continue
            max_scroll = max(0, content_h - rect[3])
            attr = ("_spec_scroll" if key == "specials"
                    else "_desc_scroll")
            value = getattr(self, attr) - direction * step
            setattr(self, attr, max(0, min(max_scroll, value)))
            return

    def handle_key(self, key):
        # Any key dismisses the message box, and none of them reaches
        # the game — ESC would otherwise cancel the whole screen.
        if self._popup.visible:
            self._popup.close()
            return
        if self._mutation is not None:
            return       # the mutation's fields carry no key (mutation.py)
        if racename.editing(self):
            # the name is being typed: every key is the field's, ESC too
            # (it restores the old name, fields.cpp:1180-1190)
            super().handle_key(key)
            return
        if key == pygame.K_ESCAPE:
            if self.app.connected:
                # Field 2 is the ESC hotkey — ACTIVATE_FIELD returns
                # it as _exit_ken which triggers the cancel path in
                # Racial_Option_Screen_().
                self.app.client.activate_field(2)
        else:
            super().handle_key(key)
