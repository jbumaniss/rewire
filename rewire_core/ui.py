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
from .win32 import monitors

from .presentation.theme import BG, PANEL, KEY, KEYHI, EDGE, FG, DIM, MUTE, ACC, OK, FONT, U, SHORT, MENU_ORDER, PresentationProfile
from .presentation.widgets import Slider, rrect
from .presentation.keyboard_view import KeyboardView
from .presentation.controller_preview import ControllerPreview

class App:
    def __init__(self, eng, repository: SettingsRepository):
        self.eng = eng
        self.repository = repository
        self.profile = PresentationProfile(eng.settings.console)
        r = self.root = tk.Tk()
        r.title("Rewire")
        r.configure(bg=BG)
        r.resizable(True, True)
        r.minsize(760, 620)
        self.place_window()
        self.s = 1.0               # window scale vs the design size
        self.u = self.REF_U
        self._fonts = {}
        self._redraw_job = None
        self.view = "foot"
        self.follow = True
        self.hover = None
        self.last_press = None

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
        self.keyboard = KeyboardView(self.kb, self.u, self.font, self.fit, self.profile,
                                     self.edit, self.on_hover, eng.settings.toggle_key)
        self.kb.bind("<Configure>", self.keyboard.center)
        self.keyboard.draw_keyboard()

        # inspector: what the key under the mouse (or the last key pressed) does
        self.editing = None
        self.panel_name = None
        self.ip = tk.Canvas(st, bg=PANEL, highlightthickness=0, height=300)
        self.ip.pack(fill="x", padx=28, pady=(16, 0))
        self.preview = ControllerPreview(self.ip, self.font, self.profile)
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
            w = Slider(sl, label, lo, hi, res, getattr(a, key), lambda k=key: self.set_aim(k),
                       scale=lambda: self.s, font=self.font, fit=self.fit)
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
        if abs(z - self.s) < 0.004 and self.keyboard.keys:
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
        self.keyboard.redraw(self.s, self.u * self.KB_ROWS + 8)
        self.show(self.view, self.follow)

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

    def show(self, mode, follow=True):
        self.view, self.follow = mode, follow
        live = self.eng.mode
        for m, button in self.tab_btns.items():
            on = m == live
            button.config(fg=BG if on else DIM, bg=(OK if self.eng.live else FG) if on else BG)
        self.keyboard.render(self.eng.settings.layouts, live, self.editing, self.s)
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
        self.preview.clear()
        if self.editing:
            self.paint_picker(W)
        elif not self.panel_name:
            self.preview.render(W, layout=self.eng.settings.layouts[self.eng.mode],
                                mode=self.eng.mode, xbox=self.eng.xbox, scale=z)
        else:
            self.paint_text(W)
        c.scale("all", 0, 0, z, z)
        self.preview.update(self.eng.controller_state)

    def paint_text(self, W):
        c, name = self.ip, self.panel_name
        c.create_text(26, 26, text=SHORT.get(name, name).upper(), fill=DIM, font=self.font(9), anchor="w")
        half = (W - 52) / 2
        for i, (m, where) in enumerate((("foot", "ON FOOT"), ("drive", "DRIVING"))):
            t = self.eng.settings.layouts[m].get(name, [])
            short, long, ps, col = self.profile.describe(m, t)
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
            col = self.profile.colors.get(t, FG)
            body = rrect(c, x, y, x + cw, y + ch, 9, fill=KEYHI if on else KEY,
                         outline=col if on else "", width=2)
            act = self.profile.actions[mode].get(t, (self.profile.names[t],))[0]
            a1 = c.create_text(x + 14, y + 18, text=act, fill=FG, font=self.font(11), anchor="w")
            a2 = c.create_text(x + 14, y + 36, text=self.profile.names[t], fill=col, font=self.font(8), anchor="w")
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
                  lambda: self.toggle_mode_flag(name), self.profile.colors["MODE"] if sw else PANEL,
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
                                fg=self.profile.symbol_colors["TRIANGLE"])
        else:
            self.padline.config(text="🎮  Keyboard + mouse mode (physical controller optional on PlayStation).",
                                fg=MUTE)
        if (e.mode, e.live) != self.last_mode:
            self.last_mode = (e.mode, e.live)
            self.show(self.view if self.editing else e.mode)
        pressed = self.keyboard.update_held(e.held_inputs(), self.editing)
        if pressed:
            self.last_press = pressed
        self.preview.update(e.controller_state)
        self.root.after(33, self.refresh)

    def quit(self):
        self.save_window()
        self.eng.running = False
        self.root.after(80, self.root.destroy)
