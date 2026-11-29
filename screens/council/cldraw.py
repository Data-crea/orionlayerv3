"""The galactic council's drawing — work order 270 (`screen`, `clgeom`).

Everything it writes is the game's: the three top lines and the message as
`Draw_Main_Council_Screen` formats them, the list's title and items as
`Council_Player_Vote` / `Council_Accept_Ruling` build them (open fix 96
sends them), the players' names from their records. HD adds only the
labels of its panels and the hint under the message while the game waits
for a click (HD EXTENSION `council_labels`).
"""
import re

import pygame

from core import colourstate, lang, palette, textfit
from core.hud import blocks as hud
from core.hud import system
from core.hud import text as hudtext
from core.structs import player as player_struct

from . import clgeom as geom
from . import clhall

NEUTRAL = (200, 200, 200)
#: The council's normal and highlight text: palette 150-155 (council.cpp:
#: 8-9) — the chamber's own palette, which HD does not load; the HUD's
#: roles stand in for them.
TEXT, DIM = "text_primary", "text_secondary"


def players(state):
    """{index: (name, race name, colour index)} from the player records."""
    out = {}
    for i, raw in enumerate(getattr(state, "player_raw", None) or []):
        try:
            p = player_struct.SPEC.parse(raw)
        except (ValueError, IndexError):
            continue
        out[i] = (str(p.name).strip(), str(p.race_name).strip(),
                  int(p.color))
    return out


def owner_rgb(colour):
    if colour is None:
        return NEUTRAL
    return tuple(palette.col("galaxy_map", f"owner_{int(colour)}", NEUTRAL))


def _size(scale, role="body"):
    """HD EXTENSION `ui_r3`: a size is a role of the design system (device px
    at `scale`; the player's text-size factor is applied by the renderer),
    not a number of the council's own."""
    return max(8, int(system.font_px(role) * scale))


def _step(scale, role="body", k=1.5):
    """A line's pitch: the role's size, the text-size factor and air."""
    from core import fontscale
    return int(_size(scale, role) * fontscale.factor() * k)


def _text(role):
    return system.colour(role)


def _render(style, text, size, rgb, engine=False):
    """One line as a picture. `engine`: the text came from the game (a
    player's or race's name, the council's message and menu) and is drawn
    verbatim, so a name equal to an HD word is not translated while its
    neighbours stay as they are (WO 408); HD's own words keep `lang.tr`."""
    if not engine:
        return style.render_text(text, size, rgb)
    with lang.verbatim():
        return style.render_text(text, size, rgb)


def _line(surface, style, text, size, rgb, rect, align, engine=False):
    if not text:
        return
    img = _render(style, text, size, rgb, engine)
    if img.get_width() > rect.w:
        img = pygame.transform.smoothscale(img, (rect.w, img.get_height()))
    hudtext.blit(surface, img, rect, align=align)


def draw(surface, screen, council, state):
    """The panels' contents (the shell and the panels are drawn by the
    screen's boxes)."""
    lay = screen.app.layout
    style, scale = screen.style, lay.scale
    who = players(state)
    pad = max(6, int(14 * scale))
    text_rgb = _text(TEXT)
    dim_rgb = _text(DIM)

    r = screen.box_screen_rect(geom.TOP)
    if r is not None:
        inner = r.inflate(-2 * pad, -pad)
        for line, align in zip(council["lines"], ("left", "center", "right")):
            _line(surface, style, line, _size(scale, "body"), text_rgb, inner,
                  align, engine=True)

    if clhall.active():
        _hall(surface, style, scale, council, state, who, text_rgb, dim_rgb)
    else:
        for k, name in enumerate((geom.NOMINEE_A, geom.NOMINEE_B)):
            r = screen.box_screen_rect(name)
            if r is not None:
                _nominee(surface, style, scale,
                         r.inflate(-2 * pad, -2 * pad), council, k, who,
                         text_rgb, dim_rgb)
        r = screen.box_screen_rect(geom.MEMBERS)
        if r is not None:
            _members(surface, style, scale, r.inflate(-2 * pad, -2 * pad),
                     council, who, text_rgb, dim_rgb)

    r = screen.box_screen_rect(geom.MESSAGE)
    if r is not None:
        screen.menu_rects = _message(surface, style, scale,
                                     r.inflate(-2 * pad, -2 * pad), council,
                                     text_rgb, dim_rgb, who)


