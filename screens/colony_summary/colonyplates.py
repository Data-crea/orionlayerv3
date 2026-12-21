"""What a colony window IS, and where its rectangle comes from.

**NO FRAME IMAGE SINCE DECISION 71.** Phase B (12 September 2026)
made one fixed image, `assets/frame.png`, the screen's only frame;
decision 71 replaced it with HUD panels drawn in code, and work order
190 deleted the image. What this module keeps is where a box's
rectangle comes from; the fill is `render_fills`, a HUD panel per
window. The rectangles are still the holes of Data's frame of 13
September 2026, typed into `layout_reference.json`.

**THE CHAIN IS TWO LINKS NOW.** Decision 3 ran
`layout_reference.json` -> mask -> plate -> `boxes.json`, with the
artwork in the middle purely to turn a rectangle into a hole so the
hole could be measured back into a rectangle. The artwork is fixed and
was drawn first; the rectangles were measured off it. So the chain is
`layout_reference.json` -> `boxes.json`,
it was written once from the reference by a tool since removed, and
`reseat` below rebuilds it in memory at every load.

**`boxes.json` IS A CACHE AND NEVER THE AUTHORITY.** Edit the
reference, forget the tool, and the screen used to draw yesterday's
fills behind today's frame with nothing saying so — which happened the
same day it became possible. `reseat` runs from
`screen._reload_boxes`, so it runs on entry AND on every resize, which
is the fault `colonyheader.install_columns` records for the column
table.

**WHAT HOLDS THE RECTANGLES.** The frame image that a smoke check
once measured them against is gone; they are held by the reference
file itself and by the screen's layout checks (008, 033, 042).
"""
import json
import os

import pygame

#: Reference-pixel bleed, so content covers what overlaps a box's own
#: edge — once the frame's rim, drawn over the content; since decision
#: 71 the HUD panel drawn at the bled rect.
#: **ONE NUMBER**: `boxes.json` was written with it and `box_rects`
#: rebuilds the same rects at startup, so a second copy would let a file
#: on disk and a screen in memory disagree by two pixels with nothing to
#: report it.
BLEED = 2

#: Keys of `layout_reference.json` that are not a window.
#:
#: **THE ONE HOME SINCE PHASE B.** `tools/frame_mask.NOT_A_WINDOW` held
#: the same list and a smoke check held the two together; that file is
#: deleted and this is what is left. A screen that derives its own
#: boxes has to be able to say what a box is with no tool on the path,
#: which is why the rule ended up on this side rather than the other.
#:
#: `list_columns` divides a window that is already here, and
#: `_resolutions` is a list of sizes. A key that is neither a rectangle
#: nor named here is an ERROR and not a silent omission — a screen that
#: quietly skipped a malformed rect would draw thirteen boxes and look
#: almost right.
#: Boxes INSIDE a window that are not holes of the artwork — brief 95
#: Part C and brief 97, 13 September 2026. Each key holds
#: `{box name: [x, y, w, h]}`, reference px, not bled, and editor-free
#: by construction: nothing slides out from under a box that is not a
#: hole. See `_planet_info_parts_note` and `_colony_panel_parts_note`.
PARTS = ("planet_info_parts", "colony_panel_parts", "screen_parts")

NOT_A_WINDOW = ("list_columns", "_resolutions") + PARTS

#: `layout_reference.json` names a RECTANGLE, `boxes.json` names a BOX,
#: and two of them differ. `tools/frame_holes.BOX_NAME` holds the same
#: mapping for the naming side and a smoke check holds the two to each
#: other. Anything absent maps to itself.
BOX_NAME = {"return_button": "return", "list": "list_area"}

REFERENCE = "layout_reference.json"


def parse_reference(data):
    """(data, {name: rect}) from an already-loaded reference dict.

    Split from `windows` so a tool can hand in a file it read itself,
    with no screen, no app and no resource stack — which is what
    `tools/frame_holes.py` and `tools/boxes_from_reference.py` both
    need and what `frame_mask.load_reference` used to give them.
    """
    out = {}
    for key, value in data.items():
        if key.startswith("_") or key in NOT_A_WINDOW:
            continue
        if not (isinstance(value, list) and len(value) == 4
                and all(isinstance(v, int) for v in value)):
            raise ValueError(
                f"{REFERENCE}: {key} is not a rectangle and is not "
                f"excluded — add it to colonyplates.NOT_A_WINDOW or "
                f"make it [x, y, w, h]")
        out[key] = value
    return data, out


