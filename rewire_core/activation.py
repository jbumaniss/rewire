"""Window-scoped activation policy, independent of Win32 and input hooks."""
from dataclasses import dataclass


@dataclass(frozen=True)
class WindowIdentity:
    hwnd: int
    pid: int


class WindowActivation:
    """Bind on a rising hotkey edge; never activate another foreground window."""

    def __init__(self, own_pid: int):
        self.own_pid = own_pid
        self.target: WindowIdentity | None = None
        self._pressed = False

    @property
    def armed(self) -> bool:
        return self.target is not None

    def disarm(self):
        self.target = None

    def update(self, pressed: bool, foreground: WindowIdentity | None) -> bool:
        if pressed and not self._pressed:
            if self.armed:
                self.disarm()
            elif foreground and foreground.pid != self.own_pid:
                self.target = foreground
        self._pressed = pressed
        return self.matches(foreground)

    def matches(self, foreground: WindowIdentity | None) -> bool:
        return self.target is not None and self.target == foreground
