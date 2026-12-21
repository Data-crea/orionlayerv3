"""The HUD's building blocks — the ONE place each is drawn (decision 71).

Every block takes the device rect it fills and the layout's `scale`
(device px per reference px), reads its colours and widths from
`assets/shared/hud/style.json` and draws itself at the device size,
cached per size and state. No screen draws its own variant: a screen
that needs a panel calls `panel`, and two screens therefore cannot wear
two panels.

The blocks, and what each is measured from (style.json says exactly):

    panel          the HUD's right info panel
    separator      the lines between that panel's rows
    slant_button   the nav row's six buttons (four states)
    action_button  the TURN button
    small_button   the action button's shape, small, for inside panels
    title_plate    a piece CUT from the HUD (`core.hud.art`) + its text
    table_header / table_row / scrollbar   Data's colony mockup
    popup          a panel lit like the action button, opaque

States: "normal", "hover", "active", "pressed", "disabled". Only
"normal" is in Data's material; the others are `chosen.button`, named
there. "active" is SELECTED (a control that is on: the shared 'on' fill
and the lit edge); "pressed" is the short click feedback: the hover shape
and the word in the GAME menu's pressed orange (`core.pressfeedback`).
Work order 225, decision 92: the two never look alike.
"""
import numpy as np
import pygame

from core.hud import art
from core.hud.icons import _drawn, icon_beside  # noqa: F401 (179)
from core.hud import glass
from core.hud import lru
from core.hud import raster
from core.hud import style as hudstyle
from core.hud import text as hudtext

STATES = ("normal", "hover", "active", "pressed", "disabled")

#: Drawn shapes, keyed on everything that changes the pixels. Bounded,
#: because a caller with a new size every frame (a resize drag) must not
#: grow it without limit; 400 covers every block of every screen at one
#: window size several times over. And by bytes (work order 263, `lru`):
#: 400 shapes at 3840x2160 were gigabytes.
_CACHE_MAX = 400
_CACHE_BYTES = 192 * 2 ** 20
_CACHE = lru.Cache(_CACHE_MAX, _CACHE_BYTES)

#: The title plate's lit inner hexagon, in the SHEET's px (the plate before
#: `hud_cut` reduces it to 3840; x0, y0, x1, y1): measured on the cut piece
#: at 4780x240, the inside of the rim the word sits in; the box is its middle.
TITLE_TEXT_BOX = (1737, 27, 3024, 190)
#: The plate in the sheet's px (`hud_cut.TITLE`); the piece is smaller.
TITLE_PLATE_PX = (4780, 240)
#: The box is widest at its top; the plate's inner slanted line runs inward
#: as it goes down and, in the rows the title's ink stands in (the middle
#: 0.404 of the box's height, `text.title.cap`), stands 35 and 36 raw px
#: inside the box's left and right edge (measured off the cut piece, 1287 raw
#: px wide). A title that fills the box touches those lines (Data, 26
#: October 2026: "die Schrift hängt im Rahmen"), so it is fitted to the box
#: less this share on each side: the measured 2.8 % and the same again as air.
TITLE_INK_INSET = 0.055


def _cached(key, build):
    # THE SCOPE IS PART OF THE KEY (UI polish phase 2): the galaxy map and
    # every other screen draw the same block with different polish values.
    key = key + (hudstyle.scope(),)
    val = _CACHE.get(key)
    return val if val is not None else _CACHE.put(key, build())


def clear():
    """Forget every drawn shape (a resize, the frame colour changing, or
    the smoke test)."""
    _CACHE.clear()
    art.clear()


hudstyle.on_change(clear)


def _px(ref_len, scale, floor=1.0):
    return max(floor, ref_len * scale)


def _blit_shape(surface, rect, built):
    surf, pad = built
    surface.blit(surf, (rect.x - pad, rect.y - pad))


def _dim(surf):
    out = surf.copy()
    a = float(hudstyle.get().get("button.disabled_alpha"))
    out.fill((255, 255, 255, int(255 * a)), special_flags=pygame.BLEND_RGBA_MULT)
    return out


# ── panel, popup, separator ──────────────────────────────────────────

