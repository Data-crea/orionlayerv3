#!/usr/bin/env python3
"""The battle played from the HD window, for acceptance — work order 199 C4.

    python tools/combat_accept.py TAG [--turns 8]

On the TEST SLOT (`tools/testsave.py`: SAVE6, "OrionLayer TEST", the
two-fleet battle at Altair) — refused unless the slot holds an indexed
test save. Load, TURN, attack from the HD popup; then on the player's own
units' turns only gestures in the HD window, each answered by the engine
and PLAYED before the next (`combat_hd_live.HdLive`):

  SCAN, then an enemy      HD's own scan view; nothing sent
  FIRE, an enemy           the beam and special rows switched on (no
                           fighters or missiles: the point defence then
                           answers at our ships, not at our craft)
  MOVE, a legal cell       toward the nearest enemy
  FACE, a right click
  DONE                     the panel's
  BOARD, once              at a unit that does not move (the star base),
                           from a unit within the game's reach (12 squares
                           with transporters, else 3): the popup (67), one
                           arrow, CAPTURE, the result box (open fix 67);
                           FIRE waits until then (or six own turns)

A "turn" row records each own turn's unit, its goal and the distance.

Each gesture's capture holds the HD window and the native frame of the same
moment; shots and specials are captured early in their playback as well.
The run's folder gets `accept.json`; `tools/combat_consistency.py` holds the
events against the state. liveguard runs in the caller.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import combat_hd_live  # noqa: E402
import flash_walk  # noqa: E402
import testsave  # noqa: E402
import pygame  # noqa: E402
from core import combatblocks as cb  # noqa: E402
from screens.combat import cbpanel  # noqa: E402

PLAYED_KINDS = ("beam_shot", "special", "bomb", "blast_hit", "web_damage",
                "missile_hit", "destroy", "retreat", "capture", "raid",
                "reflect")


class Accept(combat_hd_live.HdLive):
    def __init__(self, tag):
        super().__init__(tag)
        self.seen = {}
        self.mid = []

    def watch(self, seconds=15):
        """Frames until HD is idle again; one mid-play capture per shot."""
        t0, done = time.monotonic(), set()
        while time.monotonic() - t0 < seconds:
            self.frame()
            a = self.scr._play._anim
            if a is not None:
                ev, start, dur = a
                k = ev["kind"]
                key = (ev.get("seq"), k)
                if key not in done and dur and \
                        time.monotonic() - start > dur * 0.25:
                    done.add(key)
                    self.seen[k] = self.seen.get(k, 0) + 1
                    if k in PLAYED_KINDS and len(self.mid) < 40:
                        name = f"play_{k}_{ev.get('weapon', '')}_{ev['seq']}"
                        self.run.capture(name)
                        self.mid.append(name)
            elif self.scr._sent is None and not self.scr._play.busy() and \
                    time.monotonic() - t0 > 1.5:
                self.settle(4)            # the frames after: the view home
                return True
        return False

    def foes(self):
        c, me = self.c, self.me()
        return [i for i, u in enumerate(c["units"]) if i and u["owner"] != me
                and u["unit_status"] == 0 and u["structure_max"] > 0]

    def nearest(self, u):
        c = self.c
        f = self.foes()
        f.sort(key=lambda i: max(abs(c["units"][i]["x"] - u["x"]),
                                 abs(c["units"][i]["y"] - u["y"])))
        return f

    def scan(self, i):
        e = self.c["units"][i]
        if "scan" not in self.scr._panel.rects:
            return
        self.run.hd_click(*self.scr._panel.rects["scan"].center)
        self.settle(3)
        self.run.hd_click(*self.cell_point(e["x"], e["y"]))
        self.settle(6)
        self.run.capture(f"scan_{i}")
        ok = self.scr._pops.local_unit == i
        self.run.hd_click(5, 5)
        self.settle(4)
        self.results.append({"gesture": "scan", "unit": i, "shown": ok,
                             "closed": self.scr._pops.local_unit is None})

    def board(self, i):
        e = self.c["units"][i]
        mark = len(self.cmev)
        if "board" not in self.scr._panel.rects:
            return False                # not in this unit's live list
        self.run.hd_click(*self.scr._panel.rects["board"].center)
        self.settle(3)
        self.run.hd_click(*self.cell_point(e["x"], e["y"]))
        self.wait(lambda st: st.current_screen == 67 or
                  getattr(st, "message_box", None), 10, "board answer")
        self.settle(8)
        row = {"gesture": "board", "target": i}
        if self.st.current_screen == 67:
            self.run.capture("board_popup")
            cp = self.st.combat_popup
            row["popup"] = {k: cp[k] for k in ("min", "max", "marines")}
            m0 = cp["marines"]
            self.run.hd_click(*self.scr._pops.rects["less"].center)
            self.wait(lambda st: st.combat_popup and
                      st.combat_popup["marines"] != m0, 6, "arrow")
            self.settle(4)
            row["after_arrow"] = self.st.combat_popup["marines"]
            self.run.capture("board_arrow")
            self.run.hd_click(*self.scr._pops.rects["capture"].center)
            self.wait(lambda st: st.current_screen == 65, 10, "back to 65")
            self.watch(25)
            self.run.capture("board_after")
        else:
            box = getattr(self.st, "message_box", None)
            row["refused"] = box and box.get("text")
            self.run.capture("board_refused")
            if box:
                self.key(pygame.K_ESCAPE)       # the box's own ESC
                self.settle(8)
        row["events"] = [e["kind"] for e in self.cmev[mark:]]
        self.results.append(row)
        return "popup" in row


def set_rows(w, rows):
    """The acting unit's weapon rows switched in the HD window — each the
    original's own switch (work order 200): the rows in `rows` to 1, the
    others to -1, one click at a time, each awaited on the wire."""
    for _ in range(24):
        c = w.c
        u = c["units"][c["cur_ship"]]
        todo = [k for k, x in enumerate(u["weapons"])
                if x["count"] > 0 and x["weapon_id"] > 0 and
                x["active"] != (1 if rows >> k & 1 else -1)]
        if not todo or not w.own_turn():
            return
        k = todo[0]
        r = next((r for r, kk in w.scr._panel.rows if kk == k), None)
        if r is None:
            return
        before = u["weapons"][k]["active"]
        w.run.hd_click(*r.center)
        w.wait(lambda st: st.combat["units"][st.combat["cur_ship"]][
            "weapons"][k]["active"] != before, 4, f"row {k}")
        w.settle(2)


def turn_loop(w, turns):
    boarded, own = False, 0
    scanned = set()
    for _ in range(turns * 5):
        if getattr(w.st, "combat_result", None) or \
                not w.wait_own_turn(120) or not w.played(30):
            w.results.append({"gesture": "end", "result":
                              bool(getattr(w.st, "combat_result", None))})
            break
        c = w.c
        cur = c["cur_ship"]
        u = c["units"][cur]
        near = w.nearest(u)
        if not near:
            break
        if near[0] not in scanned:
            scanned.add(near[0])
            w.scan(near[0])
        # the boarding target: a unit that does not move if there is one
        # (a moving ship takes transporters, combat1_boarding.cpp:50)
        still = [i for i in near if c["units"][i]["current_speed"] == 0]
        goal = (still or near)[0]
        e = c["units"][goal]
        # the game's reach: 12 squares with transporters, else 3
        # (BOARDING::board_range, combat1_boarding.cpp:6-9; a square margin
        # for a large unit's offset, cmbtai.cpp:367)
        reach = 11 if 35 in cbpanel.special_bits(
            u.get("special_device_flags") or [0] * 5) else 2
        w.results.append({"gesture": "turn", "unit": cur, "goal": goal,
                           "dist": max(abs(e["x"] - u["x"]),
                                       abs(e["y"] - u["y"])), "reach": reach,
                           "at": [u["x"], u["y"]], "goal_at": [e["x"], e["y"]]})
        if not boarded and w.own_turn() and \
                max(abs(e["x"] - u["x"]), abs(e["y"] - u["y"])) <= reach:
            boarded = w.board(goal)         # the game says yes or why not
        if not w.own_turn():
            continue
        tg = getattr(w.st, "targets", None) or {}
        masks = tg.get("units", []) if tg.get("unit") == cur else []
        rows = sum(1 << k for k, x in enumerate(u["weapons"])
                   if x["count"] > 0 and x["weapon_id"] > 0 and
                   cbpanel.WEAPON_TYPE[x["weapon_id"]] in (0, 5))
        set_rows(w, rows)
        foes = [i for i, m in enumerate(masks) if m & rows and
                c["units"][i]["owner"] != w.me() and
                c["units"][i]["unit_status"] == 0]
        own += 1
        if foes and (boarded or own > 6):   # first close in and board
            mark = len(w.cmev)
            e = c["units"][foes[0]]
            w.run.hd_click(*w.cell_point(e["x"], e["y"]))
            w.watch(30)
            w.run.capture("after_fire")
            w.results.append({"gesture": "fire", "target": foes[0],
                              "events": [x["kind"] for x in w.cmev[mark:]]})
        c = w.c
        u = c["units"][c["cur_ship"]]
        if u["movement_left"] > 0 and w.own_turn():
            e = c["units"][near[0] if boarded else goal]
            # within 12 squares: a cell the original could not keep in its
            # view is refused (open fix 65, result 10)
            cells = [(x, y) for x in range(cb.GRID_W) for y in range(cb.GRID_H)
                     if cb.legal(c["legal"], x, y) and
                     w.scr._unit_at((x, y)) is None and
                     max(abs(x - u["x"]), abs(y - u["y"])) <= 12]
            if cells:
                cells.sort(key=lambda p: max(abs(p[0] - e["x"]),
                                             abs(p[1] - e["y"])))
                cam = w.scr._cam        # panned there, as a player would
                if not cam.shows(cells[0][0] * 20 + 10, cells[0][1] * 20 + 10,
                                 0.05):
                    cam.centre_on(cells[0][0] * 20 + 10, cells[0][1] * 20 + 10)
                    w.settle(3)
                from screens.combat.cbinput import SHIFT as _SH
                _s = _SH.get(int(u["size_class"]), 20)
                pt = cam.to_window(cells[0][0] * 20 + _s + 10,
                                   cells[0][1] * 20 + _s + 10)
                w.results.append({"gesture": "dbg_move", "unit": cur,
                    "cell": cells[0], "pt": pt, "ml": u["movement_left"],
                    "legal": cb.legal(c["legal"], *cells[0]),
                    "shows": cam.shows(cells[0][0] * 20 + 10, cells[0][1] * 20 + 10, 0.05),
                    "n_cells": len(cells), "me_turn": w.own_turn(),
                    "sent": str(w.scr._sent)[:80]})
                w.gesture("move", *pt)
        if w.own_turn():
            c = w.c
            u = c["units"][c["cur_ship"]]
            fx, fy = (u["x"] + 4) * 20 + 10, (u["y"] - 2) * 20 + 10
            if not w.scr._cam.shows(fx, fy, 0.05):
                w.scr._cam.centre_on(u["x"] * 20 + 10, u["y"] * 20 + 10)
                w.settle(3)             # panned back, as a player would
            w.gesture("face", *w.cell_point(u["x"] + 4, u["y"] - 2), button=3)
        if w.own_turn():
            r = w.scr._panel.rects.get("done")
            if r is not None:
                w.run.hd_click(*r.center)
                w.watch(20)
                w.results.append({"gesture": "done"})


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    ap.add_argument("--turns", type=int, default=8)
    a = ap.parse_args(argv)
    held = testsave.check()
    if held is None:
        sys.exit(f"SAVE{testsave.TEST_SLOT}.GAM holds no indexed test save "
                 f"(`tools/testsave.py import NAME`)")
    flash_walk.SLOT = testsave.TEST_SLOT
    flash_walk.FOLDER = os.environ.get("ORIONLAYER_EVIDENCE_FOLDER",
                                       "work_order_199")
    before = flash_walk.hashes()
    w = Accept(a.tag)
    out = {"slot": testsave.TEST_SLOT, "test_save": held}
    try:
        w.run.wait_for(lambda st: st.current_screen >= 0, seconds=30)
        w.settle(30)
        out["loaded"] = w.load() if w.st.current_screen == 10 else True
        out["battle"] = w.turn() and w.attack_from_hd_popup()
        if out["battle"]:
            turn_loop(w, a.turns)
            # ASTRA: the battle log after the fight so far
            lw = w.scr._logwin
            if not lw.open:
                lw.toggle()
            w.settle(8)
            w.run.capture("log_open")
            import json as _j
            rows = [dict(x) for x in getattr(w.scr._log, "lines", [])][:400]
            out["log_lines"] = len(rows)
            out["log_kinds"] = sorted({str(r.get("kind")) for r in rows})
            out["log_chances"] = [r.get("chance") for r in rows if r.get("chance") is not None][:20]
            for key in ("boarding", "losses", "shots"):
                lw.filters[key] = False
                w.settle(3)
                w.run.capture("log_no_" + key)
                lw.filters[key] = True
            lw.filters["chance"] = False
            w.settle(3)
            w.run.capture("log_no_chance")
            lw.filters["chance"] = True
    finally:
        out["results"] = w.results
        out["played"] = w.seen
        out["mid_captures"] = w.mid
        closed = flash_walk.close(w.run, before)
        w.save({"result": out, **closed})
        with open(os.path.join(w.run.dir, "cmev.json"), "w") as fh:
            json.dump(w.cmev, fh, indent=0)
        with open(os.path.join(w.run.dir, "accept.json"), "w") as fh:
            json.dump(out, fh, indent=1, default=str)
        print(json.dumps({k: v for k, v in out.items()
                          if k not in ("results", "mid_captures")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
