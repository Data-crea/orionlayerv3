"""HD EXTENSION `monster_hover` (Data, 22 December 2026): hover a row of the
monster window — a weapon's or special's damage and what it does, the hit
point rows' shield, armour and computer. The original shows none of this.
HD's own words go through `lang.tr`; the game's names and help texts are
drawn verbatim.

Damage and natural modifiers: `TECHDATA::weapons` (techdata.cpp:497-545,
`min_damage`, `max_damage`, `natural_mods`). The words: the game's own help
record of the application (`tech_app_id`, same table; specials
techdata.cpp:455-495). A monster-only weapon has no record: figures only."""
import re

import pygame

from core import lang, mouse, textfit
from core.hud import blocks as hud
from core.hud import text as hudtext
from screens.galaxy_map import syswindow

NR, DOUBLE, ARMOR, MARINES, EXTRA, SHIELDS, ENVELOP, HITS, CONT, BIO = (
    0x4, 0x2, 0x8, 0x10, 0x20, 0x100, 0x200, 0x400, 0x40, 0x80)
#: weapon id: (tech_app_id, min, max, natural_mods)
WEAPONS = dict(enumerate((
    (104, 6, 6, NR), (78, 18, 18, NR), (100, 1, 4, 0), (123, 10, 30, SHIELDS),
    (70, 2, 6, DOUBLE), (97, 2, 10, ARMOR), (79, 3, 15, EXTRA),
    (115, 3, 12, MARINES), (127, 5, 20, 0), (54, 40, 40, NR),
    (47, 50, 100, MARINES | CONT), (137, 6, 30, DOUBLE | ENVELOP),
    (165, 4, 32, 0), (121, 8, 8, 0), (106, 14, 14, 0), (149, 20, 20, 0),
    (202, 30, 30, 0), (12, 25, 25, 0), (146, 40, 40, 0), (139, 120, 120, 0),
    (119, 3, 12, 0), (71, 4, 24, 0), (10, 5, 40, 0), (118, 10, 60, 0),
    (48, 10, 10, BIO), (28, 20, 20, BIO), (105, 100, 100, HITS),
    (17, 0, 0, 0), (83, 0, 0, 0), (31, 0, 0, 0), (66, 0, 0, 0),
    (171, 0, 0, 0), (13, 0, 0, 0), (80, 1, 4, 0), (140, 5, 25, 0),
    (148, 2, 24, 0), (30, 100, 100, 0), (174, 400, 400, 0), (188, 0, 0, 0),
    (0, 300, 300, HITS), (0, 5, 10, 0), (0, 40, 80, MARINES), (0, 60, 60, HITS),
    (0, 10, 40, 0), (0, 25, 50, 0)), start=1))
#: shield type: (tech_app_id, class) — `TECHDATA::shields` (techdata.cpp:426)
SHIELD = {1: (33, 1), 2: (34, 3), 3: (35, 5), 4: (36, 7), 5: (37, 10)}
#: `shield_hull_multiplier` (techdata.cpp:103-104): a side holds
#: multiplier x class points (`Shield_Strength`)
HULL_SHIELD = (5, 10, 15, 20, 25, 35, 15, 20, 25)
#: computer type: beam attack bonus (techdata.cpp:447-453)
COMPUTER = {1: 25, 2: 50, 3: 75, 4: 100, 5: 125}
#: special device id: tech_app_id
SPECIALS = dict(enumerate((
    1, 20, 23, 25, 26, 38, 45, 53, 57, 60, 63, 64, 81, 82, 85, 90, 93, 94,
    102, 112, 111, 125, 126, 150, 151, 153, 56, 158, 159, 161, 172, 175, 177,
    185, 190, 192, 196, 199, 23), start=1))
FLAGS = ((HITS, "Always hits"), (SHIELDS, "Ignores shields"),
         (ARMOR, "Ignores armour"), (MARINES, "Kills marines"),
         (NR, "No loss of damage with range"),
         (DOUBLE, "Double range penalty"), (ENVELOP, "Envelops the target"))