def load_reference(path):
    """(data, windows) read straight off disk, no resource stack."""
    with open(path, encoding="utf-8") as fh:
        return parse_reference(json.load(fh))


def reference_path(root, screen="colony_summary"):
    return os.path.join(root, "screens", screen, REFERENCE)


def windows(screen):
    """{name: [x, y, w, h]} — every window the reference types.

    Reference px, the file's own spelling of the names
    (`return_button`, `list`), and in the file's own order, so the
    reading order of the file Data edits is the order everything
    downstream walks. Through the resource stack, so a mod can
    override it.
    """
    data = screen.app.res.load_json(
        f"screens/{screen.SCREEN_NAME}/{REFERENCE}", {}) or {}
    return parse_reference(data)[1]


def bled(rect):
    """One rectangle grown by `BLEED` on every side.

    **ONE EXPRESSION, ONE HOME** — 12 September 2026, the redundancy
    audit. `x - b, y - b, w + 2*b, h + 2*b` stood in three places:
    here, in `tools/boxes_from_reference.py` and open-coded in a smoke
    check. Three copies of an arithmetic that has to agree to the
    pixel, when what it is FOR is that the file on disk and the screen
    in memory hold the same rect.
    """
    x, y, w, h = rect
    return [x - BLEED, y - BLEED, w + 2 * BLEED, h + 2 * BLEED]


#: The six column boxes, in `list_columns`' own order. Named here
#: because `column_rects` has to produce a BOX name from a SPLIT key,
#: and `colonyheader.COLUMN_BOXES` holds the same six for the screen
#: side — a smoke check holds the two to each other, which is what
#: makes the copy legitimate (decision 36).
COLUMN_PREFIX = "col_"


def column_rects(list_box, cols):
    """{col_<key>: rect} — the six columns laid across `list_box`.

    **THE SPLIT HAS ONE HOME AND IT IS `list_columns`** — 12 September
    2026. The six rects stood in `boxes.json` as well, seated from
    here by a tool nobody had to run; they are derived at startup now,
    like the fourteen cutouts, so a list that moves takes its columns
    with it and the editor cannot save a column that disagrees with
    the reference.

    THE SCROLL COLUMN IS AN ABSOLUTE WIDTH AND THE OTHER FIVE ARE
    FRACTIONS. Native x 619..627 is 9 px, which is 27 reference px
    (colsum.cpp:263-264 for the arrows' field x, :278 and :759 for the
    track it holds). Scaling it with the rest put it at 22 the first
    time the list got narrower — a transcription quietly becoming a
    share — so it comes off the top and the remaining five split what
    is left in their own ratios. Each column ends where the next
    begins, and the last before the scroll ends where the scroll
    starts, so the six tile the box exactly by construction rather
    than by a rounding residue landing in the last one.
    """
    # `core.listgrid.column_rects` since brief 101, shared with Planets.
    from core import listgrid
    assert COLUMN_PREFIX == "col_"
    return listgrid.column_rects(list_box, cols)


def all_rects(data):
    """{box name: rect} for every box this screen has — cutouts and
    columns alike — from an already-loaded reference dict.

    Pure, so a tool or a check can ask for the geometry at any
    resolution with no screen, no app and no pygame.
    """
    _data, wins = parse_reference(data)
    out = {BOX_NAME.get(n, n): bled(r) for n, r in wins.items()}
    cols = data.get("list_columns")
    if cols:
        out.update(column_rects(out["list_area"], cols))
    out.update(part_rects(data))
    return out


def part_rects(data):
    """{box name: rect} — the boxes inside a window, as typed.

    Not bled: they sit inside a panel, clear of the frame's rim, so
    there is no edge for a bleed to cover.
    """
    return {name: list(rect)
            for key in PARTS
            for name, rect in (data.get(key) or {}).items()}


#: A key shaped `_hole_<window>` gives that window's CUTOUT, for the
#: one window whose cutout is deliberately bigger than its rectangle.
#: A PREFIX AND NOT A SUFFIX: `_<window>_hole` read
#: `_windows_without_a_hole` as a rectangle for a window called
#: "windows_without_a", and a naming rule that collides with a key
#: already in the file is a naming rule that will collide again.
HOLE_PREFIX = "_hole_"


