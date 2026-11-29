"""Full-precision mouse velocity to normalized analogue-stick translation."""
from collections import deque
import math

from .domain.settings import AimSettings, MAX_WINDOW_MS


class Aim:
    """Rolling signed-count window and configurable low-pass velocity filter.

    A controller is a velocity command, not a relative mouse position. We never
    replay a movement debt or synthesize a turn after the input window expires.
    The final radial curve compensates the game's deadzone; output is floating
    point, with quantization deferred to the platform controller adapter.
    """

    def __init__(self):
        self._events = deque()
        self._sum_x = self._sum_y = 0.0
        self._filtered_x = self._filtered_y = 0.0

    def reset(self):
        self._events.clear()
        self._sum_x = self._sum_y = 0.0
        self._filtered_x = self._filtered_y = 0.0

    def _expire(self, cutoff):
        while self._events and self._events[0][0] <= cutoff:
            _, dx, dy = self._events.popleft()
            self._sum_x -= dx
            self._sum_y -= dy
        if not self._events:
            self._sum_x = self._sum_y = 0.0

    def feed(self, t, dx, dy):
        if not (math.isfinite(t) and math.isfinite(dx) and math.isfinite(dy)):
            return
        if not dx and not dy:
            return
        if self._events and t < self._events[-1][0]:
            t = self._events[-1][0]
        self._expire(t - MAX_WINDOW_MS / 1000)
        self._events.append((t, dx, dy))
        self._sum_x += dx
        self._sum_y += dy

    def step(self, now, dt, settings: AimSettings, *, aiming=False):
        """Return normalized x/right and y/down, each within [-1, 1]."""
        window = settings.window_ms / 1000
        self._expire(now - window)
        if not self._events:
            self._filtered_x = self._filtered_y = 0.0
            return 0.0, 0.0

        if self._sum_x == 0 and self._sum_y == 0:
            self._filtered_x = self._filtered_y = 0.0
            return 0.0, 0.0
        vx = self._sum_x / window
        vy = self._sum_y / window
        if settings.smoothing_ms > 0:
            alpha = -math.expm1(-max(0.0, dt) / (settings.smoothing_ms / 1000))
        else:
            alpha = 1.0
        self._filtered_x += (vx - self._filtered_x) * alpha
        self._filtered_y += (vy - self._filtered_y) * alpha

        horizontal = settings.aim_horizontal if aiming else settings.look_horizontal
        vertical = settings.aim_vertical if aiming else settings.look_vertical
        x = self._filtered_x * horizontal * settings.sensitivity / settings.full_scale_cps
        y = self._filtered_y * vertical * settings.sensitivity / settings.full_scale_cps
        magnitude = math.hypot(x, y)
        if magnitude == 0:
            return 0.0, 0.0
        # No minimum movement threshold and no byte rounding. Even one mouse
        # count can generate an output above the configured game deadzone.
        scaled = min(1.0, magnitude) ** settings.curve
        tilt = settings.anti_deadzone + (1.0 - settings.anti_deadzone) * scaled
        return x / magnitude * tilt, y / magnitude * tilt
