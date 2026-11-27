"""The HUD's empty state: one quiet line where a panel has nothing to show.

HD EXTENSION `empty_state` (UI polish, Data, 27 Nov 2026): MOO2 draws an
empty list as an empty box and says nothing. A panel that is empty
because nothing is chosen or nothing exists says so in the HUD's own
secondary text, centred, with a dashed inner outline. No picture, no
invented data (decision 64): the words are the screens', the look is
shared, so two screens cannot wear two empty states.
"""
import pygame

from core.hud import style as hudstyle
from core.hud import text as hudtext


def empty_state(surface, rect, text, scale, style_renderer, role="value"):
    """Draw `text` centred in `rect` with a dashed outline inset by a few
    px; returns the text's rect. `text` empty draws nothing."""
    r = pygame.Rect(rect)
    if not text or r.w < 24 or r.h < 16:
        return None
    st = hudstyle.get()
    col = st.colour("panel.edge_dim")
    inset = max(4, int(8 * scale))
    box = r.inflate(-2 * inset, -2 * inset)
    dash, gap = max(4, int(8 * scale)), max(3, int(6 * scale))
    for x in range(box.x, box.right, dash + gap):
        x2 = min(x + dash, box.right)
        pygame.draw.line(surface, col, (x, box.y), (x2, box.y))
        pygame.draw.line(surface, col, (x, box.bottom - 1), (x2, box.bottom - 1))
    for y in range(box.y, box.bottom, dash + gap):
        y2 = min(y + dash, box.bottom)
        pygame.draw.line(surface, col, (box.x, y), (box.x, y2))
        pygame.draw.line(surface, col, (box.right - 1, y), (box.right - 1, y2))
    # the role's cap is a fraction of a BOX height, so a one-line hint is
    # sized by a nominal 80 px box (about 18 px type at 1080p), in the dim
    # secondary colour so it stays quiet
    h = int(80 * scale)
    surf = hudtext.render(style_renderer, text, role, h,
                          hudtext.colour("sub"))
    if surf.get_width() > box.w - 2 * inset:
        k = (box.w - 2 * inset) / surf.get_width()
        surf = pygame.transform.smoothscale(
            surf, (max(1, int(surf.get_width() * k)),
                   max(1, int(surf.get_height() * k))))
    return hudtext.blit(surface, surf, box)
