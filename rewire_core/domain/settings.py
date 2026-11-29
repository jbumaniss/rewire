"""Immutable settings and validation, independent of persistence and UI."""
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from math import isfinite
from types import MappingProxyType
from typing import Literal

from ..mappings import CONSOLE_TARGETS, DRIVE, FOOT, MOUSE_INPUTS, RESERVED, TARGETS, VK


Console = Literal["ps", "xbox"]
Layout = Mapping[str, tuple[str, ...]]
MODES = ("foot", "drive")
CFG_VERSION = 2
DEFAULT_TOGGLE = "F10"
DEFAULT_TARGETS = ("veyra_qml_ui.exe",)
MAX_WINDOW_MS = 60.0


def _number(value, default, minimum, maximum=None):
    try:
        if isinstance(value, bool):
            return default
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    if not isfinite(result) or result < minimum or (maximum is not None and result > maximum):
        return default
    return result


@dataclass(frozen=True, slots=True)
class AimSettings:
    sensitivity: float = 1.0
    anti_deadzone: float = 0.34
    curve: float = 1.0
    window_ms: float = 16.0
    invert_y: bool = False
    look_horizontal: float = 1.0
    look_vertical: float = 1.0
    aim_horizontal: float = 1.5
    aim_vertical: float = 1.5
    smoothing_ms: float = 6.0
    full_scale_cps: float = 12000.0

    def __post_init__(self):
        for name, minimum, maximum in (
            ("sensitivity", 0.05, 100.0),
            ("anti_deadzone", 0.0, 0.9),
            ("curve", 0.2, 5.0),
            ("window_ms", 1.0, MAX_WINDOW_MS),
            ("look_horizontal", 0.1, 10.0),
            ("look_vertical", 0.1, 10.0),
            ("aim_horizontal", 0.1, 10.0),
            ("aim_vertical", 0.1, 10.0),
            ("smoothing_ms", 0.0, 100.0),
            ("full_scale_cps", 100.0, 100000.0),
        ):
            default = type(self).__dataclass_fields__[name].default
            object.__setattr__(self, name, _number(getattr(self, name), default, minimum, maximum))
        if not isinstance(self.invert_y, bool):
            object.__setattr__(self, "invert_y", False)

    @classmethod
    def from_dict(cls, raw):
        if not isinstance(raw, dict):
            return cls()
        return cls(**{name: raw[name] for name in cls.__dataclass_fields__ if name in raw})


def default_layout(mode: str) -> dict[str, tuple[str, ...]]:
    if mode not in MODES:
        raise ValueError(f"Unknown layout: {mode}")
    layout = {key: tuple(values) for key, values in (FOOT if mode == "foot" else DRIVE).items()}
    layout.setdefault("V", ("L3", "R3"))
    return layout


def clean_layout(raw, toggle_key: str) -> dict[str, tuple[str, ...]]:
    if not isinstance(raw, Mapping):
        raise ValueError("Layout must be a mapping")
    result = {}
    for key, values in raw.items():
        if key not in VK and key not in MOUSE_INPUTS:
            continue
        if key in RESERVED or key == toggle_key:
            continue
        if isinstance(values, str):
            values = (values,)
        if not isinstance(values, (tuple, list)):
            continue
        valid = tuple(dict.fromkeys(t for t in values if isinstance(t, str) and t in TARGETS))
        if valid:
            result[key] = valid
    return result


def _valid_window(raw):
    if isinstance(raw, (list, tuple)) and len(raw) == 4 and all(type(v) is int for v in raw):
        if raw[2] > 0 and raw[3] > 0:
            return tuple(raw)
    return None


