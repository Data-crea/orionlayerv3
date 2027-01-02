"""Combat light drawn at camera resolution. All phases belong to the shot.

HD EXTENSION `battle_effects` (`core/effects`).
"""
import math

import pygame

from . import cbbeam, cbflare, cbparticles
from .cbfxlight import glow

_tint = cbparticles._tint


def streak(surface, start, end, k, colour, wide, frame, fighter=False):
    x, y = start
    dx, dy = end[0] - x, end[1] - y
    length = math.hypot(dx, dy)
    if length < 1:
        return
    nx, ny = -dy / length, dx / length
    death = colour == (201, 83, 196)
    width = k * (.36 if fighter else 2 if death else 1.15 if wide else .65)
    spread = 5 if fighter else 13 if death else 9 if wide else 6
    cbparticles._strand(surface, start, end, k * spread, _tint(colour, .25))
    cbparticles._strand(surface, start, end, width * 2.4, _tint(colour, .46))
    hot = _tint(colour, .56, 156)
    # A tapered spine, with an antialiased edge even on shallow diagonals.
    mx, my = x + .76 * dx, y + .76 * dy
    for gain, rgb in ((1., _tint(colour, 1.35)), (.44, hot)):
        u, v = nx * width * gain, ny * width * gain
        corners = [(x-u*.48, y-v*.48), (mx-u, my-v), end,
                   (mx+u, my+v), (x+u*.48, y+v*.48)]
        # LOOK EXCEPTION picture: a beam's body on the battle field
        pygame.draw.polygon(surface, rgb, corners)
        pygame.draw.aalines(surface, rgb, True, corners)
    if wide and not fighter:
        steps = min(320, max(10, int(length / max(2, k*.82))))
        for j in range(4 if death else 2):
            pts = []
            for i in range(steps + 1):
                t = i / steps
                phase = t * length / (k * (5.8 + j // 2 * 4)) - 1.45 * frame
                d = math.sin(phase + math.pi * j) * math.sin(math.pi*t)
                d *= k * ((5.5 + j) if death else 2.9)
                pts.append((x + t*dx + nx*d, y + t*dy + ny*d))
            rgb = hot if j % 2 else _tint(colour, 1.28)
            pygame.draw.aalines(surface, rgb, False, pts)
            if death:
                for pos in pts[::4]:
                    glow(surface, *pos, k*2.7, _tint(colour, .58))
    glow(surface, *end, spread*k, _tint(colour, .8, 24))


def bolt(surface, cam, art, ev, b, frame, shield_size):
    from . import cbshot
    src, dst, fx = b["src"], b["dst"], b["fx"]
    skip = b.get("skip", 0)
    seg = cbbeam.segment(src, dst, fx, frame, b["stop"], skip)
    k = cam.scale
    colour = cbparticles._colour(b, art)
    fighter = fx.get("min_frames") == 2
    tail = seg[:2] if seg else None
    muzzle = tail if skip else src
    if muzzle and (frame < 3 or skip or (not fighter and tail == src)):
        x, y = cam.to_window(*muzzle)
        r = (4 if fighter else 11 if b.get("variant") else 8) * k
        r *= (1, .84, .71)[frame % 3]
        glow(surface, x, y, r, colour)
        glow(surface, x, y, r*.52, _tint(colour, .76, 158))
        angle = math.atan2(dst[1]-src[1], dst[0]-src[0])
        for a in (angle-.49, angle, angle+.49):
            pygame.draw.aaline(surface, _tint(colour, 1, 84), (x, y),
                               (x+r*.86*math.cos(a), y+r*.86*math.sin(a)))
    if not seg:
        return
    head = seg[2:]
    if fx["style"] in (2, 3):
        tail, head = tail if skip else src, dst
    start, end = cam.to_window(*tail), cam.to_window(*head)
    if b["stop"] is not None:
        # Keep even full-length styles on the lit face of a held shield.
        x, y = cam.to_window(*src)
        tx, ty = cam.to_window(*dst)
        length = math.hypot(tx-x, ty-y)
        size = b["stop"] if shield_size is None else shield_size
        limit = length - k * cbflare.DIAMETERS[size] * .425
        if limit <= math.dist(start, (x, y)):
            return
        if math.dist(end, (x, y)) > limit:
            end = x+(tx-x)*limit/length, y+(ty-y)*limit/length
    streak(surface, start, end, k, colour, fx["style"] in (1, 3), frame, fighter)
    if b.get("ball") and frame < cbshot.hit_frame(b):
        glow(surface, *end, k*8, colour)
        glow(surface, *end, k*4.5, (255, 246, 202))
        for j in range(2):
            a = frame*1.6 + j*math.pi
            pts = [(end[0]+k*5*math.cos(a+i*.12),
                    end[1]+k*5*math.sin(a+i*.12)) for i in range(18)]
            pygame.draw.aalines(surface, (255, 221, 78), False, pts)
    if cbshot.explosion_shown(b, ev, frame):
        pos = end if b["stop"] is not None else cam.to_window(*dst)
        f = cbshot.explosion_frame(b, frame) % 6
        glow(surface, *pos, k*(9-f*.68), colour)
        glow(surface, *pos, k*4, (235, 218, 198))
        for i in range(7):
            a = i*2.4 + f*.29
            d = k*(3 + (3*i+f) % 6)
            pygame.draw.aaline(surface, _tint(colour, 1, 85), pos,
                               (pos[0]+math.cos(a)*d, pos[1]+math.sin(a)*d))


def shield(surface, cam, b, tick, counter):
    reflected = b.get("reflection")
    diameter = (cbflare.REFLECTION_DIAMETERS if reflected else
                cbflare.DIAMETERS)[b["flare_size"]]
    k = cam.scale
    x, y = cam.to_window(*b.get("flare_at", b["dst"]))
    radius = diameter * .5 * k
    heading = -b["flare_rot"]*math.pi/8
    heavy = b["flare_heavy"][tick]
    rgb = (206, 117, 255) if reflected else (
        (53, 224, 232) if b["flare_special"] else (53, 146, 255))
    power = min(1., (10-counter)*.32, .64+.15*counter)
    half = math.pi if heavy else min(2.12, .68+counter*.26)
    steps = min(190, max(18, round(half * diameter * .55)))
    for i in range(-steps, steps+1):
        a = heading + half*i/steps
        dx, dy = math.cos(a), math.sin(a)
        gain = power*(1-.83*(i/steps)**2)
        r = radius*(.91+.012*math.sin(counter*2))
        u, v = x+r*dx, y+r*dy
        glow(surface, u, v, k*8, _tint(rgb, round(gain*12)/96))
        glow(surface, u, v, k*1.9, _tint(rgb, round(gain*12)/17))
        if (i+counter*2) % 14 < 9:
            glow(surface, x+dx*radius*.79, y+dy*radius*.79,
                 k*1.3, _tint(rgb, round(gain*12)/28))
    glow(surface, x+math.cos(heading)*radius*.87,
         y+math.sin(heading)*radius*.87, 16*k, _tint(rgb, power))
