"""
Parsed game state from orion2re Extension API.

Entpackt die binären Struct-Arrays in Python-Objekte.
Struct-Größen kommen aus orion2re sizes.h.

**HAZARD (work order 324, documented, not redesigned): PARSING IS NOT PURE.**
`parse_state` notes the engine's language (`lang.engine_settings`, from the
settings bytes it has just read) in `core.lang`'s process-global state, so
that every text it reads next (`lang.wire_text`) is decoded in that
language's slots; and the record positions come from the process-global
layout (`core/structs/layout.py`). It is so because the texts of the blocks
after the settings must be decoded with the language the same snapshot
names, and a global is the one place the block readers (`core/blockreader.py`
and every `*wire.py`) can ask without a parameter each. What it costs: two
snapshots of two engines parsed in one process, or a snapshot parsed only to
look at it (a diagnostic tool, a check), CHANGES the language the live
client decodes with, and the next live text can be decoded wrongly until
its own snapshot is parsed. The module imports no pygame (checked by
`090zzzzzs`): a parser needs no display.
"""
import struct
from core import lang, wire_protocol
from core.nativeview import NATIVE_H, NATIVE_W
from core.structs import layout
from core.structs import settings as settings_struct
from core.structs import star as star_struct
from core.structs import ship_icon as ship_icon_struct
from dataclasses import dataclass, field
from typing import Optional


# 1.60 FALLBACK sizes (sizes.h, 64-bit build with MAX_STARS=1024: orion2re
# 1.60, `orionlayer-local`) — the engine the specs and the suite's recorded
# fixtures were read against. They are used ONLY when an engine sends no
# LAYOUT; an engine that does (every v2 build, decision 97) says its own,
# `parse_state` asks `core.structs.layout` for every one of them, and the
# client reads no snapshot until the table arrived (`GameClient`
# `_layout_pending`, check 090zzzzzn). Four of them differ on the current
# engine, listed in `ENGINE_SIZES_V201` below (work order 437, audit
# F-05/F-07); the recorded fixtures stay 1.60 bytes and are NOT re-recorded.
SETTINGS_SIZE = 0x229       # 553
PLAYER_SIZE = 0xF0E         # 3854
STAR_SIZE = 0x6A + (1024 + 7) // 8  # 234 (with BITMAP(MAX_STARS))
SHIP_SIZE = 0x81            # 129
COLONY_SIZE = 0x169         # 361
PLANET_SIZE = 0x12          # 18
NEBULA_SIZE = 0x05          # 5
LEADER_SIZE = 0x3B          # 59
ANTARAN_SIZE = 0x42         # 66
SHIP_ICON_SIZE = 12
MAX_PLAYERS = 8
MAX_LEADERS = 67

#: What the orionlayer branch (v2.0.1) compiles to, per `sizes.h` and the
#: header probe of `dev:tools/struct_header_check.py` (which fails when one
#: of these stops matching): s_player grew by `settlers[1000]` (consts.h:16,
#: CONFIGURABLE_SIZE_ASSERT 0x2d86), s_ship_data by 6, s_colony by
#: `buildings_scrapped_this_turn`, s_antaran by 2. Documentation of the
#: gap, not a fall-back: a v2 snapshot is read with the engine's own table.
ENGINE_SIZES_V201 = {"s_player": 0x2D86, "s_ship_data": 0x87,
                     "s_colony": 0x16A, "s_antaran": 0x44}


@dataclass
class FieldInfo:
    index: int = 0
    x: int = 0
    y: int = 0
    x_end: int = 0
    y_end: int = 0
    field_type: int = 0
    hotkey: int = 0


