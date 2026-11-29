"""Selective colour activation (HD EXTENSION `graphics_mods`).

A screen shows its pictures grey and gives the ones the player selected
their colour back, with a short smooth change. This module holds only the
STATE and the MIX; a screen asks `mix(surface, scope, key)` for the picture
to blit and tells `select` / `set_target` what the player chose.

  * a key is `(scope, key)`: scope = a screen's name, key = whatever the
    screen calls a box. Its degree is 0.0 (grey) .. 1.0 (colour);
  * a change of target runs `duration_ms` (mod.json `selective_colour`,
    default 250) as a smoothstep over TIME, never frames, and starts from
    the degree the key has at that moment (an interrupted change does not
    jump); the old selection falls while the new one rises;
  * groups: `define_group` names keys that go together; a selection through
    the group (or `select(..., members)`) lights all of them;
  * hover is a second, weak value (`hover`, at most `HOVER_MAX`): it is for
    a frame or glow, NEVER for the colour degree;
  * not enabled (the default design): `degree` is 1.0, `mix` returns the
    SOURCE surface itself, nothing is allocated, `animating` is False;
  * `animating()` is read by `core.drawgate` so a STILL screen keeps being
    drawn while something moves, and once more when it has come to rest;
  * grey = `grey_surface` of `core.artfilter` when it exists, else the
    fallback here; both use `LUMA` (Rec.709 weights, alpha untouched, no
    darkening). Greys and in-between mixes are cached in a byte-bounded
    `core.hud.lru.Cache`; the degree is quantised to `STEPS` levels.

**A surface `mix` returns is shared: callers blit it and never draw on it.**
Only game-neutral pictures should be asked for; colours that carry game
meaning (stars, borders, player colours, warnings) are never passed in.
"""
import time

import pygame

from core.hud import lru

#: Rec.709 luma weights; `core.artfilter` uses the very same values
LUMA = (0.2126, 0.7152, 0.0722)
_LUMA_FIX = (13933, 46871, 4732)          # LUMA * 65536, sums to 65536

STEPS = 16                                # quantised in-between levels
DEFAULT_MS = 250
HOVER_MAX = 0.35                          # the weak hover value
CACHE_ITEMS = 256
CACHE_BYTES = 160 * 1024 * 1024


class _Track:
    """One value moving to a target: from where it was, over time."""
    __slots__ = ("src", "dst", "t0")

    def __init__(self, value):
        self.src = self.dst = value
        self.t0 = 0.0


class _Ref:
    """Holds a source surface alive without the cache counting its bytes."""
    __slots__ = ("surface",)

    def __init__(self, surface):
        self.surface = surface


_cfg = {"enabled": False, "ms": DEFAULT_MS, "hover": True}
_clock = [time.monotonic]
_tracks = {}            # (scope, key) -> _Track
_hover = {}             # scope -> key under the pointer
_htracks = {}           # (scope, key) -> _Track
_groups = {}            # (scope, group) -> tuple of keys
_known = {}             # scope -> set of keys ever targeted
_settle = [False]       # a change ended since the last `animating` call
_cache = lru.Cache(CACHE_ITEMS, CACHE_BYTES)
_stats = {"built": 0, "hits": 0}
_generation = [0]
_grey_fn = [None]


def smoothstep(t):
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    return t * t * (3.0 - 2.0 * t)


def configure(meta):
    """Read mod.json's `selective_colour` (a dict, or None/anything else =
    off). Unknown or malformed values fall back to the defaults."""
    if not isinstance(meta, dict):
        meta = {}
    ms = meta.get("duration_ms", DEFAULT_MS)
    if isinstance(ms, bool) or not isinstance(ms, (int, float)):
        ms = DEFAULT_MS
    _cfg["enabled"] = meta.get("enabled") is True
    _cfg["ms"] = max(0.0, min(2000.0, float(ms)))
    _cfg["hover"] = meta.get("hover_glow", True) is not False
    reset()


def enabled():
    return _cfg["enabled"]


def set_clock(fn=None):
    """Inject the time source (seconds); None restores `time.monotonic`."""
    _clock[0] = fn or time.monotonic


def _now(now):
    return _clock[0]() if now is None else now


def reset():
    """Forget every state, hover, group and cached picture (config stays)."""
    _tracks.clear()
    _hover.clear()
    _htracks.clear()
    _groups.clear()
    _known.clear()
    _settle[0] = False
    _cache.clear()
    _stats["built"] = _stats["hits"] = 0


def invalidate():
    """The pictures behind the keys changed (mod, palette, language)."""
    _generation[0] += 1
    _cache.clear()


# -- value of a track -------------------------------------------------------

def _value(tr, now):
    ms = _cfg["ms"]
    if tr.src == tr.dst or ms <= 0.0:
        return tr.dst
    f = (now - tr.t0) * 1000.0 / ms
    if f >= 1.0:
        return tr.dst
    if f <= 0.0:
        return tr.src
    return tr.src + (tr.dst - tr.src) * smoothstep(f)


def _aim(tracks, ident, target, now, start):
    tr = tracks.get(ident)
    if tr is None:
        tr = tracks[ident] = _Track(start)
    if tr.dst == target:
        return
    tr.src, tr.dst, tr.t0 = _value(tr, now), target, now


# -- selection --------------------------------------------------------------

def define_group(scope, group, keys):
    """Name the keys of `group`: selecting through it lights them together."""
    _groups[(scope, group)] = tuple(keys)


