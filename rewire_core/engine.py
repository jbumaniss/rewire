"""Runtime coordinator for input, focus, gamepad output and game layout."""
import ctypes
import ctypes.wintypes as wt
import logging
import math
import os
import sys
import threading
import time
import traceback

from .application.controller_output import ControllerOutput
from .application.diagnostics import TimingMetrics
from .domain.controller_state import ControllerState
from .domain.settings import Settings
from .domain.input_state import InputState
from .detection.service import DetectionTarget
from .activation import WindowActivation
from .aim import Aim
from .config import HERE
from .controllers import RealPad
from .mappings import VK, VK_NAME
from .win32 import u32, foreground_window, key_pressed, hide_point

class Engine:
    def __init__(self, settings: Settings, output: ControllerOutput):
        self.settings = settings
        self.xbox = settings.console == "xbox"
        self.output = output
        self.real = RealPad(self)
        self.lock = threading.Lock()
        self.activation = WindowActivation(os.getpid())
        self.live = False          # derived from the selected window
        self.mode = "foot"
        self.inputs = InputState()
        self.capture_failed = threading.Event()
        self.aim = Aim()
        self.metrics = TimingMetrics()
        self.steer = 0.0
        self.eyes = False
        self.detection_generation = 0
        self.eyes_hold = 0.0
        self.hwnd = None
        self.controller_state = ControllerState()
        self.combo_t = 0.0         # when a both-sticks key (V) went down: let go of L3/R3 first, then press both together
        self.wake = threading.Event()   # input arrived: send it now, don't wait for the next tick
        self.error = False
        self.running = True
        self.rebuild_maps()

    @property
    def armed(self):
        return self.activation.armed

    def rebuild_maps(self):
        self.toggle_vk = VK[self.settings.toggle_key]
        lays = self.settings.layouts
        self.bound = set(lays["foot"]) | set(lays["drive"])

    def apply_settings(self, settings: Settings):
        with self.lock:
            if self.settings.vehicle_detection != settings.vehicle_detection:
                self.detection_generation += 1
                self.eyes = False
            self.settings = settings
            self.rebuild_maps()

    def layout(self):
        return self.settings.layouts[self.mode]

    def flip_mode(self):
        self.mode = "drive" if self.mode == "foot" else "foot"
        self.eyes_hold = time.perf_counter() + 2.5
        self.detection_generation += 1

    def detection_target(self):
        with self.lock:
            if not (self.live and self.hwnd and self.settings.vehicle_detection):
                return None
            return DetectionTarget(self.hwnd, self.detection_generation)

    def _matches_detection(self, target):
        return (self.live and self.settings.vehicle_detection and self.hwnd == target.hwnd
                and self.detection_generation == target.generation)

    def detection_availability(self, target, available):
        with self.lock:
            if self._matches_detection(target):
                self.eyes = available

    def vehicle_detected(self, target):
        with self.lock:
            if (self._matches_detection(target) and self.mode == "foot"
                    and time.perf_counter() >= self.eyes_hold):
                self.mode = "drive"
                self.wake.set()

    # -- hook thread. Only swallow an "up" whose "down" we swallowed,
    # so nothing is ever left half-pressed in Veyra or Windows.
    def _press(self, name, down, pulse=False, allow_unbound=False, passthrough=False):
        with self.lock:
            accept = (self.live and not passthrough and not self.capture_failed.is_set()
                      and (allow_unbound or name in self.bound))
            now = time.perf_counter()
            if pulse:
                if not self.inputs.pulse(name, now, 0.07, accept=accept):
                    return False
                if "MODE" in self.layout().get(name, ()):
                    self.flip_mode()
                self.wake.set()
                return True
            result = self.inputs.press(name, down, accept=accept)
            if result.started:
                targets = self.layout().get(name, ())
                if "L3" in targets and "R3" in targets:
                    self.combo_t = now
                if "MODE" in targets and (self.mode == "drive" or not self.eyes or len(targets) == 1):
                    self.flip_mode()
            if result.swallowed:
                self.wake.set()
            return result.swallowed

    def held_inputs(self):
        with self.lock:
            return self.inputs.held()

    def on_capture_failure(self, exc: Exception):
        self.capture_failed.set()
        self.wake.set()
        logging.getLogger(__name__).error("Input capture failed", exc_info=exc)

    def on_key(self, vk, down, alt):
        if self.capture_failed.is_set():
            return False
        if vk == self.toggle_vk:
            # Independent polling works even when the streaming client consumes the hotkey.
            return False
        name = VK_NAME.get(vk)
        # Preserve ownership while keeping new Alt shortcuts in Windows.
        return self._press(name, down, passthrough=alt) if name else False

    def on_mouse(self, name, down):
        if name.startswith("Wheel"):
            return self._press(name, True, pulse=True)
        return self._press(name, down, allow_unbound=True)

    def on_raw(self, dx, dy):
        now = time.perf_counter()
        with self.lock:
            if self.live and not self.capture_failed.is_set():
                self.aim.feed(now, dx, dy)
                self.metrics.input(now)
        self.wake.set()

    # -- output loop
    def release_all(self):
        with self.lock:
            self.inputs.release_game_inputs()
            self.aim.reset()
            self.steer = 0.0
            self.metrics.reset_pending()
            self.combo_t = 0.0
        self.publish(ControllerState())

    def set_live(self, on):
        with self.lock:
            self.live = on
            self.detection_generation += 1
            self.eyes = False
        if not on:
            self.release_all()

    def loop(self):
        ctypes.windll.winmm.timeBeginPeriod(1)
        sys.setswitchinterval(0.0005)   # the window's redraws may not hold this thread up for 5 ms
        last = time.perf_counter()
        next_fg = 0.0
        clip = None
        try:
            while self.running:
                now = time.perf_counter()
                try:
                    current = foreground_window()
                    if self.capture_failed.is_set():
                        self.activation.disarm()
                        self.error = True
                        want = False
                    else:
                        want = self.activation.update(key_pressed(self.toggle_vk), current)
                    hwnd = current.hwnd if want else None
                    self.hwnd = hwnd
                    changed = want != self.live
                    if changed:
                        self.set_live(want)
                    if changed or now >= next_fg:
                        next_fg = now + 0.05
                        if self.live:
                            r = wt.RECT()
                            if not u32.GetWindowRect(hwnd, ctypes.byref(r)):
                                self.activation.disarm()
                                self.set_live(False)
                                self.hwnd = None
                            else:
                                cx, cy = hide_point(hwnd, r)
                                clip = wt.RECT(cx, cy, cx + 1, cy + 1)
                                if not u32.ClipCursor(ctypes.byref(clip)):
                                    raise OSError(ctypes.get_last_error(), "ClipCursor failed")
                        if not self.live and clip is not None:
                            u32.ClipCursor(None)
                            clip = None
                    dt = max(now - last, 1e-4); last = now
                    self.tick(now, dt)   # always: the real controller passes through even when off
                except Exception:
                    # never keep swallowing input after an error: drop to OFF and log it
                    self.activation.disarm()
                    try:
                        self.set_live(False)
                    finally:
                        if clip is not None:
                            u32.ClipCursor(None); clip = None
                    with open(os.path.join(HERE, "errors.log"), "a", encoding="utf-8") as f:
                        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + traceback.format_exc())
                    self.error = True
                # sleep until input arrives (or 2 ms), but never spin faster than 1 kHz
                self.wake.wait(0.002)
                self.wake.clear()
                spare = 0.001 - (time.perf_counter() - now)
                if spare > 0:
                    time.sleep(spare)
        finally:
            self.activation.disarm()
            with self.lock:
                self.live = False
            if clip is not None:
                u32.ClipCursor(None)
            try:
                self.release_all()
            finally:
                ctypes.windll.winmm.timeEndPeriod(1)

    def tick(self, now, dt):
        with self.lock:
            a = self.settings.aim
            pending = self.metrics.take_pending()
            live = self.live
            active = self.inputs.active(now)
            lay = self.layout()
            targets = set()
            for n in active:
                targets.update(lay.get(n, ()))
            if now - self.combo_t < 0.05:
                targets -= {"L3", "R3"}   # V: both sticks up for a moment (Shift may be holding L3), then both down at once
            # left stick from keys, unit circle
            lx = ("LS_RIGHT" in targets) - ("LS_LEFT" in targets)
            ly = ("LS_UP" in targets) - ("LS_DOWN" in targets)
            m = math.hypot(lx, ly)
            if m:
                lx, ly = lx / m, ly / m
            if self.mode == "drive":
                # a key is all-or-nothing; ease the wheel over so A/D steer like a thumb, not a slam
                rate = (5.0 if lx and abs(lx) > abs(self.steer) or lx * self.steer < 0 else 9.0) * dt
                self.steer += max(-rate, min(rate, lx - self.steer))
                if lx and abs(self.steer) < 0.3:
                    self.steer = math.copysign(0.3, lx)    # skip the game's dead middle at once
                lx = self.steer
            else:
                self.steer = 0.0
            # Use the mapped aim action, not a hard-coded mouse button. Driving L2 is brake.
            aiming = self.mode == "foot" and "L2" in targets
            rx, mouse_y = self.aim.step(time.perf_counter(), dt, a, aiming=aiming) if live else (0.0, 0.0)
            ry = mouse_y if a.invert_y else -mouse_y
            lt = 1.0 if "L2" in targets else 0.0
            rt = 1.0 if "R2" in targets else 0.0
            real = self.real.state
            if real:
                targets |= real["buttons"]
                # keyboard + mouse always win; the pad's sticks only count when they're idle
                # (a resting thumb or worn stick must never fight WASD or the mouse)
                # while keys + mouse are on, the pad's sticks are ignored entirely: a worn stick that
                # rests off-centre made the camera "move on its own" (11-20). Off = pad works as normal.
                if not self.live:
                    if math.hypot(real["lx"], real["ly"]) > 0.15:
                        lx, ly = real["lx"], real["ly"]
                    if math.hypot(real["rx"], real["ry"]) > 0.15:
                        rx, ry = real["rx"], real["ry"]
                lt, rt = max(lt, real["lt"]), max(rt, real["rt"])
            state = ControllerState(
                buttons=frozenset(targets), lx=lx, ly=ly, rx=rx, ry=ry, lt=lt, rt=rt
            )
        self.publish(state)
        if live:
            self.metrics.report(time.perf_counter(), pending, dt)

    def publish(self, state: ControllerState) -> None:
        self.output.send(state)
        self.controller_state = state
