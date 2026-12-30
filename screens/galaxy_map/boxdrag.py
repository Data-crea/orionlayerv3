"""Dragging the system window and the fleet box by their title strip.

TRANSCRIPTION `box_drag`: the original moves both windows with the mouse
(`Move_Moveable_Box`, mainscr_main.cpp:755-761; the fleet box's drag field,
fleetpop.cpp:142) and keeps the place. HD moves its own window the same way
and keeps the offset for the run, in reference pixels so a resize keeps it.

DEVIATION `box_drag_local`: the engine's window does not move with HD's. A
map click under the engine's one goes through it (`mapinput`, open fix 141).
The monster window belongs to no star and is not dragged.
"""
import pygame


def _offsets(screen):
    if getattr(screen, "_box_offsets", None) is None:
        screen._box_offsets = {}
    return screen._box_offsets


def _shown(screen):
    if getattr(screen, "_box_shown", None) is None:
        screen._box_shown = {}
    return screen._box_shown


def shift(screen, kind, rects, panel, area):
    """`rects` moved by the player's offset for `kind`, with `panel` (the
    window's own rect) kept inside `area`; remembers where it stands."""
    scale = screen.app.layout.scale
    ox, oy = _offsets(screen).get(kind, (0.0, 0.0))
    dx, dy = int(round(ox * scale)), int(round(oy * scale))
    dx = max(area.x - panel.x, min(dx, area.right - panel.right))
    dy = max(area.y - panel.y, min(dy, area.bottom - panel.bottom))
    # the offset shown is remembered beside the player's: a window that has
    # to be clamped (another default corner) does not overwrite his place
    _shown(screen)[kind] = (dx / scale, dy / scale)
    return {n: r.move(dx, dy) for n, r in rects.items()}


def strip(screen, kind, rect):
    """This frame's title strip of the drawn window `kind`."""
    screen._box_strips[kind] = pygame.Rect(rect)


def start(screen, x, y):
    """A press at (x, y): True when it took hold of a title strip."""
    for kind, rect in (getattr(screen, "_box_strips", None) or {}).items():
        if rect.collidepoint(x, y):
            screen._box_drag = (kind, x, y)
            return True
    return False


def motion(screen, x, y):
    """True while a window is being dragged."""
    held = getattr(screen, "_box_drag", None)
    if held is None:
        return False
    kind, px, py = held
    if kind not in (getattr(screen, "_box_strips", None) or {}):                     # the window closed under the pointer
        screen._box_drag = None
        return False
    scale = screen.app.layout.scale
    # from where it stands: a push against the edge leaves nothing the way
    # back would have to undo first
    ox, oy = _shown(screen).pop(kind, _offsets(screen).get(kind, (0.0, 0.0)))
    ox += (x - px) / scale
    oy += (y - py) / scale
    _offsets(screen)[kind] = (ox, oy)
    screen._box_drag = (kind, x, y)
    return True


def end(screen):
    screen._box_drag = None