@dataclass
class GameState:
    """Kompletter Spielzustand aus einem STATE_SNAPSHOT."""

    # Game Identity
    current_screen: int = -1
    previous_screen: int = -1
    stardate: int = 0
    player_num: int = 0
    num_players: int = 0
    num_stars: int = 0
    num_ships: int = 0
    num_colonies: int = 0
    num_nebulas: int = 0
    game_type: int = 0

    # Map state
    map_scale: int = 0
    map_x: int = 0
    map_y: int = 0
    map_max_x: int = 0
    map_max_y: int = 0

    # Parsed data
    settings_raw: bytes = b""
    player_raw: list = field(default_factory=list)
    stars: list = field(default_factory=list)
    ships_raw: list = field(default_factory=list)
    colonies_raw: list = field(default_factory=list)
    planets_raw: list = field(default_factory=list)
    nebulas_raw: list = field(default_factory=list)
    leaders_raw: list = field(default_factory=list)
    antaran_raw: bytes = b""
    ship_icons: list = field(default_factory=list)
    #: Open fix 20's FSEL block: {"stack": int, "ships": [ship_idx per
    #: node], "selected": [bool per node], "chain": [node, in the fleet
    #: box's cell order]}, or None on an engine without revision 2.
    fleet_selection: Optional[dict] = None
    #: Open fix 27's FLTS block — the fleet SCREEN's view state, which
    #: is a different thing from `fleet_selection` and comes from a
    #: different array. None unless screen 4 is up on a patched engine;
    #: `screens/fleets/fltwire.py` names every key and says why each one
    #: could not be reconstructed.
    fleet_screen: Optional[dict] = None
    #: Open fix 30's OFFS block — the Leaders screen's view state
    #: (`doc/ext_officer_screen_state.patch`, APPLIED by work order 175 on
    #: orionlayer-local cc542e02). None on every screen but 29 and on an
    #: engine without the fix; `screens/leaders/ldrwire.py` names every
    #: key and what the screen does without it.
    officer_screen: Optional[dict] = None
    #: Open fix 32's INFS block — the Info screen's history divisors and
    #: the player's rendered turn messages (`doc/ext_info_screen_state.
    #: patch`, APPLIED by work order 176). {"bill": [six int16],
    #: "messages": [bytes]}; None on every screen but 9 and on an engine
    #: without the fix.
    info_screen: Optional[dict] = None
    #: Open fixes 35-40 (work order 180, NOT APPLIED): the colony screen's
    #: and the build popup's own state. Each None on every other screen and
    #: on an engine without its fix; `screens/colony/colwire.py` and
    #: `screens/build_queue/bqwire.py` name every key.
    colony_screen: Optional[dict] = None     # "COLS", fix 35
    colony_placement: Optional[dict] = None  # "CBLD", fix 36
    colony_events: Optional[dict] = None     # "CEVT", fix 37
    colony_product: Optional[dict] = None    # "CPRD", fix 38
    build_queue: Optional[dict] = None       # "BLDQ", fix 39
    build_lists: Optional[dict] = None       # "BLDL", fix 40
    refit_list: Optional[dict] = None        # "RFIT", fix 85
    fleet_buttons: Optional[dict] = None     # "FBTN", fix 86
    name_box: Optional[dict] = None          # "INBX", fix 87
    text_fields: Optional[dict] = None       # "TXTF", fix 88
    system_window: Optional[dict] = None     # "SYSW", fix 90
    #: The Ship Designer, open fixes 44 and 45 (work order 185, NOT
    #: APPLIED): `core/designblocks.py` names every key.
    ship_design: Optional[dict] = None       # "DSGN", fix 44
    design_box: Optional[dict] = None        # "DSBX", fix 45
    #: The diplomacy audience, open fixes 46 and 47 (work order 185, NOT
    #: APPLIED): `core/diplblocks.py` names every key.
    audience: Optional[dict] = None          # "DIPL", fix 47
    #: The move verdict at every star for the fleet box's selection, open
    #: fix 48 (work order 188): `core/moveblocks.py` names every key.
    fleet_move: Optional[dict] = None        # "FMOV", fix 48
    #: The generic message box that is up, open fix 29 (work order 188):
    #: `core/msgbox.py` names every key.
    message_box: Optional[dict] = None       # "MSGB", fix 29
    #: The turn-time popup that is up, open fix 49 (work order 188):
    #: `core/turnpopup.py` names every key.
    turn_popup: Optional[dict] = None        # "TPOP", fix 49
    planets_screen: Optional[dict] = None    # "PLSM", fix 97
    #: The galaxy map's merge-relocation mode, open fix 102 (work order
    #: 310): None without the block, else a bool (`core/mergemode.py`).
    merging_relocations: Optional[bool] = None  # "MREL", fix 102
    #: The last long-form settlement's outcome, open fix 103 (work order
    #: 316): None without the block (`core/settlewire.py` names every key).
    settle_outcome: Optional[dict] = None    # "STLR", fix 103
    #: The Colonies list's numbers, open fix 110 (work order 322 B2): None
    #: without the block (`core/colsumblock.py` names every key).
    colony_list_numbers: Optional[dict] = None  # "CSUM", fix 110
    #: The film that plays, open fix 112 (work order 320): None without
    #: the block (`core/filmblock.py` names every key).
    film: Optional[dict] = None              # "FILM", fix 112
    #: The map's event banners, the auto-turn banner and the multiplayer
    #: lights, open fixes 114, 118, 119 (work order 403): None without the
    #: block (`core/mapbannerblocks.py` names every key).
    map_banners: Optional[dict] = None     # "EVTB", fix 114
    tech_tree: Optional[object] = None     # "TTRE", fix 140
    auto_turn: Optional[dict] = None         # "AUTO", fix 118
    player_lights: Optional[dict] = None     # "PLRL", fix 119
    #: The end-of-game score screen, open fix 120 (work order 403): None
    #: without the block (`core/scoreblock.py` names every key).
    score: Optional[dict] = None             # "SCOR", fix 120
    #: The ship detail view outside a battle, open fix 106 (work order
    #: 317): None without the block (`core/shipviewwire.py` names every key).
    ship_view: Optional[dict] = None         # "SHPV", fix 106
    #: The Hall of Fame while it is up, open fix 50 (work order 188):
    #: `core/hofblocks.py` names every key.
    hall_of_fame: Optional[dict] = None      # "HOFM", fix 50
    #: The multiplayer step that is up, open fix 51 (work order 188):
    #: `core/mpblocks.py` names every key.
    multiplayer: Optional[dict] = None       # "MPLY", fix 51

    # Fields (from FIELD_LIST message)
    fields: list = field(default_factory=list)

    # Save slot list (MSG_SAVE_SLOTS, doc/ext_save_slots.patch). None
    # means the engine did not send one with the current field list —
    # not in a Load/Save dialog, or an engine without the patch.
    save_slots: Optional[list] = None

    # Visual (from VISUAL_FRAME message)
    framebuffer: Optional[bytes] = None
    palette: Optional[list] = None

    # Settings shortcuts (from MOX::_settings, only valid after Accept)
    difficulty: int = 0
    galaxy_size: int = 0
    galaxy_age: int = 0

    # Newgame screen local settings (from NEWGAME:: variables, live)
    ng_difficulty: int = 0
    ng_galaxy_size: int = 0
    ng_galaxy_age: int = 0
    ng_opponents: int = 0        # actual players = value + 2
    ng_tactical_combat: int = 0  # 0=tactical, 1=strategic (inverted)
    ng_tech_level: int = 0
    ng_random_events: int = 0
    ng_antarans: int = 0

    @property
    def stardate_str(self):
        """The stardate as the original prints it (z.B. '350.1').

        TRANSCRIPTION mainscr_main.cpp:8,19: the decimal sign is ',' for
        languages 1 and 2 and '.' otherwise (`lang.decimal_separator`)."""
        return (f"{self.stardate // 10}{lang.decimal_separator()}"
                f"{self.stardate % 10}")


