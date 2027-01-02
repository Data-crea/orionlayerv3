"""The colony's city laid out like Data's mockup.

HD EXTENSION `building_city_lattice` (Data, 22 December 2026): the original
draws each building where the game's 6x6 grid puts it
(`colbuildings`); HD stands them on its own spacing, as a town.

The buildings stand on an exact lattice of seven staggered rows, packed round
the middle of town, with open ground between the plates. Drawn only when the plate art lies in
`assets/grid/`; otherwise `colbuildings` draws as before. Geometry is given
for a 3760 x 1302 surface panel (a 3840x2160 window) and scaled from there.
Orbit cells, building ids and the game's own grid are untouched.
"""
import numpy as np
import pygame

from core import buildingart, resources

#: In the base pack, a mod may replace them. Without them `colbuildings`
#: draws the original's placement.
ART = "screens/colony/assets/grid"
REF_W, REF_H = 3760, 1302
HOUSES, RUBBLE, ORBITAL = (3, 14, 40, 41), 8, (3, 8, 14, 40, 41)

#: an exact rhombic lattice: rows of 6 and 5 spots, half a pitch apart, so
#: every road is one straight diagonal
ROW_Y = (420, 540, 660, 780, 900, 1020, 1140)
CENTRE_X, PITCH, PLATE_W, MAX_H = 2150, 540, 340, 220
#: (row, half-pitches from the middle) left empty: one far corner, and the two
#: front corners, where the unit strip and LEADERS lie
EMPTY = ((0, -5), (6, -5), (6, 5))
#: the buildings a colony usually gets first take the middle of town, so a
#: later one is added at the rim and the others stay where they are
EARLY = (9, 22, 7, 21, 35, 40, 26, 2, 39, 29, 31, 38, 34, 4)

#: satellites in the sky: (x, y of the middle), by orbit slot
SKY = ((2140, 165), (1600, 150), (2680, 150), (1100, 185), (3160, 185),
       (1870, 120), (2420, 120), (1350, 115), (2920, 115), (840, 140))

_art, _cache = {}, {}
#: what is on screen, back to front: (window rect, mask, building id)
_hits = []


def forget():
    """Nothing is on screen: called before each frame's drawing, so a name
    is never asked from a city that is no longer drawn."""
    del _hits[:]


def available():
    return resources.res.resolve(f"{ART}/plate.png") is not None


def complete(placement):
    """True when every building of `placement` has a painted picture. The
    city has no sprite to fall back on per building, so without one the
    whole colony is drawn the original's way, never as empty plates."""
    ids = [b for column in placement["grid"] for b in column
           if b and b not in HOUSES and b != RUBBLE]
    ids += [b for b in placement["satellites"][:len(SKY)] if b in ORBITAL]
    return all(buildingart.picture(b) is not None for b in ids)


def _load(name):
    if name not in _art:
        _art[name] = pygame.image.load(
            resources.res.resolve(f"{ART}/{name}.png"))
    return _art[name]


def _spots():
    """36 (x, y, depth, row, half), back to front and left to right."""
    out = []
    for row, y in enumerate(ROW_Y):
        for half in range(-5, 6, 2) if row % 2 == 0 else range(-4, 5, 2):
            if (row, half) not in EMPTY:
                out.append((CENTRE_X + half * PITCH / 2, y,
                            0.80 + 0.05 * row, row, half))
    return out


def _stands(placement, spots):
    """{spot: building id}: the colony's buildings packed round the middle of
    town. The game's grid scatters them; drawn so, a small colony is single
    houses far apart."""
    grid = placement["grid"]
    ids = [grid[c][r] for c in range(6) for r in range(6) if grid[c][r]]
    ids.sort(key=lambda b: (EARLY.index(b) if b in EARLY else
                            len(EARLY) + (b in HOUSES or b == RUBBLE), b))
    middle = sorted(range(len(spots)), key=lambda i: (
        ((spots[i][0] - CENTRE_X) / (PITCH / 2)) ** 2
        + (1.6 * (spots[i][3] - 3.6)) ** 2, i))
    return dict(zip(middle, ids))


def _scaled(pic, w, h):
    return pygame.transform.smoothscale(pic, (max(1, round(w)),
                                              max(1, round(h))))


#: HD EXTENSION `building_city_lattice`: Data wants more colour, not less (saturation and contrast of the buildings)
SATURATION, CONTRAST = 1.38, 1.08


def _vivid(pic):
    """`pic` with more colour; its transparency stays."""
    out = pic.copy()
    rgb = pygame.surfarray.pixels3d(out)
    v = rgb.astype(np.float32)
    grey = v @ np.array((.299, .587, .114), np.float32)
    v = grey[..., None] + (v - grey[..., None]) * SATURATION
    rgb[...] = np.clip((v - 110) * CONTRAST + 122, 0, 255).astype(np.uint8)
    del rgb
    return out


