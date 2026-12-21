"""The Fleets screen's HUD blocks (decision 71, work order 169).

Split from `fltdraw` so that module stays under the line guideline: this
draws the panels and the button blocks UNDER the screen's content;
`fltdraw` draws the content — the slots, the cells, the words — as
before.
"""
from core import mouse as mouse_input
from core.hud import blocks as hud
from core.hud import shell

from . import fltconsole
from .fltdraw import CONTROL_WORDS, _rect


#: The windows that are HUD panels since decision 71 (work order 169),
#: in the order they are drawn: the map, the ship panel, the ship grid,
#: the strip with PREV/NEXT, and the button band.
HUD_PANELS = ("map_panel", "ship_panel", "icon_area", "status_band",
              "button_band")

#: The two actions of the whole screen, slanted (work order 225, decision
#: 87): LEADERS and RETURN, the closing action at the band's bottom right.
#: The rest are controls of the band — filters, modes, the arrows' PREV and
#: NEXT — and rectangular (decision 88). Drawn and hit as one shape each.
SLANTED = ("btn_leaders", "btn_return")


def hit(name, rect, x, y):
    """A control is hit as the shape it is drawn as (decision 5)."""
    return shell.hit(rect, x, y) if name in SLANTED else \
        rect.collidepoint(x, y)


def draw_hud(surface, screen, enabled=None, filters=None):
    """The Fleets screen's HUD, under its content (decision 71): a panel
    per window and the HUD's small button behind each of the nine
    controls — lit ("active") while its filter is on, dim ("disabled")
    while the control is not live, lit on hover. The words are drawn by
    `draw_labels`, as before."""
    scale = screen.layout.scale
    if fltconsole.active():                    # ASTRA: under the steel frame
        _draw_console(surface, screen, enabled, filters)
        return
    for name in HUD_PANELS:
        rect = _rect(screen, name)
        if rect is not None:
            hud.panel(surface, rect, scale)
    mouse = mouse_input.pos()
    for name, _key in CONTROL_WORDS:
        rect = _rect(screen, name)
        if rect is None:
            continue
        if (filters or {}).get(name):
            state = "active"
        elif enabled is not None and name not in enabled:
            state = "disabled"
        elif hit(name, rect, *mouse):
            state = "hover"
        else:
            state = "normal"
        if name in SLANTED:
            # Its word with it, as every shell button (draw_labels skips it).
            hud.slant_button(surface, rect, scale, state,
                             (screen._words or {}).get(dict(CONTROL_WORDS)[name],
                                                       ""),
                             style_renderer=screen.style)
            continue
        hud.small_button(surface, rect, scale, state)


def _draw_console(surface, screen, enabled, filters):
    """Astra's frame is drawn over this: glass in the windows, the caps in
    the openings, the words with them."""
    for name, top, bottom in (("ship_panel", (11, 27, 47), (2, 6, 9)),
                              ("status_band", (23, 45, 71), (3, 8, 19)),
                              ("icon_area", (2, 8, 24), (2, 8, 24)),
                              ("button_band", (6, 12, 24), (4, 8, 16))):
        rect = _rect(screen, name)
        if rect is not None:
            fltconsole.gradient_fill(surface, rect, top, bottom)
    words = screen._words or {}
    for name, key in CONTROL_WORDS:
        rect = _rect(screen, name)
        if rect is None:
            continue
        word = words.get(key, "")
        if name in ("btn_support", "btn_combat"):
            fltconsole.filter_button(surface, rect, bool((filters or {}).get(name)),
                                     word)
            continue
        if (filters or {}).get(name):
            state = "active"
        elif enabled is not None and name not in enabled:
            state = "disabled"
        else:
            state = "normal"
        if name in ("prev_fleet", "next_fleet"):
            fltconsole.arrow(surface, rect, state,
                             "left" if name == "prev_fleet" else "right")
        else:
            fltconsole.cap(surface, rect, state, word.upper(), name)
