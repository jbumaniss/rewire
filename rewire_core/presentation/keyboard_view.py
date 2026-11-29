"""Keyboard canvas and visual held-key state."""
from ..mappings import MOUSE_INPUTS, RESERVED
from .theme import BG, DIM, EDGE, FG, KEY, KEYHI, MUTE, ROWS, SHORT
from .widgets import rrect


class KeyboardView:
    def __init__(self, canvas, unit, font, fit, profile, on_edit, on_hover, toggle_key):
        self.canvas, self.unit = canvas, unit
        self.font, self.fit, self.profile = font, fit, profile
        self.on_edit, self.on_hover = on_edit, on_hover
        self.toggle_key = toggle_key
        self.keys = {}
        self.prev_down = frozenset()

    def redraw(self, scale, height):
        self.canvas.delete("all")
        self.keys.clear()
        self.canvas.config(height=int(height * scale))
        self.draw_keyboard()
        self.canvas.scale("all", 0, 0, scale, scale)
        self.center()
        self.prev_down = frozenset()

    def center(self, event=None):
        box = self.canvas.bbox("all")
        if box:
            dx = (self.canvas.winfo_width() - (box[2] - box[0])) / 2 - box[0]
            if abs(dx) > 1:
                self.canvas.move("all", dx, 0)

    def draw_keyboard(self):
        U = self.unit
        g = max(5, int(U * 0.12))
        y = 4
        for row in ROWS:
            x = 4
            for item in row:
                if item is None:
                    x += U * 0.4
                    continue
                name, w = item
                self._key(name, x, y, U * w - g, U - g)
                x += U * w
            y += U
        ax, ay = 4 + U * 9.5, 4 + U * 4
        self._key("Up", ax + U, ay, U - g, U - g)
        for i, n in enumerate(("Left", "Down", "Right")):
            self._key(n, ax + U * i, ay + U, U - g, U - g)
        mx, mw, mh = 4 + U * 12.75, U * 2.6, U * 0.74
        self.canvas.create_text(mx + 2, 4 + U * 0.3, text="MOUSE", fill=MUTE, font=self.font(8), anchor="w")
        for i, n in enumerate(MOUSE_INPUTS):
            self._key(n, mx, 4 + U * 0.62 + i * (mh + g * 0.6), mw, mh)

    def _key(self, name, x, y, w, h, row=False):
        c = self.canvas
        reserved = name in RESERVED or name == self.toggle_key
        body = rrect(c, x, y, x + w, y + h, 9, fill=BG if reserved else KEY,
                     outline=EDGE if reserved else "", width=1)
        bar = c.create_line(x + 10, y + h - 4, x + w - 10, y + h - 4, fill=KEY, width=3, capstyle="round")
        cap = SHORT.get(name, name)
        if row:
            c.create_text(x + 12, y + h / 2, text=cap, fill=DIM, font=self.font(9, False), anchor="w")
            act = c.create_text(x + w - 40, y + h / 2, text="", fill=FG, font=self.font(10), anchor="e")
            sym = c.create_text(x + w - 12, y + h / 2, text="", fill=FG, font=self.font(10), anchor="e")
        else:
            c.create_text(x + 8, y + 6, text=cap, fill=MUTE, font=self.font(7), anchor="nw")
            act = c.create_text(x + 8, y + h * 0.62, text="", fill=FG, font=self.font(9), anchor="w")
            sym = c.create_text(x + w - 8, y + 6, text="", fill=FG, font=self.font(8), anchor="ne")
        act2 = c.create_text(x + 8, y + h * 0.80, text="", fill=DIM, font=self.font(9), anchor="w")
        if reserved:
            c.create_text(x + 8, y + h / 2 + 2, anchor="w", fill=MUTE, font=self.font(8, False),
                          text="on / off" if name == self.toggle_key else "Alt+Tab")
        else:
            for item in (body, bar, act, act2, sym):
                c.tag_bind(item, "<Button-1>", lambda e, n=name: self.on_edit(n, e))
                c.tag_bind(item, "<Enter>", lambda e, n=name: self.on_hover(n))
                c.tag_bind(item, "<Leave>", lambda e, n=name: self.on_hover(None, n))
        self.keys[name] = {"body": body, "bar": bar, "act": act, "act2": act2, "sym": sym,
                           "reserved": reserved, "w": w, "x": x, "y": y, "h": h}

    def render(self, lays, live, editing, scale):
        start = 12
        for name, k in self.keys.items():
            if k["reserved"]:
                continue
            tf, td = lays["foot"].get(name, []), lays["drive"].get(name, [])
            sf, sd = self.profile.describe("foot", tf)[0], self.profile.describe("drive", td)[0]
            t = tf if live == "foot" else td
            col = self.profile.describe(live, t)[3]
            main = [x for x in t if x != "MODE"]
            glyph = self.profile.glyphs[main[0]] if main else ("⇄" if t else "")
            if main and main[0].startswith("LS_"):
                glyph = ""
            x, y, x1, y1 = self.canvas.bbox(k["body"])   # where the key is now (scaled and re-centred)
            z = scale
            h, w = y1 - y, k["w"] * z
            side = not (h > self.unit * 0.8 * z or w < 200 * z)   # short wide mouse rows: text beside the name
            tx = x + (92 if side else 8) * z
            if side:
                w -= 110 * z                   # ...and clear of the button badge on the right
            self.canvas.coords(k["act"], tx, y + h * (0.45 if side else 0.62))
            one = sf if live == "foot" else sd
            self.canvas.itemconfig(k["act"], text=one, fill=FG if t else MUTE, font=self.fit(one, w - 14 * z, start))
            self.canvas.itemconfig(k["act2"], text="")
            self.canvas.itemconfig(k["sym"], text=glyph, fill=col)
            self.canvas.itemconfig(k["bar"], fill=col if t else BG)
            k["base"] = KEY if (tf or td) else BG
            sel = name == editing
            self.canvas.itemconfig(k["body"], fill=KEYHI if sel or name in self.prev_down else k["base"],
                               outline=FG if sel else ("" if (tf or td) else EDGE), width=2 if sel else 1)

    def update_held(self, held, editing):
        new = held - self.prev_down
        for name in held ^ self.prev_down:
            key = self.keys.get(name)
            if key and not key["reserved"]:
                self.canvas.itemconfig(key["body"], fill=KEYHI if name in held or name == editing
                                       else key.get("base", KEY))
        self.prev_down = held
        return sorted(new)[0] if new else None
