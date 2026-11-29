"""Tkinter presentation and layout/settings editor."""
from dataclasses import replace
import os
import subprocess
import sys
import tkinter as tk
import tkinter.font as tkfont

from .config import HERE, ENTRY_POINT
from .application.settings_repository import SettingsRepository
from .domain.settings import Settings, default_layout
from .mappings import VK, VK_NAME, RESERVED, MOUSE_INPUTS, TARGETS
from .win32 import monitors

BG, PANEL, KEY, KEYHI, EDGE = "#09090b", "#111115", "#17171c", "#26262e", "#202027"
FG, DIM, MUTE, ACC, OK = "#f4f2ec", "#8a877f", "#4a4842", "#ff5a36", "#3ddc84"
FONT = "Segoe UI"
U = 58   # key unit in px

# PlayStation's own symbol colours carry through every key.
SYM = {"CROSS": "#7fa7ff", "CIRCLE": "#ff6b6b", "SQUARE": "#f08fd6", "TRIANGLE": "#3fdcb0"}
GROUP = {"L1": "#c9b8ff", "R1": "#c9b8ff", "L2": "#ffb86b", "R2": "#ffb86b", "L3": "#e8e4d8",
         "R3": "#e8e4d8", "DUP": "#9fd36b", "DDOWN": "#9fd36b", "DLEFT": "#9fd36b", "DRIGHT": "#9fd36b",
         "LS_UP": FG, "LS_DOWN": FG, "LS_LEFT": FG, "LS_RIGHT": FG, "OPTIONS": "#b8b4aa",
         "TOUCHPAD": "#b8b4aa", "SHARE": "#b8b4aa", "PS": "#b8b4aa", "MODE": "#6fa8ff"}
COLOR = {**GROUP, **SYM}
XBOX_LOOK = {"CROSS": ("A", "#5fd068"), "CIRCLE": ("B", "#ff5f5f"), "SQUARE": ("X", "#4fa3ff"),
             "TRIANGLE": ("Y", "#ffd23f"), "L1": ("LB", None), "R1": ("RB", None), "L2": ("LT", None),
             "R2": ("RT", None), "L3": ("LS", None), "R3": ("RS", None), "OPTIONS": ("☰", None),
             "SHARE": ("⧉", None), "TOUCHPAD": ("⧉", None), "PS": ("Ⓧ", None)}
XBOX_NAME = {"CROSS": "A", "CIRCLE": "B", "SQUARE": "X", "TRIANGLE": "Y", "L1": "LB", "R1": "RB",
             "L2": "LT", "R2": "RT", "L3": "LS · left stick click", "R3": "RS · right stick click",
             "OPTIONS": "Menu ☰", "SHARE": "View ⧉", "TOUCHPAD": "View ⧉", "PS": "Xbox button"}


def apply_console(console):
    """Swap every on-screen button name and colour to the console's own."""
    if console != "xbox":
        return
    for t, (glyph, col) in XBOX_LOOK.items():
        TARGETS[t] = glyph
        if col:
            SYM[t] = col
            COLOR[t] = col
    PS_NAME.update(XBOX_NAME)
    App.GLYPH.update({"CROSS": "A", "CIRCLE": "B", "SQUARE": "X", "TRIANGLE": "Y", "PS": "Ⓧ",
                      "L1": "LB", "R1": "RB", "L2": "LT", "R2": "RT", "L3": "LS", "R3": "RS"})
    for m in ACTIONS.values():
        m["PS"] = ("Xbox menu", "Xbox button")
        m["SHARE"] = ("View", "View button")


def ask_console():
    """First start: which console? Saved, so it only asks once (change it under the sliders)."""
    pick = []
    r = tk.Tk()
    r.title("Rewire")
    r.configure(bg=BG)
    r.resizable(False, False)
    tk.Label(r, text="Which console are you playing on?", bg=BG, fg=FG,
             font=(FONT, 18, "bold")).pack(padx=40, pady=(34, 6))
    tk.Label(r, text="Rewire turns your keyboard and mouse into that console's controller.", bg=BG, fg=DIM,
             font=(FONT, 10)).pack(padx=40, pady=(0, 22))
    row = tk.Frame(r, bg=BG); row.pack(padx=40, pady=(0, 36))
    for key, name, sub, col in (("ps", "PlayStation", "PS5 Remote Play  ·  Veyra  ·  Chiaki", "#4f7cff"),
                                ("xbox", "Xbox", "Xbox app  ·  Cloud Gaming  ·  Remote Play", "#3ddc84")):
        b = tk.Frame(row, bg=KEY, cursor="hand2", padx=28, pady=20)
        b.pack(side="left", padx=8)
        a = tk.Label(b, text=name, bg=KEY, fg=col, font=(FONT, 16, "bold"), cursor="hand2"); a.pack(anchor="w")
        c = tk.Label(b, text=sub, bg=KEY, fg=DIM, font=(FONT, 9), cursor="hand2"); c.pack(anchor="w")
        for w in (b, a, c):
            w.bind("<Button-1>", lambda e, k=key: (pick.append(k), r.destroy()))
            w.bind("<Enter>", lambda e, ws=(b, a, c): [x.config(bg=KEYHI) for x in ws])
            w.bind("<Leave>", lambda e, ws=(b, a, c): [x.config(bg=KEY) for x in ws])
    r.update_idletasks()
    mons = monitors()
    side = [m for m in mons if not m[1]] or mons
    if side:
        l, t, rr, bb = side[0][0]
        r.geometry(f"+{l + (rr - l - r.winfo_width()) // 2}+{t + (bb - t - r.winfo_height()) // 2}")
    r.mainloop()
    return pick[0] if pick else None