@dataclass(frozen=True, slots=True)
class Settings:
    console: Console | None = None
    toggle_key: str = DEFAULT_TOGGLE
    physical_controller: bool = False
    hide_physical_controller: bool = False
    targets: tuple[str, ...] = DEFAULT_TARGETS
    layouts: Mapping[str, Layout] = field(default_factory=lambda: {
        mode: default_layout(mode) for mode in MODES
    })
    aim: AimSettings = field(default_factory=AimSettings)
    window: tuple[int, int, int, int] | None = None
    auto_switch: bool = False  # legacy field, experimental AI is offline only
    vehicle_detection: bool = True

    def __post_init__(self):
        if self.console not in (None, "ps", "xbox"):
            raise ValueError("Unknown console")
        if not isinstance(self.toggle_key, str) or self.toggle_key not in VK or self.toggle_key == "LAlt":
            raise ValueError("Invalid activation key")
        if not isinstance(self.aim, AimSettings):
            raise TypeError("Expected AimSettings")
        frozen = {
            mode: MappingProxyType(clean_layout(self.layouts.get(mode, default_layout(mode)), self.toggle_key))
            for mode in MODES
        }
        object.__setattr__(self, "layouts", MappingProxyType(frozen))
        targets = self.targets if isinstance(self.targets, (list, tuple)) else ()
        valid_targets = tuple(dict.fromkeys(t.lower() for t in targets if isinstance(t, str) and t))
        object.__setattr__(self, "targets", valid_targets or DEFAULT_TARGETS)
        for name in ("physical_controller", "hide_physical_controller", "auto_switch"):
            object.__setattr__(self, name, getattr(self, name) is True)
        object.__setattr__(self, "vehicle_detection", self.vehicle_detection is not False)
        object.__setattr__(self, "window", _valid_window(self.window))

    def with_console(self, console: Console) -> "Settings":
        if console not in CONSOLE_TARGETS:
            raise ValueError("Unknown console")
        return replace(self, console=console, targets=tuple(sorted(set(self.targets) | set(CONSOLE_TARGETS[console]))))

    def with_layout(self, mode: str, layout: Layout) -> "Settings":
        if mode not in MODES:
            raise ValueError(f"Unknown layout: {mode}")
        return replace(self, layouts={**self.layouts, mode: layout})

    def with_aim(self, key: str, value: float | bool) -> "Settings":
        if key not in AimSettings.__dataclass_fields__:
            raise ValueError(f"Unknown aim setting: {key}")
        return replace(self, aim=replace(self.aim, **{key: value}))

    @classmethod
    def from_dict(cls, raw):
        if not isinstance(raw, dict):
            raise ValueError("Settings must be a JSON object")
        version = raw.get("version")
        if type(version) is int and version > CFG_VERSION:
            raise UnsupportedSettingsVersion(version)
        toggle = raw.get("toggle_key", DEFAULT_TOGGLE)
        if not isinstance(toggle, str) or toggle not in VK or toggle == "LAlt":
            toggle = DEFAULT_TOGGLE
        console = raw.get("console")
        if console not in ("ps", "xbox"):
            # Old version-2 files without a console used PlayStation.
            # A new file without a console must still show the console picker.
            console = "ps" if version == CFG_VERSION and "console" not in raw else None
        targets = raw.get("targets")
        if not isinstance(targets, list) or not targets or not all(isinstance(t, str) and t for t in targets):
            targets = list(DEFAULT_TARGETS)
        layouts = raw.get("layouts")
        if not isinstance(layouts, dict):
            layouts = {}
        clean = {}
        for mode in MODES:
            source = layouts.get(mode, default_layout(mode))
            if not isinstance(source, dict):
                source = default_layout(mode)
            clean[mode] = clean_layout(source, toggle)
        return cls(
            console=console, toggle_key=toggle,
            physical_controller=raw.get("physical_controller") is True,
            hide_physical_controller=raw.get("hide_physical_controller") is True,
            targets=tuple(dict.fromkeys(t.lower() for t in targets)),
            layouts=clean, aim=AimSettings.from_dict(raw.get("aim")),
            window=_valid_window(raw.get("window")), auto_switch=raw.get("auto_switch") is True,
            vehicle_detection=raw.get("vehicle_detection") is not False,
        )

    def to_dict(self):
        from dataclasses import asdict
        return {
            "version": CFG_VERSION,
            "console": self.console,
            "toggle_key": self.toggle_key,
            "physical_controller": self.physical_controller,
            "hide_physical_controller": self.hide_physical_controller,
            "targets": list(self.targets),
            "layouts": {mode: {key: list(values) for key, values in layout.items()}
                        for mode, layout in self.layouts.items()},
            "aim": {**asdict(self.aim), "ramp_ms": 0.0},
            "window": list(self.window) if self.window is not None else None,
            "auto_switch": self.auto_switch,
            "vehicle_detection": self.vehicle_detection,
        }


class UnsupportedSettingsVersion(ValueError):
    """A newer settings file must not be overwritten by an older application."""
