"""Runtime coordinator for input, focus, gamepad output and game layout."""
import ctypes
import ctypes.wintypes as wt
import json
import logging
import math
import os
import sys
import threading
import time
import traceback

from .application.controller_output import ControllerOutput
from .domain.controller_state import ControllerState
from .domain.settings import Settings
from .domain.input_state import InputState
from .detection.service import DetectionTarget
from .activation import WindowActivation
from .aim import Aim
from .config import HERE
from .controllers import RealPad
from .mappings import BUTTON_TARGETS, VK, VK_NAME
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
        self.seen = 0.0
        self.steer = 0.0
        self.eyes = False
        self.detection_generation = 0
        self.eyes_hold = 0.0
        self.hwnd = None
        self.controller_state = ControllerState()
        self.calib = None          # F9 test pattern: [(start, end, stick x)]
        self.swipe = None          # F8 swipe test: [(start, end, counts/s, ramp_ms)]
        self.puppet = None         # puppet.json: inputs Claude holds until a set time
        self.macro = None          # F7 first-person trick: [(start, end, button)]     # PS buttons pressed right now (for the controller drawing)
        self.combo_t = 0.0         # when a both-sticks key (V) went down: let go of L3/R3 first, then press both together
        self.wake = threading.Event()   # input arrived: send it now, don't wait for the next tick
        self.stat = [0, 0.0, 0.0, 0]    # mouse events, worst event->output delay, worst tick gap, ticks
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

    def watch_puppet(self):
        path, seen = os.path.join(HERE, "puppet.json"), 0.0
        while self.running:
            time.sleep(0.02)
            try:
                m = os.path.getmtime(path)
                if m != seen:
                    seen = m
                    with open(path, encoding="utf-8") as f:
                        self.puppet = json.load(f)
                    self.wake.set()
            except (OSError, ValueError):
                pass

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

    def start_first_person(self):
        """The GTA 6 first-person glitch, typed for you: phone up, then put it away with Circle
        while spamming the touchpad (set to Camera in Settings > Controller). Press again if the
        view changed when the phone closed: that means it missed."""
        now = time.perf_counter()
        steps = [(now, now + 0.15, "DUP")]          # phone up
        c = now + 1.0
        steps.append((c, c + 0.08, "CIRCLE"))       # put it away...
        t = c + 0.09                                # ...THEN spam the touchpad (Camera); a press while
        while t < c + 1.4:                          # the phone is still up does something else
            steps.append((t, t + 0.05, "TOUCHPAD")); t += 0.1
        self.macro = steps
        self.wake.set()

    def start_swipe(self):
        """The same mouse movement at three speeds, each with the ramp fix off then on, left then
        right. If the fix works, every swipe turns the camera the same amount."""
        full = 6000.0 / max(self.settings.aim.sensitivity, 0.05)
        counts = 0.32 * full                 # one swipe = 0.32 s of full tilt worth of turn
        t = time.perf_counter() + 1.0
        steps = []
        for dur in (0.4, 0.8, 1.6):
            for ramp in (0.0, 650.0):
                for sign in (1, -1):
                    steps.append((t, t + dur, sign * counts / dur, ramp)); t += dur + 1.3
        self.swipe = steps
        with open(os.path.join(HERE, "calib.log"), "a", encoding="utf-8") as f:
            off = time.time() - time.perf_counter()
            f.write("swipe\n" + "".join(f"{a + off:.4f} {b + off:.4f} {v:+.1f} {r:.0f}\n" for a, b, v, r in steps))

    def start_calib(self):
        """Holds the right stick at known tilts, left then right so you end up facing the same way,
        and writes when each one started. A frame grabber records the camera; together they show
        the game's deadzone, its speed for each tilt, and how long it takes to speed up."""
        t = time.perf_counter() + 1.0
        steps = []
        for d in (0.12, 0.18, 0.24, 0.30, 0.36, 0.45, 0.55, 0.70, 0.85, 1.0):
            for sign in (1, -1):
                steps.append((t, t + 0.9, sign * d)); t += 1.5
        self.calib = steps
        with open(os.path.join(HERE, "calib.log"), "a", encoding="utf-8") as f:
            off = time.time() - time.perf_counter()
            f.write("start\n" + "".join(f"{a + off:.4f} {b + off:.4f} {d:+.2f}\n" for a, b, d in steps))

    def on_key(self, vk, down, alt):
        if self.capture_failed.is_set():
            return False
        if vk == self.toggle_vk:
            # Independent polling works even when the streaming client consumes the hotkey.
            return False
        if vk == 0x76 and self.live:  # F7: the first-person trick (in the driver's seat)
            if down and not self.macro:
                self.start_first_person()
            return True
        if vk == 0x77 and self.live and u32.GetKeyState(0x11) < 0:  # F8: swipe test (stand still, hands off, ~30 s)
            if down and not self.swipe:
                self.start_swipe()
            return True
        if vk == 0x78 and self.live and u32.GetKeyState(0x11) < 0:  # F9: measure how the game turns the camera (stand still, don't touch)
            if down and not self.calib:
                self.start_calib()
            return True
        name = VK_NAME.get(vk)
        # Preserve ownership while keeping new Alt shortcuts in Windows.
        return self._press(name, down, passthrough=alt) if name else False

    def on_mouse(self, name, down):
        if name.startswith("Wheel"):
            return self._press(name, True, pulse=True)
        return self._press(name, down, allow_unbound=True)

    def on_raw(self, dx, dy):
        with self.lock:
            if self.live and not self.capture_failed.is_set():
                self.aim.feed(time.perf_counter(), dx, dy)
                self.stat[0] += 1
        self.wake.set()

    # -- output loop
    def release_all(self):
        with self.lock:
            self.inputs.release_game_inputs()
            self.aim.reset()
            self.steer = 0.0
            self.calib = self.swipe = self.macro = None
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
        next_stat = time.perf_counter() + 5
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
                    if now >= next_stat:
                        next_stat = now + 5
                        with self.lock:
                            ev, lag, gap, n = self.stat
                            self.stat = [0, 0.0, 0.0, 0]
                        if n and ev:   # only while live and the mouse moved
                            with open(os.path.join(HERE, "timing.log"), "a", encoding="utf-8") as f:
                                f.write(f"{time.strftime('%H:%M:%S')} mouse {ev / 5:.0f}/s  sent {n / 5:.0f}/s  "
                                        f"worst wait {lag * 1000:.1f} ms  worst gap {gap * 1000:.1f} ms\n")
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
            ramp_ms = 0.0
            if self.swipe and self.live:
                for s0, s1, cps, rmp in self.swipe:
                    if s0 <= now < s1:
                        self.aim.feed(now, cps * dt, 0.0)
                    if s0 <= now < s1 + 1.0:
                        ramp_ms = rmp
                if now > self.swipe[-1][1] + 1.2:
                    self.swipe = None
            bx, by = self.aim.step(now, dt, a, ramp_ms=ramp_ms) if self.live else (0, 0)
            st = self.stat
            if self.live:
                st[3] += 1
                st[2] = max(st[2], dt)
                if self.aim.last != self.seen:    # a new mouse event: how long did it wait for us?
                    st[1] = max(st[1], now - self.aim.last)
                    self.seen = self.aim.last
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
            # right stick from mouse velocity
            if a.invert_y:
                by = -by
            rx, ry = bx / 127.0, -by / 127.0
            if self.calib:
                rx = ry = 0.0
                for a0, a1, d in self.calib:
                    if a0 <= now < a1:
                        rx = d
                if now > self.calib[-1][1] + 0.5:
                    self.calib = None
            lt = 1.0 if "L2" in targets else 0.0
            rt = 1.0 if "R2" in targets else 0.0
            if self.macro:
                for a0, a1, b in self.macro:
                    if a0 <= now < a1:
                        targets.add(b)
                if now > self.macro[-1][1]:
                    self.macro = None
            pup = self.puppet
            if self.live and pup and time.time() < pup.get("until", 0):
                targets |= set(pup.get("buttons", ())) & BUTTON_TARGETS
                if lx == 0 and ly == 0:
                    lx, ly = float(pup.get("lx", 0)), float(pup.get("ly", 0))
                if rx == 0 and ry == 0:
                    rx, ry = float(pup.get("rx", 0)), float(pup.get("ry", 0))
                lt, rt = max(lt, float(pup.get("lt", 0))), max(rt, float(pup.get("rt", 0)))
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

    def publish(self, state: ControllerState) -> None:
        self.output.send(state)
        self.controller_state = state
