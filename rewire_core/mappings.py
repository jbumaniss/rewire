"""Input names and default game layouts."""

VK = {
    **{chr(c): c for c in range(0x41, 0x5B)},
    **{str(d): 0x30 + d for d in range(10)},
    "Esc": 0x1B, "Space": 0x20, "Tab": 0x09, "Enter": 0x0D, "Backspace": 0x08,
    "LShift": 0xA0, "RShift": 0xA1, "LCtrl": 0xA2, "RCtrl": 0xA3, "LAlt": 0xA4,
    "CapsLock": 0x14, "Left": 0x25, "Up": 0x26, "Right": 0x27, "Down": 0x28,
    "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73, "F5": 0x74, "F6": 0x75,
    "F10": 0x79, "F11": 0x7A, "F12": 0x7B,
}
VK_NAME = {v: k for k, v in VK.items()}
MOUSE_INPUTS = ["LMB", "RMB", "MMB", "Mouse4", "Mouse5", "WheelUp", "WheelDown"]
RESERVED = {"LAlt", "F10"}   # Alt keeps Alt+Tab; F10 arms/disarms

# target -> label shown on the keys
TARGETS = {
    "CROSS": "✕", "CIRCLE": "○", "SQUARE": "□", "TRIANGLE": "△",
    "L1": "L1", "R1": "R1", "L2": "L2", "R2": "R2", "L3": "L3", "R3": "R3",
    "OPTIONS": "☰", "SHARE": "◫", "TOUCHPAD": "▭", "PS": "PS",
    "DUP": "D↑", "DDOWN": "D↓", "DLEFT": "D←", "DRIGHT": "D→",
    "LS_UP": "↑", "LS_DOWN": "↓", "LS_LEFT": "←", "LS_RIGHT": "→",
    "MODE": "⇄",
}
BUTTON_TARGETS = frozenset(TARGETS) - {"MODE", "LS_UP", "LS_DOWN", "LS_LEFT", "LS_RIGHT", "L2", "R2"}

# GTA 6 default PS5 scheme, driven by GTA V's PC keys.
FOOT = {
    "W": ["LS_UP"], "A": ["LS_LEFT"], "S": ["LS_DOWN"], "D": ["LS_RIGHT"],
    "Space": ["CROSS"],        # jump / climb
    "LShift": ["L3"],          # run, again = sprint
    "LCtrl": ["CIRCLE"],       # crouch
    "F": ["TRIANGLE", "MODE"], # enter vehicle -> driving layout
    "E": ["TRIANGLE"],         # interact
    "R": ["SQUARE"],           # melee
    "Q": ["R1"],               # cover
    "G": ["R1"],               # quick throw (while aiming)
    "Tab": ["L1"],             # holster / weapon menu
    "C": ["R3"],               # look behind / zoom while aiming
    "M": ["TOUCHPAD"],         # map
    "P": ["OPTIONS"], "Enter": ["OPTIONS"],
    "Up": ["DUP"], "Down": ["DDOWN"], "Left": ["DLEFT"], "Right": ["DRIGHT"],
    "Z": ["DDOWN"],            # objectives / minimap
    "CapsLock": ["MODE"],
    "F1": ["PS"], "F2": ["SHARE"],
    "LMB": ["R2"], "RMB": ["L2"], "MMB": ["R3"], "Mouse4": ["L1"], "Mouse5": ["R1"],
}
DRIVE = {
    "W": ["R2"], "S": ["L2"], "A": ["LS_LEFT"], "D": ["LS_RIGHT"],
    "LCtrl": ["LS_DOWN"],      # lean back: W + Ctrl = wheelie (GTA V PC)
    "X": ["LS_UP"],            # lean forward
    "Space": ["CROSS"],        # handbrake
    "F": ["TRIANGLE", "MODE"], # exit vehicle -> on-foot layout
    "E": ["L3"], "LShift": ["L3"],  # horn / nitrous
    "H": ["CIRCLE"],           # headlights
    "C": ["R3"],               # look behind
    "R": ["SQUARE"],           # melee
    "Q": ["DLEFT"],            # radio
    "Tab": ["L1"],
    "M": ["TOUCHPAD"], "P": ["OPTIONS"], "Enter": ["OPTIONS"],
    "Up": ["DUP"], "Down": ["DDOWN"], "Left": ["DLEFT"], "Right": ["DRIGHT"],  # phone, map, indicators
    "Z": ["DDOWN"], "CapsLock": ["MODE"], "F1": ["PS"], "F2": ["SHARE"],
    "LMB": ["R1"], "RMB": ["L1"],
}
# the apps Rewire drives for each console (exe names, lower case)
CONSOLE_TARGETS = {
    "ps": ["veyra_qml_ui.exe", "chiaki.exe", "chiaki-ng.exe", "remoteplay.exe"],
    "xbox": ["veyra_qml_ui.exe", "xboxpcapp.exe", "xbox.exe", "msedge.exe", "chrome.exe", "firefox.exe", "brave.exe"],
}