#: HD EXTENSION `blue_panel` (Data, ship scan order 332): while set, the
#: panels and separators drawn take the MEASURED blue for their edge, glow
#: and inner band, not the player's frame colour — one element a screen
#: sets apart (the scan's SPECIAL SYSTEMS and its value card); everything
#: else stays the frame's.
_BLUE = [False]


class blue:
    def __enter__(self):
        self.was, _BLUE[0] = _BLUE[0], True

    def __exit__(self, *exc):
        _BLUE[0] = self.was


def _col(st, path):
    return st.raw_colour(path) if _BLUE[0] else st.colour(path)


def colour(path):
    """The HUD colour `path`, as the blocks drawn now take it (`blue`)."""
    return _col(hudstyle.get(), path)


def panel(surface, rect, scale, lit=False, filled=True, dense=False,
          fill=None, solid=False):
    """A HUD panel. `lit` gives it the action button's edge: a popup.

    `filled=False` draws the edge, its glow and the soft inner band but
    no fill — the panel for a box whose content is ALREADY drawn when the
    border comes, which is what the `thin_border` skin always meant.

    A FILLED panel is GLASS since work order 174 (`core.hud.glass`): the
    background under it, dimmed, under the tinted gradient — `dense` the
    variant for content that must dominate (tables, portrait grids). It
    depends on where the panel is and what is behind it, so the cache key
    carries the position, the background and the slider.

    `fill` (RGB): the box filled opaque and flat with it instead of the
    player's fill family and the glass — only for a window whose fills
    are Data's own exception to decision 94 (the battle's ship scan, work
    order 315; its marking stands in `cbscanview`), so such a window
    gets its edge, inner band and glow from here and never draws a panel
    of its own.

    `solid`: the player's fill colour, opaque and flat, with the glass on
    as with it off (HD EXTENSION `solid_panel`, Data, 2 November 2026) —
    for a dialog that lies over a busy page and must not show it through:
    the designer's pickers."""
    rect = pygame.Rect(rect)
    if rect.w < 4 or rect.h < 4:
        return
    st = hudstyle.get()
    from core.hud import fill as boxfill
    # Glass off (work order 227): the fill is flat, so the panel does not
    # depend on where it stands or what is behind it. Glass on (work order
    # 253): a translucent layer over what is drawn under the panel, which
    # depends on that only through the transparency the floor allows.
    own = None if fill is None or not filled else tuple(fill[:3])
    see = filled and own is None and not solid and boxfill.glass_on()
    t = glass.t_for(surface, rect, dense) if see else None
    if see:
        glass.keep_ground(surface, rect)
    key = ("panel", rect.w, rect.h, round(scale, 4), lit, filled, dense, t,
           own, _BLUE[0], solid)

    def build():
        edge = _col(st, "popup.edge" if lit else "panel.edge")
        fill_px, fill_a = None, None
        if see:
            fill_a, col = glass.profile(rect.h, t)
            fill_px = np.broadcast_to(col[:, None, :],
                                      (rect.h, rect.w, 3))
        elif solid and filled and own is None:
            flat = boxfill.member("dense" if dense else "panel")
            fill_px = np.broadcast_to(np.array(flat, np.float32),
                                      (rect.h, rect.w, 3)).copy()
        elif filled and own is None:
            fill_px = glass.fill(None, rect.w, rect.h, dense, rect=rect)
        return raster.shape(
            lambda w, h: panel_polygon(w, h, scale), rect.w, rect.h,
            fill=own or st.colour("panel.fill"), edge=edge,
            edge_w=_px(st.get("panel.edge_width"), scale),
            glow=_col(st, "panel.glow"),
            glow_w=_glow_w(st, scale),
            inner=_col(st, "panel.fill_edge"),
            inner_w=_px(st.get("panel.inner_glow"), scale),
            fill_alpha=1.0 if filled else 0.0,
            ss=int(st.get("supersample")), glass=fill_px,
            glass_alpha=fill_a)
    _blit_shape(surface, rect, _cached(key, build))
    if filled and st.get("glass.corner_lines", False):
        glass.corner_lines(surface, rect, scale)


def panel_polygon(w, h, scale):
    """The panel's outline at w x h device px: what `panel` fills and
    edges, and what a picture standing in a box is clipped to (the Leaders
    screen's pictures, work order 237) — one shape, so a picture cannot
    reach past the corners the edge draws."""
    ch = min(_px(hudstyle.get().get("panel.chamfer"), scale), min(w, h) / 4)
    return raster.chamfered(w, h, ch)