PS_NAME = {"CROSS": "✕ Cross", "CIRCLE": "○ Circle", "SQUARE": "□ Square", "TRIANGLE": "△ Triangle",
           "L1": "L1", "R1": "R1", "L2": "L2", "R2": "R2", "L3": "L3 · left stick click",
           "R3": "R3 · right stick click", "OPTIONS": "Options", "SHARE": "Create", "TOUCHPAD": "Touchpad",
           "PS": "PS button", "DUP": "D-pad ↑", "DDOWN": "D-pad ↓", "DLEFT": "D-pad ←", "DRIGHT": "D-pad →",
           "LS_UP": "Left stick ↑", "LS_DOWN": "Left stick ↓", "LS_LEFT": "Left stick ←",
           "LS_RIGHT": "Left stick →", "MODE": "Switch layout"}

# What each PS button does in GTA 6 (default scheme): (short, long)
ACTIONS = {
    "foot": {
        "LS_UP": ("Forward", "Walk forward"), "LS_DOWN": ("Back", "Walk back"),
        "LS_LEFT": ("Left", "Strafe left"), "LS_RIGHT": ("Right", "Strafe right"),
        "CROSS": ("Jump", "Jump · climb · vault"), "CIRCLE": ("Crouch", "Crouch · hold to rest"),
        "SQUARE": ("Melee", "Melee attack"), "TRIANGLE": ("Interact", "Interact · enter a vehicle"),
        "L1": ("Weapons", "Holster · hold for the weapon and item menu"),
        "R1": ("Cover", "Take cover · quick throw while aiming"),
        "L2": ("Aim", "Aim · interact"), "R2": ("Shoot", "Shoot"),
        "L3": ("Run", "Run · press again to sprint"),
        "R3": ("Look back", "Look behind · zoom or throw path while aiming"),
        "TOUCHPAD": ("Map", "Open the map"), "OPTIONS": ("Pause", "Pause menu"),
        "DUP": ("Phone", "Phone · zoom scope in while aiming"),
        "DDOWN": ("Minimap", "Objectives and minimap · zoom scope out while aiming"),
        "DLEFT": ("Radio", "Radio · switch shoulder while aiming"),
        "DRIGHT": ("Detonate", "Detonate · hold for partner menu / switch character"),
        "PS": ("PS menu", "PlayStation button"), "SHARE": ("Capture", "Create · screenshot or clip"),
        "MODE": ("Switch", "Switch between the on-foot and driving layouts"),
    },
    "drive": {
        "LS_LEFT": ("Steer L", "Steer left"), "LS_RIGHT": ("Steer R", "Steer right"),
        "LS_UP": ("Lean fwd", "Lean forward (bikes)"), "LS_DOWN": ("Lean back", "Lean back (bikes)"),
        "R2": ("Gas", "Accelerate"), "L2": ("Brake", "Brake · reverse"),
        "CROSS": ("Handbrake", "Handbrake"), "TRIANGLE": ("Get out", "Exit the vehicle"),
        "CIRCLE": ("Lights", "Headlights"), "SQUARE": ("Melee", "Melee from the vehicle"),
        "L3": ("Horn", "Horn · nitrous"), "R3": ("Look back", "Look behind"),
        "R1": ("Shoot", "Drive-by shooting"), "L1": ("Weapons", "Holster · weapon menu"),
        "TOUCHPAD": ("Map", "Open the map"), "OPTIONS": ("Pause", "Pause menu"),
        "DUP": ("Phone", "Phone"), "DDOWN": ("Minimap", "Objectives and minimap"),
        "DLEFT": ("Blinker L", "Left indicator · hold for the radio"),
        "DRIGHT": ("Blinker R", "Right indicator"),
        "PS": ("PS menu", "PlayStation button"), "SHARE": ("Capture", "Create · screenshot or clip"),
        "MODE": ("Switch", "Switch between the driving and on-foot layouts"),
    },
}

