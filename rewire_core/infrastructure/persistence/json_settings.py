"""Atomic JSON persistence and non-destructive invalid-file recovery."""
import json
import os
from pathlib import Path
import shutil
import tempfile
from uuid import uuid4

from ...domain.settings import Settings, UnsupportedSettingsVersion


class JsonSettingsRepository:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def load(self) -> Settings:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return Settings.from_dict(raw)
        except FileNotFoundError:
            return Settings()
        except UnsupportedSettingsVersion:
            raise
        except (ValueError, UnicodeError):
            backup = self.path.with_name(f"{self.path.name}.{uuid4().hex}.broken")
            shutil.copy2(self.path, backup)
            return Settings()

    def save(self, settings: Settings) -> None:
        # Never truncate the existing file before the new snapshot is complete.
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent,
                prefix=f"{self.path.name}.", suffix=".tmp", delete=False
            ) as temp:
                temp_path = Path(temp.name)
                json.dump(settings.to_dict(), temp, indent=2, allow_nan=False)
                temp.write("\n")
            os.replace(temp_path, self.path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