class _Reader:
    """A cursor over the snapshot: every block reader below moves the one
    `pos`, and a block that refuses itself puts it back to its start."""

    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def i16(self):
        v = struct.unpack_from('<h', self.data, self.pos)[0]
        self.pos += 2
        return v

    def u8(self):
        v = self.data[self.pos]
        self.pos += 1
        return v

    def i8(self):
        v = struct.unpack_from('<b', self.data, self.pos)[0]
        self.pos += 1
        return v

    def i32(self):
        v = struct.unpack_from('<i', self.data, self.pos)[0]
        self.pos += 4
        return v

    def bytes(self, n):
        v = self.data[self.pos:self.pos + n]
        self.pos += n
        return v


def parse_state(data: bytes) -> GameState:
    """Parst einen STATE_SNAPSHOT Payload in ein GameState-Objekt."""
    gs = GameState()
    r = _Reader(data)
    _read_identity(gs, r)
    _read_settings(gs, r)
    n_icons = _read_records(gs, r)
    _read_newgame_settings(gs, r)
    _read_icon_owners(gs, r, n_icons)
    _read_fsel(gs, r)
    _read_flts(gs, r)
    _read_offs(gs, r)
    _read_infs(gs, r)
    pos = _parse_chained_blocks(gs, data, r.pos)
    # bytes left over: a block nobody read, said once (work order 326 H1)
    wire_protocol.stopped_at(data, pos)
    return gs


