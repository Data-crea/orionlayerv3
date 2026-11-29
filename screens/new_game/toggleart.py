"""The switches' picture — Data's picture in the sixth panel.
HD EXTENSION `toggle_art`, 29 November 2026.

One picture stands behind the three switches (`assets/toggles/switches.png` in the
screen's folder, mod-overridable). Three parts of it ARE the switches:
the Antarans (the monster, right) the ANTARANS ATTACK, the dice RANDOM
EVENTS, the grid with the ships TACTICAL COMBAT. A part is LIT when its
switch is on and DIM when it is off; what belongs to no switch stays at
a calm middle. The parts are polygons traced round the drawing in the picture's own
pixels (`layout.json` "toggle_art"), softened at the edge; a pixel of
the Antarans belongs to them alone, so the grid's switch never lights
the monster's tentacles and theirs never the planet or the ships. A mod's
picture of the same composition needs only its numbers changed.

COVER, ANCHORED: scaled to the panel's height at the picture's aspect and
cut at the left (`anchor` "right" keeps the monster), the picture's own
frame line trimmed off (`trim`) so it does not double the panel's edge.
A soft shade on the left keeps the switch words readable. The picture
fills the WHOLE panel, clipped to the panel's outline
(`blocks.panel_polygon`), and the panel's edge is drawn over it by the
screen (`blocks.panel(filled=False)`) — the Leaders pictures' way. One
surface is kept per panel size and switch state (eight at most).
"""

import numpy as np
import pygame

#: brightness of what belongs to no switch, of an off part, of an on part
MIDDLE, OFF, ON = 0.55, 0.22, 1.0
#: the left shade: alpha at the left edge, fading to nothing at this share
SHADE, SHADE_REACH = 0.45, 0.62


def _field(size, poly, feather):
    """`poly` (source px) as a 0..1 field of `size`, softened by
    `feather` source px."""
    sw, sh = size
    ss = 4
    big = pygame.Surface((max(1, sw // ss), max(1, sh // ss)))
    big.fill((0, 0, 0))
    pygame.draw.polygon(big, (255, 255, 255),
                        [(x / ss, y / ss) for x, y in poly])
    f = max(1, int(feather / ss))
    small = pygame.transform.smoothscale(
        big, (max(1, big.get_width() // f), max(1, big.get_height() // f)))
    soft = pygame.transform.smoothscale(small, (sw, sh))
    return pygame.surfarray.array_red(soft).astype(np.float32) / 255.0


class ToggleArt:
    def __init__(self):
        self._src = None
        self._kept = {}
        self._fields = {}

    def set_source(self, img):
        """The picture (a loaded surface, or None); a new one drops the
        kept copies."""
        if img is not self._src:
            self._src, self._kept, self._fields = img, {}, {}

    def surface(self, size, states, cfg, scale=1.0):
        """The picture for a panel `size` and the switches' `states`
        ({name: bool}), clipped to the panel's outline, or None when no
        picture is loaded."""
        if self._src is None:
            return None
        names = list(cfg.get("parts", {}))
        key = (size, round(scale, 4), tuple(bool(states.get(n))
                                            for n in names))
        if key not in self._kept:
            if len(self._kept) >= 8:
                self._kept.clear()
            self._kept[key] = self._build(size, states, cfg, names, scale)
        return self._kept[key]

    def _parts(self, cfg, names):
        """Each part's field over the whole source, the first part's
        pixels taken out of the later ones (a pixel has one owner)."""
        if "p" not in self._fields:
            sw, sh = self._src.get_size()
            raw = {n: _field((sw, sh), cfg["parts"][n]["poly"],
                             cfg["parts"][n].get("feather", 10))
                   for n in names}
            own = cfg.get("owner_first")
            if own in raw:
                for n in names:
                    if n != own:
                        raw[n] = raw[n] * (1.0 - raw[own])
            self._fields["p"] = raw
        return self._fields["p"]

    def _build(self, size, states, cfg, names, scale):
        w, h = size
        t = int(cfg.get("trim", 0))
        sw, sh = self._src.get_size()
        fields = self._parts(cfg, names)
        # trim, then scale to the height, then cut: the same for the
        # picture and every field
        k = h / (sh - 2 * t)
        nw = max(w, round((sw - 2 * t) * k))
        cut = (nw - w) if cfg.get("anchor", "right") == "right" \
            else (nw - w) // 2

        def fit(surf):
            src = surf.subsurface((t, t, sw - 2 * t, sh - 2 * t))
            big = pygame.transform.smoothscale(src, (nw, h))
            return big.subsurface((cut, 0, w, h))

        rgb = pygame.surfarray.array3d(fit(self._src)).astype(np.float32)
        lit = np.zeros((w, h), np.float32)
        dark = np.zeros((w, h), np.float32)
        for n in names:
            f8 = pygame.Surface((sw, sh))
            pygame.surfarray.blit_array(
                f8, np.repeat((fields[n] * 255).astype(np.uint8)[:, :, None],
                              3, axis=2))
            m = pygame.surfarray.array_red(fit(f8)).astype(np.float32) / 255
            if states.get(n):
                lit = np.maximum(lit, m)
            else:
                dark = np.maximum(dark, m)
        b = MIDDLE + (OFF - MIDDLE) * dark
        b = b + (ON - b) * lit
        xs = np.linspace(0.0, 1.0, w, dtype=np.float32)
        shade = SHADE * np.clip(1.0 - xs / SHADE_REACH, 0.0, 1.0)
        b = b * (1.0 - shade[:, None])
        rgb *= b[:, :, None]
        out = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.surfarray.blit_array(out, np.clip(rgb, 0, 255).astype(np.uint8))
        # clipped to the panel's own outline, edges smoothed
        from core.hud import blocks as hud
        ss = 4
        big = pygame.Surface((w * ss, h * ss))
        big.fill((0, 0, 0))
        pygame.draw.polygon(big, (255, 255, 255),
                            [(x * ss, y * ss)
                             for x, y in hud.panel_polygon(w, h, scale)])
        mask = pygame.surfarray.array_red(
            pygame.transform.smoothscale(big, (w, h)))
        alpha = pygame.surfarray.pixels_alpha(out)
        alpha[:] = np.where(mask > 250, 255, mask)
        del alpha
        return out
