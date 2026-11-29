"""Virtual gamepad mappings and optional physical-controller integration."""
import json
import os
import subprocess
import sys
import threading
import time

import vgamepad as vg

DS4B, DS4S, DPAD = vg.DS4_BUTTONS, vg.DS4_SPECIAL_BUTTONS, vg.DS4_DPAD_DIRECTIONS
BTN = {"CROSS": DS4B.DS4_BUTTON_CROSS, "CIRCLE": DS4B.DS4_BUTTON_CIRCLE,
       "SQUARE": DS4B.DS4_BUTTON_SQUARE, "TRIANGLE": DS4B.DS4_BUTTON_TRIANGLE,
       "L1": DS4B.DS4_BUTTON_SHOULDER_LEFT, "R1": DS4B.DS4_BUTTON_SHOULDER_RIGHT,
       "L3": DS4B.DS4_BUTTON_THUMB_LEFT, "R3": DS4B.DS4_BUTTON_THUMB_RIGHT,
       "OPTIONS": DS4B.DS4_BUTTON_OPTIONS, "SHARE": DS4B.DS4_BUTTON_SHARE}
SPECIAL = {"PS": DS4S.DS4_SPECIAL_BUTTON_PS, "TOUCHPAD": DS4S.DS4_SPECIAL_BUTTON_TOUCHPAD}
DPAD_DIR = {(0, 1): DPAD.DS4_BUTTON_DPAD_NORTH, (1, 1): DPAD.DS4_BUTTON_DPAD_NORTHEAST,
            (1, 0): DPAD.DS4_BUTTON_DPAD_EAST, (1, -1): DPAD.DS4_BUTTON_DPAD_SOUTHEAST,
            (0, -1): DPAD.DS4_BUTTON_DPAD_SOUTH, (-1, -1): DPAD.DS4_BUTTON_DPAD_SOUTHWEST,
            (-1, 0): DPAD.DS4_BUTTON_DPAD_WEST, (-1, 1): DPAD.DS4_BUTTON_DPAD_NORTHWEST,
            (0, 0): DPAD.DS4_BUTTON_DPAD_NONE}

XB = vg.XUSB_BUTTON
XBTN = {"CROSS": XB.XUSB_GAMEPAD_A, "CIRCLE": XB.XUSB_GAMEPAD_B, "SQUARE": XB.XUSB_GAMEPAD_X,
        "TRIANGLE": XB.XUSB_GAMEPAD_Y, "L1": XB.XUSB_GAMEPAD_LEFT_SHOULDER,
        "R1": XB.XUSB_GAMEPAD_RIGHT_SHOULDER, "L3": XB.XUSB_GAMEPAD_LEFT_THUMB,
        "R3": XB.XUSB_GAMEPAD_RIGHT_THUMB, "OPTIONS": XB.XUSB_GAMEPAD_START, "SHARE": XB.XUSB_GAMEPAD_BACK,
        "TOUCHPAD": XB.XUSB_GAMEPAD_BACK, "PS": XB.XUSB_GAMEPAD_GUIDE,
        "DUP": XB.XUSB_GAMEPAD_DPAD_UP, "DDOWN": XB.XUSB_GAMEPAD_DPAD_DOWN,
        "DLEFT": XB.XUSB_GAMEPAD_DPAD_LEFT, "DRIGHT": XB.XUSB_GAMEPAD_DPAD_RIGHT}
HIDHIDE = r"C:\Program Files\Nefarius Software Solutions\HidHide\x64\HidHideCLI.exe"
OUR_PAD_GUID = "4c050000c4050000"   # vendor 054C / product 05C4: the virtual DS4 Rewire creates


