"""The ship scan's window — work order 290 (`cbscan` says what it shows).

DEVIATION `scan_view`: a HUD window in the shell's look over the dimmed
battle (decision 71), laid out as Data's sketch and mockup of 17 October
2026 — ship, officer, crew on the left; the shields round the unit's own
picture and the combat values in the middle; hull and systems, the special
systems on the right; the weapons across the foot — not COMBAT.LBX 5 with
the game's own lines (cmbtdrw1.cpp:2699-3447). No weapon or special icons
(Data: the game has none).

DEVIATION `scan_fills` (Data, work order 315): the window's own fills
from Data's mockup (`ship_scan_mockup_315.png`, 1672 x 941, kept in
`~/claude/references/`): the ground between the boxes, each box's body,
its title strip, the row under the pointer — opaque, not the player's
box fill (decision 94) and no glass; the edges stay the HUD's. The
transparency slider of work order 292 and the state legend in the foot
are gone (Data, 315: "not needed any more"; "everyone who plays can
read" the state words).
DEVIATION `scan_one_view` (Data, work order 298): one view that shows more
than the original's — what its scan prints and HD's additions (`cbscan`)
in one window, with the click rule of `scan_card_click`; the Normal /
Detailed switch of work orders 290-297 is gone: Normal was a subset and
every layout had to hold twice.
INVENTION `scan_turn`: the battle's turn (CMBT `turn` + 1) in the head —
the original shows it nowhere.

Geometry in 1920 x 1080 reference pixels, scaled by the window's `k` as
the battle's other popups (`cbpopups._k`); nothing is held across frames
but the click rects of the frame drawn last.
"""
import contextlib
import math

import pygame

from core import lang
from core.hud import blocks as hud
from core.hud import system
from core.hud import text as hudtext
from . import cbart, cbscan, cbscancard

#: The window and its boxes, reference px. Work order 297 (Data, from the
#: analysis of 18 Oct 2026): each box as high as what it holds needs —
#: SHIELDS gives up height, WEAPONS (8 rows of 22 px text), OFFICER (every
#: combat skill) and COMBAT VALUES gain; measured by check 090znb at three
#: window sizes, every text inside its box.
WINDOW = (60, 30, 1800, 1020)
#: HD EXTENSION `scan_blue` (Data, work order 332): SPECIAL SYSTEMS and the
#: value card that explains a combat value glow blue (`hud.blue`), the
#: window and every other box keep the frame colour; the title's word
#: is the mockup's light blue.
_NONE = contextlib.nullcontext()
BOXES = {
    # work order 370: OFFICER takes ten px from CREW (a gap under the strip)
    "ship": (80, 114, 520, 200), "officer": (80, 328, 520, 260),
    "crew": (80, 602, 520, 116),
    "shields": (614, 114, 600, 350), "values": (614, 478, 600, 240),
    # a designed ship has 8 special systems at most (the designer's
    # `special_devices[8]`, design.cpp:94-101): 8 rows in one column; 9-16
    # in two, beyond 16 the 16th cell says how many more (work order 297)
    "hull": (1228, 114, 612, 250), "specials": (1228, 378, 612, 340),
    "weapons": (80, 732, 1760, 248),
}
TITLES = {"ship": "SHIP", "officer": "OFFICER", "crew": "CREW",
          "shields": "SHIELDS", "values": "COMBAT VALUES",
          "hull": "HULL AND SYSTEMS", "specials": "SPECIAL SYSTEMS",
          "weapons": "WEAPONS"}
#: HD EXTENSION `scan_states`: a part's state by colour — operational,
#: damaged, destroyed (the original colours only a destroyed special).
STATE_RGB = {cbscan.OK: (80, 210, 110), cbscan.DAMAGED: (240, 170, 60),
             cbscan.DESTROYED: (230, 70, 60)}
BAR_BACK = (40, 46, 60)
#: DEVIATION `scan_fills` (Data, work order 315): the fills measured off
#: his mockup, medians of text-free areas — the ground between the boxes
#: (13, 19, 23; the window's margins 12-14, 18-19, 22-24), a box's body
#: (the seven boxes 11-15, 18-22, 22-26; OFFICER's own median), the title
#: strip (31, 37, 41; SHIP, SHIELDS, COMBAT VALUES, HULL alike within 1),
#: the row under the pointer (47, 48, 38, its text-free parts).
GROUND, BODY = (13, 19, 23), (14, 21, 25)
STRIP, SELECTED = (31, 37, 41), (47, 48, 38)
#: the title strip's height from a box's top, and WEAPONS' strip a tab
#: round its title only: its column heads share the title's line (the
#: mockup's tab; "#" stands at 176), reference px
STRIP_H, WEAPONS_TAB = 38, 190
#: ASTRA EXTENSION: a title strip of Astra's glass sits lower and has an
#: ornament at each end — the words in its line move by these (ref px)
HEAD_DY, HEAD_DX = [0], [0]
#: The facing at which a unit's nose points up the screen, so the shield
#: ring's Front stands at its nose: 0 is nose right, 4 nose up, 12 nose
#: down (`cbart.stored_facing`; rendered, work order 296 — 12 had stood
#: here since work order 290 and drew the engines under "Front").
NOSE_UP = 4
#: The weapons table, (column, left edge from the box's left, width),
#: reference px (work order 297): what a weapon is and how well it is —
#: Count, HP, State side by side — then how it fires, the mods last and
#: widest.
WEAPON_COLUMNS = (("#", 206, 30), ("Weapon", 244, 300), ("Count", 554, 90),
                  ("HP", 654, 90), ("State", 754, 160), ("Arc", 924, 110),
                  ("Ammo", 1044, 110), ("Mods", 1164, 584))
