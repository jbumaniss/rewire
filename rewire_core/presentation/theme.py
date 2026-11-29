"""Presentation colors and per-console labels; domain mappings remain unchanged."""
from ..mappings import TARGETS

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


class PresentationProfile:
    def __init__(self, console):
        self.glyphs = dict(TARGETS)
        self.names = dict(PS_NAME)
        self.colors = dict(COLOR)
        self.symbol_colors = dict(SYM)
        self.actions = {mode: dict(values) for mode, values in ACTIONS.items()}
        if console == "xbox":
            self.names.update(XBOX_NAME)
            for target, (glyph, color) in XBOX_LOOK.items():
                self.glyphs[target] = glyph
                if color:
                    self.symbol_colors[target] = color
                    self.colors[target] = color
            for actions in self.actions.values():
                actions["PS"] = ("Xbox menu", "Xbox button")
                actions["SHARE"] = ("View", "View button")

    def describe(self, mode, targets):
        """-> (short action, long action, ps label, colour) for a key's targets."""
        main = [t for t in targets if t != "MODE"]
        if not targets:
            return "", "Not bound", "", MUTE
        if not main:
            s, l = self.actions[mode]["MODE"]
            return s, l, self.names["MODE"], self.colors["MODE"]
        t = main[0]
        s, l = self.actions[mode].get(t, (self.names[t], self.names[t]))
        if "L3" in main and "R3" in main:
            return "Ability", "Special ability · both sticks clicked at once", "L3 + R3", self.colors.get("L3", FG)
        if "MODE" in targets:
            if t == "TRIANGLE":
                s, l = ("Get in", "Enter a vehicle · switches to the driving layout") if mode == "foot" else \
                       ("Get out", "Exit the vehicle · switches to the on-foot layout")
            else:
                l += " · also switches layout"
        return s, l, self.names[t], self.colors.get(t, FG)


