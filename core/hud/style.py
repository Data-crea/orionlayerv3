"""The HUD style values — one file every screen reads (decision 71).

`assets/shared/hud/style.json`, resolved through the resource roots so a
mod can replace the look (decision 16). Its `measured` block is held to
`dev:tools/hud_measure.py` by the smoke test; its `chosen` block carries what
nothing in Data's material shows, each value with its reason.

Read ONCE per process, like the palette (decision 18): the blocks cache
drawn surfaces keyed on sizes, and a style that changed under them would
leave yesterday's panels in the cache.
"""
import logging

from core import resources, usermod
from core.hud import tint

log = logging.getLogger("hud")

PATH = "assets/shared/hud/style.json"

_STYLE = None

#: the screen being drawn (set by the dispatcher before each frame); blocks
#: cache by `scope()` so a shape drawn for one scope is never reused in
#: the other.
SCREEN = ""


def set_screen(name):
    global SCREEN
    SCREEN = name or ""


def scope():
    """"p1" on the screens that keep phase 1's look, else "p2"."""
    st = _STYLE
    p1 = (st._walk(st.chosen, "polish.phase1_screens") or []) if st else []
    return "p1" if SCREEN in p1 else "p2"


class HudStyle:
    """Dotted access to style.json: `get("panel.edge")`.

    A key that starts in `measured` or `chosen` is looked up there;
    anything else is looked up in `measured` first, then `chosen`, so a
    block names a value by what it is and not by where it came from.
    `*_from` values in `chosen` are indirections ("action.edge") and are
    resolved here, once, so no block has to know which values borrow.
    """

    def __init__(self, data):
        self.data = data or {}
        self.measured = self.data.get("measured", {})
        self.chosen = self.data.get("chosen", {})

    def _walk(self, root, path):
        node = root
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
        return node

    def get(self, path, default=None):
        if path.startswith("polish."):
            v = self._polish(path)
            if v is not None:
                return v
        for root in (self.measured, self.chosen):
            v = self._walk(root, path)
            if v is not None:
                return v
        if default is None:
            raise KeyError(f"hud style has no value {path!r}")
        return default

    def _polish(self, path):
        """HD EXTENSION ui_polish2: a `polish.X` value, taken from
        `polish.phase2.X` when the active screen is not one of
        `polish.phase1_screens` (the galaxy map keeps phase 1's look)."""
        leaf = path.split(".", 1)[1]
        if "." in leaf:
            return None
        p1 = self._walk(self.chosen, "polish.phase1_screens") or []
        if SCREEN in p1:
            return None
        return self._walk(self.chosen, "polish.phase2." + leaf)

    def colour(self, path):
        """An RGB tuple; a `*_from` indirection is followed.

        Turned to the player's frame colour (`core.hud.tint`, HD
        EXTENSION, work order 170) — except a TEXT colour and the
        background placeholder, which the setting never touches.
        `mix.<name>` is a fill that must be seen (`mixed`)."""
        c = self._colour(path, path)
        floor = self._walk(self.chosen, "selected_floor")
        if isinstance(floor, dict) and isinstance(floor.get(path), str):
            c = raise_to(c, self.get(floor[path]))
        return c

    def raw_colour(self, path):
        """`path`'s colour as measured — the blue of Data's picture — whatever
        frame colour the player chose: for the one element a screen sets
        apart from the frame (`core.hud.blocks.blue`)."""
        v = self._walk(self.chosen, path + "_from")
        if isinstance(v, str):
            return self.raw_colour(v)
        return tuple(int(x) for x in self.get(path)[:3])

    def _colour(self, path, kind):
        """`path`'s colour, tinted as `kind` is — an indirection keeps the
        class of the name that asked (a word stays a word, work order
        226: `text.value.color` borrows the picture's grey untinted)."""
        if path.startswith("mix."):
            base, lit, t = self.mix_parts(path[4:])
            return self.mix(base, lit, t)
        if path.startswith("fill."):
            # THE BOX FILL (work order 227, decision 94): the player's
            # colour and its family, never turned by the frame colour.
            from core.hud import fill
            return fill.member(path[5:])
        v = self._walk(self.chosen, path + "_from")
        if isinstance(v, str):
            if v.startswith("system.colour."):
                # HD EXTENSION graphics_mods: an indirection INTO the design
                # system's colours is that colour as it is. A mod points
                # `button.hover_edge_from` at `system.colour.highlight` to
                # get a cyan hover on a grey frame; the frame colour never
                # turns a system colour (it would go grey at saturation 0).
                got = self.get(v)
                if isinstance(got, (list, tuple)) and len(got) >= 3:
                    return tuple(int(x) for x in got[:3])
            return self._colour(v, kind)
        c = tuple(int(x) for x in self.get(path)[:3])
        if not_tinted(kind):
            return c
        return tint.transform(c, word=follows_as_word(kind))

    def mix(self, a, b, t):
        """`a` moved a fraction `t` towards `b`, both RGB tuples."""
        return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))

    def mix_parts(self, name):
        """(base, lit, share) of `chosen.mix.<name>` at the current frame
        colour — work order 223. A fill that must be SEEN (a field, the
        'on' state) is its base moved towards an EDGE colour, because
        edges keep their floors when the frame colour takes fills to
        black. The share is the chosen one, or lower where a HUD word
        (`glass.WORDS`) would fall under `glass.floor_contrast` on it:
        the fill gives way, never the words."""
        key = (name, tint.hue(), tint.sat(), tint.bright())
        hit = _mixes.get(key)
        if hit is not None:
            return hit
        spec = self.chosen["mix"][name]
        base, lit = self.colour(spec["base"]), self.colour(spec["lit"])
        from core.hud import glass
        words = [self.colour(w) for w in glass.WORDS]
        floor = float(self.get("glass.floor_contrast"))
        t = float(spec["share"])
        while t > 0 and min(_contrast(self.mix(base, lit, t), w)
                            for w in words) < floor:
            t = round(t - 0.01, 2)
        _mixes[key] = (base, lit, max(0.0, t))
        return _mixes[key]


