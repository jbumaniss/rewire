"""Runtime coordinator for input, focus, gamepad output and game layout."""
import ctypes
import ctypes.wintypes as wt
import json
import math
import os
import subprocess
import sys
import threading
import time
import traceback

import vgamepad as vg

from .activation import WindowActivation
from .aim import Aim
from .config import HERE
from .controllers import RealPad, XBTN, BTN, SPECIAL, DS4B, DPAD_DIR
from .mappings import VK, VK_NAME
from .win32 import u32, foreground_window, key_pressed, hide_point

class Engine:
    def __init__(self, cfg):
        self.cfg = cfg
        self.xbox = cfg.get("console") == "xbox"
        self.pad = vg.VX360Gamepad() if self.xbox else vg.VDS4Gamepad()
        self.real = RealPad(self)
        real = self.real

        def on_rumble(client, target, large_motor, small_motor, lightbar_color, user_data):
            real.rumble = (large_motor, small_motor)   # the game's rumble goes back to the real pad
        try:
            self.pad.register_notification(callback_function=on_rumble)
            self._rumble_cb = on_rumble
        except Exception:
            pass
        self.lock = threading.Lock()
        self.activation = WindowActivation(os.getpid())
        self.live = False          # derived from the selected window
        self.mode = "foot"
        self.down = set()          # input names whose press we swallowed (held)
        self.pulses = {}           # wheel input -> release time
        self.aim = Aim()
        self.seen = 0.0
        self.steer = 0.0
        self.eyes = False          # detect.py is up and watching the picture
        self.eyes_hold = 0.0
        self.eyes_proc = None
        self.hwnd = None
        self.out = frozenset()
        self.calib = None          # F9 test pattern: [(start, end, stick x)]
        self.swipe = None          # F8 swipe test: [(start, end, counts/s, ramp_ms)]
        self.puppet = None         # puppet.json: inputs Claude holds until a set time
        self.macro = None          # F7 first-person trick: [(start, end, button)]     # PS buttons pressed right now (for the controller drawing)
        self.combo_t = 0.0         # when a both-sticks key (V) went down: let go of L3/R3 first, then press both together
        self.card_seen = []        # the last few card readings (time, yes, numbers), saved when Caps says the eyes missed
        self.wake = threading.Event()   # input arrived: send it now, don't wait for the next tick
        self.stat = [0, 0.0, 0.0, 0]    # mouse events, worst event->output delay, worst tick gap, ticks
        self.rs = self.ls = (0.0, 0.0)
        self.error = False
        self.running = True
        self.rebuild_maps()

    @property
    def armed(self):
        return self.activation.armed

    def rebuild_maps(self):
        self.toggle_vk = VK[self.cfg["toggle_key"]]
        lays = self.cfg["layouts"]
        self.bound = set(lays["foot"]) | set(lays["drive"])

    def layout(self):
        return self.cfg["layouts"][self.mode]

    def flip_mode(self):
        self.mode = "drive" if self.mode == "foot" else "foot"
        self.eyes_hold = time.perf_counter() + 2.5   # you said so: the eyes wait for the animation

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

    def watch_card(self):
        """Getting in: GTA shows the vehicle's name above the minimap. See it -> driving layout.
        Getting out is the F key itself. So nobody has to switch by hand."""
        try:
            import eyes
        except Exception:
            return
        if eyes.np is None:
            return
        self.eyes = True
        seen = 0
        while self.running:
            time.sleep(0.2)
            hwnd = self.hwnd
            if not (self.live and hwnd):
                seen = 0
                continue
            try:
                a = eyes.card_region(hwnd)
                yes, why = eyes.has_card(a) if a is not None else (False, "no picture")
                seen = seen + 1 if yes else 0
            except Exception as e:
                yes, why, seen = False, f"error {e}", 0
            self.card_seen = (self.card_seen + [(time.strftime("%H:%M:%S"), self.mode, yes, why)])[-25:]
            if seen == 2 and self.mode != "drive" and time.perf_counter() >= self.eyes_hold:
                with self.lock:
                    self.mode = "drive"

    def save_miss(self, was):
        """Caps Lock pressed while the eyes are on = they missed. Save the game picture and the last
        5 s of card readings to misses/, so the next fix is built on real misses, not guesses."""
        hwnd, log = self.hwnd, list(self.card_seen)

        def work():
            try:
                import eyes
                d = os.path.join(HERE, "misses")
                os.makedirs(d, exist_ok=True)
                stamp = time.strftime("%m%d_%H%M%S")
                want = "foot" if was == "drive" else "drive"
                base = os.path.join(d, f"{stamp}_should_be_{want}")
                if hwnd:
                    eyes.save_png(eyes.grab_full(hwnd), base + ".png")
                with open(base + ".txt", "w", encoding="utf-8") as f:
                    f.write(f"Rewire was on {was}, you switched it to {want}\n")
                    f.writelines(f"{t} {m} card={'YES' if y else 'no'} {why}\n" for t, m, y, why in log)
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def watch(self):
        """Reads detect.py's verdicts and switches on foot / driving by itself."""
        try:
            exe = os.path.join(os.path.dirname(sys.executable), "python.exe")
            proc = subprocess.Popen([exe, os.path.join(HERE, "detect.py"), "--live", *self.cfg["targets"]],
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                    creationflags=0x08000000 | 0x00004000)   # no window, below-normal priority
        except OSError:
            return
        self.eyes_proc = proc
        run = 0; last = None
        for line in proc.stdout:
            if not self.running:
                break
            parts = line.split()
            if parts and parts[0] == "ready":
                self.eyes = True
                continue
            if len(parts) != 2 or parts[0] not in ("drive", "foot"):
                continue
            want, conf = parts[0], float(parts[1])
            run = run + 1 if want == last and conf >= 0.62 else (1 if conf >= 0.62 else 0)
            last = want
            if run >= 3 and want != self.mode and self.live and time.perf_counter() >= self.eyes_hold:
                with self.lock:
                    self.mode = want
        self.eyes = False

    # -- hook thread. Only swallow an "up" whose "down" we swallowed,
    # so nothing is ever left half-pressed in Veyra or Windows.
    def _press(self, name, down, pulse=False):
        with self.lock:
            if down:
                if not self.live or name not in self.bound:
                    return False
                if pulse:
                    self.pulses[name] = time.perf_counter() + 0.07
                    if "MODE" in self.layout().get(name, ()):
                        self.flip_mode()
                    return True
                if name not in self.down:
                    self.down.add(name)
                    t = self.layout().get(name, ())
                    if "L3" in t and "R3" in t:
                        self.combo_t = time.perf_counter()
                    if "MODE" in t and (self.mode == "drive" or not self.eyes or len(t) == 1):
                        if len(t) == 1 and self.eyes:
                            self.save_miss(self.mode)   # a hand switch = the eyes got it wrong: keep the evidence
                        self.flip_mode()
                self.wake.set()
                return True
            if name in self.down:
                self.down.discard(name)
                self.wake.set()
                return True
        return False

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
        full = 6000.0 / max(self.cfg["aim"]["sensitivity"], 0.05)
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
        if alt and down:
            return False              # keep Alt+Tab / Alt+F4 working
        name = VK_NAME.get(vk)
        return self._press(name, down) if name else False

    def on_mouse(self, name, down):
        if name.startswith("Wheel"):
            return self._press(name, True, pulse=True)
        if down and self.live and name not in self.bound:
            with self.lock:
                self.down.add(name)   # swallow unbound clicks too, so Veyra doesn't react
            return True
        return self._press(name, down)

    def on_raw(self, dx, dy):
        with self.lock:
            if self.live:
                self.aim.feed(time.perf_counter(), dx, dy)
                self.stat[0] += 1
        self.wake.set()

    # -- output loop
    def release_all(self):
        with self.lock:
            self.down.clear(); self.pulses.clear()
            self.aim.reset()
            self.steer = 0.0
            self.calib = self.swipe = self.macro = None
        self.pad.reset(); self.pad.update()
        self.rs = self.ls = (0.0, 0.0)

    def set_live(self, on):
        with self.lock:
            self.live = on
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
                                u32.ClipCursor(ctypes.byref(clip))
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
                    self.set_live(False)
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
            self.release_all()
            ctypes.windll.winmm.timeEndPeriod(1)

    def tick(self, now, dt):
        a = self.cfg["aim"]
        with self.lock:
            if self.swipe and self.live:
                a = dict(a)
                for s0, s1, cps, rmp in self.swipe:
                    if s0 <= now < s1:
                        self.aim.feed(now, cps * dt, 0.0)
                    if s0 <= now < s1 + 1.0:
                        a["ramp_ms"] = rmp
                if now > self.swipe[-1][1] + 1.2:
                    self.swipe = None
            bx, by = self.aim.step(now, dt, a) if self.live else (0, 0)
            st = self.stat
            if self.live:
                st[3] += 1
                st[2] = max(st[2], dt)
                if self.aim.last != self.seen:    # a new mouse event: how long did it wait for us?
                    st[1] = max(st[1], now - self.aim.last)
                    self.seen = self.aim.last
            active = set(self.down)
            for n, t in list(self.pulses.items()):
                if t > now:
                    active.add(n)
                else:
                    del self.pulses[n]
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
        if a["invert_y"]:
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
            targets |= set(pup.get("buttons", ())) & (set(BTN) | set(SPECIAL) | {"DUP", "DDOWN", "DLEFT", "DRIGHT"})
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
        p = self.pad
        p.reset()
        if self.xbox:
            for t in targets:
                if t in XBTN:
                    p.press_button(XBTN[t])
            p.left_trigger_float(lt if lt > 0.08 else 0.0)
            p.right_trigger_float(rt if rt > 0.08 else 0.0)
            p.left_joystick_float(lx, ly)     # XInput: positive y = up
            p.right_joystick_float(rx, ry)
            p.update()
            self.ls, self.rs = (lx, ly), (rx, ry)
            return
        for t in targets:
            if t in BTN:
                p.press_button(BTN[t])
            elif t in SPECIAL:
                p.press_special_button(SPECIAL[t])
        if lt > 0.08:      # a real trigger resting slightly pressed must not aim or fire
            p.press_button(DS4B.DS4_BUTTON_TRIGGER_LEFT); p.left_trigger_float(lt)
        if rt > 0.08:
            p.press_button(DS4B.DS4_BUTTON_TRIGGER_RIGHT); p.right_trigger_float(rt)
        hx = ("DRIGHT" in targets) - ("DLEFT" in targets)
        hy = ("DUP" in targets) - ("DDOWN" in targets)
        p.directional_pad(DPAD_DIR[(hx, hy)])
        p.left_joystick_float(lx, -ly)    # DS4: positive y = down
        p.right_joystick_float(rx, -ry)
        p.update()
        self.ls, self.rs = (lx, ly), (rx, ry)
        out = set(targets)
        if lt > 0.08: out.add("L2")
        if rt > 0.08: out.add("R2")
        for name, on in (("LS_UP", ly > 0.3), ("LS_DOWN", ly < -0.3), ("LS_LEFT", lx < -0.3), ("LS_RIGHT", lx > 0.3)):
            if on: out.add(name)
        self.out = frozenset(out)