def _read_identity(gs, r):
    # Game Identity
    gs.current_screen = r.i16()
    gs.previous_screen = r.i8()
    gs.stardate = r.i32()
    gs.player_num = r.i16()
    gs.num_players = r.i16()
    gs.num_stars = r.i16()
    gs.num_ships = r.i16()
    gs.num_colonies = r.i16()
    gs.num_nebulas = r.u8()
    gs.game_type = r.i8()

    # Map state
    gs.map_scale = r.i16()
    gs.map_x = r.i16()
    gs.map_y = r.i16()
    gs.map_max_x = r.i16()
    gs.map_max_y = r.i16()


def _read_settings(gs, r):
    # Settings
    # the engine's language (open fix 70) noted before any of its texts below
    gs.settings_raw = lang.engine_settings(
        r.bytes(layout.size("s_settings", SETTINGS_SIZE)))
    settings = settings_struct.parse(gs.settings_raw)
    gs.difficulty = settings.game_difficulty
    gs.galaxy_size = settings.galaxy_size
    gs.galaxy_age = settings.galaxy_age


def _read_records(gs, r):
    """The fixed sections from the players to the ship icons; returns the
    icon count, which the optional owner block after them is sized by."""
    # Players
    player_size = layout.size("s_player", PLAYER_SIZE)
    gs.player_raw = []
    for i in range(layout.constant("MAX_PLAYERS", MAX_PLAYERS)):
        gs.player_raw.append(r.bytes(player_size))

    # Stars (verified spec: core/structs/star.py)
    n_stars = r.i16()
    star_size = layout.size("s_star_data", STAR_SIZE)
    star_raws = [r.bytes(star_size) for _ in range(n_stars)]
    gs.stars = star_struct.parse_all(star_raws)

    # Ships
    n_ships = r.i16()
    ship_size = layout.size("s_ship_data", SHIP_SIZE)
    gs.ships_raw = []
    for i in range(n_ships):
        gs.ships_raw.append(r.bytes(ship_size))

    # Colonies
    n_colonies = r.i16()
    colony_size = layout.size("s_colony", COLONY_SIZE)
    gs.colonies_raw = []
    for i in range(n_colonies):
        gs.colonies_raw.append(r.bytes(colony_size))

    # Planets
    n_planets = r.i16()
    planet_size = layout.size("s_planet_data", PLANET_SIZE)
    gs.planets_raw = []
    for i in range(n_planets):
        gs.planets_raw.append(r.bytes(planet_size))

    # Nebulas
    n_nebulas = r.u8()
    nebula_size = layout.size("s_nebula", NEBULA_SIZE)
    gs.nebulas_raw = []
    for i in range(n_nebulas):
        gs.nebulas_raw.append(r.bytes(nebula_size))

    # Leaders
    leader_size = layout.size("s_leader_data", LEADER_SIZE)
    gs.leaders_raw = []
    for i in range(layout.constant("MAX_LEADERS", MAX_LEADERS)):
        gs.leaders_raw.append(r.bytes(leader_size))

    # Antarans
    gs.antaran_raw = r.bytes(layout.size("s_antaran", ANTARAN_SIZE))

    # Ship icons (verified spec: core/structs/ship_icon.py)
    n_icons = r.i16()
    icon_size = layout.size("s_ship_icon", SHIP_ICON_SIZE)
    icon_raws = [r.bytes(icon_size) for _ in range(n_icons)]
    gs.ship_icons = ship_icon_struct.parse_all(icon_raws)
    return n_icons