ROWS = [
    [("Esc", 1), None, ("F1", 1), ("F2", 1), ("F3", 1), ("F4", 1), ("F5", 1), ("F6", 1), None, ("F10", 1)],
    [("1", 1), ("2", 1), ("3", 1), ("4", 1), ("5", 1), ("6", 1), ("7", 1), ("8", 1), ("9", 1), ("0", 1),
     ("Backspace", 1.6)],
    [("Tab", 1.5), ("Q", 1), ("W", 1), ("E", 1), ("R", 1), ("T", 1), ("Y", 1), ("U", 1), ("I", 1),
     ("O", 1), ("P", 1)],
    [("CapsLock", 1.8), ("A", 1), ("S", 1), ("D", 1), ("F", 1), ("G", 1), ("H", 1), ("J", 1), ("K", 1),
     ("L", 1), ("Enter", 1.9)],
    [("LShift", 2.3), ("Z", 1), ("X", 1), ("C", 1), ("V", 1), ("B", 1), ("N", 1), ("M", 1)],
    [("LCtrl", 1.5), ("LAlt", 1.3), ("Space", 5.2)],
]
SHORT = {"Backspace": "Bksp", "CapsLock": "Caps", "LShift": "Shift", "LCtrl": "Ctrl", "LAlt": "Alt",
         "Mouse4": "Side 1", "Mouse5": "Side 2", "WheelUp": "Wheel up", "WheelDown": "Wheel down",
         "LMB": "Left click", "RMB": "Right click", "MMB": "Middle click"}
MENU_ORDER = ["CROSS", "CIRCLE", "SQUARE", "TRIANGLE", "L1", "R1", "L2", "R2", "L3", "R3",
              "DUP", "DDOWN", "DLEFT", "DRIGHT", "LS_UP", "LS_DOWN", "LS_LEFT", "LS_RIGHT",
              "OPTIONS", "TOUCHPAD", "SHARE", "PS"]


def describe(mode, targets):
    """-> (short action, long action, ps label, colour) for a key's targets."""
    main = [t for t in targets if t != "MODE"]
    if not targets:
        return "", "Not bound", "", MUTE
    if not main:
        s, l = ACTIONS[mode]["MODE"]
        return s, l, PS_NAME["MODE"], COLOR["MODE"]
    t = main[0]
    s, l = ACTIONS[mode].get(t, (PS_NAME[t], PS_NAME[t]))
    if "L3" in main and "R3" in main:
        return "Ability", "Special ability · both sticks clicked at once", "L3 + R3", COLOR.get("L3", FG)
    if "MODE" in targets:
        if t == "TRIANGLE":
            s, l = ("Get in", "Enter a vehicle · switches to the driving layout") if mode == "foot" else \
                   ("Get out", "Exit the vehicle · switches to the on-foot layout")
        else:
            l += " · also switches layout"
    return s, l, PS_NAME[t], COLOR.get(t, FG)


def rrect(c, x0, y0, x1, y1, r, **kw):
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
           x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, splinesteps=12, **kw)


class Slider:
    """Thin custom slider: label, track, accent fill, knob, value."""

    def __init__(self, parent, label, lo, hi, res, value, on_change):
        self.label, self.lo, self.hi, self.res = label, lo, hi, res
        self.value, self.on_change = value, on_change
        self.c = tk.Canvas(parent, bg=BG, highlightthickness=0, height=46 * Slider.app.s, cursor="hand2")
        self.c.bind("<Configure>", lambda e: self.draw())
        self.c.bind("<Button-1>", self.drag)
        self.c.bind("<B1-Motion>", self.drag)

    def drag(self, e):
        z = Slider.app.s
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
        z = Slider.app.s
        c.config(height=46 * z)
        w = max(c.winfo_width() - 60 * z, 10)
        f = (self.value - self.lo) / (self.hi - self.lo)
        y = 32 * z
        c.create_text(0, 9 * z, text=self.label, fill=DIM, font=Slider.app.fit(self.label, c.winfo_width() - 4, 9, False), anchor="w")
        c.create_line(8 * z, y, 8 * z + w, y, fill=KEY, width=max(2, 4 * z), capstyle="round")
        c.create_line(8 * z, y, 8 * z + w * f, y, fill=ACC, width=max(2, 4 * z), capstyle="round")
        x = 8 * z + w * f
        c.create_oval(x - 7 * z, y - 7 * z, x + 7 * z, y + 7 * z, fill=FG, outline="")
        c.create_text(c.winfo_width() - 2, y, text=f"{self.value:g}", fill=DIM, font=Slider.app.font(10),
                      anchor="e")