def _shadow(pic, strength):
    s = pic.copy()
    s.fill((0, 0, 0, strength), special_flags=pygame.BLEND_RGBA_MULT)
    small = pygame.transform.smoothscale(
        s, (max(1, s.get_width() // 9), max(1, s.get_height() // 9)))
    return pygame.transform.smoothscale(small, s.get_size())


def road_pairs(spots, used):
    """A road between every two neighbouring plates: none ends in the open."""
    return [(a, b) for a in used for b in used
            if spots[b][3] == spots[a][3] + 1
            and abs(spots[b][4] - spots[a][4]) == 1]


def _roads(layer, spots, used, k):
    pairs = road_pairs(spots, used)
    for width, colour in ((34, (128, 136, 142, 235)), (26, (52, 57, 66, 255)),
                          (2, (200, 190, 145, 130))):
        for a, b in pairs:
            (x1, y1, f1), (x2, y2, f2) = spots[a][:3], spots[b][:3]
            w = max(1, round(width * (f1 + f2) / 2 * k))
            pygame.draw.line(layer, colour, (x1 * k, y1 * k),
                             (x2 * k, y2 * k), w)


#: what `hit` answers for a residential block
HOUSE_HIT = -1


def hit(x, y):
    """The building id drawn under window point (x, y), or None."""
    for rect, mask, bid in reversed(_hits):
        if rect.collidepoint(x, y) and mask.get_at((x - rect.x, y - rect.y)):
            return bid
    return None


def _note(found, pic, left, top, ox, oy, bid):
    """Where `pic` ends up in the surface `compose` returns (it draws at
    twice the size)."""
    small = _scaled(pic, pic.get_width() / 2, pic.get_height() / 2)
    at = (round((ox + left) / 2), round((oy + top) / 2))
    found.append((small.get_rect(topleft=at),
                  pygame.mask.from_surface(small, 40), bid))


def compose(size, placement, found):
    """The city as one transparent surface of `size` (drawn at twice the
    size and scaled down, so edges and roads are smooth)."""
    big = (size[0] * 2, size[1] * 2)
    k = min(big[0] / REF_W, big[1] / REF_H)
    ox = (big[0] - REF_W * k) / 2
    oy = big[1] - REF_H * k
    city = pygame.Surface((round(REF_W * k), round(REF_H * k)),
                          pygame.SRCALPHA)
    spots = _spots()
    stands = _stands(placement, spots)
    used = set(stands)
    _roads(city, spots, used, k)

    plate = _load("plate")
    for i in sorted(used, key=lambda i: spots[i][1]):
        x, y, f = spots[i][:3]
        pw = PLATE_W * f * k
        s = pw / plate.get_width()
        pic = _scaled(plate, pw, plate.get_height() * s)
        at = (x * k - pw / 2, y * k - 136 * s)
        city.blit(_shadow(pic, 150), (at[0] + 8 * k, at[1] + 10 * k))
        city.blit(pic, at)

    for i in sorted(used, key=lambda i: spots[i][1]):
        x, y, f = spots[i][:3]
        bid = stands[i]
        if bid in HOUSES:
            raw = _load("house")
        elif bid == RUBBLE:
            raw = _load("rubble")
        else:
            raw = buildingart.picture(bid)
        if raw is None:
            continue
        raw = raw.subsurface(raw.get_bounding_rect(min_alpha=24))
        s = min(PLATE_W * .74 * f / raw.get_width(),
                MAX_H * f / raw.get_height()) * k
        pic = _scaled(raw, raw.get_width() * s, raw.get_height() * s)
        pic = _vivid(pic)
        left = x * k - pic.get_width() / 2
        top = y * k + 30 * f * k - pic.get_height()
        city.blit(_shadow(pic, 170), (left + 12 * k, top + 9 * k))
        city.blit(pic, (left, top))
        _note(found, pic, left, top, ox, oy, bid)
        if bid in HOUSES:   # a grid house carries a satellite's id
            found[-1] = found[-1][:2] + (HOUSE_HIT,)

    for slot, bid in enumerate(placement["satellites"][:len(SKY)]):
        raw = buildingart.picture(bid) if bid in ORBITAL else None
        if raw is None:
            continue
        raw = raw.subsurface(raw.get_bounding_rect(min_alpha=24))
        s = min(190 / raw.get_width(), 230 / raw.get_height()) * k
        pic = _scaled(raw, raw.get_width() * s, raw.get_height() * s)
        pic = _vivid(pic)
        x, y = SKY[slot]
        left = x * k - pic.get_width() / 2
        top = y * k - pic.get_height() / 2
        city.blit(pic, (left, top))
        _note(found, pic, left, top, ox, oy, bid)
        found[-1][1].fill()         # a ring is hollow: its whole box counts

    out = pygame.Surface(big, pygame.SRCALPHA)
    out.blit(city, (ox, oy))
    return pygame.transform.smoothscale(out, size)


def draw(surface, rect, placement):
    """Lay the city in `rect`, composed once per content and size."""
    key = (rect.size, tuple(map(tuple, placement["grid"])),
           tuple(placement["satellites"]), buildingart.present())
    got = _cache.get(key)
    if got is None:
        if len(_cache) >= 4:
            _cache.clear()
        found = []
        got = _cache[key] = (compose(rect.size, placement, found), found)
    city, found = got
    k = min(rect.w / REF_W, rect.h / REF_H)
    # the lattice leans right of the panel's middle (the list's old room);
    # the list lies over the city now, so the town stands in the middle
    dx = -round((CENTRE_X - REF_W / 2) * k)
    at = (rect.x + dx, rect.y)
    surface.blit(city, at)
    _hits[:] = [(r.move(at), mask, bid) for r, mask, bid in found]
    return True
