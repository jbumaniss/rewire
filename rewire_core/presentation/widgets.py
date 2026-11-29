"""Reusable Tk canvas controls."""
import tkinter as tk

from .theme import BG, DIM, KEY, ACC, FG

def rrect(c, x0, y0, x1, y1, r, **kw):
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
           x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, splinesteps=12, **kw)


class Slider:
    """Thin custom slider: label, track, accent fill, knob, value."""

    def __init__(self, parent, label, lo, hi, res, value, on_change, *, scale, font, fit):
        self.scale, self.font, self.fit = scale, font, fit
        self.label, self.lo, self.hi, self.res = label, lo, hi, res
        self.value, self.on_change = value, on_change
        self.c = tk.Canvas(parent, bg=BG, highlightthickness=0, height=46 * self.scale(), cursor="hand2")
        self.c.bind("<Configure>", lambda e: self.draw())
        self.c.bind("<Button-1>", self.drag)
        self.c.bind("<B1-Motion>", self.drag)

    def drag(self, e):
        z = self.scale()
        w = max(self.c.winfo_width() - 60 * z, 10)
        f = min(1.0, max(0.0, (e.x - 8 * z) / w))
        v = self.lo + f * (self.hi - self.lo)
        v = round(round(v / self.res) * self.res, 3)
        if v != self.value:
            self.value = v
            self.draw()
            self.on_change()

    def draw(self):
        c = self.c
        c.delete("all")
        z = self.scale()
        c.config(height=46 * z)
        w = max(c.winfo_width() - 60 * z, 10)
        f = min(1.0, max(0.0, (self.value - self.lo) / (self.hi - self.lo)))
        y = 32 * z
        c.create_text(0, 9 * z, text=self.label, fill=DIM, font=self.fit(self.label, c.winfo_width() - 4, 9, False), anchor="w")
        c.create_line(8 * z, y, 8 * z + w, y, fill=KEY, width=max(2, 4 * z), capstyle="round")
        c.create_line(8 * z, y, 8 * z + w * f, y, fill=ACC, width=max(2, 4 * z), capstyle="round")
        x = 8 * z + w * f
        c.create_oval(x - 7 * z, y - 7 * z, x + 7 * z, y + 7 * z, fill=FG, outline="")
        c.create_text(c.winfo_width() - 2, y, text=f"{self.value:g}", fill=DIM, font=self.font(10),
                      anchor="e")