def outline_width(scale):
    """Whole device px of `outline`'s line at this scale — never under
    one. Public because what stands ON a ruled cell's bottom line (the
    colony screen's figures, work order 326) must know how far up its
    floor is: two px at 3840x2160, one below."""
    w = _px(hudstyle.get().get("separator.width"), scale)
    return max(1, round(max(1.0, w)))


def outline(surface, rect, scale, lit=False):
    """The thinnest block: a line round a cell or a plate INSIDE a
    panel, corners cut small. No fill, no glow — a separator that goes
    round, and what decision 51's `draw_plate` draws since decision 71.

    Its colour is the HUD's DIM edge (`panel.edge_dim`, the panel's own
    top and bottom line), not the separator's: sixty of these tile the
    colony list, and at separator brightness the grid outshone the
    figures in it. The colony figure checks rely on it staying below
    the figures' brightness, and assert that they do."""
    rect = pygame.Rect(rect)
    if rect.w < 3 or rect.h < 3:
        return
    st = hudstyle.get()
    key = ("outline", rect.w, rect.h, round(scale, 4), lit)

    def build():
        # WHOLE PIXELS, NOT A SUPERSAMPLED SHAPE: a line one or two px
        # wide came out of the smoothscale at 98 % coverage, so no pixel
        # was ever the outline's colour — and "the plate's colour on
        # every edge of the drop rect" is how the colony list proves its
        # plate rect IS its drop rect (decision 5). The outer polygon is
        # filled with the colour and the inner one keyed out.
        w = outline_width(scale)
        ch = min(_px(st.get("panel.chamfer"), scale) * 0.35,
                 min(rect.w, rect.h) / 4)
        key_col = (255, 0, 255)
        s = pygame.Surface(rect.size)
        s.fill(key_col)
        s.set_colorkey(key_col)
        outer = raster.chamfered(rect.w - 1, rect.h - 1, round(ch))
        pygame.draw.polygon(s, st.colour("field.on_edge" if lit
                                         else "panel.edge_dim"),
                            [(round(x), round(y)) for x, y in outer])
        inner = raster.inset(outer, w)
        pygame.draw.polygon(s, key_col,
                            [(round(x), round(y)) for x, y in inner])
        return s, 0
    _blit_shape(surface, rect, _cached(key, build))


def field(surface, rect, scale, on=False):
    """An EMPTY FIELD — work order 223, proposal A (decision 71 as
    amended): the box the original draws where the player acts or reads
    a list, its striped field. A cell of the fill family (decision 93,
    work order 226: dense glass, or with the glass off the opaque fill,
    with the cell shade over it) and the outline round it; `on` — a
    chosen entry, a mode that is set — takes the family's "selected" and
    the lit edge, as a chosen row and a button that is on (decision 92).
    One block: no screen draws its own field."""
    rect = pygame.Rect(rect)
    if rect.w < 3 or rect.h < 3:
        return
    from core import popupkit              # ASTRA EXTENSION: Astra's cell
    if popupkit.armed() and popupkit.cell(surface, rect, on):
        return
    st = hudstyle.get()
    if on:
        # "Selected" is one look (decision 92): a chosen field is drawn as
        # a chosen row — since work order 227 the fill family's selected.
        glass.draw(surface, rect, dense=True, shade=st.colour("field.on_fill"),
                   shade_alpha=float(st.get("glass.selected_shade")))
    else:
        # A CELL since work order 226 (decision 93): darker than its panel,
        # set in, as Data's Planets picture draws it.
        glass.draw(surface, rect, dense=True, shade=st.colour("field.shade"),
                   shade_alpha=float(st.get("glass.row_shade")))
    outline(surface, rect, scale, lit=on)


