"""Mouse velocity to analogue-stick conversion (upstream algorithm)."""
import math

from .domain.settings import AimSettings

GAME_EXP = 1.8   # GTA 6's stick response, measured with the F9 test (2026-11-19)


class Aim:
    """Mouse counts -> right stick, losing nothing.

    The console reads the stick once per game frame, so every count is spread evenly over one
    frame-length window. A running tally ("debt") of counts received minus counts the camera has
    really turned is fed back in, so the turn adds up to the hand movement.

    GTA 6 also ramps the camera up to speed over ~0.65 s whatever the settings say (F9 test).
    `w` is Rewire's model of how fast the camera is really turning right now: the stick goes
    to full tilt at the start of a move so the ramp climbs as fast as it can, settles on the
    tilt for the wanted speed once the camera gets there, and only what `w` really turned is
    taken off the tally.
    """
    CATCHUP = 0.030     # s to work off the tally

    def __init__(self):
        self.ev = []            # (t, dx, dy) inside the window
        self.debt_x = self.debt_y = 0.0
        self.wx = self.wy = 0.0  # modelled camera speed, counts/s
        self.last = 0.0

    def reset(self):
        self.ev.clear()
        self.debt_x = self.debt_y = 0.0
        self.wx = self.wy = 0.0
        self.moving = False
        self.sx = self.sy = 0.0
        self.last = 0.0

    def feed(self, t, dx, dy):
        self.ev.append((t, dx, dy))
        self.debt_x += dx
        self.debt_y += dy
        self.last = t

    TAU = 0.018    # s (was 0.028, felt draggy 11-21): the stick glides to each new tilt instead of jumping (smooth, still quick)

    def classic(self, ev, win, a, dt):
        bx, by = self._classic(ev, win, a)
        k = math.exp(-dt / self.TAU)
        if bx == 0 and by == 0:
            k = math.exp(-dt / 0.012)          # letting go stops quicker than speeding up
        self.sx = getattr(self, "sx", 0.0) * k + bx * (1 - k)
        self.sy = getattr(self, "sy", 0.0) * k + by * (1 - k)
        if abs(self.sx) < 1 and abs(self.sy) < 1:
            self.sx = self.sy = 0.0
        return round(self.sx), round(self.sy)

    def _classic(self, ev, win, a):
        """The plain mapping from the version that felt best (11-19): stick tilt = mouse speed
        over the last game frame. No tally, no catch-up: the camera stops the moment the mouse does."""
        self.debt_x = self.debt_y = self.wx = self.wy = 0.0
        vx = sum(e[1] for e in ev) / win
        vy = sum(e[2] for e in ev) / win
        speed = math.hypot(vx, vy)
        full = 6000.0 / max(a.sensitivity, 0.05)
        # start at 3 % of full speed, but once moving keep going down to 1 %: a slow scoped-in hand sat
        # right on one line and the stick flickered between 0 and the starting push (choppy, "snaps back")
        if speed < full * (0.01 if getattr(self, "moving", False) else 0.03):
            self.moving = False
            return 0, 0
        self.moving = True
        adz = min(max(a.anti_deadzone, 0.0), 0.9)
        d = min(1.0, speed / full) ** max(a.curve, 0.2)
        out = min(1.0, adz + (1 - adz) * d)
        return round(vx / speed * out * 127), round(vy / speed * out * 127)

    def step(self, now, dt, a: AimSettings, *, ramp_ms: float = 0.0):
        """Returns the stick as two bytes offsets (-127..127), x right, y down (mouse sense)."""
        win = min(max(a.window_ms, 24.0), 60.0) / 1000.0   # under ~24 ms the stick flickers between reports
        ramp = max(ramp_ms, 0.0) / 1000.0
        max_lag = 0.15 if ramp else 0.05     # how far behind the camera may fall before the rest is dropped
        idle = 0.15 if ramp else 0.06        # how long it may keep catching up after the mouse stops
        ev = self.ev
        i = 0
        while i < len(ev) and now - ev[i][0] >= win:
            i += 1
        if i:
            del ev[:i]
        if not ev and now - self.last > win + idle:
            self.debt_x = self.debt_y = self.wx = self.wy = 0.0
            return 0, 0
        if not ramp:
            return self.classic(ev, win, a, dt)
        vx = vy = px = py = 0.0     # window speed, and counts the window still owes
        for t, dx, dy in ev:
            vx += dx; vy += dy
            left = 1.0 - (now - t) / win
            px += dx * left; py += dy * left
        vx /= win; vy /= win
        full = 6000.0 / max(a.sensitivity, 0.05)   # counts/s that = full tilt
        adz = min(max(a.anti_deadzone, 0.0), 0.9)
        curve = max(a.curve, 0.2)
        ex, ey = self.debt_x - px, self.debt_y - py   # what the window won't cover by itself
        cap = full * max_lag
        e = math.hypot(ex, ey)
        if e > cap:
            self.debt_x -= ex * (1 - cap / e); self.debt_y -= ey * (1 - cap / e)
            ex *= cap / e; ey *= cap / e
        tx, ty = vx + ex / self.CATCHUP, vy + ey / self.CATCHUP
        speed = math.hypot(tx, ty)
        if speed <= 0:
            self.wx = self.wy = 0.0
            return 0, 0
        # GTA 6 turns at speed ~ ((tilt - deadzone) / (1 - deadzone)) ** GAME_EXP (measured with F9),
        # so take the GAME_EXP root: then mouse speed -> camera speed is straight (curve 1 = linear)
        want = min(1.0, speed / full)
        out = adz + (1 - adz) * (want ** curve) ** (1.0 / GAME_EXP)
        w_along = (self.wx * tx + self.wy * ty) / speed          # camera speed in the wanted direction
        if ramp and w_along < 0.97 * min(speed, full):
            out = 1.0                                            # still ramping: full tilt climbs fastest
        bx, by = round(tx / speed * out * 127), round(ty / speed * out * 127)
        m = math.hypot(bx, by) / 127.0
        if m <= adz:
            self.wx = self.wy = 0.0
            return 0, 0     # inside the game's deadzone it does nothing: wait and send a real step
        # the speed this tilt asks the game for (counts/s), and how the game gets there
        vt = full * (min(1.0, (m - adz) / (1 - adz)) ** GAME_EXP) ** (1.0 / curve)
        gx, gy = bx / (m * 127.0) * vt, by / (m * 127.0) * vt
        if ramp and vt > math.hypot(self.wx, self.wy):
            dxw, dyw = gx - self.wx, gy - self.wy
            d = math.hypot(dxw, dyw)
            stepw = vt / ramp * dt
            if d > stepw:
                gx, gy = self.wx + dxw / d * stepw, self.wy + dyw / d * stepw
        self.wx, self.wy = gx, gy                                # slowing down is instant in the game
        self.debt_x -= gx * dt; self.debt_y -= gy * dt
        return bx, by