def _clean(body):
    """A help record's words without its layout codes."""
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f]+", " ", body)).strip()


def _hit_points(screen, ship, row, parts):
    """The structure, armour and shield rows, with what the window does not
    list: armour type and computer."""
    def name(table, index):
        got = parts.name(table, index) if parts is not None else None
        return got or ""
    if row == 1:
        kind = SHIELD.get(int(ship.shield_type))
        if kind is None:
            return "", "", ""
        app, strength = kind
        hull = int(ship.size)
        head = lang.tr("Stops up to {n} damage of every hit").format(
            n=strength)
        flags = ""
        if 0 <= hull < len(HULL_SHIELD):
            # 30%: combinit_config.cpp:87, `shield_recharge_rate` 3 of 10
            flags = lang.tr("{n} points per side, recharges 30% each turn"
                            ).format(n=HULL_SHIELD[hull] * strength)
        record = screen.helptext.entry(app)
        return head, flags, _clean(record[1]) if record else ""
    if row == 2:
        body = lang.tr("Damage hits the shield first, then the armour, then "
                       "the structure. At 0 structure the ship is destroyed.")
        extra = []
        armour = name("armor", int(ship.armor_type))
        if int(ship.armor_type) > 1 and armour:
            extra.append(armour)
        bonus = COMPUTER.get(int(ship.computer_type))
        if bonus:
            computer = name("computers", int(ship.computer_type))
            extra.append((computer + ": " if computer else "") + lang.tr(
                "beam attack +{n}").format(n=bonus))
        return "", ", ".join(extra), body
    return "", "", ""


def _content(screen, kind, index, ship=None, parts=None):
    """(damage line or "", flag line, the game's text) for one row."""
    if kind == "hp":
        return _hit_points(screen, ship, index, parts)
    head, flags, app = "", "", 0
    if kind == "weapon" and index in WEAPONS:
        app, low, high, mods = WEAPONS[index]
        if high:
            figure = str(high) if low == high else f"{low}-{high}"
            head = lang.tr("Damage %s per shot") % figure
        if not app:
            flags = ", ".join(lang.tr(word) for bit, word in FLAGS
                              if mods & bit)
    elif kind == "special":
        app = SPECIALS.get(index, 0)
    record = screen.helptext.entry(app) if app else None
    return head, flags, _clean(record[1]) if record else ""


def draw(screen, surface, rows, ship=None, parts=None):
    """`rows`: [(rect, kind, part index, name)] as drawn this frame."""
    at = mouse.pos()
    row = next((r for r in rows if r[0].collidepoint(at)), None)
    if row is None:
        return
    _rect, kind, index, name = row
    head, flags, body = _content(screen, kind, index, ship, parts)
    if not (head or flags or body):
        return
    scale = screen.layout.scale
    size = max(10, syswindow.font(screen, "monster_text", 20))
    step, pad = int(size * 1.3), max(8, int(16 * scale))
    width = max(int(560 * scale), 260)
    ink = hudtext.colour("value")
    if kind == "hp":        # HD's row label; the shield's name is stored
        name = lang.tr(name)
    with lang.verbatim():
        lines = [(name, hudtext.colour("title"))]
        lines += [(part, hudtext.colour("label"))
                  for t in (head, flags) if t
                  for part in textfit.wrap_text(screen.style, t, size, width)]
        if body:
            lines += [(t, ink) for t in textfit.wrap_text(
                screen.style, body, size, width)]
        box = pygame.Rect(at[0] + pad, at[1] + pad, width + 2 * pad,
                          step * len(lines) + 2 * pad)
        # the sidebar is drawn after this card: keep it over the map
        area = screen.box_screen_rect("map_area")
        right = area[0] + area[2] if area else surface.get_width()
        if box.right > right:
            box.right = at[0] - pad
        box.bottom = min(box.bottom, surface.get_height() - pad)
        hud.popup(surface, box, scale)
        for i, (words, colour) in enumerate(lines):
            surface.blit(screen.style.render_text(words, size, tuple(
                colour[:3])), (box.x + pad, box.y + pad + step * i))
