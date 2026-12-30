"""A screen's painted frame — HD EXTENSION, work order 197 E (195's Q3).

THE SLOT. `screens/<screen>/assets/frame.png`, 3840x2160 with alpha, laid
over the whole window after the screen has drawn. OrionLayer ships no
frame (decision 71: every screen frameless); a mod fills the slot — the
player's `frames/<screen>.png` (`core.usermod`) or a developer mod's file
at the tree path. Without a frame nothing new is drawn.

DRAWN ONLY WHERE IT FITS (195 §3.4-3.5, decided as Q3 (c): one full-screen
frame now, per-panel pieces later):
  - the window is 16:9 (within 1 %): a painted picture scales uniformly,
    the boxes do not at other aspects (anchors, stretching rows);
  - the frame was painted for the screen's CURRENT layout: its layout hash
    (`layout_hash`, generated from the boxes the screen places at
    3840x2160 — never a counter somebody bumps) is in the PNG's text chunk
    `orionlayer-layout`, written there by `tools/frame_template.py`, or in
    the mod's `mod.json` `{"frames": {"<screen>": "<hash>"}}`. A frame
    without one, or for another layout, is not drawn: a crooked frame is
    worse than none.
Every refusal is logged once and kept in `REFUSED` for the settings row.
"""
import hashlib
import json
import logging
import os

import pygame

log = logging.getLogger("frameslot")

SIZE = (3840, 2160)
ASPECT, TOLERANCE = 16 / 9, 0.01
CHUNK = "orionlayer-layout"
TREE = "screens/{screen}/assets/frame.png"

#: screen -> why its frame is not drawn (the last refusal).
REFUSED = {}
#: Screens whose frame stands back this frame (`hold_off`).
HELD_OFF = set()
#: screen -> whether its frame was drawn on the last frame (ASTRA: the
#: battle's console buttons draw only under a frame).
LIVE = {}


def hold_off(screen, held):
    """A screen that lays its content where its frame's panels would cover
    it says so each time it draws (the council's hall)."""
    if held:
        HELD_OFF.add(screen)
    else:
        HELD_OFF.discard(screen)


def active(screen):
    return bool(LIVE.get(screen))


def mod_has_frames(res):
    """Whether the active mod carries any painted frame (ASTRA EXTENSION:
    then a window that is not 16:9 is letterboxed, `main`). Asked on a
    resize only, never per frame."""
    try:
        from core.config import SCREENS_DIR
        names = [n for n in os.listdir(SCREENS_DIR)
                 if not n.startswith(("_", "."))]
    except OSError:
        return False
    return any(res.resolve(TREE.format(screen=n)) for n in names)
_cache = {}


#: Screens whose geometry is code, not boxes.json (ASTRA EXTENSION, 20 Dec
#: 2026: the battle). Their frame slot hashes the rectangles the code
#: places at 3840x2160, so a moved window still retires a painted frame.
CODE_SCREENS = ("combat",)


def code_rects(screen):
    """[[name, [x, y, w, h]], ...] of a code-laid screen at 3840x2160, or
    None. The battle: the panel's band, its five windows and the field."""
    if screen != "combat":
        return None
    from core.layout import Layout
    from screens.combat.cbpanel import Panel as CombatPanel
    scale = Layout(*SIZE).scale
    band = CombatPanel.area(*SIZE)
    rows = [["band", list(band)],
            ["field", [0, 0, SIZE[0], band.y]]]
    for key, r in CombatPanel.windows(SIZE, scale).items():
        rows.append([key, list(r)])
    rows.sort(key=lambda row: str(row[0]))
    return rows


