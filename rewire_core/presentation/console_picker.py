"""First-run console selection dialog."""
import tkinter as tk

from ..win32 import monitors
from .theme import BG, DIM, FG, FONT, KEY, KEYHI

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