def _read_newgame_settings(gs, r):
    # Newgame screen local settings (8 × int16, appended by ext_api)
    if r.pos + 16 <= len(r.data):
        gs.ng_difficulty = r.i16()
        gs.ng_galaxy_size = r.i16()
        gs.ng_galaxy_age = r.i16()
        gs.ng_opponents = r.i16()
        gs.ng_tactical_combat = r.i16()
        gs.ng_tech_level = r.i16()
        gs.ng_random_events = r.i16()
        gs.ng_antarans = r.i16()


def _read_icon_owners(gs, r, n_icons):
    # Ship icon owners — OPTIONAL trailing block, one uint8 per icon,
    # 0xFF meaning "no ship behind this icon".
    #
    # s_ship_icon itself carries no owner: the C++ resolves it via
    # node_idx -> MOX::_ship_node[] -> MOX::_ship[].owner, and
    # _ship_node is not serialized. Open fix 20 appends this block
    # (block 1 of doc/ext_fleet_selection.patch, which carries the
    # retired ext_ship_icon_owner.patch); without it every icon stays
    # owner=None and screens/galaxy_map/ships.py falls back to
    # inferring the owner from the ships parked at the star.
    #
    # Deliberately LAST in the snapshot so an unpatched orion2re and a
    # patched one both parse — never insert a field above this line
    # without moving it.
    if n_icons and r.pos + n_icons <= len(r.data):
        for icon in gs.ship_icons:
            owner = r.u8()
            icon.set_derived("owner", None if owner == 0xFF else owner)


def _read_fsel(gs, r):
    # Ship node table and fleet box selection — OPTIONAL block after the
    # owners, open fix 20 revision 2 (doc/ext_fleet_selection.patch):
    # "FSEL", int16 the stack the fleet box shows (-1 while closed), int16
    # N nodes, N x (int16 _ship_node[i].ship_idx, uint8 selected), int16 L,
    # L x int16 node — the box's chain in the order its cells are built.
    # The table is read, never rebuilt: Sort_Ships_In_Stack_ rewrites
    # ship_idx inside every chain (brief 119). Absent on an unpatched
    # engine and short on a revision-1 one (one byte per node, no chain):
    # then `fleet_selection` stays None — a state, said once as a refusal
    # because the blocks after it are lost with it (work order 326 H1).
    gs.fleet_selection = None
    if r.data[r.pos:r.pos + 4] == b"FSEL" and r.pos + 8 <= len(r.data):
        _start = r.pos
        r.pos += 4
        stack = r.i16()
        nodes = r.i16()
        chain = None
        if 0 <= nodes and r.pos + 3 * nodes + 2 <= len(r.data):
            ships, selected = [], []
            for _ in range(nodes):
                ships.append(r.i16())
                selected.append(r.u8() != 0)
            length = r.i16()
            if 0 <= length and r.pos + 2 * length <= len(r.data):
                chain = [r.i16() for _ in range(length)]
        if chain is None:
            # a count outside the block has no end to step to: back to
            # the start, said (FLTS's rule, work order 326 H1)
            wire_protocol.refused("FSEL", "count outside the block",
                                  f"{nodes} nodes")
            r.pos = _start
        elif all(0 <= n < nodes for n in chain) and (stack >= 0 or
                                                     not chain):
            gs.fleet_selection = {"stack": stack, "ships": ships,
                                  "selected": selected, "chain": chain}
        else:
            wire_protocol.refused("FSEL", "chain outside the node table",
                                  f"{nodes} nodes", skipped=True)


