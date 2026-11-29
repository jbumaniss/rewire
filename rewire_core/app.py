"""Application composition and lifecycle."""
import logging
import threading

from .config import load_cfg
from .controllers import ControllerSession
from .engine import Engine
from .input_hooks import input_thread
from .infrastructure.controllers import create_output
from .ui import App, apply_console, ask_console
from .win32 import u32


def main():
    cfg = load_cfg()
    if cfg.get("console") not in ("ps", "xbox") and not ask_console(cfg):
        return
    apply_console(cfg["console"])
    output = create_output(cfg["console"])
    eng = Engine(cfg, output)
    if not eng.xbox and cfg["physical_controller"]:
        try:
            output.set_rumble_handler(eng.real.set_rumble)
        except Exception:
            logging.getLogger(__name__).exception("Physical-controller rumble unavailable")
    controllers = ControllerSession(eng)
    ready = []
    out = threading.Thread(target=eng.loop, daemon=True)
    try:
        controllers.start()
        threading.Thread(target=input_thread, args=(eng, ready), daemon=True).start()
        out.start()
        threading.Thread(target=eng.watch_card, daemon=True).start()
        threading.Thread(target=eng.watch_puppet, daemon=True).start()
        if eng.cfg.get("auto_switch"):
            threading.Thread(target=eng.watch, daemon=True).start()
        App(eng).root.mainloop()
    finally:
        eng.running = False
        eng.wake.set()
        if out.is_alive():
            out.join(timeout=1)
        if eng.eyes_proc:
            eng.eyes_proc.kill()
        controllers.stop()
        if ready:
            u32.PostThreadMessageW(ready[0], 0x12, 0, 0)
