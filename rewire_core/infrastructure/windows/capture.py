"""One Win32 client-window capture implementation, with deterministic GDI cleanup."""
import ctypes
import ctypes.wintypes as wt

from ...win32 import u32

gdi = ctypes.WinDLL("gdi32", use_last_error=True)
u32.GetDC.argtypes = [wt.HWND]
u32.GetDC.restype = wt.HDC
u32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
u32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
u32.GetClientRect.restype = wt.BOOL
u32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
u32.PrintWindow.restype = wt.BOOL
gdi.CreateCompatibleDC.argtypes = [wt.HDC]
gdi.CreateCompatibleDC.restype = wt.HDC
gdi.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
gdi.CreateCompatibleBitmap.restype = wt.HBITMAP
gdi.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi.SelectObject.restype = wt.HGDIOBJ
gdi.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT,
                          ctypes.c_void_p, ctypes.c_void_p, wt.UINT]
gdi.GetDIBits.restype = ctypes.c_int
gdi.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi.DeleteDC.argtypes = [wt.HDC]


class WindowCapture:
    def grab(self, hwnd):
        import numpy as np

        rect = wt.RECT()
        if not u32.GetClientRect(hwnd, ctypes.byref(rect)):
            return None
        w, h = rect.right, rect.bottom
        if w <= 0 or h <= 0 or w * h > 16_777_216:
            return None
        dc = mdc = bmp = old = None
        try:
            dc = u32.GetDC(hwnd)
            if not dc:
                return None
            mdc = gdi.CreateCompatibleDC(dc)
            bmp = gdi.CreateCompatibleBitmap(dc, w, h)
            if not mdc or not bmp:
                return None
            old = gdi.SelectObject(mdc, bmp)
            if not old or old == ctypes.c_void_p(-1).value:
                old = None
                return None
            ok = u32.PrintWindow(hwnd, mdc, 3)
            if not gdi.SelectObject(mdc, old):
                return None
            old = None
            if not ok:
                return None
            hdr = (ctypes.c_uint32 * 10)(40, w, (-h) & 0xFFFFFFFF, 1 | (32 << 16), 0, 0, 0, 0, 0, 0)
            buf = ctypes.create_string_buffer(w * h * 4)
            if gdi.GetDIBits(mdc, bmp, 0, h, buf, hdr, 0) != h:
                return None
            return np.frombuffer(buf, np.uint8).reshape(h, w, 4)[..., 2::-1]
        finally:
            if old:
                gdi.SelectObject(mdc, old)
            if bmp:
                gdi.DeleteObject(bmp)
            if mdc:
                gdi.DeleteDC(mdc)
            if dc:
                u32.ReleaseDC(hwnd, dc)
