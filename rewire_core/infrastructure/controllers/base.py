"""Shared report publication for vgamepad adapters."""
from abc import ABC, abstractmethod
from collections.abc import Callable

from ...domain.controller_state import ControllerState


class VGamepadOutput(ABC):
    def __init__(self, pad):
        self._pad = pad

    def send(self, state: ControllerState) -> None:
        self._pad.reset()
        self._write(state)
        self._pad.update()

    def close(self) -> None:
        pad = self._pad
        if pad is None:
            return
        try:
            pad.reset()
            pad.update()
        finally:
            self._pad = None
            self._rumble_callback = None

    @abstractmethod
    def _write(self, state: ControllerState) -> None:
        ...

    def set_rumble_handler(self, handler: Callable[[int, int], None]) -> None:
        def callback(client, target, large_motor, small_motor, lightbar_color, user_data):
            handler(large_motor, small_motor)

        self._rumble_callback = callback
        self._pad.register_notification(callback_function=callback)
