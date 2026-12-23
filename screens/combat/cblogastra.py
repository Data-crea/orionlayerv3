"""The battle log window in Astra's pieces — ASTRA EXTENSION, 20 Dez 2026.

Astra painted the table's parts (`astra_tools/pilot/logfenster/ziel/`, its
`beschreibung.md` is the specification: all numbers are at 3840 x 2160 for a
window of 2760 x 1576 inside the steel); this draws the rows of
`LogWindow.body` with them. Everything is laid out in Astra's units `u` =
window width / 2760. Without the pieces `cblog` draws its own window.
"""
import pygame

from core import mouse, popupkit
from core.hud import blocks as hud

TITLE, HEAD, COLNAME = (243, 248, 255), (225, 244, 255), (186, 210, 232)
#: the window inside the steel, and Astra's rows
WIN_W, WIN_H = 2760, 1576
TABLE_X, TABLE_W = 40, 2616
TABLE_Y, TABLE_B = 272, 1388
ROW, HEAD_H, GAP = 56, 72, 16
BAR_X, BAR_W = 2672, 48
#: the columns of a table row, as offsets in the table's width
SUMMARY_COLS = (0, 708, 1800, 2072, 2344, 2616)
EVENT_COLS = (0, 180, 648, 1152, 1800, 2072, 2344, 2616)
#: with the "Hit chance" column (open fix 136); "Blocked" is open fix 138's
EVENT_COLS_C = (0, 180, 600, 1080, 1496, 1800, 2072, 2344, 2616)
#: the filter chips, in the order of the bar (key, word)
NOTES = ("missed", "no damage", "destroyed", "retreats", "captured",
         "repelled")
FILTERS = (("shots", "SHOTS"), ("chance", "HIT CHANCE"),
           ("boarding", "BOARDING / RAIDS"),
           ("losses", "LOSSES"), ("special", "SPECIAL SYSTEMS"),
           ("moves", "MOVES"))


def height_for(width):
    return int(width * WIN_H / WIN_W)