class Hider:
    """While Rewire runs, HidHide hides real game controllers from every other app, so the
    Remote Play app only sees Rewire's controller (which carries the real pad too).
    Cloaking is switched off again when Rewire closes; unhide.bat does the same by hand."""

    def __init__(self):
        self.ok = os.path.exists(HIDHIDE)
        self.active = False
        self.hidden = set()

    def cli(self, *args):
        try:
            return subprocess.run([HIDHIDE, *args], capture_output=True, text=True, timeout=10,
                                  creationflags=0x08000000).stdout
        except Exception:
            return ""

    def start(self):
        if not self.ok:
            return
        me = sys.executable
        self.scan(["--app-reg", me, "--cloak-on"])
        self.active = True

    def scan(self, extra=()):
        args = list(extra)
        try:
            groups = json.loads(self.cli("--dev-gaming") or "[]")
        except ValueError:
            groups = []
        for g in groups:
            for d in g.get("devices", []):
                path = d.get("deviceInstancePath", "")
                # virtual pads (ours) have no physical base container: never hide those
                if d.get("present") and d.get("gamingDevice") and d.get("baseContainerDeviceInstancePath") \
                        and path not in self.hidden:
                    args += ["--dev-hide", path]
                    self.hidden.add(path)
        if args:
            self.cli(*args)

    def stop(self):
        if self.ok and self.active:
            self.cli("--cloak-off")
            self.active = False


class RealPad(threading.Thread):
    """Reads the first real controller (DualSense, DS4, Xbox...) so its input is merged
    into Rewire's controller. Rumble from the game is passed back to it."""
    BUTTONS = {0: "CROSS", 1: "CIRCLE", 2: "SQUARE", 3: "TRIANGLE", 4: "SHARE", 5: "PS", 6: "OPTIONS",
               7: "L3", 8: "R3", 9: "L1", 10: "R1", 11: "DUP", 12: "DDOWN", 13: "DLEFT", 14: "DRIGHT",
               20: "TOUCHPAD"}

    def __init__(self, eng):
        super().__init__(daemon=True)
        self.eng = eng
        self.state = None        # latest reading, replaced whole (no lock needed)
        self.name = ""
        self.rumble = (0, 0)

    def run(self):
        os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
        os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"
        os.environ["SDL_JOYSTICK_HIDAPI_PS5_RUMBLE"] = "1"
        os.environ["SDL_JOYSTICK_HIDAPI_PS4_RUMBLE"] = "1"
        try:
            import pygame
            from pygame._sdl2 import controller
            pygame.display.init(); pygame.joystick.init(); controller.init()
        except Exception:
            return
        pad, next_scan, sent = None, 0.0, None
        while self.eng.running:
            try:
                pygame.event.pump()
                now = time.perf_counter()
                if (pad is None or not pad.attached()) and now >= next_scan:
                    pad, self.name, self.state = None, "", None
                    next_scan = now + 1.0
                    for i in range(pygame.joystick.get_count()):
                        if not controller.is_controller(i):
                            continue
                        if OUR_PAD_GUID in pygame.joystick.Joystick(i).get_guid():
                            continue
                        pad = controller.Controller(i)
                        self.name = controller.name_forindex(i) or "Controller"
                        break
                if pad is not None:
                    ax = lambda a: pad.get_axis(a) / 32767.0
                    btn = {t for b, t in self.BUTTONS.items() if pad.get_button(b)}
                    self.state = {"lx": ax(0), "ly": -ax(1), "rx": ax(2), "ry": -ax(3),
                                  "lt": max(0.0, ax(4)), "rt": max(0.0, ax(5)), "buttons": btn}
                    if self.rumble != sent:
                        lo, hi = self.rumble
                        if lo or hi:
                            pad.rumble(lo / 255.0, hi / 255.0, 2000)
                        else:
                            pad.stop_rumble()
                        sent = self.rumble
            except Exception:
                pad, self.state = None, None
            time.sleep(0.004)

class ControllerSession:
    """Own optional physical-controller resources for the application lifetime."""

    def __init__(self, engine):
        self.engine = engine
        self.hider = Hider()
        self.enabled = False
        self._stop = threading.Event()
        self._scanner = None

    def start(self):
        # The upstream real-pad filter recognizes only virtual DS4 devices.
        # Polling Xbox pads can read our own X360 output back as real input.
        if self.engine.xbox or not self.engine.cfg["physical_controller"]:
            return
        self.enabled = True
        if self.engine.cfg["hide_physical_controller"]:
            self.hider.start()
        self.engine.real.start()
        if self.hider.active:
            self._scanner = threading.Thread(target=self._rescan, daemon=True)
            self._scanner.start()

    def _rescan(self):
        while not self._stop.wait(3):
            self.hider.scan()

    def stop(self):
        self._stop.set()
        if self._scanner is not None:
            self._scanner.join()
        if self.enabled and self.engine.real.is_alive():
            self.engine.real.join(timeout=1)
        self.hider.stop()