def layout_hash(res, screen, astra=False):
    """12 hex digits of the screen's box rectangles at 3840x2160, as
    `Box.update_layout` places them (anchors included), or None for a
    screen without boxes.json (its geometry is code — no frame slot)."""
    from core.box import load_boxes
    from core.layout import Layout
    if screen in CODE_SCREENS:
        rows = code_rects(screen)
        if rows is None:
            return None
        blob = json.dumps(rows, separators=(",", ":")).encode()
        return hashlib.sha1(blob).hexdigest()[:12]
    path = res.screen_file(screen, "boxes.json")
    if not path:
        return None
    layout = Layout(*SIZE)
    rows = []
    for box in load_boxes(path, *SIZE, astra=astra):
        box.update_layout(layout)
        r = box.screen_rect
        rows.append([box.name, list(r) if r is not None else None])
    rows.sort(key=lambda row: str(row[0]))
    blob = json.dumps(rows, separators=(",", ":")).encode()
    return hashlib.sha1(blob).hexdigest()[:12]


_astra_cache = {}


def astra_boxes(res, screen):
    """ASTRA EXTENSION (work order 447): whether the screen's frame was
    painted for its boxes' `astra_rect`s, not the default `rect`s — then
    those are the screen's boxes while that frame is there. A frame that
    `frame_for` would refuse for its size does not count (a review found
    Astra's geometry seated with no picture). Cached per frame file and
    boxes file: the hall of fame asks every frame."""
    path = frame_file(res, screen)
    if not path:
        return False
    boxes = res.screen_file(screen, "boxes.json")
    try:
        key = (screen, path, os.path.getmtime(path),
               os.path.getmtime(boxes) if boxes else 0)
    except OSError:
        return False
    if key in _astra_cache:
        return _astra_cache[key]
    from core import usermod
    have = painted_for(path) or usermod.frame_layouts().get(screen)
    answer = False
    if have is not None:
        astra = layout_hash(res, screen, astra=True)
        answer = have == astra and astra != layout_hash(res, screen)
    if answer:
        try:
            from PIL import Image
            with Image.open(path) as img:
                answer = img.size == SIZE
        except (OSError, ValueError, ImportError):
            answer = False
    _astra_cache.clear()
    _astra_cache[key] = answer
    return answer


def painted_for(path):
    """The layout hash a frame PNG carries in its text chunk, or None."""
    try:
        from core import imagecap
        imagecap.header_size(path)
        from PIL import Image
        with Image.open(path) as img:
            return (img.text or {}).get(CHUNK) if hasattr(img, "text") \
                else img.info.get(CHUNK)
    except (OSError, ValueError, ImportError):
        return None


def _refuse(screen, why):
    if REFUSED.get(screen) != why:
        log.info("frame of %s not drawn: %s", screen, why)
    REFUSED[screen] = why
    return None


def _read(res, screen, path):
    """(why, picture): why the frame file `path` does not belong on `screen`,
    or None and the picture."""
    from core import usermod
    want = layout_hash(res, screen)
    have = painted_for(path) or usermod.frame_layouts().get(screen)
    if want is None:
        return "the screen has no boxes to paint a frame for", None
    if have is None:
        return ("no layout hash (paint over the template from "
                "tools/frame_template.py, or name it in mod.json)"), None
    if have != want and have != layout_hash(res, screen, astra=True):
        return (f"painted for layout {have}, the screen's is {want} — "
                "repaint over a new template"), None
    try:
        from core import imagecap
        imagecap.header_size(path)
        img = pygame.image.load(path)
    except (pygame.error, OSError, ValueError) as err:
        return f"cannot be read ({err})", None
    if img.get_size() != SIZE:
        return f"{img.get_width()}x{img.get_height()}, not 3840x2160", None
    return None, img


_chosen = {}


def frame_file(res, screen):
    """The frame file the screen wears, or None. ASTRA IS THE FALLBACK: a
    mod's frame that does not belong on the screen gives way to Astra's
    own. The picture and the box geometry (`astra_boxes`) both ask here, so
    they never come from different files. Cached per frame and boxes file."""
    path = res.resolve(TREE.format(screen=screen)) if screen else None
    if not path:
        return None
    boxes = res.screen_file(screen, "boxes.json")
    try:
        key = (screen, path, os.path.getmtime(path),
               os.path.getmtime(boxes) if boxes else 0)
    except OSError:
        return None
    if key not in _chosen:
        chosen = path
        why = _read(res, screen, path)[0]
        if why:
            _refuse(screen, why)
            from core import graphicsmods, modlayout
            base = graphicsmods.base_look()
            own = base and os.path.join(base, modlayout.FRAMES,
                                        f"{screen}.png")
            if own and os.path.isfile(own) and not _read(res, screen, own)[0]:
                chosen = own
        _chosen[key] = chosen
    return _chosen[key]