def _text(win, style, text, size, rgb, room=None, shadow=True):
    def build():
        img = style.render_text(text, size, rgb)
        if room is not None and img.get_width() > room > 0:
            img = pygame.transform.smoothscale(
                img, (room, img.get_height()))
        if shadow:
            sh = style.render_text(text, size, (0, 0, 0))
            if sh.get_width() != img.get_width():      # squeezed with its word
                sh = pygame.transform.smoothscale(sh, img.get_size())
            sh.set_alpha(230)
            d = max(1, size // 18)
            out = pygame.Surface((img.get_width() + d, img.get_height() + d),
                                 pygame.SRCALPHA)
            out.blit(sh, (d, d))
            out.blit(img, (0, 0))
            if room is not None and out.get_width() > room > 0:
                out = pygame.transform.smoothscale(
                    out, (room, out.get_height()))
            return out
        return img
    return win._pics.fetch((id(style), text, size, tuple(rgb), room, shadow,
                            "astra"), build)


def draw(win, surface, style, scale, r, log, colours):
    u = r.w / float(WIN_W)
    def U(v):
        return int(round(v * u))
    size = max(12, U(36))
    # the title on Astra's plate
    plate = pygame.Rect(r.x, r.y, r.w, U(120))
    title = _text(win, style, "BATTLE LOG", U(68), TITLE, shadow=True)
    popupkit.title_bar(surface, r, pygame.Rect(
        r.centerx - title.get_width() // 2, plate.centery - U(34),
        title.get_width(), U(68)))
    surface.blit(title, (r.centerx - title.get_width() // 2,
                         plate.centery - title.get_height() // 2))
    # the filter bar
    bar = pygame.Rect(r.x + U(TABLE_X), r.y + U(140), U(2680), U(112))
    popupkit.log_strip(surface, "filter_leiste", bar, 40)
    win.chips = {}
    n = len(FILTERS)
    gap = U(12)
    cw = (bar.w - U(32) - gap * (n - 1)) // n
    for i, (key, word) in enumerate(FILTERS):
        chip = pygame.Rect(bar.x + U(16) + i * (cw + gap), bar.y + U(16),
                           cw, U(80))
        win.chips[key] = chip
        on = win.filters.get(key, True)
        name = "filter_an" if on else "filter_aus"
        if chip.collidepoint(mouse.pos()):
            name = "filter_zeiger" if not on else name
        popupkit.log_strip(surface, name, chip, 40)
        img = _text(win, style, word, U(34), COLNAME if not on else
                    (239, 250, 255), room=chip.w - U(96), shadow=on)
        surface.blit(img, (chip.x + U(48) + (chip.w - U(96) - img.get_width())
                           // 2, chip.centery - img.get_height() // 2))
    # the table
    table = pygame.Rect(r.x + U(TABLE_X), r.y + U(TABLE_Y), U(TABLE_W),
                        U(TABLE_B - TABLE_Y))
    win.chance_col = bool(win.filters.get("chance", True))
    rows = win._body(log, colours)
    heights = [U(HEAD_H) if role == "head" else U(ROW) for _c, role in rows]
    gaps = [U(GAP) if role == "head" and i else 0
            for i, (_c, role) in enumerate(rows)]

    def fit(first):
        used, count = 0, 0
        for i in range(first, len(rows)):
            used += gaps[i] + heights[i]
            if used > table.h:
                break
            count += 1
        return max(1, count)
    last_first = 0
    while last_first < len(rows) - 1 and fit(last_first) < len(rows) - last_first:
        last_first += 1
    if win.first is None:
        win.first = last_first
    win.first = max(0, min(win.first, last_first))
    visible = fit(win.first)
    win._rows = visible
    arrow = U(BAR_W)                    # the track between Astra's two arrows
    win.bar = pygame.Rect(r.x + U(BAR_X), table.y + arrow, U(BAR_W),
                          table.h - 2 * arrow)
    win.arrows = (pygame.Rect(win.bar.x, table.y, U(BAR_W), arrow),
                  pygame.Rect(win.bar.x, win.bar.bottom, U(BAR_W), arrow))
    win.total, win.last_first = len(rows), last_first
    clip = surface.get_clip()
    surface.set_clip(table.inflate(0, 2))
    y, section = table.y, SUMMARY_COLS
    for _c, _role in reversed(rows[:win.first + 1]):    # the section the first
        if _role == "head":                   # visible row belongs to
            section = SUMMARY_COLS if _c[0][0] == "SUMMARY" else (
                EVENT_COLS_C if win.chance_col else EVENT_COLS)
            break
    win.hover = None
    for i in range(win.first, win.first + visible):
        cells, role = rows[i]
        y += gaps[i]
        rect = pygame.Rect(table.x, y, table.w, heights[i])
        if role == "head":
            popupkit.log_strip(surface, "abschnitt_kopf", rect, 40)
            section = SUMMARY_COLS if cells[0][0] == "SUMMARY" else (
                EVENT_COLS_C if win.chance_col else EVENT_COLS)
            img = _text(win, style, cells[0][0], U(42), HEAD)
            surface.blit(img, (rect.x + U(54), rect.centery - img.get_height()
                               // 2))
        elif role == "cols":
            popupkit.log_strip(surface, "spalten_kopf", rect, 32)
            _cells(win, surface, style, cells, rect, section, u, size,
                   COLNAME, heads=True)
        else:
            loss = role == "row_loss"
            hover = rect.collidepoint(mouse.pos())
            name = "zeile_verlust" if loss else (
                "zeile_zeiger" if hover else
                ("zeile_a" if i % 2 == 0 else "zeile_b"))
            popupkit.log_strip(surface, name, rect, 24)
            _cells(win, surface, style, cells, rect, section, u, size, None)
        y += heights[i]
    surface.set_clip(clip)
    hud.scrollbar(surface, pygame.Rect(r.x + U(BAR_X), table.y, U(BAR_W),
                                       table.h), scale, win.first, visible,
                  max(len(rows), 1))
    popupkit.rule(surface, r.x + U(TABLE_X), r.x + U(2720), r.y + U(1412))
    win.close_rect = pygame.Rect(r.x + U(2400), r.y + U(1452), U(320), U(96))
    hud.small_button(surface, win.close_rect, scale, "normal", "CLOSE",
                     style_renderer=style, icon="close")


def _cells(win, surface, style, cells, rect, section, u, size, force,
           heads=False):
    n = len(cells)
    note = None
    events = section is not SUMMARY_COLS
    if events and not heads and n >= 7 and cells[n - 3][0] in NOTES and \
            not cells[n - 2][0] and not cells[n - 1][0]:
        note = cells[n - 3]
    # summary: Unit, Status, Blocked, Shields, Damage; events: 7 cells map
    # to Turn, Attacker, Weapon, Target, Blocked, Shields, Damage
    if section is SUMMARY_COLS:
        order = ((1, 0), (2, 1), (4, 2), (5, 3), (6, 4))   # cell -> column
    else:
        order = tuple((i, i) for i in range(n))
    cols = [rect.x + int(c * u) for c in section]
    pad = int(24 * u)
    # the column dividers
    div = popupkit.log_piece("spalten_trenner")
    if div is not None:
        for c in cols[1:-1]:
            d = pygame.transform.smoothscale(
                div, (max(1, int(8 * u)), rect.h))
            surface.blit(d, (c - d.get_width() // 2, rect.y))
    for cell_i, col in order:
        if cell_i >= n:
            continue
        text, rgb = cells[cell_i]
        if note is not None and cell_i == n - 3:
            text, rgb = note
            x1 = cols[-1] - pad
            img = _text(win, style, text, size, rgb, room=cols[-1] - cols[-4]
                        - pad)
            surface.blit(img, (x1 - img.get_width(),
                               rect.centery - img.get_height() // 2))
            continue
        if not text:
            continue
        x0, x1 = cols[col] + pad, cols[col + 1] - pad
        img = _text(win, style, text, size, force or rgb, room=max(8, x1 - x0))
        right = col >= len(section) - 4 if events else col >= 2
        if events and cell_i == n - 4 and n == 8:
            right = True                       # the hit chance column
        if events and col == 0:
            x = (cols[0] + cols[1]) // 2 - img.get_width() // 2
        else:
            x = x1 - img.get_width() if right else x0
        surface.blit(img, (x, rect.centery - img.get_height() // 2))