"""Runtime paths for source and packaged Windows application."""
import os
from pathlib import Path
import sys

APP_NAME = "Rewire"


def data_directory(*, frozen=False, source_root=None, local_appdata=None):
    if frozen:
        root = Path(local_appdata) if local_appdata else Path.home() / "AppData" / "Local"
        return root / APP_NAME
    return Path(source_root) if source_root is not None else Path(__file__).resolve().parent.parent


def restart_command(*, frozen=False, executable=None, entry_point=None):
    executable = executable or sys.executable
    if frozen:
        return [str(executable)]
    return [str(executable), str(entry_point or ENTRY_POINT)]


FROZEN = bool(getattr(sys, "frozen", False))
HERE = str(data_directory(frozen=FROZEN, local_appdata=os.environ.get("LOCALAPPDATA")))
ENTRY_POINT = str(Path(__file__).resolve().parent.parent / "rewire.pyw")
CFG_PATH = str(Path(HERE) / "config.json")