#: A table row, reference px, and the smallest text a crowded box may draw
#: (the analysis' floor: 18 reference px, 12 device px at 1280 x 720).
ROW, WEAPON_TEXT, FLOOR = 26, 20, 18
SPECIAL_ROW, SPECIAL_ROWS = 30, 8
#: The combat values' number column ends this far from the box's right
#: edge: the state marker and the breakdown's info sign stand right of it.
VALUE_PAD = 64
SKILL_ROW = 26
#: the portrait's widest part, reference px (HD EXTENSION `scan_portrait_full`);
#: a figure wider than WIDE_ASPECT (Mystic_X) may reach PORTRAIT_WIDE, its arms
#: under the text (Data, WO 370)
PORTRAIT_MAX, PORTRAIT_WIDE, WIDE_ASPECT = 266, 320, 1.5
#: the portrait's gap under the title strip (the left gap is the box's own)
PORTRAIT_GAP = 16
#: SHIP's and OFFICER's first line from the box's top: a gap under the
#: title strip (Data, work order 370; it stood at 42)
SCAN_GAP = 52
#: a table's column head under a box's title: its top from the box's top,
#: its text size and the gap to the first row — SPECIAL SYSTEMS' and, since
#: work order 301, HULL AND SYSTEMS' "HP" alike
HEAD_Y, HEAD_TEXT, HEAD_GAP = 44, 18, 28
#: HULL AND SYSTEMS: a row's height (its hover band) and how far its hits
#: end from the box's right edge — the ⓘ stands right of them (work order
#: 302)
HULL_ROW, HULL_PAD = 44, 40
#: COMBAT VALUES' four rows share the box under its title: from this far
#: below the box's top to this far above its foot (work order 301)
VALUES_TOP, VALUES_FOOT = 40, 6
#: the state marker's square and stroke, reference px (work orders 297, 301)
MARKER, MARKER_STROKE = 12, 3
ELLIPSIS = "…"
_FITTED = {}


def F(role):
    """HD EXTENSION `ui_r3`: the reference px of a design-system role (the
    scan's grid is the 1920 x 1080 reference, so a role's px is its size
    here; `_Pen.px` scales it by the window and the renderer by the text
    factor)."""
    return system.font_px(role)


def k_of(surface):
    w, h = surface.get_size()
    return min(w / 1920, h / 1080)


def fitted(style, text, size, room):
    """THE CELL RULE (work order 297): a text wider than its cell is cut
    with an ellipsis, never drawn past it. Kept per (text, size, room)."""
    # cut what is drawn: OrionLayer's own words in the player's language,
    # then kept from being translated again (`core.lang.Stored`)
    text = lang.tr(text)
    key = (text, size, room, id(style))
    hit = _FITTED.get(key)
    if hit is None:
        if len(_FITTED) > 2048:
            _FITTED.clear()
        width = lambda t: style.render_text(t, size, (255, 255, 255)).get_width()
        hit = lang.Stored(text)
        if room > 0 and width(text) > room:
            cut = text
            while cut and width(cut.rstrip(", ·") + ELLIPSIS) > room:
                cut = cut[:-1]
            hit = lang.Stored(cut.rstrip(", ·") + ELLIPSIS)
        _FITTED[key] = hit
    return hit


def value_bands(box, k):
    """COMBAT VALUES' four hover bands, top down: the box under its title
    in four equal parts that meet (work order 301)."""
    x, w = box.x + max(1, round(4 * k)), box.w - 2 * max(1, round(4 * k))
    top = box.y + max(9, int(VALUES_TOP * k))
    step = (box.bottom - max(1, round(VALUES_FOOT * k)) - top) / 4
    edges = [top + round(n * step) for n in range(5)]
    return [pygame.Rect(x, a, w, b - a) for a, b in zip(edges, edges[1:])]