#: `mix_parts` per (name, frame colour): the share search runs once.
_mixes = {}


def raise_to(colour, floor):
    """`colour`, lifted in linear light to `floor`'s relative luminance
    where it is darker — work order 226 B: 'selected' never weaker than
    Data's picture. Hue and saturation stay the frame colour's."""
    import numpy as np
    want = float(tint.luminance(floor[:3]))
    have = float(tint.luminance(colour[:3]))
    if have >= want:
        return tuple(colour[:3])
    lin = tint._lin(np.asarray(colour[:3], np.float64) / 255.0)
    if have <= 1e-9:
        lin = np.full(3, want)
    else:
        lin = np.clip(lin * want / have, 0.0, 1.0)
    w = tint._W
    if float((lin * w).sum()) < want:
        # A saturated colour clips before it gets there: the rest of the
        # way towards white, in light, by the share that reaches it.
        short = want - float((lin * w).sum())
        room = float(((1.0 - lin) * w).sum())
        lin = lin + (1.0 - lin) * min(1.0, short / max(room, 1e-9))
    out = tint._srgb(lin)
    # rounded UP: rounded to nearest it could land a hair under the floor
    return tuple(min(255, int(np.ceil(v * 255 - 1e-9)))
                 for v in np.clip(out, 0, 1))


def _contrast(a, b):
    la, lb = tint.luminance(a), tint.luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


#: THE ACCENT-COLOURED WORDS — work order 171 (170 P5 decided): the
#: labels that wear the frame's own blue follow its colour, at their own
#: luminance. Everything else that is a word — values, white text, the
#: sub-values, the table's rows, the red negative — never turns.
WORDS_THAT_FOLLOW = ("text.title.color", "text.label.color",
                     "text.button.color", "mockup_colony.text_header")


def follows_as_word(path):
    return path in WORDS_THAT_FOLLOW


def not_tinted(path):
    """The style values the frame colour never turns: every word that is
    not an accent label (`WORDS_THAT_FOLLOW`) and the background
    placeholder (work order 170's never-recolour list, kept)."""
    if follows_as_word(path):
        return False
    return (path.startswith("text.") or path.startswith("mockup_colony.text_")
            or path == "background_placeholder")


_listeners = []


def on_change(fn):
    """Call `fn()` whenever the frame colour changes — the block and
    piece caches, which are built per colour."""
    _listeners.append(fn)


def _text_size_changed():
    """The player's text size (`core.fontscale`) moved: the same caches
    as for a colour, since a block's pieces hold drawn text."""
    for fn in _listeners:
        fn()


from core import fontscale  # noqa: E402  (after the listener list it feeds)
fontscale.on_change(_text_size_changed)


def set_tone(hue=None, sat=None, bright=None):
    """Set the frame colour — hue, saturation, brightness; None each for
    the DEFAULT — and invalidate every cache built for the old one.
    Applies at once, no restart.

    The default is the measured value, or the mod folder's colour.json
    where it names one (decision 72): so RESET returns to the mod's
    colour, and the player's own choice still beats it."""
    mod = usermod.frame_colour() if usermod.active() else {}
    hue = mod.get("hue") if hue is None else hue
    sat = mod.get("saturation") if sat is None else sat
    bright = mod.get("brightness") if bright is None else bright
    if tint.set_tone(hue, sat, bright):
        for fn in _listeners:
            fn()
        return True
    return False


def apply_settings(user_settings):
    """The saved frame colour (hud_hue, hud_sat, hud_bright; any may be
    absent — a 170 file carries the hue alone), Panel glass (174) and the
    box fill — the glass switch and the fill colour (227) — applied at
    start."""
    from core.hud import fill, glass
    glass.set_value(_number(user_settings.get("hud_glass")))
    fontscale.apply_settings(user_settings)
    fill.apply_settings(user_settings)
    return set_tone(_number(user_settings.get("hud_hue")),
                    _number(user_settings.get("hud_sat")),
                    _number(user_settings.get("hud_bright")))


def _number(value):
    """`value` if it is a finite number, else None (the default): a damaged
    `user_settings.json` ("hud_hue": "red", NaN) must not end the start with
    a ValueError out of `float()` (WO 427; `fontscale` repairs its own)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if value == value and abs(value) != float("inf") else None


def set_hue(value):
    """The hue alone (170's API), the other two kept."""
    return set_tone(value, tint._sat, tint._bright)


def get():
    """The process's HUD style, loaded on first use."""
    global _STYLE
    if _STYLE is None:
        data = resources.res.load_json(PATH, None)
        if data is None:
            log.error("HUD style %s missing or unreadable — every block "
                      "will fail; run from a complete tree", PATH)
        else:
            # The player's partial style.json, key by key (decision 72).
            data = usermod.style_overrides(data)
        _STYLE = HudStyle(data)
        # The edge floors stand on the fill (work order 227).
        from core.hud import fill
        tint.set_ground(*fill.ground_pair())
    return _STYLE


def reset():
    """Forget the loaded style (the smoke test, after swapping roots)."""
    global _STYLE
    _STYLE = None
    _mixes.clear()
    from core.hud import fill
    fill.reset()