def _read_flts(gs, r):
    # The fleet SCREEN's view state — OPTIONAL block after FSEL, open
    # fix 27 (doc/ext_fleet_screen_state.patch). Written by the engine
    # only while screen 4 is up, so its ABSENCE is three different
    # states and the screen has to tell them apart itself: another
    # screen, an unpatched engine, or a truncated block. All three land
    # on None here, and `screens/fleets/fltwire.py` turns None into a
    # named refusal rather than an empty grid.
    #
    # Fourteen scalars, then N x (int16 ship_idx, uint8 selected) in the
    # screen's DISPLAY order. Read whole or not at all: a short block is
    # None, never a half-filled dict, because a half-filled one would
    # draw a grid that is missing its last ships without saying so.
    gs.fleet_screen = None
    if r.data[r.pos:r.pos + 4] == b"FLTS" and \
            r.pos + 4 + 26 + 2 <= len(r.data):
        _start = r.pos
        r.pos += 4
        _flt = {}
        for _key in ("stack", "head_node", "owner", "icons", "icons_added",
                     "rows", "first_row", "selected_count", "scanned_big",
                     "scanned_small", "support_filter", "combat_filter"):
            _flt[_key] = r.i16()
        _flt["relocate_mode"] = r.u8()
        _flt["merging_relocations"] = r.u8() != 0
        _n = r.i16()
        if _n < 0 or r.pos + 3 * _n > len(r.data):
            # no end to step to: back to the block's start (the rule of
            # every refused block, `wire_protocol.refused`) — left after
            # the count, the next tag compare read the middle of the block
            wire_protocol.refused("FLTS", "record count outside the block",
                                  f"{_n} records")
            r.pos = _start
        elif _n == _flt["icons"]:
            _ships, _sel = [], []
            for _ in range(_n):
                _ships.append(r.i16())
                _sel.append(r.u8() != 0)
            _flt["ship_idx"] = _ships
            _flt["ship_selected"] = _sel
            gs.fleet_screen = _flt
        else:
            # the block says how many records follow, so it is stepped
            # OVER: left where it stood the scalars' end is mistaken for
            # the next tag and every block after FLTS is lost
            wire_protocol.refused(
                "FLTS", "records do not match the icons",
                f"{_n} records for {_flt['icons']} icons", skipped=True)
            r.pos += 3 * _n


def _read_offs(gs, r):
    # The Leaders screen's view state — OPTIONAL block after FSEL, open
    # fix 30 (doc/ext_officer_screen_state.patch). Written only while
    # screen 29 is up, so it never meets FLTS. Four int8, sixteen int16,
    # a count, then N x (int16 ship_idx, uint8 selected). Read whole or
    # not at all, for FLTS's reason: a half-read block would draw a grid
    # missing its last ships without saying so.
    gs.officer_screen = None
    if r.data[r.pos:r.pos + 4] == b"OFFS" and \
            r.pos + 4 + 4 + 32 + 2 <= len(r.data):
        _start = r.pos
        r.pos += 4
        _off = {}
        for _key in ("view", "mode", "selected", "scanned"):
            _off[_key] = r.i8()
        for _key in ("star_displayed", "star_chosen", "n_officers"):
            _off[_key] = r.i16()
        _off["id_list"] = [r.i16() for _ in range(4)]
        for _key in ("stack", "head_node", "first_row", "picked_icon",
                     "scanned_big", "scanned_small", "scanned_star",
                     "popup_leader", "popup_state"):
            _off[_key] = r.i16()
        _n = r.i16()
        if 0 <= _n and r.pos + 3 * _n <= len(r.data):
            _ships, _sel = [], []
            for _ in range(_n):
                _ships.append(r.i16())
                _sel.append(r.u8() != 0)
            _off["ship_idx"] = _ships
            _off["ship_selected"] = _sel
            gs.officer_screen = _off
        else:
            # FLTS's sibling (work order 326 H1): back to the start, said
            wire_protocol.refused("OFFS", "record count outside the block",
                                  f"{_n} records")
            r.pos = _start


