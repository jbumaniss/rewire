"""Persistent settings and repository-relative application paths."""
import json
import os

from .mappings import VK, MOUSE_INPUTS, RESERVED, TARGETS, FOOT, DRIVE

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRY_POINT = os.path.join(HERE, "rewire.pyw")
CFG_PATH = os.path.join(HERE, "config.json")
CFG_VERSION = 2

DEFAULTS = {
    "version": CFG_VERSION,
    "toggle_key": "F10",
    "physical_controller": False,
    "hide_physical_controller": False,
    # Remote Play apps Rewire drives. Add yours (e.g. chiaki-ng) by its .exe name.
    "targets": ["veyra_qml_ui.exe"],
    "layouts": {"foot": FOOT, "drive": DRIVE},
    # window_ms = one game frame: 16 for a 60 fps game, 33 for 30 fps
    "aim": {"sensitivity": 1.0, "anti_deadzone": 0.34, "curve": 1.0,
            "window_ms": 16.0, "ramp_ms": 0.0, "invert_y": False},
}
def _clean_layout(lay):
    out = {}
    if isinstance(lay, dict):
        for k, v in lay.items():
            if (k in VK or k in MOUSE_INPUTS) and k not in RESERVED:
                v = v if isinstance(v, list) else [v]
                v = [t for t in v if t in TARGETS]
                if v:
                    out[k] = v
    return out


def load_cfg():
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        with open(CFG_PATH, encoding="utf-8") as f:
            user = json.load(f)
        for key in ("physical_controller", "hide_physical_controller"):
            if isinstance(user.get(key), bool):
                cfg[key] = user[key]
        if isinstance(user.get("aim"), dict):
            cfg["aim"].update(user["aim"])
        if user.get("version") == CFG_VERSION:
            if user.get("toggle_key") in VK:
                cfg["toggle_key"] = user["toggle_key"]
            win = user.get("window")
            if isinstance(win, list) and len(win) == 4 and all(isinstance(v, int) for v in win):
                cfg["window"] = win
            # older configs were all PlayStation: don't ask those people again
            cfg["console"] = user["console"] if user.get("console") in ("ps", "xbox") else "ps"
            t = user.get("targets")
            if isinstance(t, list) and t and all(isinstance(x, str) for x in t):
                cfg["targets"] = [x.lower() for x in t]
            lays = user.get("layouts", {})
            for m in ("foot", "drive"):
                if m in lays:
                    cfg["layouts"][m] = _clean_layout(lays[m])
    except FileNotFoundError:
        pass
    except (ValueError, AttributeError, TypeError):
        try:
            os.replace(CFG_PATH, CFG_PATH + ".broken")
        except OSError:
            pass
    for m in ("foot", "drive"):          # special ability on V unless V is taken or it's bound already
        lay = cfg["layouts"][m]
        if "V" not in lay and not any("L3" in v and "R3" in v for v in lay.values()):
            lay["V"] = ["L3", "R3"]
    a = cfg["aim"]
    a["ramp_ms"] = 0.0   # the turn-boost aim felt like the mouse moved on its own (11-20): always classic
    for k, v in DEFAULTS["aim"].items():
        try:
            a[k] = bool(a[k]) if isinstance(v, bool) else float(a[k])
        except (KeyError, TypeError, ValueError):
            a[k] = v
    save_cfg(cfg)
    return cfg


def save_cfg(cfg):
    tmp = CFG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    os.replace(tmp, CFG_PATH)

