# Astra: engine change "hit chance" for the battle log

Status: ported 21 December 2026 as open fix 136 (work order 447): committed on
`~/orion2re` branch `orionlayer` (`18664875`), bundled, patch `doc/ext_hit_chance.patch`.
The formula below was corrected in the port (Random is 1..100); see the fix list.
Not on the fork yet (Data's release).

## What it does

The engine reports the chance (percent) that a volley's shots hit, as a new
battle event, just before the volley's `CEV_BEAM_SHOT` events. The battle log
shows it next to each shot (the "Hit Chance" part of the video tour).

- Event: `CEV_HIT_CHANCE = 26`, fields: source, target, weapon, chance
  (0-100), range, shots in the volley, target kind (0 ship, else missile).
- Computed from values the engine already has (`range_modifier`, `hit_chance`,
  the always-hits weapon flag, the Displacement Device's miss percent). It
  draws **no** random number and changes nothing in the game.
- Everything sits behind `#ifdef ORION2RE_EXT`.
- Source reference: `cmbtfire.cpp` (the shot loop it precedes, roll 96-99
  always hits; otherwise a hit when roll + hit_chance reaches range_modifier).
  The formula was copied from that loop, not measured separately.
  UNVERIFIED against a live battle beyond what the battle log shows.

## Files

| What | Where |
|---|---|
| Patch (2 files: `src/ext/ext_api.h`, `src/game/cmbtfire.cpp`) | `doc/ext_hit_chance.patch` (open fix 136) |
| Applies to | orion2re `orionlayer` at `823a4f09` (v2.0.3 merge); `git apply --check` passes |
| Engine source it was built from | `~/claude/scratch/hitchance/orion2re/` (working copy, uncommitted, vendors copied from `~/orion2re`) |
| Binary built from it | `~/claude/astra/MOO2-Astra/orion2re` (md5 `27dc212bf94a29d97cc9e87dc290b233`, built 20 Dec 2026 19:15, identical to `~/claude/scratch/hitchance/orion2re/out/build/Linux/linux-release/orion2re`) |
| Client side | `core/combatblocks.py` (event 26 `hit_chance`), `screens/combat/cblog.py` (the log keeps the chance per source/target/weapon and puts it on the next beam shot) |

## What is different from the main OrionLayer tree

- The main tree (`~/orionlayerv3`) has neither the client entry for event 26
  nor a patch for it, and its engine (`/home/data/Master of Orion 2/orion2re`,
  15 Dec 2026, md5 `337a0d4c...`) does not send it.
- A client without the engine change simply never receives event 26, so the
  log shows no chance. A client with it and an engine without it works as
  before.

## Open points

1. **Number clash.** Settled: the markers say open fix 136.
   `orion2re_open_fixes.md` is the galactic council on the wire. The next free
   number there is 136. Rename the markers when the fix is ported.
2. **Not in the fix list**, no bundle, no commit: the only copy of the source
   edit is the scratch working copy and the patch file above.
3. Nothing in this folder's smoke suite checks the event yet.
4. Release question: the log's chance column needs this engine change. A
   public orion2re build does not have it.