def _read_infs(gs, r):
    # The Info screen's block — OPTIONAL, after OFFS's place, open fix 32
    # (doc/ext_info_screen_state.patch). Written only while screen 9 is up.
    # Six int16 (`MOX::_bill_savegame`), then N x (int16 length, bytes) —
    # the messages as `MSG_::sprintf_msg_` renders them. Whole or None.
    gs.info_screen = None
    if r.data[r.pos:r.pos + 4] == b"INFS" and \
            r.pos + 4 + 12 + 2 <= len(r.data):
        _start = r.pos
        r.pos += 4
        _bill = [r.i16() for _ in range(6)]
        _n = r.i16()
        _msgs, _ok = [], 0 <= _n
        for _ in range(max(0, _n)):
            if r.pos + 2 > len(r.data):
                _ok = False
                break
            _len = r.i16()
            if _len < 0 or r.pos + _len > len(r.data):
                _ok = False
                break
            _msgs.append(r.bytes(_len))
        if _ok:
            gs.info_screen = {"bill": _bill, "messages": _msgs}
        else:
            # FLTS's sibling (work order 326 H1): back to the start, said
            wire_protocol.refused("INFS", "message count or length "
                                  "outside the block", f"{_n} messages")
            r.pos = _start


def _parse_chained_blocks(gs, data, pos):
    """The tagged blocks after INFS, each parser handed the position the
    last one ended at; returns where the chain stopped. The ORDER is the
    engine's write order (checked by the suite), not a free choice."""
    from core import colonyblocks, designblocks, diplblocks, moveblocks
    from core import msgboxwire
    pos = diplblocks.parse(gs, data, pos)
    pos = colonyblocks.parse(gs, data, pos)
    pos = designblocks.parse(gs, data, pos)
    pos = moveblocks.parse(gs, data, pos)     # FMOV, open fix 48
    pos = msgboxwire.parse(gs, data, pos)     # MSGB, open fix 29
    from core import turnpopupwire
    pos = turnpopupwire.parse(gs, data, pos)  # TPOP, open fix 49
    from core import hofblocks
    pos = hofblocks.parse(gs, data, pos)      # HOFM, open fix 50
    from core import mpblocks
    pos = mpblocks.parse(gs, data, pos)       # MPLY, open fix 51
    from core import combatblocks
    pos = combatblocks.parse(gs, data, pos)   # CMBT…, open fixes 53-57
    from core import fleetscroll
    pos = fleetscroll.parse(gs, data, pos)    # FBSC, open fix 59
    # The engine writes CMEV AFTER FBSC (ext_api.cpp's sections 23, 24): with
    # the fleet box open the events came here and were lost (work order 199).
    pos = combatblocks.parse_events_after(gs, data, pos)
    from core import combatpopup, combatoptions, helplist
    pos = combatpopup.parse(gs, data, pos)    # CPOP, open fix 66
    from core import shipviewwire
    pos = shipviewwire.parse(gs, data, pos)   # SHPV, open fix 106
    pos = combatoptions.parse(gs, data, pos)  # COPT, open fix 68
    pos = helplist.parse(gs, data, pos)       # HLPL, open fix 69
    pos = colonyblocks.parse_refit(gs, data, pos)   # RFIT, open fix 85
    from core import fleetbuttons, nameboxwire, systemwindow, textfields
    pos = fleetbuttons.parse(gs, data, pos)   # FBTN, open fix 86
    pos = nameboxwire.parse(gs, data, pos)    # INBX, open fix 87
    pos = textfields.parse(gs, data, pos)     # TXTF, open fix 88
    pos = systemwindow.parse(gs, data, pos)   # SYSW, open fix 90
    from core import planetsblock
    pos = planetsblock.parse(gs, data, pos)   # PLSM, open fix 97
    from core import mergemode
    pos = mergemode.parse(gs, data, pos)      # MREL, open fix 102
    from core import settlewire
    pos = settlewire.parse(gs, data, pos)     # STLR, open fix 103
    from core import colsumblock
    pos = colsumblock.parse(gs, data, pos)    # CSUM, open fix 110
    from core import mapbannerblocks, scoreblock
    pos = mapbannerblocks.parse(gs, data, pos)  # EVTB 114, AUTO 118, PLRL 119
    pos = scoreblock.parse(gs, data, pos)     # SCOR, open fix 120
    from core import techtree
    pos = techtree.parse(gs, data, pos)       # TTRE, open fix 140
    from core import filmblock
    pos = filmblock.parse(gs, data, pos)      # FILM, open fix 112, LAST
    return pos


