"""Race Statistics: what a race's special means, shown on HOVER.

HD EXTENSION `race_hover_help` (Data, 28 Nov 2026): the original opens a
trait's help text (HELP.LBX, info.cpp:1719-1751) only on a right click. Data
wants to read what "Dictatorship" or "Creative" means WITHOUT a click, so the
same text opens by itself while the pointer rests on the line and closes
when it leaves. Nothing here is invented: the words are the engine's help
entry for the same id the right click opens (`InfoScreen.trait_at`).

The box is the HUD's popup block, set in the design system's roles (heading
`section`, body `description`), placed beside the line and kept inside the
window. It is a hint, not a dialog: no backdrop, it never takes a click, and
the right-click help (which does dim) wins when it is open.
"""
import re

import pygame

from core import helpformat
from core import textfit
from core.hud import blocks as hud
from core.hud import system

TIP_W = 520        # reference px
PAD = 14
GAP = 10


def text_of(entry):
    """(title, [paragraph, ...]) of a help entry (title, raw body)."""
    title, body = entry
    head = " ".join(l.plain() for l in helpformat.parse(title or "")).strip()
    paras, cur = [], []
    for line in helpformat.parse(body or ""):
        t = line.plain().strip()
        if t:
            cur.append(t)
        if (line.paragraph_break or not t) and cur:
            paras.append(" ".join(cur))
            cur = []
    if cur:
        paras.append(" ".join(cur))
    # the help body's own markers: a leftover value slot ("Cost[0]:") is
    # dropped and the original's "^" bullets become real bullet lines
    out = []
    for para in paras:
        parts = para.split("^")
        first = re.sub(r"^\s*\w+\[\d+\]:\s*", "", parts[0]).strip()
        if first:
            out.append(first)
        out += ["\u2022 " + p.strip() for p in parts[1:] if p.strip()]
    return head, out


def draw(surface, screen, rect, entry):
    """The tip for `entry` beside the line `rect` (window px)."""
    head, paras = text_of(entry)
    if not head and not paras:
        return None
    L, style = screen.layout, screen.style
    fs = system.font(L, "description")
    width = int(TIP_W * L.scale)
    pad, gap = int(PAD * L.scale), int(GAP * L.scale)
    lines = []
    for p in paras:
        lines += textfit.wrap_text(style, p, fs, width - 2 * pad) or [p]
        lines.append("")
    if lines and lines[-1] == "":
        lines.pop()
    head_s = (style.render_text(head, system.font(L, "section"),
                                system.colour("text_primary"))
              if head else None)
    line_h = int(fs * 1.3)
    height = 2 * pad + (head_s.get_height() + gap if head_s else 0) \
        + len(lines) * line_h
    sw, sh = surface.get_size()
    x = rect.right + gap
    if x + width > sw - gap:
        x = max(gap, rect.x - gap - width)
    y = max(gap, min(rect.y, sh - height - gap))
    box = pygame.Rect(x, y, width, height)
    hud.popup(surface, box, L.scale)
    ty = y + pad
    if head_s is not None:
        surface.blit(head_s, (x + pad, ty))
        ty += head_s.get_height() + gap
    for line in lines:
        if line:
            surface.blit(style.render_text(line, fs,
                                           system.colour("text_primary")),
                         (x + pad, ty))
        ty += line_h
    return box