def _nominee(surface, style, scale, r, council, k, who, text_rgb, dim_rgb):
    """One role per line (HD EXTENSION `ui_r3`): the label secondary, the
    name panel_title and the race body in the player's colour, the count a
    metric, its labels secondary; the stack follows the sizes."""
    player = council["nominees"][k]
    name, race, colour = who.get(player, (f"#{player}", "", None))
    rgb = owner_rgb(colour)
    y = r.y

    def put(text, role, colour_, engine=False, gap=1.4):
        nonlocal y
        h = _step(scale, role, gap)
        _line(surface, style, text, _size(scale, role), colour_,
              pygame.Rect(r.x, y, r.w, h), "center", engine=engine)
        y += h

    put("NOMINEE", "secondary", dim_rgb)
    put(name, "panel_title", rgb, engine=True)
    put(race, "body", rgb, engine=True, gap=2.0)
    put(str(council["received"][k]), "metric", text_rgb, gap=1.5)
    put("VOTES RECEIVED", "secondary", dim_rgb)
    put(f"{council['own_votes'][k]} OWN VOTES", "secondary", dim_rgb,
        gap=2.0)
    if council["state"] == "elected" and council["vote_for"] == k:
        put("ELECTED", "section", rgb)
    if council["voter"] == player:
        pad = max(6, int(14 * scale))
        hud.outline(surface, r.inflate(pad, pad), scale)


def _members(surface, style, scale, r, council, who, text_rgb, dim_rgb):
    size = _size(scale, "body")
    row_h = int(size * 1.9)
    _line(surface, style, "COUNCIL MEMBERS", _size(scale, "secondary"),
          dim_rgb, pygame.Rect(r.x, r.y, r.w, row_h), "left")
    _line(surface, style, "VOTES", _size(scale, "secondary"), dim_rgb,
          pygame.Rect(r.x, r.y, r.w, row_h), "right")
    y = r.y + row_h
    for i, m in enumerate(council["members"]):
        if y + row_h > r.bottom:
            break
        row = pygame.Rect(r.x, y, r.w, row_h)
        voting = council["voter"] == m["player"] and \
            council["state"] in ("vote", "abstain")
        hud.table_row(surface, row, scale, i, selected=voting)
        name, race, colour = who.get(m["player"], (f"#{m['player']}", "",
                                                   None))
        label = f"{race}  {name}" if race else name
        _line(surface, style, label, size, owner_rgb(colour),
              row.inflate(-size, 0), "left", engine=True)
        _line(surface, style, str(m["votes"]), size, text_rgb,
              row.inflate(-size, 0), "right")
        y += row_h


def _coloured(style, line, size, text_rgb, names):
    """One message line, each leader's name in that player's map colour
    (HD EXTENSION `council_name_colours`, Data, 11 Nov 2026); `names` is
    {name: rgb}. A line without a name is the plain render."""
    spans = []
    if names:
        pat = "|".join(re.escape(n) for n in
                       sorted(names, key=len, reverse=True))
        spans = [(m.start(), m.end(), names[m.group(0)])
                 for m in re.finditer(r"(?<!\w)(?:%s)(?!\w)" % pat, line)]
    if not spans:
        return _render(style, line, size, text_rgb, True)
    parts, at = [], 0
    for a, b, rgb in spans:
        if a > at:
            parts.append(_render(style, line[at:a], size, text_rgb, True))
        parts.append(_render(style, line[a:b], size, rgb, True))
        at = b
    if at < len(line):
        parts.append(_render(style, line[at:], size, text_rgb, True))
    out = pygame.Surface((sum(i.get_width() for i in parts),
                          max(i.get_height() for i in parts)),
                         pygame.SRCALPHA)
    x = 0
    for img in parts:
        out.blit(img, (x, 0))
        x += img.get_width()
    return out