def hole_rects(data):
    """{box name: rect} — cutouts that are larger than their box.

    `galaxy_inset` is the only one and is meant to be: it keeps the
    original's coverage aspect (movebox.cpp:20-21) inside a hole Data
    drew wider, so 34 reference px of cutout have no box over them.
    What goes there is the panel's own BLACK and not the screen's
    background, which is what this rect is for — it seats nothing, the
    editor never sees it, and `render_fills` is its only reader.

    Declared rather than measured at run time on purpose: Phase B
    ended the practice of deriving geometry from artwork while the
    game is running. A smoke check re-measures it off the alpha.
    """
    out = {}
    wins = parse_reference(data)[1]
    for key, value in data.items():
        if not key.startswith(HOLE_PREFIX):
            continue
        name = key[len(HOLE_PREFIX):]
        if name not in wins:
            raise ValueError(
                f"{REFERENCE}: {key} names a hole for {name!r}, which "
                f"is not a window in this file")
        out[BOX_NAME.get(name, name)] = list(value)
    return out


def box_rects(screen):
    """{box name: [x, y, w, h]} — every box, reference px."""
    return all_rects(reference(screen))


def reference(screen):
    """The reference file this screen loads, through the mod stack."""
    return screen.app.res.load_json(
        f"screens/{screen.SCREEN_NAME}/{REFERENCE}", {}) or {}


def reseat(screen):
    """Give every box its rect, from `layout_reference.json`.

    **THE COLUMNS COME THROUGH HERE TOO SINCE 12 September 2026.**
    They were strips of `list_area` placed by hand in the editor and
    seated from `list_columns` by a tool somebody had to remember to
    run; the split has one home now and the six follow the list the
    way the fourteen cutouts do. What that costs is the drag: a
    column moved in the F3 editor is rebuilt from the reference at the
    next load, so the way to move one is to edit `list_columns`. The
    editor says so — `core/editor/boxclass.py` classes them from the
    screen's rules, not from a flag in a file.

    `boxes.json` carries no rectangle at all for this screen now, so
    this is not a correction of what was loaded — it is where the
    geometry comes from.
    """
    data = reference(screen)
    want = all_rects(data)
    # STASHED HERE BECAUSE RENDERING MUST NOT READ JSON. `render_fills`
    # runs every frame and `res.load_json` opens the file every call —
    # so the hole fills are read where the rects are, once per load and
    # per resize, and the renderer only draws them.
    screen._hole_fills = hole_rects(data)
    seat(screen.boxes, want, screen.layout)
    return want


def seat(boxes, rects, layout):
    """Give each box in `boxes` its rect from `rects`, and lay it out.

    Split from `reseat` so a check can seat a box list it built itself
    — `load_boxes` returns boxes with no rectangle for this screen now,
    and a second loop that filled them in would be a second copy of
    the one rule that matters here.
    """
    for box in boxes:
        rect = rects.get(box.name)
        if rect is None:
            continue
        if box.ref_rect is None or tuple(box.ref_rect) != tuple(rect):
            box.ref_rect = tuple(rect)
        box.derived = True
        box.update_layout(layout)
    missing = [b.name for b in boxes if b.ref_rect is None]
    assert not missing, (
        f"{missing} have no rectangle: boxes.json names them and "
        f"neither layout_reference.json nor list_columns places them. "
        f"A box this screen cannot seat is a box nothing can draw")
    return boxes


def editor_free(data):
    """Box names the F3 editor may move, from a loaded reference.

    The declared windows, plus every part (`PARTS`), which is free by
    construction and has no hole to slide out from under.
    """
    free = {BOX_NAME.get(n, n): n for n in data.get("_editor_free", ())}
    free.update({n: n for n in part_rects(data)})
    return free


