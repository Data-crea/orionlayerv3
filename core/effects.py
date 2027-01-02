"""The two switches of OrionLayer's own animation — HD EXTENSION
`battle_effects` and `colony_life` (Data, 2 January 2027).

The original has neither: its battle draws stored pictures, its colony
stands still. Both are on by default and switched in the OrionLayer
settings window (GRAPHICS), applied at once: every reader asks here at
draw time.

`ORIONLAYER_NO_FX=1` holds both off whatever the settings say. The smoke
suite sets it, because it measures the transcribed drawing; the checks of
the effects switch them on themselves.
"""
import os

#: settings key -> what it switches
KEYS = {"battle": "battle_effects", "colony": "colony_life"}
_on = {"battle": True, "colony": True}


def _held():
    return os.environ.get("ORIONLAYER_NO_FX") == "1"


def configure(user_settings):
    """Read both switches (`usersettings`: "on" or "off"; anything else is
    on, the default)."""
    for name, key in KEYS.items():
        _on[name] = user_settings.get(key) != "off"


def set_on(name, on):
    _on[name] = bool(on)


def battle():
    return _on["battle"] and not _held()


def colony():
    return _on["colony"] and not _held()
