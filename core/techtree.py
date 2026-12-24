"""The technology tree as the engine loaded it — "TTRE", open fix 140.

WHY: the research panels are built from the engine's tables
(`TECH::Init_Entry_Data_`, `Get_Group_List_`), and orion2re v2 reads those
from the rule mod's config. The tables this project transcribed are the
classic ones; with `ice`, `ice-x` or `vdc-gm3` the reconstruction disagreed
with the game's field list and the screens handed over (work order 457).

While the block is on the wire it is the one source: `core/researchlist.py`,
`core/research.py` and `core/technames.py` ask here first. Without it (an
engine without the fix) the transcribed tables stand, as before.

The block (`doc/ext_tech_tree.patch`): uint8 version 1; uint8 the game's
language; uint8 n and int16 first field per group; uint8 n fields and per field int16 next, int16 x 4
applications, int32 the local player's cost, a name (uint8 length and
bytes); int16 n applications and a name for each.

THE NAMES are in the engine's language. They are used where that is HD's
language too, and where a mod renamed one; else the name from the player's
own file stands, by the same id (`core/technames.py`).
"""
import struct

from core.blockreader import Reader
# in the order of the original's language numbers (`lang.NUMBERS`)
from core.lang import LANGUAGES

TAG = b"TTRE"


class TechTree:
    __slots__ = ("language", "first_field", "next_field", "apps", "costs",
                 "field_names", "app_names", "app_field")

    def __init__(self, language, first_field, fields, app_names):
        self.language = (LANGUAGES[language]
                         if 0 <= language < len(LANGUAGES) else "")
        self.first_field = tuple(first_field)
        self.next_field = tuple(f[0] for f in fields)
        #: {field: (app, ...)}; an empty slot is application 0
        self.apps = {i: tuple(a for a in f[1] if a > 0)
                     for i, f in enumerate(fields) if any(a > 0 for a in f[1])}
        self.costs = tuple(f[2] for f in fields)
        self.field_names = tuple(f[3] for f in fields)
        self.app_names = tuple(app_names)
        self.app_field = {app: field for field, apps in self.apps.items()
                          for app in apps}


#: The tree of the last snapshot, or None.
_active = None


def active():
    return _active


def activate(tree):
    global _active
    _active = tree


def parse(gs, data, pos):
    """Read "TTRE" at `pos` into `gs.tech_tree` and make it the active one;
    absent, short or of another version leaves None. Returns the position."""
    gs.tech_tree = None
    activate(None)
    r = Reader(data, pos)
    if not r.at_tag(TAG):
        return pos
    r.pos += len(TAG)
    try:
        version = r.one("B")
        if version != 1:
            r.refuse(TAG.decode(), f"version {version}")
            return pos
        language = r.one("B")
        first = [r.one("h") for _ in range(r.one("B"))]
        fields = []
        for _ in range(r.one("B")):
            nxt = r.one("h")
            apps = [r.one("h") for _ in range(4)]
            cost = r.one("i")
            fields.append((nxt, apps, cost, r.text8()))
        names = [r.text8() for _ in range(r.one("h"))]
    except ValueError:
        r.refuse(TAG.decode(), "short")
        return pos
    # a link or a slot outside its table would raise in the middle of a draw
    n = len(fields)
    if (not all(0 <= f < n for f in first)
            or not all(0 <= f[0] < n for f in fields)
            or not all(0 <= a < len(names) for f in fields for a in f[1])):
        r.refuse(TAG.decode(), "an index outside its table")
        return pos
    gs.tech_tree = TechTree(language, first, fields, names)
    activate(gs.tech_tree)
    return r.pos


def build(language, first_field, fields, app_names):
    """The block as the engine writes it — for the checks' stand-ins.
    `fields` is [(next, (app x 4), cost, name), ...]."""
    def text(s):
        raw = s.encode("latin-1")
        return bytes([len(raw)]) + raw
    out = TAG + struct.pack("<BBB", 1, language, len(first_field))
    out += struct.pack(f"<{len(first_field)}h", *first_field)
    out += bytes([len(fields)])
    for nxt, apps, cost, name in fields:
        out += struct.pack("<hhhhhi", nxt, *apps, cost) + text(name)
    return (out + struct.pack("<h", len(app_names))
            + b"".join(text(n) for n in app_names))