def write_back(screen, folder=None):
    """Write the editor-free boxes' rects back into the reference.

    **THE ONLY WAY A DRAG SURVIVES A RESTART ON THIS SCREEN.**
    `boxes.json` carries no rectangle and `reseat` rebuilds every one
    at load, so a rect saved there is overwritten before it is drawn.
    `Editor._save` calls `screen.save_geometry()` — the same hook it
    already uses for the race portraits' crops — and this edits
    `layout_reference.json` in place.

    ONLY THE DECLARED NAMES, and the rest of the file byte for byte:
    it is re-serialised at indent 2 with the key order preserved,
    which is the convention the JSON formatting check holds every file
    in this tree to. A box that is not in `_editor_free` is not
    written even if something moved it, because the editor refuses to
    move those in the first place and a second writer for them is
    exactly decision 3's fault.

    The BLEED comes off again on the way in: `boxes.json`'s rect is
    the typed rect grown by what overlaps it, and what is typed here
    is the rect itself.

    `folder`: a mod's screen folder (a player's save, work order 334). The
    reference is READ from where the stack finds it and WRITTEN there, so
    the base project's file is never touched.
    """
    path = os.path.join(screen._screen_dir, REFERENCE)
    data = None
    if folder:
        # a player's save: read what the stack loads (a damaged mod file
        # falls back to the next, as `reference` does), write into the mod
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, REFERENCE)
        for src in screen.app.res.candidates(
                f"screens/{screen.SCREEN_NAME}/{REFERENCE}"):
            try:
                with open(src, encoding="utf-8") as fh:
                    data = json.load(fh, object_pairs_hook=_ordered())
                break
            except (OSError, ValueError):
                continue
    if data is None:
        with open(os.path.join(screen._screen_dir, REFERENCE),
                  encoding="utf-8") as fh:
            data = json.load(fh, object_pairs_hook=_ordered())
    free = editor_free(data)
    if not free:
        return []
    by_name = {b.name: b for b in screen.boxes}
    wrote = []
    for box_name, ref_name in free.items():
        box = by_name.get(box_name)
        if box is None or box.ref_rect is None:
            continue
        x, y, w, h = box.ref_rect
        parts = next((data[k] for k in PARTS
                      if ref_name in (data.get(k) or {})), None)
        if parts is not None:
            # A PART IS TYPED AS DRAWN — no bleed came on, none comes off.
            rect = [x, y, w, h]
            if parts.get(ref_name) != rect:
                parts[ref_name] = rect
                wrote.append((ref_name, rect))
            continue
        rect = [x + BLEED, y + BLEED, w - 2 * BLEED, h - 2 * BLEED]
        if data.get(ref_name) != rect:
            data[ref_name] = rect
            wrote.append((ref_name, rect))
    if wrote:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
            fh.write("\n")
    return wrote


def _ordered():
    import collections
    return collections.OrderedDict