def _message(surface, style, scale, r, council, text_rgb, dim_rgb,
             who=None):
    """The message, then the list; returns [(rect, item index)]."""
    size = _size(scale, "body")
    y = r.y
    names = {n: owner_rgb(c) for n, _race, c in (who or {}).values()
             if len(n) > 1}
    with lang.verbatim():           # the engine's message (WO 408)
        message = textfit.wrap_text(style, council["message"] or "", size,
                                    r.w)
    for line in message:
        img = _coloured(style, line, size, text_rgb, names)
        if y + img.get_height() > r.bottom:
            break
        surface.blit(img, (r.centerx - img.get_width() // 2, y))
        y += int(img.get_height() * 1.15)
    menu = council.get("menu")
    rects = []
    if menu:
        y += size
        # the vote prompt is body text, primary (HD EXTENSION `ui_r3`)
        _line(surface, style, menu["title"].strip(), size, text_rgb,
              pygame.Rect(r.x, y, r.w, size * 2), "center", engine=True)
        y += size * 2
        items = [(i, it) for i, it in enumerate(menu["items"])
                 if it["text"].strip()]
        bw = min(r.w // max(1, len(items)) - size, int(260 * scale))
        bh = int(size * 2.2)
        total = len(items) * bw + (len(items) - 1) * size
        x = r.centerx - total // 2
        # HD EXTENSION `ui_r3`: the choices lit, the last one (ABSTAIN, or
        # refusing the ruling) quiet, a disabled one dimmed; the words and
        # the list are the engine's, only the look is HD's
        last = len(menu["items"]) - 1 if len(items) > 1 else -1
        for i, it in items:
            b = pygame.Rect(x, min(y, r.bottom - bh), bw, bh)
            state = "normal" if it["enabled"] else "disabled"
            with lang.verbatim():       # the engine's menu word (WO 408)
                hud.slant_button(surface, b, scale, state,
                                 it["text"].strip(), style_renderer=style,
                                 underline=it["enabled"],
                                 primary=it["enabled"] and i != last)
            if it["enabled"]:
                rects.append((b, i))
            x += bw + size
    else:
        _line(surface, style, "Click to continue", _size(scale, "secondary"),
              dim_rgb, pygame.Rect(r.x, r.bottom - size * 2, r.w, size * 2),
              "center")
    return rects


def _plate(surface, style, scale, rect, lines):
    """A dark plate with centred lines [(text, size, rgb)] — the hall's
    label, over a picture and so on its own ground."""
    # a line is (text, size, rgb) or (text, size, rgb, engine)
    imgs = [_render(style, l[0], l[1], l[2], len(l) > 3 and l[3])
            for l in lines if l[0]]
    if not imgs:
        return
    pad = max(4, int(6 * scale))
    w = min(rect.w, max(i.get_width() for i in imgs) + 2 * pad)
    h = int(sum(i.get_height() * 1.1 for i in imgs)) + 2 * pad
    box = pygame.Rect(0, 0, w, h)
    box.midtop = rect.midtop
    ground = pygame.Surface(box.size, pygame.SRCALPHA)
    ground.fill((0, 0, 0, 170))
    surface.blit(ground, box)
    y = box.y + pad
    for img in imgs:
        if img.get_width() > w - 2 * pad:
            img = pygame.transform.smoothscale(
                img, (w - 2 * pad, img.get_height()))
        surface.blit(img, (box.centerx - img.get_width() // 2, y))
        y += int(img.get_height() * 1.1)


def _wall_key(player):
    return "wall:%s" % player


def _hall(surface, style, scale, council, state, who, text_rgb, dim_rgb):
    """HD EXTENSION `council_hall` (`clhall`): the leaders in the wall
    screens, the nominees in front. The voting member's screen is lit and
    outlined in its player's colour, the rest are dimmed (council.cpp:
    182-190)."""
    w, h = surface.get_size()
    screens = clhall.member_rects(w, h)
    stands = clhall.nominee_rects(w, h)
    if screens is None or stands is None:
        return
    voting = council["state"] in ("vote", "abstain")
    # HD EXTENSION `graphics_mods` (selective colour): with the mod on, the
    # voting member's screen is the chosen one and the rest are GREY at full
    # brightness, not dimmed (DEVIATION from council.cpp:182-190, only then);
    # the voter comes with each snapshot, which already redraws this STILL
    # screen, and the change then runs through `colourstate.animating`.
    tone = colourstate.enabled()
    colourstate.select("council", _wall_key(council["voter"]) if voting
                       else None)
    for i, m in enumerate(council["members"][:len(clhall.SLOT)]):
        rect = screens[clhall.SLOT[i]]
        name, race, colour = who.get(m["player"], (f"#{m['player']}", "",
                                                   None))
        lit = voting and council["voter"] == m["player"]
        pic = clhall.leader(clhall.race_of(state, m["player"]), rect.w,
                            rect.h, "head", dim=not lit and not tone)
        if pic is not None:
            surface.blit(colourstate.mix(pic, "council",
                                         _wall_key(m["player"])), rect)
        if lit:
            pygame.draw.ellipse(surface, owner_rgb(colour), rect,
                                max(2, int(4 * scale)))
        _plate(surface, style, scale,
               pygame.Rect(rect.x, rect.bottom + int(4 * scale), rect.w, 0),
               [(name, _size(scale, "compact"), owner_rgb(colour), True),
                (f"{m['votes']}", _size(scale, "compact"), text_rgb)])
    for k, rect in enumerate(stands):
        player = council["nominees"][k]
        name, race, colour = who.get(player, (f"#{player}", "", None))
        pic = clhall.leader(clhall.race_of(state, player), rect.w, rect.h,
                            "figure")
        if pic is not None:
            surface.blit(pic, rect)
        if council["voter"] == player:
            pygame.draw.ellipse(surface, owner_rgb(colour), rect,
                                max(2, int(3 * scale)))
        lines = [(name, _size(scale, "body"), owner_rgb(colour), True),
                 (race, _size(scale, "secondary"), owner_rgb(colour), True),
                 (f"{council['received'][k]} VOTES RECEIVED  ·  "
                  f"{council['own_votes'][k]} OWN", _size(scale, "secondary"),
                  dim_rgb)]
        if council["state"] == "elected" and council["vote_for"] == k:
            lines.append(("ELECTED", _size(scale, "body"), owner_rgb(colour)))
        _plate(surface, style, scale,
               pygame.Rect(rect.x, rect.bottom - int(110 * scale),
                           rect.w, 0), lines)
