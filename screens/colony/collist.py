"""The colony's building list, folded away behind a header button.

HD EXTENSION `building_list_fold` (Data, 22 December 2026): the list is
closed by default so the city is seen whole; its header opens and closes it.
It lies OVER the city (nothing shifts to make room), its words follow the
player's text size, and rows that do not fit are reached with the mouse
wheel instead of being squeezed. It stands where the box `col_buildings`
stands, so the F3 editor still moves and resizes it; drawing and clicks ask
`geometry` alone."""
import pygame

from core import fontscale
from core import lang
from core import nativedraw as nd
from core.hud import blocks as hud
from core.hud import text as hudtext
from core.hud import unfold

from . import colbuildings
from . import coldraw
from . import colconsole

SIZE = 0.95          # over the old list's font
WIDTH = 1.05         # over the box's saved width
STEP = 3             # rows a wheel notch moves


def _parts(screen):
    """(header, body, font size, row height, pad) in window pixels."""
    box = screen.box_screen_rect(colbuildings.LIST_BOX)
    f = max(1.0, fontscale.factor())
    size = int(coldraw.font(screen.layout, "small_hd") * f * SIZE)
    pitch = int(size * 1.6)
    pad = max(4, size // 3)
    header = pygame.Rect(box.x, box.y, int(box.w * WIDTH * f),
                         pitch + 2 * pad)
    body = pygame.Rect(box.x, header.bottom + pad // 2, header.w,
                       box.bottom - header.bottom - pad // 2
                       - int(box.h * 0.07))       # clear of the soldiers
    return header, body, size, pitch, pad


def _view_rows(screen, n):
    _h, body, _s, pitch, pad = _parts(screen)
    shown = max(0, min(n, (body.h - 2 * pad) // pitch))
    first = max(0, min(getattr(screen, "list_scroll", 0), n - shown))
    return first, shown


def geometry(screen, n):
    """(panel, [one rect per building]); a row out of sight is empty, so
    nothing hits it and the rows stay in the buildings' order."""
    _header, body, _size, pitch, pad = _parts(screen)
    rows = [pygame.Rect(0, 0, 0, 0) for _ in range(n)]
    if not getattr(screen, "list_open", False):
        return body, rows
    first, shown = _view_rows(screen, n)
    for k in range(shown):
        rows[first + k] = pygame.Rect(body.x + pad, body.y + pad + k * pitch,
                                      body.w - 2 * pad - pad, pitch)
    return pygame.Rect(body.x, body.y, body.w, shown * pitch + 2 * pad), rows


def covers(screen, x, y):
    """True where the header or the open list lies."""
    n = getattr(screen, "list_count", 0)
    if not n:
        return False
    if _parts(screen)[0].collidepoint(x, y):
        return True
    return bool(getattr(screen, "list_open", False)) and \
        geometry(screen, n)[0].collidepoint(x, y)


def _panel(surface, screen, rect, rows):
    if colconsole.active():
        colconsole.list_box(surface, screen, rect, rows)
    else:
        hud.panel(surface, rect, screen.layout.scale)


def draw(surface, screen, names):
    n = screen.list_count = len(names)
    header, _body, size, _pitch, pad = _parts(screen)
    is_open = getattr(screen, "list_open", False)
    _panel(surface, screen, header, [])
    ink = hudtext.colour("value")
    x = header.x + 3 * pad
    title = colbuildings.label(screen.style, lang.tr("BUILDINGS") + " (%d)" % n, size,
                               header.w - 8 * pad - size, ink)
    surface.blit(title, (x, header.centery - title.get_height() // 2))
    a, cx, cy = size // 3, header.right - 3 * pad - size // 3, header.centery
    d = a if not is_open else -a            # points down when folded
    pygame.draw.polygon(surface, hudtext.colour("value"),
                        [(cx - a, cy - d // 2), (cx + a, cy - d // 2),
                         (cx, cy + d // 2)])
    if not is_open:
        return
    fading = unfold.cover(getattr(screen, "list_since", None))
    under = None
    if fading > 0.0:                        # fading in over the city
        area = _parts(screen)[1].clip(surface.get_rect())
        under = (surface.subsurface(area).copy(), area)
    panel, rows = geometry(screen, n)
    first, shown = _view_rows(screen, n)
    screen.list_scroll = first
    seen = rows[first:first + shown]
    _panel(surface, screen, panel, seen)
    prev = surface.get_clip()
    # one size for the whole list, so it does not jump while scrolling
    room = seen[0].w - 3 * pad if seen else 0
    one = min((nd.fit(screen.style, w, max(1, room), size) for w in names),
              default=size)
    for word, row in zip(names[first:first + shown], seen):
        surf = colbuildings.label(screen.style, word, one, room,
                                  hudtext.colour("label"))
        surface.set_clip(row.clip(prev))
        surface.blit(surf, (row.x + 2 * pad,
                            row.centery - surf.get_height() // 2))
    surface.set_clip(prev)
    if shown < n:                                             # scrollbar
        wide = max(8, pad)          # the block draws its bar half as wide
        hud.scrollbar(surface, pygame.Rect(
            panel.right - int(1.3 * pad) - wide // 4, panel.y + pad, wide,
            panel.h - 2 * pad), screen.layout.scale, first, shown, n)
    if under:
        under[0].set_alpha(int(255 * fading))
        surface.blit(under[0], under[1])


def click(screen, x, y):
    """True when the header took the click (fold / unfold)."""
    if not getattr(screen, "list_count", 0) or \
            not _parts(screen)[0].collidepoint(x, y):
        return False
    screen.list_open = not getattr(screen, "list_open", False)
    screen.list_since = unfold.start()
    return True


def wheel(screen, direction, x, y):
    if not getattr(screen, "list_open", False) or not covers(screen, x, y):
        return False
    screen.list_scroll = getattr(screen, "list_scroll", 0) - direction * STEP
    screen.list_scroll = _view_rows(screen, screen.list_count)[0]
    return True
