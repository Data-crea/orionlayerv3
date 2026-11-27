"""The HUD's table blocks: header band, row, selected row, scroll bar.

Split out of `core/hud/blocks.py` by work order 172 (the line
guideline); `blocks` re-exports every name, so callers are unchanged.
Measured off Data's colony mockup (`mockup_colony` in style.json).
"""
import pygame

from core.hud import glass
from core.hud import style as hudstyle


def _px(ref_len, scale, floor=1.0):
    return max(floor, ref_len * scale)


def separator(surface, x0, x1, y, scale):
    from core.hud import blocks
    blocks.separator(surface, x0, x1, y, scale)



def table_header(surface, rect, scale):
    """The header band of a table, and the line under it."""
    st = hudstyle.get()
    r = pygame.Rect(rect)
    # GLASS since work order 174: the header band is dense glass with
    # its colour over it, not a flat near-black band.
    glass.draw(surface, r, dense=True, shade=st.colour("table.header"),
               shade_alpha=float(st.get("glass.header_shade")))
    separator(surface, r.x, r.right, r.bottom - 1, scale)
    # THE HEADER RULE (UI polish, HD EXTENSION): a heavier line under the
    # band so a header is told from a data row at a glance.
    w = max(2, round(_px(st.get("separator.width"), scale)
                     * float(st.get("polish.header_rule"))))
    pygame.draw.line(surface, st.colour("panel.edge_dim"),
                     (r.x, r.bottom - 1), (r.right - 1, r.bottom - 1), w)


def table_row(surface, rect, scale, index, selected=False, fill=None):
    """One table row: striped by LIST index, the selected row filled and
    rimmed as the colony mockup draws it, a thin line under every row.
    `fill` (RGB): a selected row filled opaque with it instead of the
    shared 'on' — only where `blocks.panel`'s `fill` is (the scan, work
    order 315); the lit edge stays the shared one."""
    st = hudstyle.get()
    r = pygame.Rect(rect)
    if selected:
        if fill is not None:
            # Data's mockup for the scan (work order 315): its own fills,
            # one of them this row's, where the shared 'on' would be
            pygame.draw.rect(surface, tuple(fill[:3]), r,
                             border_radius=max(2, int(4 * scale)))
        else:
            # THE SHARED 'ON' (work order 223, proposal C): a chosen row is
            # 'on' like a chosen button, so it stays visible at every frame
            # colour (the mockup's selected blue went to black under a dark
            # one).
            glass.draw(surface, r, dense=True,
                       shade=st.colour("field.on_fill"),
                       shade_alpha=float(st.get("glass.selected_shade")))
        # THE LIT EDGE, as a selected button wears it (work order 225,
        # decision 92: "selected" looks the same everywhere).
        edge = st.colour("field.on_edge")
        w = max(1, round(_px(st.get("panel.edge_width"), scale) * 0.6
                         * float(st.get("polish.active_edge_boost"))))
        pygame.draw.rect(surface, edge, r, w,
                         border_radius=max(2, int(4 * scale)))
        # A LIT BAR on the left (UI polish, HD EXTENSION): the selected
        # row is told from a hovered one by shape, not by colour alone.
        bar = max(3, int(4 * scale))
        pygame.draw.rect(surface, edge, (r.x, r.y, bar, r.h))
        return
    key = "table.row_a" if index % 2 == 0 else "table.row_b"
    glass.draw(surface, r, dense=True, shade=st.colour(key),
               shade_alpha=float(st.get("glass.row_shade")))
    pygame.draw.line(surface, st.colour("mockup_colony.row_line"),
                     (r.x, r.bottom - 1), (r.right - 1, r.bottom - 1))


def scrollbar(surface, rect, scale, first=0, visible=1, total=1):
    """A scroll track and its thumb; the thumb covers visible/total of
    the track, starting at first/total, and is `scrollbar.width_frac`
    of the column wide, centred."""
    st = hudstyle.get()
    r = pygame.Rect(rect)
    tw = max(2, int(r.w * st.get("scrollbar.width_frac")))
    track = pygame.Rect(r.centerx - tw // 2, r.y, tw, r.h)
    rad = tw // 2
    pygame.draw.rect(surface, st.colour("mockup_colony.scroll_track"),
                     track, border_radius=rad)
    total = max(total, 1)
    frac = min(1.0, visible / total)
    th = max(tw, int(r.h * frac))
    ty = r.y + int((r.h - th) * (first / max(1, total - visible))
                   if total > visible else 0)
    pygame.draw.rect(surface, st.colour("mockup_colony.scroll_thumb"),
                     (track.x, ty, tw, th), border_radius=rad)


def draw_number(surface, style, text, rect, role="value", scale=1.0,
                align="right", colour_=None):
    """A table's number cell: right aligned on a common edge with a small
    inner margin, so the digits of one column stand under each other (UI
    polish, HD EXTENSION: the screens aligned numbers each their own way).
    The font is sized by the row's height, as every HUD word is."""
    from core.hud import text as hudtext
    r = pygame.Rect(rect)
    s = hudtext.render(style, str(text), role, r.h, colour_, scale)
    pad = max(2, int(r.h * 0.18))
    return hudtext.blit(surface, s, pygame.Rect(r.x, r.y, r.w - pad, r.h),
                        align=align)