def parse_fields(data: bytes) -> list:
    """Parst einen FIELD_LIST Payload in eine Liste von FieldInfo.

    Byte layout lives in core.wire_protocol.parse_field_list_raw
    (single source, also used by the standalone ext_diag* tools).

    **SLOT 0 IS DROPPED HERE, ONCE.** `fields::Clear_Fields_` sets
    `_fields_count = 1`, not 0 (fields.cpp:207), so slot 0 is never
    cleared and no `Add_*_Field_` ever writes it — while
    `SerializeFields` sends every field from `i = 0`
    (ext_api.cpp:326). Nothing in the engine sets the count to 0, so a
    real field can never land there.

    Decision 59 has said "never field 0" since 14 September 2026, and
    until work order 142 B that was an INTENTION every consumer had to
    keep on its own — sixteen of them, of which two did not: the
    Planets screen's `_send_available` asked the whole list for a
    hotkey, and its `_return` took the first ESC field and ACTIVATED
    ITS INDEX, so a stale hotkey in slot 0 would have sent
    `ACTIVATE_FIELD 0`. Work order 141 A had already paid for the same
    shape on the Fleets screen. "A labelling rule without a check is
    an intention, and it decays": dropping it once makes it a property
    instead.

    **THE INDICES STAY THE ENGINE'S.** `FieldInfo.index` carries the
    array index `ACTIVATE_FIELD` sends; leaving the entry out
    renumbers nothing.

    The per-consumer filters stay where they are. They cost nothing,
    they document the rule where a reader meets it, and one of them —
    `injection._signature` — legitimately wants to see the whole list.
    `dev:tools/ext_diag.py` builds its own list straight from the bytes,
    deliberately redundant, and still sees slot 0.

    **A HOT KEY IS UPPER CASE HERE, ONCE** (work order 243). The original
    stores a field's one-letter hot key upper case (fields.cpp:296-297 in
    orion2re 1.60); v2.0.0 stores it lower case (fields.cpp:13-17) and
    matches keys without case. Every reader in OrionLayer compares with
    the upper-case letter, so the list is normalised where it is parsed,
    the way slot 0 is dropped.
    """
    fields = []
    for idx, x, y, xe, ye, ft, hk in wire_protocol.parse_field_list_raw(data):
        if idx == 0:
            continue
        f = FieldInfo()
        f.index, f.x, f.y = idx, x, y
        f.x_end, f.y_end = xe, ye
        f.field_type = ft
        f.hotkey = hk - 32 if 0x61 <= hk <= 0x7A else hk
        fields.append(f)
    return fields


def parse_visual(data: bytes):
    """Parst einen VISUAL_FRAME Payload in Framebuffer + Palette."""
    fb_size = NATIVE_W * NATIVE_H         # the plane, `core/nativeview`
    framebuffer = data[:fb_size]
    palette = []
    pos = fb_size
    for i in range(256):
        r = data[pos]; pos += 1
        g = data[pos]; pos += 1
        b = data[pos]; pos += 1
        palette.append((r, g, b))
    return framebuffer, palette
