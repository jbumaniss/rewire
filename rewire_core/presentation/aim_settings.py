"""Advanced aim editor; no runtime internals or hardware dependencies."""
from dataclasses import replace
import tkinter as tk
from tkinter import messagebox, ttk
from math import isfinite
from ..domain.settings import AIM_LIMITS


FIELDS = (
    ("look_horizontal", "Look horizontal multiplier"),
    ("look_vertical", "Look vertical multiplier"),
    ("aim_horizontal", "Aim horizontal multiplier"),
    ("aim_vertical", "Aim vertical multiplier"),
    ("window_ms", "Input window (ms)"),
    ("smoothing_ms", "Smoothing (ms)"),
    ("full_scale_cps", "Full-scale mouse counts/s"),
)


def open_aim_settings(parent, settings, commit):
    dialog = tk.Toplevel(parent)
    dialog.title("Advanced aim")
    dialog.transient(parent)
    dialog.resizable(False, False)
    dialog.grab_set()
    panel = ttk.Frame(dialog, padding=16)
    panel.grid(sticky="nsew")
    variables = {}
    for row, (key, title) in enumerate(FIELDS):
        lo, hi = AIM_LIMITS[key]
        ttk.Label(panel, text=title).grid(row=row, column=0, sticky="w", pady=4)
        var = tk.StringVar(value=str(getattr(settings.aim, key)))
        ttk.Entry(panel, textvariable=var, width=12).grid(row=row, column=1, padx=12)
        ttk.Label(panel, text=f"{lo:g}–{hi:g}").grid(row=row, column=2, sticky="w")
        variables[key] = var
    vehicle_detection = tk.BooleanVar(value=settings.vehicle_detection)
    ttk.Checkbutton(panel, text="Automatic vehicle detection", variable=vehicle_detection).grid(
        row=len(FIELDS), column=0, columnspan=3, sticky="w", pady=8
    )

    def save():
        values = {}
        for key, title in FIELDS:
            lo, hi = AIM_LIMITS[key]
            try:
                value = float(variables[key].get())
                if not isfinite(value) or not lo <= value <= hi:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid value", f"{title}: enter a number from {lo:g} to {hi:g}.", parent=dialog)
                return
            values[key] = value
        try:
            commit(replace(settings, aim=replace(settings.aim, **values),
                           vehicle_detection=vehicle_detection.get()))
        except OSError as exc:
            messagebox.showerror("Settings not saved", str(exc), parent=dialog)
            return
        dialog.destroy()

    ttk.Button(panel, text="Cancel", command=dialog.destroy).grid(row=len(FIELDS)+1, column=1, pady=8)
    ttk.Button(panel, text="Save", command=save).grid(row=len(FIELDS)+1, column=2, pady=8)