class App:
    def __init__(self, eng, repository: SettingsRepository):
        self.eng = eng
        self.repository = repository
        r = self.root = tk.Tk()
        r.title("Rewire")
        r.configure(bg=BG)
        r.resizable(True, True)
        r.minsize(760, 620)
        self.place_window()
        self.s = 1.0               # window scale vs the design size
        Slider.app = self
        self.u = self.REF_U
        self._fonts = {}
        self._redraw_job = None
        self.view = "foot"
        self.follow = True
        self.hover = None
        self.last_press = None
        self.prev_down = set()

        st = self.stage = tk.Frame(r, bg=BG, width=self.REF_W, height=self.REF_H)
        st.pack_propagate(False)
        st.place(relx=0.5, rely=0.5, anchor="center")
        top = tk.Frame(st, bg=BG); top.pack(fill="x", padx=28, pady=(22, 0))
        self.state = tk.Label(top, text="", bg=BG, fg=FG, font=self.font(34), anchor="w")
        self.state.pack(side="left")
        right = tk.Frame(top, bg=BG); right.pack(side="right")
        self.tab_btns = {}
        for m, label in (("foot", "On foot"), ("drive", "Driving")):
            b = tk.Label(right, text=label, bg=BG, fg=DIM, font=self.font(11), padx=16, pady=8,
                         cursor="hand2")
            b.pack(side="left", padx=(6, 0))
            b.bind("<Button-1>", lambda e, m=m: self.pick_tab(m))
            self.tab_btns[m] = b
        self.sub = tk.Label(st, text="", bg=BG, fg=DIM, font=self.font(10, False), anchor="w")
        self.sub.pack(fill="x", padx=30)
        self.padline = tk.Label(st, text="", bg=BG, fg=MUTE, font=self.font(10, False), anchor="w")
        self.padline.pack(fill="x", padx=30, pady=(2, 14))

        self.kb = tk.Canvas(st, bg=BG, highlightthickness=0, width=int(U * 15.4 + 8), height=int(self.REF_U * 6.4 + 8))
        self.kb.pack(padx=28, fill="x")
        r.bind("<Configure>", self.on_resize)
        self.kb.bind("<Configure>", self.center)     # re-centre once the canvas has its new width
        self.keys = {}
        self.draw_keyboard()

        # inspector: what the key under the mouse (or the last key pressed) does
        self.editing = None
        self.panel_name = None
        self.ip = tk.Canvas(st, bg=PANEL, highlightthickness=0, height=300)
        self.ip.pack(fill="x", padx=28, pady=(16, 0))
        self.ip.bind("<Configure>", lambda e: self.paint_panel())
        r.bind("<Escape>", lambda e: self.stop_edit())

        bottom = tk.Frame(st, bg=BG); bottom.pack(fill="x", padx=28, pady=(16, 22))
        self.bottom = bottom
        sl = tk.Frame(bottom, bg=BG); sl.pack(side="left", fill="x", expand=True)
        a = eng.settings.aim
        self.sliders = {}
        self.last_mode = None
        for i, (key, label, lo, hi, res) in enumerate((
                ("sensitivity", "Mouse speed  ·  how far the camera turns for a mouse move", 0.2, 12.0, 0.1),
                ("anti_deadzone", "Starting push  ·  raise if tiny mouse moves do nothing", 0.0, 0.7, 0.01),
                ("curve", "Small moves  ·  lower = small moves turn more", 0.3, 3.0, 0.05))):
            sl.columnconfigure(i, weight=1, uniform="s")
            w = Slider(sl, label, lo, hi, res, getattr(a, key), lambda k=key: self.set_aim(k))
            w.c.grid(row=0, column=i, sticky="ew", padx=(0, 26), pady=(0, 6))
            self.sliders[key] = w
        foot = tk.Frame(sl, bg=BG); foot.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self.inv = tk.BooleanVar(value=a.invert_y)
        tk.Checkbutton(foot, text="Invert Y", variable=self.inv, command=lambda: self.set_aim("invert_y"),
                       bg=BG, fg=DIM, selectcolor=BG, activebackground=BG, activeforeground=FG,
                       font=self.font(9, False)).pack(side="left")
        advanced = tk.Button(foot, text="Advanced aim…", command=self.open_aim_settings)
        advanced.pack(side="left", padx=(14, 0))
        other = "PlayStation" if eng.xbox else "Xbox"
        sw = tk.Label(foot, text=f"Playing on {other}? Switch", bg=BG, fg=MUTE, font=self.font(9, False), cursor="hand2")
        sw.pack(side="left", padx=(18, 0))
        sw.bind("<Button-1>", lambda e: self.switch_console())
        reset = tk.Label(foot, text="Reset this layout", bg=BG, fg=MUTE, font=self.font(9, False), cursor="hand2")
        reset.pack(side="right", padx=(0, 18))
        reset.bind("<Button-1>", lambda e: self.reset_layout())

        self.pads = [(top, 28, (22, 0)), (self.sub, 30, 0), (self.padline, 30, (2, 14)), (self.kb, 28, 0),
                     (self.ip, 28, (16, 0)), (bottom, 28, (16, 22))]
        r.protocol("WM_DELETE_WINDOW", self.quit)
        self.show("foot")
        self.inspect(None)
        self.refresh()

    # -- keyboard
    # -- window placement: never on the main (gaming) monitor by default
    def place_window(self):
        mons = monitors()
        saved = self.eng.settings.window
        if saved is not None:
            x, y, w, h = (int(v) for v in saved)
            if any(l <= x + 40 < r and t <= y + 20 < b for (l, t, r, b), _ in mons):
                self.root.geometry(f"{w}x{h}+{x}+{y}")
                return
        side = [m for m in mons if not m[1]]
        pick = min(side, key=lambda m: (m[0][2] - m[0][0]) * (m[0][3] - m[0][1])) if side else \
            (mons[0] if mons else None)
        if pick:
            l, t, r, b = pick[0]
            w, h = min(1300, r - l - 60), min(980, b - t - 60)
            self.root.geometry(f"{w}x{h}+{l + 30}+{t + 30}")

    def save_window(self):
        try:
            self.root.update_idletasks()
            geometry = (self.root.winfo_x(), self.root.winfo_y(),
                        self.root.winfo_width(), self.root.winfo_height())
            self._commit_settings(replace(self.eng.settings, window=geometry))
        except Exception:
            pass

    KB_ROWS = 6.4   # keyboard height in key units (mouse column is the tallest part)

    REF_W, REF_H, REF_U = 1300, 1050, 66   # the design: window size and keyboard key size

    def on_resize(self, event=None):
        if event is not None and event.widget is not self.root:
            return
        if self._redraw_job:
            self.root.after_cancel(self._redraw_job)
        self._redraw_job = self.root.after(40, self.relayout)

    def relayout(self):
        self._redraw_job = None
        r = self.root
        z = max(0.4, min(r.winfo_width() / self.REF_W, r.winfo_height() / self.REF_H))
        if abs(z - self.s) < 0.004 and self.keys:
            return
        self.s = z
        for (size, bold), f in self._fonts.items():
            f.configure(size=max(4, round(size * z)))
        self.stage.config(width=round(self.REF_W * z), height=round(self.REF_H * z))
        for w, px, py in self.pads:
            sc = lambda v: tuple(round(i * z) for i in v) if isinstance(v, tuple) else round(v * z)
            w.pack_configure(padx=sc(px), pady=sc(py))
        for b in self.tab_btns.values():
            b.config(padx=round(16 * z), pady=round(8 * z))
        self.ip.config(height=300 * z)
        for sl in self.sliders.values():
            sl.draw()
        self.redraw()
        self.paint_panel()

    def redraw(self):
        self.kb.delete("all")
        self.keys = {}
        z = self.s
        self.kb.config(height=int((self.u * self.KB_ROWS + 8) * z))
        self.draw_keyboard()          # drawn at design size...
        self.kb.scale("all", 0, 0, z, z)   # ...then scaled
        self.center()
        self.prev_down = set()
        self.show(self.view, self.follow)

    def center(self, event=None):
        box = self.kb.bbox("all")
        if box:
            dx = (self.kb.winfo_width() - (box[2] - box[0])) / 2 - box[0]
            if abs(dx) > 1:
                self.kb.move("all", dx, 0)

    def font(self, size, bold=True):
        """Font at design size `size`, shown at size * scale. One object per size: when the window
        is resized every text using it resizes with it."""
        key = (size, bold)
        if key not in self._fonts:
            self._fonts[key] = tkfont.Font(family=FONT, size=max(4, round(size * self.s)),
                                           weight="bold" if bold else "normal")
        return self._fonts[key]

    def fit(self, text, width, start, bold=True):
        for size in range(start, 6, -1):
            if self.font(size, bold).measure(text) <= width:
                return self.font(size, bold)
        return self.font(6, bold)

    def draw_keyboard(self):
        U = self.u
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
        self.kb.create_text(mx + 2, 4 + U * 0.3, text="MOUSE", fill=MUTE, font=self.font(8), anchor="w")
        for i, n in enumerate(MOUSE_INPUTS):
            self._key(n, mx, 4 + U * 0.62 + i * (mh + g * 0.6), mw, mh)

    def _key(self, name, x, y, w, h, row=False):
        c = self.kb
        reserved = name in RESERVED or name == self.eng.settings.toggle_key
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
                          text="on / off" if name == "F10" else "Alt+Tab")
        else:
            for item in (body, bar, act, act2, sym):
                c.tag_bind(item, "<Button-1>", lambda e, n=name: self.edit(n, e))
                c.tag_bind(item, "<Enter>", lambda e, n=name: self.on_hover(n))
                c.tag_bind(item, "<Leave>", lambda e, n=name: self.on_hover(None, n))
        self.keys[name] = {"body": body, "bar": bar, "act": act, "act2": act2, "sym": sym,
                           "reserved": reserved, "w": w, "x": x, "y": y, "h": h}

    def show(self, mode, follow=True):
        """Every key shows both jobs at once: on foot above, driving below. The layout that is
        live right now is bright, the other one dim. `mode` is only which one a click edits."""
        self.view, self.follow = mode, follow
        live = self.eng.mode
        for m, b in self.tab_btns.items():
            on = m == live
            b.config(fg=BG if on else DIM, bg=(OK if self.eng.live else FG) if on else BG)
        lays = self.eng.settings.layouts
        start = 12
        for name, k in self.keys.items():
            if k["reserved"]:
                continue
            tf, td = lays["foot"].get(name, []), lays["drive"].get(name, [])
            sf, sd = describe("foot", tf)[0], describe("drive", td)[0]
            t = tf if live == "foot" else td
            col = describe(live, t)[3]
            main = [x for x in t if x != "MODE"]
            glyph = TARGETS[main[0]] if main else ("⇄" if t else "")
            if main and main[0].startswith("LS_"):
                glyph = ""
            x, y, x1, y1 = self.kb.bbox(k["body"])   # where the key is now (scaled and re-centred)
            z = self.s
            h, w = y1 - y, k["w"] * z
            side = not (h > self.u * 0.8 * z or w < 200 * z)   # short wide mouse rows: text beside the name
            tx = x + (92 if side else 8) * z
            if side:
                w -= 110 * z                   # ...and clear of the button badge on the right
            if True:                           # one job per key: the layout on screen
                self.kb.coords(k["act"], tx, y + h * (0.45 if side else 0.62))
                one = sf if live == "foot" else sd
                self.kb.itemconfig(k["act"], text=one, fill=FG if t else MUTE, font=self.fit(one, w - 14 * z, start))
                self.kb.itemconfig(k["act2"], text="")
            else:
                small = max(7, start - 2)
                top, bot = (sf or "–"), (sd or "–")
                self.kb.coords(k["act"], tx, y + h * (0.30 if side else 0.47))
                self.kb.coords(k["act2"], tx, y + h * (0.66 if side else 0.74))
                self.kb.itemconfig(k["act"], text=top, font=self.fit(top, w - 14 * z, start if live == "foot" else small),
                                   fill=(FG if tf else MUTE) if live == "foot" else DIM)
                self.kb.itemconfig(k["act2"], text=bot, font=self.fit(bot, w - 14 * z, start if live == "drive" else small),
                                   fill=(FG if td else MUTE) if live == "drive" else DIM)
            self.kb.itemconfig(k["sym"], text=glyph, fill=col)
            self.kb.itemconfig(k["bar"], fill=col if t else BG)
            k["base"] = KEY if (tf or td) else BG
            sel = name == self.editing
            self.kb.itemconfig(k["body"], fill=KEYHI if sel or name in self.prev_down else k["base"],
                               outline=FG if sel else ("" if (tf or td) else EDGE), width=2 if sel else 1)
        self.inspect(self.hover)

    def pick_tab(self, m):
        with self.eng.lock:
            if self.eng.mode != m:
                self.eng.flip_mode()
        self.show(m)

    def pick_edit(self, m):
        self.show(m, follow=False)

    def on_hover(self, name, leaving=None):
        if name is None and leaving != self.hover:
            return
        self.hover = name
        self.inspect(name)

    def inspect(self, name):
        self.panel_name = name
        self.paint_panel()

    def paint_panel(self):
        c = self.ip
        c.delete("all")
        z = self.s
        W = max(c.winfo_width() / z, 600)       # design units
        self.pad_items = {}
        if self.editing:
            self.paint_picker(W)
        elif not self.panel_name:
            self.paint_pad(W)
        else:
            self.paint_text(W)
        c.scale("all", 0, 0, z, z)
        if self.pad_items:
            self.update_pad()

    def paint_text(self, W):
        c, name = self.ip, self.panel_name
        c.create_text(26, 26, text=SHORT.get(name, name).upper(), fill=DIM, font=self.font(9), anchor="w")
        half = (W - 52) / 2
        for i, (m, where) in enumerate((("foot", "ON FOOT"), ("drive", "DRIVING"))):
            t = self.eng.settings.layouts[m].get(name, [])
            short, long, ps, col = describe(m, t)
            on = m == self.eng.mode
            x = 26 + i * half
            c.create_text(x, 52, text=where + ("   ·   NOW" if on else ""), fill=OK if on else MUTE,
                          font=self.font(9), anchor="w")
            c.create_text(x - 2, 92, text=short or "Nothing", fill=(FG if on else DIM) if t else MUTE,
                          font=self.fit(short or "Nothing", (half - 30) * self.s, 28), anchor="w")
            c.create_text(x, 128, text=long, fill=DIM, font=self.font(10, False), anchor="w")
            if t:
                c.create_text(x, 150, text=ps, fill=col, font=self.font(9), anchor="w")
        c.config(height=300 * self.s)      # same height as the controller: hovering doesn't jump the window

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
        lay = self.eng.settings.layouts[self.eng.mode]
        ks = [SHORT.get(k, k) for k, v in lay.items() if target in v]
        return " / ".join(ks[:2]) + (" …" if len(ks) > 2 else "")

    def paint_pad(self, W):
        """The console's controller. The game says "press L3"? Find L3 here: it names your key."""
        c = self.ip
        H = 300
        c.config(height=H * self.s)
        mode = self.eng.mode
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
            col = COLOR.get(t, FG)
            if shape == "circle":
                body_id = c.create_oval(x0, y0, x0 + w, y0 + h, fill=KEY, outline=EDGE)
            else:
                body_id = rrect(c, x0, y0, x0 + w, y0 + h, min(9, h / 2), fill=KEY, outline=EDGE)
            g = self.GLYPH.get(t, t)
            gl = c.create_text(cx + x, top + y, text=g, fill=col, font=f_glyph) if g else None
            key = self.keys_for(t)
            act = ACTIONS[mode].get(t, ("",))[0]
            lab = f"{key}  ·  {act}" if key and act else (key or "")
            lx, ly, anc = {"w": (x0 - 8, top + y, "e"), "e": (x0 + w + 8, top + y, "w"),
                           "n": (cx + x, y0 - 8, "s"), "s": (cx + x, y0 + h + (24 if t in ("L3", "R3") else 8), "n"),
                           "c": (cx + x, top + y, "c")}[side]
            if t in ("L1", "L2", "R1", "R2"):
                lx = x0 - 10 if side == "w" else x0 + w + 10
            label = c.create_text(lx, ly, text=lab or "—", fill=FG if key else MUTE,
                                  font=f_lab if key else self.font(8, False), anchor=anc)
            if t in ("L1", "L2", "R1", "R2", "TOUCHPAD", "SHARE", "OPTIONS", "L3", "R3"):
                name = ({"TOUCHPAD": "view", "SHARE": "view", "OPTIONS": "menu"} if self.eng.xbox else
                        {"TOUCHPAD": "touchpad", "SHARE": "create", "OPTIONS": "options"}).get(t, TARGETS.get(t, t))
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

    def update_pad(self):
        items = getattr(self, "pad_items", None)
        if not items:
            return
        e, c, z = self.eng, self.ip, self.s
        state = e.controller_state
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

    def paint_picker(self, W):
        c = self.ip
        name, mode = self.editing, self.view
        cur = self.eng.settings.layouts[mode].get(name, [])
        where = "ON FOOT" if mode == "foot" else "DRIVING"
        c.create_text(26, 28, text=f"{SHORT.get(name, name).upper()}  DOES …", fill=FG,
                      font=self.font(13), anchor="w")
        px = 26 + self.font(13).measure(f"{SHORT.get(name, name).upper()}  DOES …") / self.s + 18
        for m, lab in (("foot", "ON FOOT"), ("drive", "WHEN DRIVING")):
            on = m == mode
            pw = self.font(9).measure(lab) / self.s + 24
            b = rrect(c, px, 15, px + pw, 41, 13, fill=FG if on else PANEL, outline="" if on else EDGE)
            tx = c.create_text(px + pw / 2, 28, text=lab, fill=BG if on else DIM, font=self.font(9))
            for it in (b, tx):
                c.tag_bind(it, "<Button-1>", lambda e, m=m: self.pick_edit(m))
            px += pw + 8
        cols = max(4, int((W - 40 + 10) // 158))
        cw, ch, gap = (W - 40 - (cols - 1) * 10) / cols, 50, 10
        y0 = 52
        for i, t in enumerate(MENU_ORDER):
            x = 20 + (i % cols) * (cw + gap)
            y = y0 + (i // cols) * (ch + gap)
            on = t in cur
            col = COLOR.get(t, FG)
            body = rrect(c, x, y, x + cw, y + ch, 9, fill=KEYHI if on else KEY,
                         outline=col if on else "", width=2)
            act = ACTIONS[mode].get(t, (PS_NAME[t],))[0]
            a1 = c.create_text(x + 14, y + 18, text=act, fill=FG, font=self.font(11), anchor="w")
            a2 = c.create_text(x + 14, y + 36, text=PS_NAME[t], fill=col, font=self.font(8), anchor="w")
            for it in (body, a1, a2):
                c.tag_bind(it, "<Button-1>", lambda e, t=t: self.assign(name, t))
                c.tag_bind(it, "<Enter>", lambda e: c.config(cursor="hand2"))
                c.tag_bind(it, "<Leave>", lambda e: c.config(cursor=""))
        rows = -(-len(MENU_ORDER) // cols)
        y = y0 + rows * (ch + gap) + 6

        def pill(x, label, cmd, fill, fg, anchor_right=False):
            f = self.font(10)
            w = f.measure(label) / self.s + 32
            x0 = x - w if anchor_right else x
            b = rrect(c, x0, y, x0 + w, y + 36, 18, fill=fill, outline=EDGE if fill == PANEL else "")
            tx = c.create_text(x0 + w / 2, y + 18, text=label, fill=fg, font=f)
            for it in (b, tx):
                c.tag_bind(it, "<Button-1>", lambda e: cmd())
                c.tag_bind(it, "<Enter>", lambda e: c.config(cursor="hand2"))
                c.tag_bind(it, "<Leave>", lambda e: c.config(cursor=""))
            return w

        sw = "MODE" in cur
        x = 20
        x += pill(x, ("⇄  Also switches layout: ON" if sw else "⇄  Also switches layout: off"),
                  lambda: self.toggle_mode_flag(name), COLOR["MODE"] if sw else PANEL,
                  BG if sw else DIM) + 10
        pill(x, "Clear", lambda: self.assign(name, None), PANEL, DIM)
        pill(W - 20, "Done", self.stop_edit, FG, BG, anchor_right=True)
        c.config(height=max(300, y + 56) * self.s)

    # -- editing
    def edit(self, name, event=None):
        self.editing = None if self.editing == name else name
        self.sync_bottom()
        self.show(self.view, self.follow)

    def sync_bottom(self):
        # the picker takes the sliders' space while it's open
        if self.editing:
            self.bottom.pack_forget()
        elif not self.bottom.winfo_ismapped():
            self.bottom.pack(fill="x", padx=28, pady=(16, 22))

    def stop_edit(self):
        if self.editing:
            self.editing = None
            self.sync_bottom()
            self.show(self.eng.mode)

    def _commit_settings(self, settings: Settings):
        self.repository.save(settings)
        self.eng.apply_settings(settings)

    def _save_layout(self, layout):
        self._commit_settings(self.eng.settings.with_layout(self.view, layout))
        self.show(self.view, self.follow)

    def assign(self, name, target):
        lay = dict(self.eng.settings.layouts[self.view])
        keep_mode = "MODE" in lay.get(name, ())
        new = ([target] if target else []) + (["MODE"] if keep_mode and target else [])
        if new:
            lay[name] = new
        else:
            lay.pop(name, None)
        self._save_layout(lay)

    def toggle_mode_flag(self, name):
        lay = dict(self.eng.settings.layouts[self.view])
        had = "MODE" in lay.get(name, ())
        cur = [t for t in lay.get(name, ()) if t != "MODE"] + ([] if had else ["MODE"])
        if cur:
            lay[name] = cur
        else:
            lay.pop(name, None)
        self._save_layout(lay)

    def reset_layout(self):
        self._save_layout(default_layout(self.view))

    def switch_console(self):
        """Save the other console and restart Rewire with its virtual controller."""
        console = "ps" if self.eng.xbox else "xbox"
        self._commit_settings(self.eng.settings.with_console(console))
        self.quit()
        subprocess.Popen([os.path.join(os.path.dirname(sys.executable), "pythonw.exe"), ENTRY_POINT],
                         cwd=HERE)

    def open_aim_settings(self):
        from .presentation.aim_settings import open_aim_settings
        open_aim_settings(self.root, self.eng.settings, self._commit_settings)

    def set_aim(self, key):
        value = bool(self.inv.get()) if key == "invert_y" else round(self.sliders[key].value, 3)
        self._commit_settings(self.eng.settings.with_aim(key, value))

    # -- live refresh
    def refresh(self):
        e = self.eng
        tk_ = e.settings.toggle_key
        if e.live:
            self.state.config(text="PLAYING", fg=OK)
            self.sub.config(text=f"Your keys and mouse are the controller now.  {tk_} or Alt+Tab stops it.  "
                                 + ("It switches to driving keys by itself when you get in a car (Caps Lock if it misses)." if e.eyes else
                                    "Caps Lock swaps between on-foot and driving keys."))
        elif e.armed:
            self.state.config(text="READY", fg=ACC)
            self.sub.config(text=f"Return to the selected game window, or press {tk_} to disarm.")
        else:
            self.state.config(text="OFF", fg=MUTE)
            msg = f"Focus the game window and press {tk_} to bind it."
            if e.capture_failed.is_set():
                msg = "Input capture failed. Restart Rewire before playing."
            elif e.error:
                msg = "Stopped after an error (see errors.log).   " + msg
            self.sub.config(text=msg)
        if e.real.name:
            self.padline.config(text=f"🎮  {e.real.name} connected: its buttons work too. Its sticks pause while keys + mouse are on.",
                                fg=SYM["TRIANGLE"])
        else:
            self.padline.config(text="🎮  Keyboard + mouse mode (physical controller optional on PlayStation).",
                                fg=MUTE)
        if (e.mode, e.live) != self.last_mode:
            self.last_mode = (e.mode, e.live)
            self.show(self.view if self.editing else e.mode)
        held = e.held_inputs()
        new = held - self.prev_down
        if new:
            self.last_press = sorted(new)[0]
        for name in held ^ self.prev_down:
            k = self.keys.get(name)
            if k and not k["reserved"]:
                self.kb.itemconfig(k["body"], fill=KEYHI if name in held or name == self.editing
                                   else k.get("base", KEY))
        self.prev_down = held
        self.update_pad()
        self.root.after(33, self.refresh)

    def quit(self):
        self.save_window()
        self.eng.running = False
        self.root.after(80, self.root.destroy)
