"""Track physical key ownership separately from currently active game inputs."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PressResult:
    swallowed: bool
    started: bool = False


class InputState:
    """Caller serializes access. A captured down owns its up, even across focus loss."""

    def __init__(self):
        self._owned: set[str] = set()
        self._active: set[str] = set()
        self._passed: set[str] = set()
        self._pulses: dict[str, float] = {}

    def press(self, name: str, down: bool, *, accept: bool) -> PressResult:
        if not down:
            owned = name in self._owned
            self._owned.discard(name)
            self._active.discard(name)
            self._passed.discard(name)
            return PressResult(owned)
        if name in self._owned:
            return PressResult(True)
        if name in self._passed:
            return PressResult(False)
        if not accept:
            self._passed.add(name)
            return PressResult(False)
        self._owned.add(name)
        self._active.add(name)
        return PressResult(True, True)

    def pulse(self, name: str, now: float, duration: float, *, accept: bool) -> bool:
        if not accept:
            return False
        self._pulses[name] = now + duration
        return True

    def held(self) -> frozenset[str]:
        return frozenset(self._active)

    def active(self, now: float) -> frozenset[str]:
        for name, deadline in tuple(self._pulses.items()):
            if deadline <= now:
                del self._pulses[name]
        return frozenset(self._active | self._pulses.keys())

    def release_game_inputs(self) -> None:
        self._active.clear()
        self._pulses.clear()
