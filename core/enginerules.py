"""The engine's rule mods, chosen in the launcher — work order 457.

HD EXTENSION launcher. orion2re picks its mod with an `enable <id>;` line in
`data/orion2re.cfg` of the game folder. THAT FILE IS THE PLAYER'S AND IS NOT
WRITTEN: for a choice, a copy of it is written beside it (`RULES_CFG`) with
the mod lines replaced by the one chosen, and the engine is started with
`-config` naming the copy (startup_options.cpp "config"). With no choice the
engine starts as it always did.
"""
import os
import re

RULES_KEY = "engine_rules"
#: The mods of the MOD SELECTION block in the engine's own orion2re.cfg that a
#: single player can start. `improved-mp` is left out: a new game with it ends
#: the engine at its check of the changed galaxy ("new_game.postprocess
#: produced invalid construction state", live with 2, 5 and 8 players, work
#: order 457; the cause is in open fix 137).
RULES = ("basic", "improved", "ice", "ice-x", "vdc-gm3")
#: Their tech tree is another: the HD research lists hand over to the
#: original's picture there (live, work order 457).
OWN_TREE = ("ice", "ice-x", "vdc-gm3")
#: Every mod line a choice replaces.
_REPLACED = RULES + ("improved-mp",)
CFG, RULES_CFG = "orion2re.cfg", "orionlayer_rules.cfg"
#: play.py -> engine_start / winlaunch: the config the engine is to read.
ENV = "ORIONLAYER_ENGINE_CONFIG"
_LINE = re.compile(
    r"^[ \t]*enable[ \t]+(?:%s|v150i?(?:-mp)?)[ \t]*;.*$"
    % "|".join(re.escape(r) for r in sorted(_REPLACED, key=len, reverse=True)),
    re.M)


def _data(game_dir):
    """The engine's own folder, `data`: not the original's DATA, which can
    lie beside it (`paths.problems` names it the same way)."""
    return os.path.join(game_dir, "data")


def available(game_dir):
    """The mods the engine's data in the game folder holds, in `RULES`
    order; [] without a config to copy."""
    data = _data(game_dir)
    if not os.path.isfile(os.path.join(data, CFG)):
        return []
    mods = os.path.join(data, "mods")
    return [r for r in RULES
            if os.path.isfile(os.path.join(mods, r + ".zip"))
            or os.path.isdir(os.path.join(mods, r))]


def compose(text, rule):
    """The player's config with `rule` as its one mod: in the place of the
    first mod line, so that the player's own lines after it still override;
    at the top when there is none."""
    line = f"enable {rule};"
    first = _LINE.search(text)
    if first is None:
        return line + "\n" + text
    rest = _LINE.sub("# (replaced by the OrionLayer launcher)",
                     text[first.end():])
    return text[:first.start()] + line + rest


def prepare(game_dir, rule):
    """The config name to start the engine with, or "" for the player's own.
    Raises OSError when the copy cannot be written."""
    data = _data(game_dir)
    copy = os.path.join(data, RULES_CFG)
    if rule not in available(game_dir):
        if os.path.isfile(copy):
            os.remove(copy)
        return ""
    with open(os.path.join(data, CFG), encoding="utf-8",
              errors="surrogateescape") as f:
        text = f.read()
    with open(copy, "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(compose(text, rule))
    return RULES_CFG


def launch_args(prefix="-", environ=None):
    """The engine's arguments for the start play.py prepared."""
    name = (os.environ if environ is None else environ).get(ENV, "")
    return [f"{prefix}config", name] if name == RULES_CFG else []
