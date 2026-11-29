"""Controller canvas component driven only by layout and output snapshots."""
from .theme import ACC, BG, DIM, EDGE, FG, KEY, MUTE, SHORT
from .widgets import rrect


class ControllerPreview:
    def __init__(self, canvas, font, profile):
        self.canvas = canvas
        self.font = font
        self.profile = profile
        self.pad_items = {}

    def clear(self):
        self.pad_items = {}

    # (target, shape, x, y, w, h, label side) — x from the centre, in a 640 x 250 box
    PAD = [
        ("L2", "rect", -215, 18, 92, 20, "w"), ("L1", "rect", -215, 44, 92, 16, "w"),
        ("R2", "rect", 215, 18, 92, 20, "e"), ("R1", "rect", 215, 44, 92, 16, "e"),
        ("SHARE", "pill", -120, 78, 20, 30, "n"), ("OPTIONS", "pill", 120, 78, 20, 30, "n"),
        ("TOUCHPAD", "rect", 0, 92, 170, 64, "c"),
        ("DUP", "rect", -205, 102, 24, 26, "w"), ("DDOWN", "rect", -205, 158, 24, 26, "w"),
        ("DLEFT", "rect", -233, 130, 26, 24, "w"), ("DRIGHT", "rect", -177, 130, 26, 24, "e"),
        ("TRIANGLE", "circle", 205, 100, 30, 30, "e"), ("CROSS", "circle", 205, 160, 30, 30, "e"),
        ("SQUARE", "circle", 175, 130, 30, 30, "w"), ("CIRCLE", "circle", 235, 130, 30, 30, "e"),
        ("L3", "circle", -105, 190, 50, 50, "s"), ("R3", "circle", 105, 190, 50, 50, "s"),
        ("PS", "circle", 0, 185, 22, 22, "s"),
    ]
    GLYPH = {"CROSS": "✕", "CIRCLE": "○", "SQUARE": "□", "TRIANGLE": "△", "DUP": "▲", "DDOWN": "▼",
             "DLEFT": "◀", "DRIGHT": "▶", "TOUCHPAD": "", "SHARE": "", "OPTIONS": "", "PS": "PS"}

    def keys_for(self, target):
        lay = self.layout
        ks = [SHORT.get(k, k) for k, v in lay.items() if target in v]
        return " / ".join(ks[:2]) + (" …" if len(ks) > 2 else "")

    def render(self, W, *, layout, mode, xbox, scale):
        """The console's controller. The game says "press L3"? Find L3 here: it names your key."""
        self.layout = layout
        self.s = scale
        self.pad_items = {}
        c = self.canvas
        H = 300
        c.config(height=H * self.s)
        c.create_text(26, H - 44, text="The game shows a button? Find it here.", fill=DIM, font=self.font(9), anchor="w")
        c.create_text(26, H - 26, text="Showing " + ("on-foot" if mode == "foot" else "driving") + " keys",
                      fill=MUTE, font=self.font(9, False), anchor="w")
        cx, top = W / 2, 22
        # body: two grips joined by the middle
        body = [cx - 250, top + 64, cx - 140, top + 52, cx + 140, top + 52, cx + 250, top + 64,
                cx + 292, top + 175, cx + 300, top + 245, cx + 250, top + 258, cx + 200, top + 220,
                cx + 135, top + 218, cx - 135, top + 218, cx - 200, top + 220, cx - 250, top + 258,
                cx - 300, top + 245, cx - 292, top + 175]
        c.create_polygon(body, smooth=True, splinesteps=16, fill="#15151a", outline=EDGE, width=1)
        f_lab, f_glyph = self.font(9), self.font(10)
        for t, shape, x, y, w, h, side in self.PAD:
            x0, y0 = cx + x - w / 2, top + y - h / 2
            col = self.profile.colors.get(t, FG)
            if shape == "circle":
                body_id = c.create_oval(x0, y0, x0 + w, y0 + h, fill=KEY, outline=EDGE)
            else:
                body_id = rrect(c, x0, y0, x0 + w, y0 + h, min(9, h / 2), fill=KEY, outline=EDGE)
            g = self.GLYPH.get(t, t)
            if xbox and t in ("CROSS", "CIRCLE", "SQUARE", "TRIANGLE", "PS", "L1", "R1", "L2", "R2", "L3", "R3"):
                g = self.profile.glyphs[t]
            gl = c.create_text(cx + x, top + y, text=g, fill=col, font=f_glyph) if g else None
            key = self.keys_for(t)
            act = self.profile.actions[mode].get(t, ("",))[0]
            lab = f"{key}  ·  {act}" if key and act else (key or "")
            lx, ly, anc = {"w": (x0 - 8, top + y, "e"), "e": (x0 + w + 8, top + y, "w"),
                           "n": (cx + x, y0 - 8, "s"), "s": (cx + x, y0 + h + (24 if t in ("L3", "R3") else 8), "n"),
                           "c": (cx + x, top + y, "c")}[side]
            if t in ("L1", "L2", "R1", "R2"):
                lx = x0 - 10 if side == "w" else x0 + w + 10
            label = c.create_text(lx, ly, text=lab or "—", fill=FG if key else MUTE,
                                  font=f_lab if key else self.font(8, False), anchor=anc)
            if t in ("L1", "L2", "R1", "R2", "TOUCHPAD", "SHARE", "OPTIONS", "L3", "R3"):
                name = ({"TOUCHPAD": "view", "SHARE": "view", "OPTIONS": "menu"} if xbox else
                        {"TOUCHPAD": "touchpad", "SHARE": "create", "OPTIONS": "options"}).get(t, self.profile.glyphs.get(t, t))
                c.create_text(cx + x, top + y + (0 if t != "TOUCHPAD" else -20), text=name, fill=MUTE,
                              font=self.font(7))
            self.pad_items[t] = (body_id, gl, label, col)
        # left stick's four directions, around L3
        sx, sy = cx - 105, top + 190
        for t, dx, dy, anc in (("LS_UP", 0, -30, "s"), ("LS_DOWN", 0, 30, "n"), ("LS_LEFT", -32, 0, "e"), ("LS_RIGHT", 32, 0, "w")):
            key = self.keys_for(t)
            if key:
                txt = c.create_text(sx + dx, sy + dy, text=key, fill=DIM, font=self.font(8), anchor=anc)
                self.pad_items[t] = (None, None, txt, ACC)
        c.create_text(cx + 105, top + 160, text="mouse", fill=MUTE, font=self.font(8), anchor="s")
        self.pad_dots = (c.create_oval(0, 0, 0, 0, fill=ACC, outline=""), c.create_oval(0, 0, 0, 0, fill=ACC, outline=""))
        self.pad_lit = None
        self.pad_box = (cx, top)

    def update(self, state):
        items = getattr(self, "pad_items", None)
        if not items:
            return
        c, z = self.canvas, self.s
        cx, top = self.pad_box
        for dot, (x, y), (px, py) in zip(self.pad_dots, (state.left_stick, state.right_stick), ((cx - 105, top + 190), (cx + 105, top + 190))):
            px, py = (px + x * 16) * z, (py - y * 16) * z
            c.coords(dot, px - 5 * z, py - 5 * z, px + 5 * z, py + 5 * z)
        lit = state.active_indicators
        if lit == self.pad_lit:
            return
        for t, (body_id, gl, label, col) in items.items():
            on = t in lit
            was = self.pad_lit is not None and t in self.pad_lit
            if self.pad_lit is not None and on == was:
                continue
            if body_id is not None:
                c.itemconfig(body_id, fill=col if on else KEY)
                if gl is not None:
                    c.itemconfig(gl, fill=BG if on else col)
            elif label is not None:
                c.itemconfig(label, fill=ACC if on else DIM)
        self.pad_lit = lit

