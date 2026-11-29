"""Narrow output port implemented by virtual controllers or test doubles."""
from typing import Protocol

from ..domain.controller_state import ControllerState


class ControllerOutput(Protocol):
    def send(self, state: ControllerState) -> None:
        """Publish one complete controller report."""
        ...
