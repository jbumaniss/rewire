"""Immutable, console-independent controller output."""
from dataclasses import dataclass
from math import isfinite

from ..mappings import BUTTON_TARGETS


TRIGGER_THRESHOLD = 0.08
STICK_DISPLAY_THRESHOLD = 0.3


def _bounded(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value)) if isfinite(value) else 0.0


@dataclass(frozen=True, slots=True)
class ControllerState:
    """Normalized axes: positive x right, positive y up. Triggers range 0..1."""

    buttons: frozenset[str] = frozenset()
    lx: float = 0.0
    ly: float = 0.0
    rx: float = 0.0
    ry: float = 0.0
    lt: float = 0.0
    rt: float = 0.0

    def __post_init__(self):
        object.__setattr__(self, "buttons", frozenset(self.buttons) & BUTTON_TARGETS)
        for name in ("lx", "ly", "rx", "ry"):
            object.__setattr__(self, name, _bounded(getattr(self, name), -1.0, 1.0))
        for name in ("lt", "rt"):
            value = _bounded(getattr(self, name), 0.0, 1.0)
            object.__setattr__(self, name, value if value > TRIGGER_THRESHOLD else 0.0)

    @property
    def left_stick(self) -> tuple[float, float]:
        return self.lx, self.ly

    @property
    def right_stick(self) -> tuple[float, float]:
        return self.rx, self.ry

    @property
    def active_indicators(self) -> frozenset[str]:
        indicators = set(self.buttons)
        for name, active in (
            ("L2", self.lt > 0),
            ("R2", self.rt > 0),
            ("LS_UP", self.ly > STICK_DISPLAY_THRESHOLD),
            ("LS_DOWN", self.ly < -STICK_DISPLAY_THRESHOLD),
            ("LS_LEFT", self.lx < -STICK_DISPLAY_THRESHOLD),
            ("LS_RIGHT", self.lx > STICK_DISPLAY_THRESHOLD),
        ):
            if active:
                indicators.add(name)
        return frozenset(indicators)