def outline_inner(rect, scale):
    """The largest rect inside `outline(rect, scale)` that keeps clear of
    its line AND of its cut corners: what is drawn there leaves the line's
    every pixel as it was (work order 239, the Fleets plate). The corner's
    diagonal runs from (ch, 0) to (0, ch); its inner side lies about
    1.42 w further in, so a corner at (d, d) is clear for
    2 d >= ch + 1.42 w."""
    rect = pygame.Rect(rect)
    st = hudstyle.get()
    w = outline_width(scale)
    ch = round(min(_px(st.get("panel.chamfer"), scale) * 0.35,
                   min(rect.w, rect.h) / 4))
    d = max(w, int(-(-(ch + 1.42 * w) // 2)))
    return rect.inflate(-2 * d, -2 * d)


def _glow_w(st, scale, mult=1.0):
    """Outer glow width, thinned by `chosen.polish.glow_scale` (UI polish,
    HD EXTENSION): the frame must not outshine what it holds."""
    return _px(st.get("panel.glow_width"), scale) * float(
        st.get("polish.glow_scale")) * mult


def glow_pad(scale):
    """Device px a panel's (or popup's) outer glow reaches past its rect
    — `raster.shape`'s pad for the panel's measured glow. A caller that
    must keep EVERYTHING it draws inside a box insets the panel by this
    (the help popup does)."""
    g = _glow_w(hudstyle.get(), scale)
    return int(-(-g * 2.2 // 1)) + 2


def popup(surface, rect, scale, fill=None):
    """A dialog body: opaque, lit (`chosen.popup`); `fill` as `panel`'s."""
    from core import popupkit              # ASTRA EXTENSION: Astra's window
    if popupkit.window(surface, pygame.Rect(rect), scale):
        return
    if fill is None:
        # the one call every popup made before work order 315, so a
        # wrapper round `panel` (a check's spy) sees what it always saw
        panel(surface, rect, scale, lit=True)
    else:
        panel(surface, rect, scale, lit=True, fill=fill)


def separator(surface, x0, x1, y, scale, vertical=False):
    """One separator line from x0 to x1 at y (or y0..y1 at x)."""
    st = hudstyle.get()
    w = max(1, round(_px(st.get("separator.width"), scale)))
    col = _col(st, "separator.color")
    # HD EXTENSION ui_polish2: secondary separators recede (1.0 = as measured)
    k = float(st.get("polish.separator_dim"))
    if k < 1.0:
        col = tuple(int(c * k) for c in col[:3])
    if vertical:
        pygame.draw.rect(surface, col, (int(y) - w // 2, int(x0), w,
                                        int(x1 - x0)))
    else:
        pygame.draw.rect(surface, col, (int(x0), int(y) - w // 2,
                                        int(x1 - x0), w))


def panel_inner(rect, scale):
    """The part of a panel's rect clear of its edge and inner glow's
    brightest band — where content goes. Separators are inset by their
    measured insets from THIS rect's sides."""
    st = hudstyle.get()
    e = int(round(_px(st.get("panel.edge_width"), scale))) + 2
    return pygame.Rect(rect).inflate(-2 * e, -2 * e)


def separator_span(rect, scale):
    """(x0, x1) of a separator across panel `rect`, at the measured
    insets from the panel's two edge lines."""
    st = hudstyle.get()
    r = pygame.Rect(rect)
    return (r.x + st.get("separator.inset_left") * scale,
            r.right - st.get("separator.inset_right") * scale)


# ── buttons ──────────────────────────────────────────────────────────

def _button_colours(state, small=False):
    st = hudstyle.get()
    # A rectangular button's fill is the picture's (work order 226 B).
    fill = st.colour("small_button.fill" if small else "button.fill")
    edge = st.colour("button.edge")
    if state in ("hover", "pressed"):
        fill, edge = st.colour("button.hover_fill"), st.colour("button.hover_edge")
    elif state == "active":
        fill, edge = st.colour("button.active_fill"), st.colour("button.active_edge")
    return fill, edge


def slant_offset(rect, scale=None):
    """How far a slanted button's top is shifted right of its bottom."""
    return hudstyle.get().get("button.slant") * pygame.Rect(rect).h


def slant_hit(rect, x, y):
    """True when (x, y) is inside the parallelogram `slant_button` draws
    in `rect` — the drawing and the hit are one shape (decision 5)."""
    r = pygame.Rect(rect)
    if not r.collidepoint(x, y):
        return False
    # Pixel CENTRES, as the rasteriser covers them: a pixel is drawn
    # when its centre is inside the polygon, so it is hit on the same
    # rule — at the corners of pixels the two disagreed on 57 of them.
    cx, cy = x + 0.5, y + 0.5
    s = min(slant_offset(r), r.w / 2)
    d = s * (r.bottom - cy) / max(1, r.h)
    return r.x + d <= cx <= r.right - (s - d)


def picture_button(surface, rect, scale, state="normal"):
    """The lit look of a button that is PART OF A PICTURE (work order 420):
    the galaxy map's frame holds the buttons, so nothing can be redrawn
    under the pointer — hover and pressed are an overlay in the button's
    rectangle, in the colours of the drawn buttons' states (`button.
    hover_fill` / `hover_edge`), a rim and a translucent fill. "normal"
    draws nothing."""
    rect = pygame.Rect(rect)
    if state == "normal" or rect.w < 6 or rect.h < 6:
        return
    key = ("picbtn", rect.w, rect.h, round(scale, 4), state)

    def build():
        fill, edge = _button_colours(state)
        surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        strong = state == "pressed"
        surf.fill(tuple(fill[:3]) + (110 if strong else 56,))
        w = max(2, int(round(2 * scale)))
        rim = tuple(edge[:3]) + (230 if strong else 150,)
        for r in (pygame.Rect(0, 0, rect.w, w),
                  pygame.Rect(0, rect.h - w, rect.w, w),
                  pygame.Rect(0, 0, w, rect.h),
                  pygame.Rect(rect.w - w, 0, w, rect.h)):
            surf.fill(rim, r)
        return surf, 0
    _blit_shape(surface, rect, _cached(key, build))


def picture_label(surface, style_renderer, rect, label, role, state,
                  text_h=None, align="left"):
    """A button's WORD over a picture that has the button but no text
    (work order 420): drawn left-aligned in `rect` — the room the picture
    leaves right of its icon — in the label colour of every state (the
    press is orange, decision 92), and squeezed to the room when it would
    run past it, as the shell squeezes a long German word."""
    r = pygame.Rect(rect)
    if not label or r.w < 4 or r.h < 4:
        return
    col = hudtext.colour(role)
    if state == "pressed":
        from core import pressfeedback
        col = tuple(pressfeedback.pressed_colour()[:3])
    s = hudtext.render(style_renderer, label.upper(), role, text_h or r.h,
                       col)
    ink = s.get_bounding_rect()
    if ink.w > r.w:
        s = pygame.transform.smoothscale(
            s, (max(1, int(s.get_width() * r.w / ink.w)),
                max(1, int(s.get_height() * r.w / ink.w))))
    hudtext.blit(surface, s, r, align=align)


def _label(surface, style_renderer, rect, label, role, state, icon, scale,
           text_h=None):
    if icon is None and not label:
        return
    r = pygame.Rect(rect)
    # ONE LABEL COLOUR IN EVERY STATE: the state is the block's, never
    # the word's. Data's rule for the colony sort keys (12 September
    # 2026 — a dimmed PRODUCING was read as a wrong colour twice), made
    # the rule for every HUD button.
    col = hudtext.colour(role)
    if state == "pressed":
        # THE ONE EXCEPTION, and it is the press, not the state (decision
        # 92): the GAME menu's orange word, for the span of the click.
        from core import pressfeedback
        col = tuple(pressfeedback.pressed_colour()[:3])
    hot = ("btn", icon, r.x, r.y, r.w) if icon else None
    art.aim(hot, state in ("hover", "pressed"))      # graphics_mods colour
    ic = art.icon(icon, int(r.h * 0.6), hot) if icon else None
    s = (hudtext.render(style_renderer, label.upper(), role,
                        text_h or r.h, col)
         if label else None)
    left = r.x
    if ic is not None:
        ix = r.x + int(r.h * 0.35)
        after = ix + ic.get_width() + int(r.h * 0.12)
        # THE WORD STAYS WHOLE (work order 179): an icon that would push
        # the word past the button's edge is not drawn — the word is what
        # the button says, the icon only helps to find it.
        if s is None or s.get_width() <= r.right - after:
            surface.blit(ic, (ix, r.y + (r.h - ic.get_height()) // 2))
            _drawn(icon)
            left = after
    if s is not None:
        hudtext.blit(surface, s, pygame.Rect(left, r.y, r.right - left, r.h))


def _edge_w(st, scale, state, key="button.edge_width"):
    """Edge width of a state: SELECTED is thicker than hover (UI polish,
    HD EXTENSION `chosen.polish.active_edge_boost`) so the two are told
    apart by line weight and not by colour alone."""
    w = _px(st.get(key), scale)
    return w * float(st.get("polish.active_edge_boost")) \
        if state == "active" else w


def slant_button(surface, rect, scale, state="normal", label="",
                 icon=None, style_renderer=None, underline=True,
                 text_h=None, primary=False):
    """A nav button: parallelogram, dim edge, glowing underline, and its
    label (and icon, when the HUD has one) drawn in code. `text_h` sizes
    the word as if the button were that tall (two buttons of one group
    share one word size)."""
    rect = pygame.Rect(rect)
    if rect.w < 6 or rect.h < 6:
        return
    st = hudstyle.get()
    key = ("slant", rect.w, rect.h, round(scale, 4), state, underline,
           primary)

    def build():
        fill, edge = _button_colours(state)
        if primary and state == "normal":
            # PRIMARY ACTION (UI polish, HD EXTENSION): the one decision
            # button of a screen wears the lit edge of TURN; a secondary
            # button (RETURN, CANCEL) keeps the dim one.
            edge = st.colour("action.edge")
        surf, pad = raster.shape(
            lambda w, h: raster.slanted(w, h, st.get("button.slant")),
            rect.w, rect.h, fill=fill, edge=edge,
            edge_w=(_px(st.get("action.edge_width"), scale)
                    * float(st.get("polish.primary_edge")) if primary
                    else _edge_w(st, scale, state)),
            glow=edge, glow_w=_glow_w(st, scale, 0.6),
            inner=st.colour("panel.fill_edge"),
            inner_w=_px(st.get("panel.inner_glow"), scale) * 0.5,
            ss=int(st.get("supersample")))
        if underline:
            _underline(surf, pad, rect.w, rect.h, scale,
                       bright=state in ("hover", "active", "pressed")
                       or primary,
                       idle=state == "normal" and not primary)
        return (_dim(surf) if state == "disabled" else surf), pad
    _blit_shape(surface, rect, _cached(key, build))
    if style_renderer is not None:
        inner = pygame.Rect(rect.x + int(slant_offset(rect)), rect.y,
                            rect.w - 2 * int(slant_offset(rect)), rect.h)
        # HD EXTENSION ui_polish2: the primary action's word is TURN's
        # role (larger, whiter), a secondary one keeps the button role.
        _label(surface, style_renderer, inner, label,
               "action" if primary else "button", state,
               icon, scale, text_h)


def slant_strip(surface, rect, scale):
    """**HD EXTENSION `sort_strip`** (Data's Futuristic colony mockup, 20
    Nov 2026): the OUTLINE of one slanted strip — the slanted button's
    shape and slope, edge and glow, no fill — for a row of keys that stand
    on one band. The caller draws what is in it."""
    rect = pygame.Rect(rect)
    if rect.w < 6 or rect.h < 6:
        return
    st = hudstyle.get()
    key = ("slant_strip", rect.w, rect.h, round(scale, 4))

    def build():
        fill, edge = _button_colours("normal")
        return raster.shape(
            lambda w, h: raster.slanted(w, h, st.get("button.slant")),
            rect.w, rect.h, fill=fill, edge=edge, fill_alpha=0.0,
            edge_w=_px(st.get("button.edge_width"), scale),
            glow=edge, glow_w=_glow_w(st, scale, 0.6),
            ss=int(st.get("supersample")))
    _blit_shape(surface, rect, _cached(key, build))


def _underline(surf, pad, w, h, scale, bright=False, idle=False):
    """The glowing bar centred on the bottom edge (measured: 6 found,
    each `button.underline_width` wide and `underline_height` tall)."""
    st = hudstyle.get()
    uw = _px(st.get("button.underline_width"), scale)
    uh = max(2.0, _px(st.get("button.underline_height"), scale))
    if bright:
        uw *= 1.6
    core = st.colour("button.underline")
    glow = st.colour("action.edge")
    if idle:
        # a button at rest does not glow (UI polish, HD EXTENSION)
        k = float(st.get("polish.idle_underline"))
        core = tuple(int(c * k) for c in core[:3])
        glow = tuple(int(c * k) for c in glow[:3])
    cx = pad + w / 2        # the box's centre, as the six measured are
    cy = pad + h
    g = pygame.Surface((int(uw * 2), int(uh * 5)), pygame.SRCALPHA)
    gw, gh = g.get_size()
    for i in range(4, 0, -1):
        a = int(40 * (5 - i))
        pygame.draw.ellipse(g, (*glow, a), (gw / 2 - uw * (0.5 + 0.12 * i),
                                            gh / 2 - uh * (0.5 + 0.45 * i),
                                            uw * (1 + 0.24 * i),
                                            uh * (1 + 0.9 * i)))
    surf.blit(g, (cx - gw / 2, cy - gh / 2))
    pygame.draw.rect(surf, core, (cx - uw / 2, cy - uh / 2, uw, uh),
                     border_radius=int(uh / 2))


def action_button(surface, rect, scale, state="normal", label="",
                  icon=None, style_renderer=None):
    """The large action button (TURN): chamfered, brightly lit edge."""
    rect = pygame.Rect(rect)
    if rect.w < 6 or rect.h < 6:
        return
    from core import popupkit              # ASTRA EXTENSION: inside a steel
    if popupkit.armed() and (not label or style_renderer is not None):
        ink = popupkit.cap(surface, rect, state, True, 2)   # inside a steel window
        if ink is not None:                                 # the lit button is the light cap
            if label:
                s = hudtext.render(style_renderer, label.upper(), "button",
                                   int(rect.h * 0.6), tuple(ink[:3]))
                hudtext.blit(surface, s, rect)
            return
    st = hudstyle.get()
    key = ("action", rect.w, rect.h, round(scale, 4), state)

    def build():
        edge = st.colour("action.edge")
        fill = st.colour("action.fill")
        if state in ("hover", "pressed"):
            fill = st.colour("button.hover_fill")
        elif state == "active":
            fill = st.colour("button.active_fill")
        ch = min(_px(st.get("panel.chamfer"), scale), rect.h / 4)
        surf, pad = raster.shape(
            lambda w, h: raster.chamfered(w, h, ch), rect.w, rect.h,
            fill=fill, edge=edge, edge_w=_px(st.get("action.edge_width"), scale),
            glow=st.colour("action.inner"),
            glow_w=_px(st.get("panel.glow_width"), scale) * 1.6,
            inner=st.colour("action.inner"),
            inner_w=_px(st.get("panel.inner_glow"), scale),
            ss=int(st.get("supersample")))
        return (_dim(surf) if state == "disabled" else surf), pad
    _blit_shape(surface, rect, _cached(key, build))
    if style_renderer is not None:
        _label(surface, style_renderer, rect, label, "action", state,
               icon, scale)


def small_button(surface, rect, scale, state="normal", label="",
                 style_renderer=None, role="button", icon=None):
    """A button inside a panel: the action button's shape, small."""
    rect = pygame.Rect(rect)
    if rect.w < 4 or rect.h < 4:
        return
    from core import popupkit              # ASTRA EXTENSION: Astra's small cap
    if popupkit.armed() and popupkit.small_cap(
            surface, rect, state, label, getattr(icon, "name", icon) if icon else None):
        return
    st = hudstyle.get()
    key = ("small", rect.w, rect.h, round(scale, 4), state)

    def build():
        fill, edge = _button_colours(state, small=True)
        ch = min(_px(st.get("panel.chamfer"), scale)
                 * st.get("small_button.chamfer_frac"), rect.h / 3)
        surf, pad = raster.shape(
            lambda w, h: raster.chamfered(w, h, ch), rect.w, rect.h,
            fill=fill, edge=edge,
            edge_w=_edge_w(st, scale, state),
            # NO OUTER GLOW: a small button sits inside a panel and draws
            # inside its own rect, nothing past it — which is what the
            # research EXIT button's check holds it to.
            inner=st.colour("panel.fill_edge"),
            inner_w=_px(st.get("panel.inner_glow"), scale) * 0.4,
            ss=int(st.get("supersample")))
        return (_dim(surf) if state == "disabled" else surf), pad
    _blit_shape(surface, rect, _cached(key, build))
    if style_renderer is not None and label:
        _label(surface, style_renderer, rect, label, role, state, icon, scale)


def checkbox(surface, rect, scale, checked, hover=False):
    """A checkbox (work order 172): the small button's square and, when
    `checked`, a tick in the lit edge colour — so it follows the frame
    colour and, at the edge floors, stays visible on a black frame. Both
    states are drawn every frame; the state is never a shade alone."""
    rect = pygame.Rect(rect)
    small_button(surface, rect, scale,
                 "active" if checked else ("hover" if hover else "normal"))
    if not checked:
        return
    st = hudstyle.get()
    col = st.colour("action.edge")
    w = max(2, int(round(rect.h / 7)))
    pts = [(rect.x + rect.w * 0.24, rect.y + rect.h * 0.52),
           (rect.x + rect.w * 0.43, rect.y + rect.h * 0.72),
           (rect.x + rect.w * 0.78, rect.y + rect.h * 0.30)]
    pygame.draw.lines(surface, col, False, pts, w)
    for p in pts:
        pygame.draw.circle(surface, col, (int(p[0]), int(p[1])), w // 2)


# ── the title plate ──────────────────────────────────────────────────

#: The smallest share of its size a title steps down to before it is
#: squeezed to the plate's box (`title_plate`).
TITLE_MIN_K = 0.3


def title_plate_rect(center_x, top_y, scale):
    """(plate rect, text rect) in device px: the cut piece at the HUD's
    own proportion — its width in the HUD times 1920/6704 reference px
    — centred on `center_x`, its top at `top_y`."""
    # The plate's size in the SHEET's px, whatever size the cut piece has:
    # since the HUD pieces are derived at 3840 px (HD EXTENSION `hud_4k`,
    # `tools/hud_cut.py`) the file is smaller than the sheet, and the plate
    # is placed by the sheet's own numbers (`TITLE_PLATE_PX`, TEXT_BOX).
    pw, ph = TITLE_PLATE_PX
    k = hudstyle.get().get("source.to_ref") * scale
    w, h = pw * k, ph * k
    plate = pygame.Rect(int(center_x - w / 2), int(top_y), int(w), int(h))
    x0, y0, x1, y1 = TITLE_TEXT_BOX
    text = pygame.Rect(int(plate.x + x0 * k), int(plate.y + y0 * k),
                       int((x1 - x0) * k), int((y1 - y0) * k))
    return plate, text


def title_plate(surface, center_x, top_y, scale, text="",
                style_renderer=None, colour=None):
    """The title plate (a cut piece) and its title (drawn in code).

    Without the piece — a clone that has not run setup — the text is
    drawn on a small lit panel of the same text box, so the title is
    never lost. Returns the text rect, which is the plate's click area."""
    plate, box = title_plate_rect(center_x, top_y, scale)
    img = art.fit(art.TITLE_PLATE, plate.h, plate.w)
    if img is not None:
        surface.blit(img, plate.topleft)
    else:
        panel(surface, box, scale, lit=True)
    if text and style_renderer is not None:
        col = colour or hudtext.colour("title")
        s = hudtext.render(style_renderer, text.upper(), "title", box.h, col)
        # A TITLE FITS ITS PLATE (work order 225): a long one — the colony's
        # "INDUSTRIAL COLONY OF SOL II" — steps down until it stands inside
        # the lit box instead of running into the lamps; one that fits is
        # drawn exactly as before. Since work order 332 (Data, 26 October
        # 2026) the steps go on below half the size — "AGRICULTURAL COLONY
        # OF NEW ALPHA CENTAURI PRIME II", or the German "LANDWIRTSCHAFTLICHE
        # KOLONIE VON …", ran out of the box at the old floor of 0.5 — and a
        # title still wider at the smallest size is squeezed to the box.
        fit_w = int(box.w * (1 - 2 * TITLE_INK_INSET))
        k = 1.0
        while s.get_width() > fit_w and k > TITLE_MIN_K:
            k -= 0.05
            s = hudtext.render(style_renderer, text.upper(), "title", box.h,
                               col, scale=k)
        if s.get_width() > fit_w > 0:
            s = pygame.transform.smoothscale(
                s, (fit_w, max(1, s.get_height() * fit_w // s.get_width())))
        hudtext.blit(surface, s, box)
    return box


# ── tables — `core/hud/tables.py`, re-exported here so every block is
# still reached as `blocks.<name>` (split for the line guideline, 172) ──

from core.hud.tables import (  # noqa: E402,F401
    scrollbar, table_header, table_row)