def frame_for(res, screen, win_w, win_h):
    """The frame scaled to the window, or None (with `REFUSED[screen]`
    saying why, unless there simply is no frame)."""
    path = frame_file(res, screen)
    if not path:
        REFUSED.pop(screen, None)
        return None
    if win_h <= 0 or abs(win_w / win_h - ASPECT) > ASPECT * TOLERANCE:
        return _refuse(screen, f"the window is {win_w}x{win_h}, not 16:9")
    try:
        stamp = os.path.getmtime(path)
    except OSError:
        return None
    key = (screen, path, stamp, win_w, win_h)
    if key in _cache:
        return _cache[key]
    why, img = _read(res, screen, path)
    if why:
        return _refuse(screen, why)
    surf = img.convert_alpha() if pygame.display.get_surface() else img
    scaled = pygame.transform.smoothscale(surf, (win_w, win_h))
    _cache.clear()
    _cache[key] = scaled
    if path == res.resolve(TREE.format(screen=screen)):
        REFUSED.pop(screen, None)      # a stand-in keeps the mod's reason
    return scaled


def draw(surface, res, screen):
    """Lay the screen's frame over `surface` where it fits."""
    img = None if screen in HELD_OFF else \
        frame_for(res, screen, *surface.get_size())
    LIVE[screen] = img is not None
    if img is not None:
        surface.blit(img, (0, 0))
        _retitle(surface, img, screen)
    return img is not None


#: ASTRA EXTENSION: the frames whose title is painted into the picture.
PAINTED_TITLES = {"colony_summary": "COLONIES", "fleets": "FLEET OPERATIONS",
                  "leaders": "LEADERS", "planets": "PLANET SUMMARY",
                  "races": "RACE RELATIONS"}


def _retitle(surface, img, screen):
    """In another language than the painted one: cover the letters with a
    clean column of the same plate and write the translated title."""
    from core import lang, shellconsole
    word = PAINTED_TITLES.get(screen)
    if not word or lang.tr(word) == word:
        return
    w, h = img.get_size()
    top, height = round(h * 48 / 2160), round(h * 78 / 2160)
    column = img.subsurface((round(w * 0.28), top, 2, height))
    patch = pygame.Rect(round(w * 0.33), top, round(w * 0.34), height)
    surface.blit(pygame.transform.scale(column, patch.size), patch)
    shellconsole.title(surface, word)


def content_size(res, w, h):
    """ASTRA EXTENSION: the size to draw at in a w x h window or fullscreen
    content: the largest centred 16:9 where the mod has painted frames and
    w x h is another shape, else w x h."""
    if h <= 0 or abs(w / h - ASPECT) <= ASPECT * TOLERANCE \
            or not mod_has_frames(res):
        return w, h
    return _fit(w, h)


def _fit(w, h):
    cw = min(w, h * 16 // 9)
    return cw, cw * 9 // 16


def apply_letterbox(app, w, h):
    """ASTRA EXTENSION: painted frames fit 16:9 only; in another window
    shape draw on a centred 16:9 surface with black bars, as fullscreen
    does (`_fs_*`), instead of dropping the frames."""
    from core import displaytools, fsurface
    from core import mouse as mouse_input
    disp = displaytools.set_mode(w, h, pygame.RESIZABLE)
    gw, gh = disp.get_size()
    cw, ch = _fit(gw, gh)
    app._fs_surface = disp
    app.win_w, app.win_h = cw, ch
    app.surface = fsurface.content_surface(cw, ch)
    app._fs_offset = ((gw - cw) // 2, (gh - ch) // 2)
    mouse_input.set_offset(app._fs_offset)
    app._after_resolution_change()
    app._resize.expect((w, h), (gw, gh))
