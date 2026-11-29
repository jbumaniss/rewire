"""Rewire desktop entry point and packaging smoke check."""
import sys


def main():
    if "--self-test" in sys.argv:
        try:
            import importlib.util
            from pathlib import Path
            import rewire_core.app
            spec = importlib.util.find_spec("vgamepad")
            if spec is None or not spec.origin:
                raise RuntimeError("Missing vgamepad")
            root = Path(spec.origin).parent
            if not (root / "win" / "vigem" / "client" / "x64" / "ViGEmClient.dll").is_file():
                raise RuntimeError("Missing 64-bit ViGEmClient.dll")
        except Exception:
            return 1
        return 0
    from rewire_core.app import main as run
    try:
        run()
    except Exception as exc:
        import logging
        from tkinter import messagebox
        logging.getLogger(__name__).exception("Rewire startup failed")
        messagebox.showerror("Rewire", str(exc))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
