"""Low-level keyboard, mouse and raw-input message loop."""
import ctypes
import ctypes.wintypes as wt
import struct

from .win32 import u32, k32, KBD, MSLL, HOOKPROC, WNDPROC, WNDCLASSEXW, RAWINPUTDEVICE

def input_thread(eng, ready):
    hinst = k32.GetModuleHandleW(None)
    WM_KEYDOWN, WM_SYSKEYDOWN = 0x100, 0x104
    mouse_names = {0x201: ("LMB", 1), 0x202: ("LMB", 0), 0x204: ("RMB", 1), 0x205: ("RMB", 0),
                   0x207: ("MMB", 1), 0x208: ("MMB", 0)}

    def kb_proc(n, w, l):
        if n == 0:
            ev = ctypes.cast(l, ctypes.POINTER(KBD)).contents
            if not (ev.flags & 0x10):  # ignore injected keys
                if eng.on_key(ev.vk, w in (WM_KEYDOWN, WM_SYSKEYDOWN), bool(ev.flags & 0x20)):
                    return 1
        return u32.CallNextHookEx(None, n, w, l)

    def ms_proc(n, w, l):
        if n == 0 and w != 0x200:
            ev = ctypes.cast(l, ctypes.POINTER(MSLL)).contents
            if w in mouse_names:
                name, down = mouse_names[w]
                if eng.on_mouse(name, down):
                    return 1
            elif w in (0x20B, 0x20C):
                xb = "Mouse4" if (ev.data >> 16) == 1 else "Mouse5"
                if eng.on_mouse(xb, w == 0x20B):
                    return 1
            elif w == 0x20A:
                delta = ctypes.c_short(ev.data >> 16).value
                if eng.on_mouse("WheelUp" if delta > 0 else "WheelDown", True):
                    return 1
        return u32.CallNextHookEx(None, n, w, l)

    buf = ctypes.create_string_buffer(64)

    def wnd_proc(h, msg, w, l):
        if msg == 0x00FF:  # WM_INPUT
            size = wt.UINT(64)
            if u32.GetRawInputData(l, 0x10000003, buf, ctypes.byref(size), 24) > 0:
                if struct.unpack_from("<I", buf, 0)[0] == 0:
                    flags, _, _, lx, ly = struct.unpack_from("<HxxIIii", buf, 24)
                    if not (flags & 1):
                        eng.on_raw(lx, ly)
        return u32.DefWindowProcW(h, msg, w, l)

    kb_cb, ms_cb, wp_cb = HOOKPROC(kb_proc), HOOKPROC(ms_proc), WNDPROC(wnd_proc)
    wc = WNDCLASSEXW(cbSize=ctypes.sizeof(WNDCLASSEXW), lpfnWndProc=wp_cb, hInstance=hinst,
                     lpszClassName="RewireRaw")
    u32.RegisterClassExW(ctypes.byref(wc))
    hwnd = u32.CreateWindowExW(0, "RewireRaw", "rewire", 0, 0, 0, 0, 0, None, None, hinst, None)
    rid = RAWINPUTDEVICE(1, 2, 0x100, hwnd)  # mouse, RIDEV_INPUTSINK
    u32.RegisterRawInputDevices(ctypes.byref(rid), 1, ctypes.sizeof(rid))
    h1 = u32.SetWindowsHookExW(13, kb_cb, hinst, 0)
    h2 = u32.SetWindowsHookExW(14, ms_cb, hinst, 0)
    ready.append(k32.GetCurrentThreadId())
    msg = wt.MSG()
    while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        u32.TranslateMessage(ctypes.byref(msg)); u32.DispatchMessageW(ctypes.byref(msg))
    u32.UnhookWindowsHookEx(h1); u32.UnhookWindowsHookEx(h2)