def set_target(scope, key, selected, group=None, now=None):
    """Aim `key` (and every key of `group`, when given) at colour or grey.
    Other keys are left alone (use `select` for an exclusive choice)."""
    if not _cfg["enabled"]:
        return
    now = _now(now)
    keys = (key,) + tuple(_groups.get((scope, group), ()) if group else ())
    seen = _known.setdefault(scope, set())
    for k in keys:
        seen.add(k)
        _aim(_tracks, (scope, k), 1.0 if selected else 0.0, now, 0.0)


def select(scope, key, group_members=(), now=None):
    """The player chose `key`: it and `group_members` go to colour, every
    other key of the scope goes to grey, all at once. `key=None` clears."""
    if not _cfg["enabled"]:
        return
    now = _now(now)
    lit = set(group_members)
    if key is not None:
        lit.add(key)
    seen = _known.setdefault(scope, set())
    seen |= lit
    for k in seen:
        _aim(_tracks, (scope, k), 1.0 if k in lit else 0.0, now, 0.0)


def degree(scope, key, now=None):
    """0.0 grey .. 1.0 colour; always 1.0 when the mod does not ask for it."""
    if not _cfg["enabled"]:
        return 1.0
    tr = _tracks.get((scope, key))
    return 0.0 if tr is None else _value(tr, _now(now))


# -- hover (never a colour degree) -----------------------------------------

def set_hover(scope, key, now=None):
    """The pointer is over `key` of `scope` (None: over none of them)."""
    if not (_cfg["enabled"] and _cfg["hover"]):
        return
    now = _now(now)
    old = _hover.get(scope)
    if old == key:
        return
    if old is not None:
        _aim(_htracks, (scope, old), 0.0, now, 0.0)
    if key is None:
        _hover.pop(scope, None)
    else:
        _hover[scope] = key
        _aim(_htracks, (scope, key), 1.0, now, 0.0)


def hover(scope, key, now=None):
    """The weak hover value, 0..`HOVER_MAX`; for a frame or glow only."""
    if not (_cfg["enabled"] and _cfg["hover"]):
        return 0.0
    tr = _htracks.get((scope, key))
    return 0.0 if tr is None else _value(tr, _now(now)) * HOVER_MAX


# -- the drawing gate -------------------------------------------------------

def animating(now=None):
    """True while a degree or hover value moves, and ONCE MORE on the call
    after the last one arrived, so the gate draws the resting frame."""
    if not _cfg["enabled"] or not (_tracks or _htracks):
        return False
    now = _now(now)
    moving = False
    for tracks in (_tracks, _htracks):
        for ident, tr in list(tracks.items()):
            if tr.src == tr.dst:
                if tr.dst == 0.0 and tracks is _htracks:
                    del tracks[ident]
                continue
            if _value(tr, now) == tr.dst:
                tr.src = tr.dst
                _settle[0] = True
            else:
                moving = True
    if moving:
        return True
    settle, _settle[0] = _settle[0], False
    return settle


# -- the picture ------------------------------------------------------------

def _grey_fallback(surface):
    """Rec.709 luma into a copy; alpha untouched, brightness kept."""
    src = surface if surface.get_bitsize() == 32 else None
    if src is None:
        src = pygame.Surface(surface.get_size(), pygame.SRCALPHA, 32)
        src.blit(surface, (0, 0))
    out = src.copy()
    rgb = pygame.surfarray.pixels3d(out)
    r = rgb[..., 0].astype("uint32")
    g = rgb[..., 1].astype("uint32")
    b = rgb[..., 2].astype("uint32")
    y = ((r * _LUMA_FIX[0] + g * _LUMA_FIX[1] + b * _LUMA_FIX[2] + 32768)
         >> 16).astype("uint8")
    rgb[..., 0] = rgb[..., 1] = rgb[..., 2] = y
    del rgb
    return out


def _grey(surface):
    fn = _grey_fn[0]
    if fn is None:
        try:
            from core import artfilter
            fn = getattr(artfilter, "grey_surface", None)
        except Exception:
            fn = None
        fn = _grey_fn[0] = fn or _grey_fallback
    return fn(surface)


def _blend(grey, colour, level):
    """grey -> colour in `level`/`STEPS`, alpha kept from the colour."""
    src = colour if colour.get_bitsize() == 32 else None
    if src is None:
        src = pygame.Surface(colour.get_size(), pygame.SRCALPHA, 32)
        src.blit(colour, (0, 0))
    out = src.copy()
    o = pygame.surfarray.pixels3d(out)
    g = pygame.surfarray.pixels3d(grey).astype("int16")
    c = o.astype("int16")
    o[...] = (g + (((c - g) * level + STEPS // 2) // STEPS)).astype("uint8")
    del o
    return out


def _entry(surface, level):
    key = (id(surface), surface.get_size(), level, _generation[0])
    hit = _cache.get(key)
    if hit is not None and hit[1].surface is surface:
        _stats["hits"] += 1
        return hit[0]
    if level == 0:
        built = _grey(surface)
    else:
        built = _blend(_entry(surface, 0), surface, level)
    _stats["built"] += 1
    _cache.put(key, (built, _Ref(surface)))
    return built


def mix(surface, scope, key, dest=None, now=None):
    """The picture of `surface` at the degree of `(scope, key)`: the source
    itself at colour (and whenever the mod is off), the cached grey at 0, a
    cached quantised mix between. With `dest` the result is blitted at
    (0, 0) and `dest` is returned."""
    out = surface
    if _cfg["enabled"]:
        tr = _tracks.get((scope, key))
        d = 0.0 if tr is None else _value(tr, _now(now))
        level = int(d * STEPS + 0.5)
        if level < STEPS:
            out = _entry(surface, level)
    if dest is not None:
        dest.blit(out, (0, 0))
        return dest
    return out


def cache_info():
    """(entries, bytes, built, hits) of the picture cache."""
    return len(_cache), _cache.bytes, _stats["built"], _stats["hits"]
