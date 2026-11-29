"""GTA vehicle-card heuristic; no Windows dependency."""
import numpy as np

CARD = (0.0165, 0.697, 0.174, 0.8127)


def has_card(a):
    """a = the CARD region as an RGB array. -> (yes/no, the numbers behind it)."""
    h, w, _ = a.shape
    lum = a.astype(np.int16).sum(2) // 3
    title = lum[int(h * 0.14):int(h * 0.60), int(w * 0.06):int(w * 0.94)]     # name on a dark plate
    strip = lum[int(h * 0.72):int(h * 0.95), int(w * 0.06):int(w * 0.94)]     # grey band with the icons
    above = lum[:max(1, int(h * 0.06)), int(w * 0.06):int(w * 0.94)]          # the road, just over the card
    dark = float(np.median(title))
    text = float((title > 185).mean())                                       # white letters
    plate = float((title < dark + 22).mean())                                # how much of it is the flat plate
    band = float(np.median(strip))
    edge = float(np.median(above)) - dark
    px = a[int(h * 0.72):int(h * 0.95)].astype(np.int16)
    green = float(((px[..., 1] > px[..., 0] + 35) & (px[..., 1] > px[..., 2] + 25)).mean())
    ok = dark < 75 and 0.02 < text < 0.35 and plate > 0.55 and 8 < band - dark < 90 and (edge > 25 or green > 0.01)
    return ok, f"dark {dark:.0f} text {text:.2f} plate {plate:.2f} band {band - dark:+.0f} edge {edge:+.0f} green {green:.3f}"



def detect_vehicle(frame):
    """Crop the centered 16:9 game picture before applying the heuristic."""
    if frame is None:
        return None
    h, w = frame.shape[:2]
    if w < 320 or h < 180 or not frame[::32, ::32].any():
        return None
    pw, ph = (w, round(w * 9 / 16)) if w * 9 <= h * 16 else (round(h * 16 / 9), h)
    ox, oy = (w - pw) // 2, (h - ph) // 2
    x0, x1 = ox + round(CARD[0] * pw), ox + round(CARD[2] * pw)
    y0, y1 = oy + round(CARD[1] * ph), oy + round(CARD[3] * ph)
    return has_card(frame[y0:y1, x0:x1])[0]