def render_fills(screen, surface):
    """Every cutout that shows content gets its panel fill.

    Since decision 71 each window is a HUD panel at its own (bled)
    rect; no frame is drawn over the fills any more (see the comment
    in the body).

    A panel may name its own fill: its value in the `panels` block is
    `true` for the panel base or the NAME of a `colors.json` key — the
    header wears `header_background` and the galaxy inset
    `galaxy_inset_fill`, whose note carries the measurement it rests
    on. Until 13 September 2026 the inset's black was an RGB list
    beside it as `galaxy_inset_fill` in `layout.json`; a colour there
    was a place no skin could reach (decision 14). A per-box value
    rather than a renderer change, because `colonyinset` draws no
    background at all, by transcription (movebox.cpp:36-38).

    **AND IT IS READ FROM `panels`, NOT FROM THE TOP LEVEL.** For a day
    it was `screen._data.get(name + "_fill")` while the value sat in
    `panels` — so the lookup found nothing, every panel silently took
    `PANEL_BG`, and the status document said the inset was black on the
    strength of the measurement that chose the value rather than of the
    frame it was drawn in. A missing key here cannot raise, because
    most panels have none; the smoke check is what makes a stray one
    visible.
    """
    from . import sumconsole
    if sumconsole.active():             # ASTRA EXTENSION: Astra's frame
        sumconsole.fill(screen, surface)
        return
    from core import palette
    from .screen import PANEL_BG
    panels = screen._data.get("panels", {})

    def _fill(name, rect):
        # A STRING NAMES A SKIN KEY — 13 September 2026, brief 96. The
        # colour itself is the skin's (decision 14); `panels` only says
        # which key a cutout wears. `true` is the panel base.
        key = panels.get(name)
        colour = (palette.require("colony_summary", key)
                  if isinstance(key, str) else PANEL_BG)
        # LOOK EXCEPTION picture: the galaxy inset's measured black (movebox.cpp:36-38) — the map, named in 006f
        surface.fill(tuple(colour)[:3],
                     pygame.Rect(*screen.layout.rect(rect)))

    # THE HOLES THAT ARE BIGGER THAN THEIR BOX GO DOWN FIRST, so the
    # box's own fill lands on top of the part it covers. Only
    # `galaxy_inset` has one; see `hole_rects`.
    from core.hud import blocks as hud
    holed = set()
    for name, rect in getattr(screen, "_hole_fills", {}).items():
        # The hole is the WINDOW (decision 71): its panel, and its own
        # colour inside the panel's edge.
        outer = pygame.Rect(*screen.layout.rect(bled(rect)))
        hud.panel(surface, outer, screen.layout.scale)
        colour = panels.get(name)
        if isinstance(colour, str):
            from core import palette as _pal
            # LOOK EXCEPTION picture: the galaxy inset's measured black inside its panel (movebox.cpp:36-38)
            surface.fill(tuple(_pal.require("colony_summary", colour))[:3],
                         hud.panel_inner(outer, screen.layout.scale))
        holed.add(name)
    # SINCE DECISION 71 (work order 169) A WINDOW IS A HUD PANEL. The
    # frame that used to cover the fill's bleed is not drawn, so each
    # window is the panel block at its own rect; the header is the table
    # header band; a sort slot or RETURN is a button and draws itself
    # (`colonysort`). The galaxy inset keeps its measured black inside
    # its panel — `colonyinset` draws nothing behind the map, by
    # transcription (movebox.cpp:36-38).
    scale = screen.layout.scale
    for name in panels:
        box = None if name.startswith("_") else screen.box_rect(name)
        if not box or name.startswith("sort_") or name == "return":
            continue
        if name in holed:
            continue
        rect = pygame.Rect(*screen.layout.rect(box))
        if name == "header":
            hud.table_header(surface, rect, scale)
            continue
        # The colony TABLE is a dense table: DENSE glass (work order 174;
        # since work order 225 the panel holds the header and the rows).
        hud.panel(surface, rect, scale, dense=(name == "table"))
        if isinstance(panels.get(name), str):
            _fill(name, box)


#: The windows whose edges are redrawn: the two Data saw cut (the galaxy
#: inset and the panel beside it). The table's rows and the planet's picture
#: run to within a few px of THEIR edges, and the soft inner band over them
#: would change what the colony checks measure there.
EDGE_LAST = ("colony_panel", "galaxy_inset")


def render_edges(screen, surface):
    """The edges of `EDGE_LAST` once more, over everything (Data, 21
    November 2026: the bottom edge of the galaxy inset and of the panel
    beside it did not show; "the frame must be in front, the backgrounds cut
    the edges"). The panel block without its fill — edge, glow and the soft
    inner band — at the rect `render_fills` drew it at, as the last thing
    the screen draws before the shell, so no fill, row or button drawn after
    the panel can lie over its line."""
    from core.hud import blocks as hud
    from . import sumconsole
    if sumconsole.active():             # ASTRA EXTENSION: the frame has the edges
        return
    scale = screen.layout.scale
    holes = getattr(screen, "_hole_fills", {})
    for name in EDGE_LAST:
        if name in holes:
            rect = pygame.Rect(*screen.layout.rect(bled(holes[name])))
        else:
            box = screen.box_rect(name)
            if not box:
                continue
            rect = pygame.Rect(*screen.layout.rect(box))
        # the planet's picture runs to within 2 px of the panel's edge and is
        # core/imagebox's drawing to the pixel (check 034): it goes back
        # over the soft inner band, the edge itself lies outside it
        keep = []
        if name == "colony_panel":
            pic = screen.box_rect("planet_surface")
            if pic:
                pr = pygame.Rect(*screen.layout.rect(pic)).clip(
                    surface.get_rect())
                if pr.w > 0 and pr.h > 0:     # a smaller surface: nothing
                    keep.append((pr, surface.subsurface(pr).copy()))
        hud.panel(surface, rect, scale, filled=False)
        for pr, saved in keep:
            surface.blit(saved, pr.topleft)