def marker_box(right, cy, k):
    """The marker's square, its right edge at `right`, centred on `cy`."""
    s = max(1, round(MARKER * k))
    return pygame.Rect(right - s, cy - s // 2, s, s)


def marker_shapes(box, state, k):
    """The marker as filled polygons inside `box`, one stroke width for
    both: the "!" a stem and a square dot centred upright, the cross two
    bars corner to corner — their ends cut so neither leaves the box, so
    the drawn signs are the box's height alike."""
    wd = max(1, round(MARKER_STROKE * k))
    if state == cbscan.DAMAGED:
        x0 = box.centerx - wd // 2
        gap = max(1, round(wd * 0.6))
        return ([(x0, box.y), (x0 + wd - 1, box.y),
                 (x0 + wd - 1, box.bottom - 1 - wd - gap),
                 (x0, box.bottom - 1 - wd - gap)],
                [(x0, box.bottom - wd), (x0 + wd - 1, box.bottom - wd),
                 (x0 + wd - 1, box.bottom - 1), (x0, box.bottom - 1)])
    # a bar of perpendicular width `wd`: the fill takes both edges' pixels,
    # so the outline is one px narrower and the drawn bar is as heavy as the
    # stem; its ends inset by half that width along each axis, so its
    # corners touch the box's edges and never pass them
    h = (wd - 1) / 2 / math.sqrt(2)
    l, t = box.x, box.y
    r, b = box.right - 1, box.bottom - 1
    # one bar's corners rounded, the other its mirror about the box's
    # middle: the fill truncates fractional corners, which drew the two
    # bars' ends unlike
    c = math.ceil(2 * h)            # whole px, up: the stem's weight
    one = [(l + c, t), (r, b - c), (r - c, b), (l, t + c)]
    return one, [(l + r - x, y) for x, y in one]


def title_strip(surface, box, scale, k, tab=False):
    """A box's title strip in the mockup's fill (DEVIATION `scan_fills`,
    work order 315): inside the box's edge, its chamfered top corners
    kept, a separator under it; WEAPONS' a tab round its title."""
    from core.hud import raster
    from core.hud import style as hudstyle
    e = max(1, round(float(hudstyle.get().get("panel.edge_width")) * scale))
    h = max(9, int(STRIP_H * k))
    shape = [(box.x + x, box.y + y) for x, y in raster.inset(
        hud.panel_polygon(box.w - 1, box.h - 1, scale), e)]
    band = pygame.Rect(box.x, box.y, round(WEAPONS_TAB * k) if tab
                       else box.w, h)
    keep = surface.get_clip()
    surface.set_clip(band.clip(keep))
    # LOOK EXCEPTION marking: the title strip's fill, Data's mockup for the
    # scan (work order 315), where the HUD's boxes have none
    pygame.draw.polygon(surface, STRIP, shape)
    surface.set_clip(keep)
    x0, x1 = box.x + e, band.right - (e if not tab else 0)
    hud.separator(surface, x0, x1, box.y + h, scale)
    if tab:
        hud.separator(surface, box.y + e, box.y + h, band.right, scale,
                      vertical=True)


class _Pen:
    """One frame's drawing tools, bound to the surface it is drawn on: the
    window's reference-px grid (`R`), the scaled text sizes, text, the HUD
    button and the state signs. A class instead of closures in `View.draw`
    so that each box of the scan can be a method of its own."""

    def __init__(self, view, surface, style, scale):
        self.view, self.surface = view, surface
        self.style, self.scale = style, scale
        self.k = k_of(surface)
        w, h = surface.get_size()
        self.ox = (w - WINDOW[2] * self.k) / 2 - WINDOW[0] * self.k
        self.oy = (h - WINDOW[3] * self.k) / 2 - WINDOW[1] * self.k
        # HD EXTENSION `ui_r3`: the roles' colours, not the HUD's olive
        # label/value pair
        self.label = system.colour("text_secondary")
        self.value = system.colour("text_primary")
        self.head = system.colour("text_secondary")

    def R(self, x, y, rw, rh):
        return pygame.Rect(round(self.ox + x * self.k),
                           round(self.oy + y * self.k),
                           round(rw * self.k), round(rh * self.k))

    def px(self, n):
        return max(9, int(n * self.k))

    def thin(self, n):
        """A line's width or a gap below `px`'s 9 device px."""
        return max(1, round(n * self.k))

    def width(self, t, size):
        return self.style.render_text(str(t), self.px(size),
                                      self.value[:3]).get_width()

    def text(self, t, at, size, rgb, anchor="topleft", room=None):
        """`room` (device px): the cell's width — cut to fit it."""
        t = str(t)
        whole = lang.tr(t)          # what is drawn when nothing is cut
        if room is not None:
            t = fitted(self.style, t, self.px(size), room)
        img = self.style.render_text(t, self.px(size), rgb[:3])
        r = img.get_rect(**{anchor: at})
        self.surface.blit(img, r)
        if t != whole:
            self.view.cut.append((r, whole))
        return r

    def button(self, rect, word):
        """A HUD small button whose word reaches the tables' floor
        (Data, work order 299, P8 of 298): the HUD sizes a button's word
        by its height (9-10 device px at 1280 x 720 against the floor's
        12); the word, its colour and its centring stay the HUD's."""
        from core import popupkit          # ASTRA EXTENSION: Astra's cap + word
        if popupkit.armed() and popupkit.small_cap(
                self.surface, rect, "normal", word, None):
            return
        hud.small_button(self.surface, rect, self.scale, "normal")
        size = max(hudtext.size_for(self.style, "button", rect.h),
                   self.px(FLOOR))
        img = self.style.render_text(word.upper(), size,
                                     hudtext.colour("button")[:3])
        hudtext.blit(self.surface, img, rect)

    def marker(self, right, cy, state):
        """The state beside a coloured number, so it never rests on the
        colour alone (work order 297): an "!" for damaged, a cross for
        destroyed. Drawn, so no font need have the glyph — and both as
        filled shapes on one square box with one stroke width, so the
        "!" stands upright and straight with the cross's height and
        weight (Data, work orders 300 and 301). Returns its left
        edge."""
        if state not in (cbscan.DAMAGED, cbscan.DESTROYED):
            return right
        box = marker_box(right, cy, self.k)
        rgb = STATE_RGB[state]
        # LOOK EXCEPTION marking: the state's sign beside a number (297)
        for shape in marker_shapes(box, state, self.k):
            pygame.draw.polygon(self.surface, rgb, shape)
        return box.x

    def bar(self, r, frac, rgb):
        # LOOK EXCEPTION data: a part's hits as a bar (work order 290)
        pygame.draw.rect(self.surface, BAR_BACK, r)
        if frac > 0:
            # LOOK EXCEPTION data: the hits left, in the part's state colour
            pygame.draw.rect(self.surface, rgb,
                             (r.x, r.y, int(r.w * min(1, frac)), r.h))

    def fit_img(self, img, box):
        if img is None:
            return None
        # the drawing's own pixels, not its canvas
        img = img.subsurface(img.get_bounding_rect(min_alpha=8)) \
            if img.get_bounding_rect(min_alpha=8).w else img
        iw, ih = img.get_size()
        s = min(box.w / iw, box.h / ih)
        size = (max(1, int(iw * s)), max(1, int(ih * s)))
        how = cbart.smooth if cbart.hd_factor(img) > 1 or s < 1 \
            else pygame.transform.scale
        return how(img, size)

    def ink(self, state):
        return STATE_RGB[state] if state in (
            cbscan.DAMAGED, cbscan.DESTROYED) else self.value


class View:
    def __init__(self):
        self.rects = {}
        self.ring = self.window = None
        self.boxes = {}
        #: the card drawn last (see `card_at`); None before the first draw
        self.card = None
        #: the cells drawn cut this frame: [(rect, the whole text)] — what
        #: the card shows under the pointer (work order 297 part B)
        self.cut = []

    def draw(self, surface, style, scale, model, turn, pics, pointer=None):
        """One frame of the scan of `model` (`cbscan.Model`); `pics` hands
        in the pictures (`ship`, `upright`, `portrait`, `skill_icon`).
        `pointer`: where the pointer is — the card of what is under it (HD
        EXTENSION `scan_breakdown`) and the value row under it in the
        selected look."""
        self.rects, self.cut = {}, []
        self.card = None
        pen = _Pen(self, surface, style, scale)
        self._chrome(pen, turn)
        m = model
        self._ship(pen, m, pics)
        self._officer(pen, m, pics)
        self._crew(pen, m)
        self._shields(pen, m, pics)
        self._values(pen, m, pointer)
        self._hull(pen, m, pointer)
        self._specials(pen, m)
        self._weapons(pen, m)
        R, button, label, value, k = \
            pen.R, pen.button, pen.label, pen.value, pen.k
        # ── the foot ───────────────────────────────────────────
        cr = R(840, 996, 240, 42)
        button(cr, "CLOSE")
        self.rects["close"] = cr
        # CLOSE alone in the foot: no state legend (the tables say each
        # state in words) and no transparency slider (Data, work order 315)
        self.boxes = {key: R(*b) for key, b in BOXES.items()}
        self.window = R(*WINDOW)
        if pointer is not None:
            cbscancard.show(self, surface, style, scale, k, model, pointer,
                            {"label": label, "value": value,
                             "state": STATE_RGB}, R(80, 0, 520, 0))

    def _chrome(self, pen, turn):
        """The window, the boxes' fills and titles, the head and its X."""
        R, px, text, button = pen.R, pen.px, pen.text, pen.button
        value, head = pen.value, pen.head
        surface, scale, k = pen.surface, pen.scale, pen.k
        # DEVIATION `scan_fills`: Data's fills, the HUD's edges
        hud.popup(surface, R(*WINDOW), scale, fill=GROUND)
        for key, box in BOXES.items():
            r = R(*box)
            from core import popupkit      # ASTRA EXTENSION: Astra's glass + head
            if popupkit.armed() and popupkit.glass(surface, r):
                popupkit.head_strip(surface, pygame.Rect(
                    r.x + int(10 * k * 2), r.y + int(6 * k),
                    r.w - int(20 * k * 2), max(9, int(STRIP_H * k))))
                self.astra_titles = True
                HEAD_DY[0], HEAD_DX[0] = 5, 24
                continue
            with (hud.blue() if key == "specials" else _NONE):
                hud.panel(surface, r, scale, dense=True, fill=BODY)
                title_strip(surface, r, scale, k, key == "weapons")
        text("SHIP SCAN", R(960, 44, 0, 0).topleft, F("screen_title"), value,
             "midtop")
        if turn is not None:
            text(f"Combat turn  {turn}", R(1790, 52, 0, 0).topleft,
                 F("body"), value, "topright")
        x = R(1804, 44, 40, 40)
        button(x, "X")
        self.rects["close_x"] = x
        for key, box in BOXES.items():
            r = R(*box)
            # HD EXTENSION `ui_r3`: every box title the same role and
            # colour (SPECIAL SYSTEMS had its own blue, which read as a
            # hover highlight); its frame keeps the blue glow
            text(TITLES[key], (r.x + px(40 if getattr(
                self, "astra_titles", False) else 14), r.y + px(
                14 if getattr(self, "astra_titles", False) else 9)),
                 F("panel_title"), head)


    def _ship(self, pen, m, pics):
        """The SHIP box: picture, name field, hull, owner, date."""
        R, px, text, fit_img = pen.R, pen.px, pen.text, pen.fit_img
        label, value, surface = pen.label, pen.value, pen.surface
        scale = pen.scale
        # ── A the ship ─────────────────────────────────────────
        r = R(*BOXES["ship"])
        pic_box = R(BOXES["ship"][0] + 16, BOXES["ship"][1] + 52, 140, 140)
        img = fit_img(pics.ship, pic_box)
        if img is not None:
            surface.blit(img, img.get_rect(center=pic_box.center))
        tx = r.x + px(172)
        room = r.right - px(16) - tx
        y = r.y + px(SCAN_GAP)
        # the name's place: outside a battle the whole name line is the
        # field a click opens (`core/shipview.py`, open fix 106), marked by
        # the HUD's separator under it (the hint is labelled there)
        text(m.name, (tx, y), F("panel_title"), value, room=room)
        self.rects["name"] = pygame.Rect(tx, y, room, px(38))
        if getattr(m, "name_editable", False):
            hud.separator(surface, tx, tx + room, y + px(38), scale)
        y += px(40)
        for line, size, rgb in ((m.hull, F("body"), value),
                                (m.owner_name, F("body"), label),
                                (m.design_date and
                                 f"Design date {m.design_date}",
                                 F("body"), label),
                                (m.captured and m.words["captured"],
                                 F("body"),
                                 STATE_RGB[cbscan.DESTROYED])):
            if line:
                text(line, (tx, y), size, rgb, room=room)
                y += px(28)


    def _officer(self, pen, m, pics):
        """The OFFICER box: portrait, name, level, skills."""
        R, px, text, label = pen.R, pen.px, pen.text, pen.label
        value, k, surface, scale = pen.value, pen.k, pen.surface, pen.scale
        # ── B the officer ──────────────────────────────────────
        r = R(*BOXES["officer"])
        o = m.officer
        if o is None:
            text("No officer", (r.x + px(16), r.y + px(48)), F("body"),
                 label)
        else:
            # HD EXTENSION `scan_portrait_full` (Data, work orders 332, 370):
            # each leader whole and on its own, never cut or stretched, on
            # the box's lower edge under a gap below the strip; one wider
            # than PORTRAIT_MAX stands smaller, but a very wide one (aspect
            # over WIDE_ASPECT) fills the height and reaches under the text
            pad = max(1, round(2 * k))
            top = R(0, BOXES["officer"][1] + 38 + PORTRAIT_GAP, 0, 0).y
            port = pygame.Rect(r.x + px(6), top, 0,
                               r.bottom - pad - top)
            pic = pics.portrait(o, (px(PORTRAIT_WIDE), port.h))
            if pic is not None and px(PORTRAIT_MAX) < pic.get_width() <= \
                    WIDE_ASPECT * pic.get_height():
                pic = pics.portrait(o, (px(PORTRAIT_MAX), port.h))
            if pic is not None:
                port.w = min(pic.get_width(), px(PORTRAIT_MAX))
                surface.blit(pic, (port.x, port.bottom - pic.get_height()))
            else:
                port.w = px(150)
                hud.field(surface, port, scale)
            tx = port.right + px(16)
            room = r.right - px(16) - tx
            text(o["name"], (tx, r.y + px(SCAN_GAP)), F("panel_title"), value,
                 room=room)
            # the level on the title's line (work order 297)
            # HD EXTENSION ui_de: "Level 3" translated before the officer's
            # mark is joined to it (a joined string matches no key)
            lw = o["level_word"] or lang.tr(f"Level {o['level']}")
            # the level first: a long title is what the cell rule cuts
            what = " · ".join(p for p in (f"{lw} {m.officer_mark}",
                                          o["title"]) if p)
            text(what, (tx, r.y + px(SCAN_GAP + 36)), F("description"), label,
                 room=room)
            y = r.y + px(SCAN_GAP + 68)
            fit = (r.bottom - px(6) - y) // px(SKILL_ROW)
            skills = o["skills"]
            shown = skills if len(skills) <= fit else skills[:fit - 1]
            for sid, name, val in shown:
                self.rects.setdefault("skills", {})[sid] = pygame.Rect(
                    tx, y, r.right - px(16) - tx, px(SKILL_ROW))
                icon = pics.skill_icon(sid, px(22))
                if icon is not None:
                    surface.blit(icon, (tx, y))
                vr = text(val, (r.right - px(16), y), F("table"),
                          STATE_RGB[cbscan.OK], "topright")
                text(name, (tx + px(30), y), F("table"), label,
                     room=vr.x - px(8) - (tx + px(30)))
                y += px(SKILL_ROW)
            if len(shown) < len(skills):
                more = text(f"+{len(skills) - len(shown)} more",
                            (tx + px(30), y), F("description"), label)
                self.cut.append((more, ", ".join(
                    f"{n} {v}" for _s, n, v in skills[len(shown):])))
            if not skills:
                text("no skill that acts in battle", (tx, y), F("description"),
                     label,
                     room=room)


    def _crew(self, pen, m):
        """The CREW box: level stars, experience and marines."""
        R, px, text, label = pen.R, pen.px, pen.text, pen.label
        value, surface = pen.value, pen.surface
        # ── C the crew: the stars on the level's line, experience and
        # marines on one (work order 297) ───────────────────────
        r = R(*BOXES["crew"])
        y = r.y + px(44)
        if m.crew is not None:
            stars = max(0, min(5, m.crew_quality))
            left = r.right - px(16 + 5 * 26)
            for n in range(5):
                c = (left + px(13 + n * 26), y + px(12))
                rgb = (240, 170, 60) if n < stars else (60, 66, 80)
                pts = [(c[0] + px(11) * math.sin(a * math.pi / 5) *
                        (1 if a % 2 == 0 else 0.45),
                        c[1] - px(11) * math.cos(a * math.pi / 5) *
                        (1 if a % 2 == 0 else 0.45)) for a in range(10)]
                # LOOK EXCEPTION data: the crew stars, one a level (cmbtdrw1.cpp:1222-1245)
                pygame.draw.polygon(surface, rgb, pts)
            # HD EXTENSION `ui_r3`: the level's label and the crew word are
            # one size, the largest (down to the secondary role) at which
            # both stand whole between the box's edge and the stars;
            # German "Besatzungsstufe" had been cut to "Besatz..."
            avail = (left - px(12)) - (r.x + px(16)) - px(12)
            cs = F("body")
            while cs > F("secondary") and pen.width("Crew level", cs) + \
                    pen.width(m.crew, cs) > avail:
                cs -= 1
            cr = text(m.crew, (left - px(12), y), cs, value, "topright")
            text("Crew level", (r.x + px(16), y), cs, label,
                 room=cr.x - px(12) - (r.x + px(16)))
        y2 = y + px(36)
        # Experience and Marines: each a label with its number next to it,
        # in two columns (the marines had been right-aligned away from
        # their label)
        mx = r.x + px(16)
        if m.experience is not None:
            er = text("Experience", (mx, y2), F("body"), label)
            text(str(m.experience), (er.right + px(10), y2), F("body"),
                 value)
        if m.marines is not None:
            mx2 = r.x + (r.w - px(32)) // 2 + px(16)
            er = text(m.words["marines"], (mx2, y2), F("body"), label)
            text(str(m.marines), (er.right + px(10), y2), F("body"), value)


    def _shields(self, pen, m, pics):
        """The SHIELDS box: generator, upgrades, the ring and arcs."""
        R, px, width, text = pen.R, pen.px, pen.width, pen.text
        marker, fit_img, ink = pen.marker, pen.fit_img, pen.ink
        label, surface = pen.label, pen.surface
        # ── D the shields ──────────────────────────────────────
        r = R(*BOXES["shields"])
        # the generator and its state in the title's line, the upgrades
        # and a damper field under it (work order 297, ACGIFT)
        hx = r.right - px(16 + HEAD_DX[0])
        if m.shield_system is not None:
            cur, most = m.shield_system
            st = cbscan.part_state(cur, most)
            vr = text(f"{cur} / {most}", (hx, r.y + px(10 + HEAD_DY[0])), F("table"), ink(st),
                      "topright")
            mx = marker(vr.x - px(6), vr.centery, st)
            text(m.shield_name or "Shield", (mx - px(10), r.y + px(10 + HEAD_DY[0])),
                 F("table"), label, "topright")
        elif m.damper is not None:
            name, st = m.damper
            vr = text(st, (hx, r.y + px(10 + HEAD_DY[0])), F("table"), STATE_RGB[st],
                      "topright")
            text(name, (vr.x - px(10), r.y + px(10 + HEAD_DY[0])), F("table"), label,
                 "topright")
        elif m.shield_name:
            text(m.shield_name, (hx, r.y + px(10)), F("table"), label, "topright")
        x0, ty = r.x + px(16), r.y + px(40)
        tags = m.shield_tags
        for n, (name, st) in enumerate(tags):
            sep = px(26) if n else 0
            need = width(name, F("table")) + (px(18) if st != cbscan.OK else 0)
            rest = len(tags) - n - 1
            end = r.right - px(16) - (px(48) if rest else 0)
            if x0 + sep + need > end:
                # the rest by number; the card names them
                more = text(f"+{len(tags) - n}", (x0 + sep, ty), F("table"),
                            label)
                self.cut.append((more, ", ".join(t for t, _s in
                                                 tags[n:])))
                break
            if n:
                text("·", (x0 + px(9), ty), F("table"), label)
            tr = text(name, (x0 + sep, ty), F("table"),
                      ink(st) if st != cbscan.OK else label)
            x0 = tr.right
            if st != cbscan.OK:
                x0 = tr.right + px(18)
                marker(x0, tr.centery, st)
        # the ring and its four arcs below the head
        c = (r.centerx, r.y + px(206))
        sp = getattr(pics, "shield_picture", lambda *a: None)(m, px(190))
        img = sp or fit_img(pics.upright, pygame.Rect(0, 0, px(104), px(104)))
        if img is not None:
            surface.blit(img, img.get_rect(center=c))
        most = max(1, m.shield_max)
        rad = px(80)
        box = pygame.Rect(0, 0, 2 * rad, 2 * rad)
        box.center = c
        self.ring = box.copy()                  # held by check 090znb
        names = ("Front", "Right", "Rear", "Left")
        # arc centres on the screen, counter-clockwise from right (pygame):
        # front up, right right, rear down, left left
        centres = (90, 0, 270, 180)
        for arc in range(4):
            frac = m.arcs[arc] / most if m.shield_max > 0 else 0
            rgb = STATE_RGB[cbscan.OK] if frac >= 0.75 else \
                STATE_RGB[cbscan.DAMAGED] if frac > 0 else (70, 76, 90)
            a0 = math.radians(centres[arc] - 38)
            a1 = math.radians(centres[arc] + 38)
            sp or pygame.draw.arc(surface, rgb, box, a0, a1, max(3, px(10)))
            at = {0: (c[0], c[1] - rad - px(62)),
                  2: (c[0], c[1] + rad + px(6)),
                  3: (c[0] - rad - px(92), c[1] - px(24)),
                  1: (c[0] + rad + px(92), c[1] - px(24))}[arc]
            lr = text(names[arc], at, F("table"), label, "midtop")
            text(f"{m.arcs[arc]} / {m.shield_max}",
                 (lr.centerx, lr.bottom), F("body"), rgb, "midtop")


    def _values(self, pen, m, pointer):
        """The COMBAT VALUES box: four rows, marker and card sign."""
        R, px, thin, text = pen.R, pen.px, pen.thin, pen.text
        marker, ink = pen.marker, pen.ink
        label, value, head, k = pen.label, pen.value, pen.head, pen.k
        surface, scale = pen.surface, pen.scale
        # ── E the combat values: four rows spread evenly over the box,
        # nothing under them (Data, work order 301: the card shows every
        # part; the computer's sub-line of 297 showed one as the only one);
        # the number coloured by THIS ship's systems behind it, the label
        # never
        r = R(*BOXES["values"])
        self.rects["values"] = {}
        vs = m.value_states
        rows = ((m.words["beam_attack"], cbscan.signed(m.attack), "attack"),
                (m.words["beam_defense"], cbscan.signed(m.defense),
                 "defense"),
                (m.words["missile_evasion"], f"{m.evasion}%", "evasion"),
                ("Combat speed", f"{m.speed[0]} / {m.speed_max}", "speed"))
        for band in value_bands(r, k):
            lab, val, key = rows[len(self.rects["values"])]
            st = vs.get(key, cbscan.OK)
            vx, cy = r.right - px(VALUE_PAD), band.centery
            # the bands tile the box under its title: no gap where the card
            # would go away for a frame or a click would close the scan
            lit = bool(m.cards) and pointer is not None and \
                band.collidepoint(pointer)
            if lit:
                # the row under the pointer: the selected look's lit edge
                # (decision 92, Data, work order 298) on the mockup's fill
                # (DEVIATION `scan_fills`, work order 315)
                hud.table_row(surface, band, scale, 0, selected=True,
                              fill=SELECTED)
            if key == "speed":
                # the current speed follows the drive, the maximum not
                mr = text(f" / {m.speed_max}", (vx, cy), F("body"), value,
                          "midright")
                vr = text(f"{m.speed[0]}", (mr.x, cy), F("body"), ink(st),
                          "midright").union(mr)
            else:
                vr = text(val, (vx, cy), F("body"), ink(st), "midright")
            marker(r.right - px(40), vr.centery, st)
            if m.cards:
                cbscancard.info_sign(surface, (r.right - px(25),
                                               vr.centery), thin(8),
                                     value if lit else head)
            text(lab, (r.x + px(16), cy), F("body"), label, "midleft",
                 room=vr.x - px(12) - (r.x + px(16)))
            self.rects["values"][key] = band


    def _hull(self, pen, m, pointer):
        """The HULL AND SYSTEMS box: a bar and a card sign a row."""
        R, px, thin, text, bar = pen.R, pen.px, pen.thin, pen.text, pen.bar
        label, value, head = pen.label, pen.value, pen.head
        surface, scale = pen.surface, pen.scale
        # ── F hull and systems: a card for each row (HD EXTENSION
        # `scan_hull_cards`, Data, work order 302) — its ⓘ right of the
        # hits, the row under the pointer in the selected look ──────
        r = R(*BOXES["hull"])
        # the hits' column head, as SPECIAL SYSTEMS' "System · HP · State"
        # head: its size, colour and place under the title, so both boxes
        # look alike; no State — the bar's colour says it (Data, work
        # orders 301 and 302)
        head_y = r.y + px(HEAD_Y)
        nx = r.right - px(HULL_PAD)
        text("HP", (nx, head_y), F("table_header"), label, "topright")
        y = head_y + px(HEAD_GAP)
        wd = m.words
        cards = getattr(m, "hull_cards", None) or {}
        # the part's own name ("Xentronium Armor") stands for the word; the
        # drive's galaxy speed is in Combat speed's card (Data, work order
        # 302, P1 of 301: nothing in a battle reads it)
        lines = [("structure", wd["structure"], m.structure)]
        # the planet has no armour row: the original prints no figure for
        # it (TRANSCRIPTION `scan_planet_hull`, cbscan.build)
        if m.armour is not None:
            lines.append(("armor", m.armour_name or wd["armor"], m.armour))
        if m.drive is not None:
            lines.append(("drive", wd["drive"], m.drive))
        lines.append(("computer", m.computer_name or wd["computer"],
                      m.computer))
        # the computer's longest name (299 px at 22) keeps its room
        bar_x = r.right - px(HULL_PAD + 242)
        # the bar ends before the widest hits (work order 370), 24-100 px
        hits = max(pen.width(f"{c} / {mo}" if mo is not None else str(c), F("table"))
                   for _key, _lab, (c, mo) in lines)
        bar_w = max(px(24), min(px(100), nx - hits - px(14) - bar_x))
        self.rects["hull"] = {}
        for key, lab, pair in lines:
            cur, most = pair
            band = pygame.Rect(r.x + px(4), y - px(10), r.w - px(8),
                               px(HULL_ROW))
            lit = key in cards and pointer is not None and \
                band.collidepoint(pointer)
            if lit:
                hud.table_row(surface, band, scale, 0, selected=True,
                              fill=SELECTED)
            frac = cur / most if most else 0
            rgb = STATE_RGB[cbscan.OK] if most and cur >= most else \
                STATE_RGB[cbscan.DAMAGED] if cur > 0 else \
                STATE_RGB[cbscan.DESTROYED]
            text(lab, (r.x + px(16), y), F("table"), label,
                 room=bar_x - px(10) - (r.x + px(16)))
            bar(pygame.Rect(bar_x, y + px(4), bar_w, px(16)), frac, rgb)
            # a part at 0 HP says so in its number, the empty bar stays
            # (Data, work order 303, P5 of 302)
            nr = text(f"{cur} / {most}" if most is not None else str(cur),
                      (nx, y), F("table"), STATE_RGB[cbscan.DESTROYED]
                      if most and cur <= 0 else value, "topright")
            if key in cards:
                cbscancard.info_sign(surface, (r.right - px(25),
                                               nr.centery), thin(8),
                                     value if lit else head)
                self.rects["hull"][key] = band
            y += px(HULL_ROW)


    def _specials(self, pen, m):
        """The SPECIAL SYSTEMS box: one or two columns."""
        R, px, text, marker = pen.R, pen.px, pen.text, pen.marker
        label, value = pen.label, pen.value
        # ── G the special systems: 8 rows; 9-16 in two columns; beyond
        # 16 the last cell says how many more (work order 297) ───────
        r = R(*BOXES["specials"])
        rows = m.specials
        if not rows:
            text(m.words["no_specials"], (r.x + px(16), r.y + px(48)), F("table"),
                 label)
        else:
            head_y = r.y + px(HEAD_Y)
            two = len(rows) > SPECIAL_ROWS
            cols = 2 if two else 1
            cw = (r.w - px(32)) // cols
            cells = rows if len(rows) <= 2 * SPECIAL_ROWS else \
                rows[:2 * SPECIAL_ROWS - 1]
            size = F("table") if not two else F("description")
            for col in range(cols):
                x0 = r.x + px(16) + col * cw
                x1 = x0 + cw - (px(28) if two and col == 0 else 0)
                text("System", (x0, head_y), F("table_header"), label)
                text("HP", (x1 - (px(154) if not two else 0), head_y),
                     F("table_header"), label, "topright")
                if not two:
                    text("State", (x1, head_y), F("table_header"), label, "topright")
            y0 = head_y + px(HEAD_GAP)
            for n, (_b, name, cur, most, state) in enumerate(cells):
                col, line = divmod(n, SPECIAL_ROWS)
                x0 = r.x + px(16) + col * cw
                x1 = x0 + cw - (px(28) if two and col == 0 else 0)
                y = y0 + line * px(SPECIAL_ROW)
                rgb = STATE_RGB[state] if state != cbscan.OK else value
                hp = "—" if most is None else f"{cur} / {most}"
                if two:
                    mk = marker(x1, y + px(11), state)
                    hr = text(hp, (mk - px(6), y), size, value, "topright")
                    right = hr.x
                else:
                    sr = text(state, (x1, y), size, STATE_RGB[state],
                              "topright")
                    hr = text(hp, (x1 - px(154), y), size, value,
                              "topright")
                    right = min(hr.x, sr.x)
                text(name, (x0, y), size, rgb, room=right - px(10) - x0)
            if len(cells) < len(rows):
                col, line = divmod(len(cells), SPECIAL_ROWS)
                at = (r.x + px(16) + col * cw,
                      y0 + line * px(SPECIAL_ROW))
                more = text(f"+{len(rows) - len(cells)} more", at, size,
                            label)
                self.cut.append((more, ", ".join(
                    name for _b, name, _c, _m, _s in rows[len(cells):])))


    def _weapons(self, pen, m):
        """The WEAPONS table across the foot."""
        R, px, text, label = pen.R, pen.px, pen.text, pen.label
        value, k = pen.value, pen.k
        # ── W the weapons ──────────────────────────────────────
        r = R(*BOXES["weapons"])
        cols = WEAPON_COLUMNS
        for name, x, _w in cols:
            text(name, (r.x + px(x), r.y + px(10 + HEAD_DY[0])), F("table_header"),
                 label)
        rows = m.weapons
        room = r.h - px(40 + 3 * HEAD_DY[0])
        step = max(px(FLOOR + 2), min(px(ROW), room // max(1, len(rows))))
        size = max(FLOOR, min(F("table"), int(step / k * 0.85)))
        y = r.y + px(38 + 3 * HEAD_DY[0])
        for n, wr in enumerate(rows):
            rgb = STATE_RGB[wr["state"]] if wr["state"] != cbscan.OK \
                else value
            # "count/original" and the HP of the weapon in front, HP and
            # State in the state's colour (work order 294)
            cells = {"#": str(n + 1), "Weapon": wr["name"],
                     "Count": wr["count_of"],
                     "Arc": wr["arc"], "Ammo": wr["ammo"],
                     "Mods": wr["mods"], "HP": wr["hp"],
                     "State": wr["state"]}
            for name, x, cw in cols:
                tint = STATE_RGB[wr["state"]] if name in ("HP", "State") \
                    else rgb if name == "Count" else value
                text(cells[name], (r.x + px(x), y), size, tint,
                     room=px(cw) - px(8))
            y += step
        if not rows:
            text(m.words["none"], (r.x + px(210), r.y + px(40)), F("table"), label)

    def card_at(self, x, y):
        """A card drawn in the frame drawn last for what is at (x, y): a
        value row, a HULL AND SYSTEMS row (work order 302) or a cut cell (the click rule, DEVIATION
        `scan_card_click`) — never a row whose card found no place."""
        if self.card is None:
            return False
        rows = self.rects.get("values") or {}
        hit = self.card[2] if self.card[0] in ("cell", "hull", "skill") else \
            rows.get(self.card[0])
        return hit is not None and hit.collidepoint(x, y)
