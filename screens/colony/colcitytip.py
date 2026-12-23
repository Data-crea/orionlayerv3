"""The building's name under the pointer, in the HUD's popup.

HD EXTENSION `building_hover_name` (Data, 22 December 2026): the original
names a building only in its list; HD names the one the pointer is on."""
import pygame

from core import lang
from core import mouse as mouse_input
from core import nativedraw as nd
from core.hud import blocks as hud
from core.hud import text as hudtext

from . import colbuildings
from . import colcity
from . import collist
from . import coldraw


def draw(surface, screen, names):
    if screen.carry.carrying or not colcity.available() or \
            colbuildings.shown(screen._state) is None:
        return
    x, y = mouse_input.pos()
    if collist.covers(screen, x, y):
        return
    bid = colcity.hit(x, y)
    if bid is None:
        return
    size = max(nd.MIN_FONT, int(round(coldraw.font(screen.layout, "line")
                                      * 1.3)))
    # HD EXTENSION: the game has no name for its houses and rubble
    word = {colcity.HOUSE_HIT: lang.tr("Residential Area"),
            colcity.RUBBLE: lang.tr("Rubble")}.get(bid) or names.building(bid)
    text = screen.style.render_text(word, size,
                                    hudtext.colour("value"))
    pad = max(4, int(6 * nd.native_scale(screen.layout)))
    box = pygame.Rect(0, 0, text.get_width() + 2 * pad,
                      text.get_height() + 2 * pad)
    box.midbottom = (x, y - pad)
    box.clamp_ip(surface.get_rect())
    hud.popup(surface, box, screen.layout.scale)
    surface.blit(text, (box.x + pad, box.y + pad))
