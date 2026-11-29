"""Repository-relative application paths (no settings state)."""
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRY_POINT = os.path.join(HERE, "rewire.pyw")
CFG_PATH = os.path.join(HERE, "config.json")
