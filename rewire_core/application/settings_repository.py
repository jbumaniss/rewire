"""Persistence boundary for application settings."""
from typing import Protocol

from ..domain.settings import Settings


class SettingsRepository(Protocol):
    def load(self) -> Settings:
        ...

    def save(self, settings: Settings) -> None:
        ...
