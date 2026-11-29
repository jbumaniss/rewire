"""Windows low-level input and raw mouse capture with explicit resource ownership."""
import ctypes
import ctypes.wintypes as wt
import threading

from ...application.input_capture import InputSink
from ...win32 import (
    u32, k32, KBD, MSLL, HOOKPROC, WNDPROC, WNDCLASSEXW, RAWINPUTDEVICE,
    RAWINPUTHEADER,
)
from .raw_mouse import decode_relative_mouse


WM_INPUT = 0x00FF
WM_QUIT = 0x0012
KEY_DOWN_MESSAGES = (0x0100, 0x0104)
MOUSE_BUTTON_MESSAGES = {
    0x0201: ("LMB", True), 0x0202: ("LMB", False),
    0x0204: ("RMB", True), 0x0205: ("RMB", False),
    0x0207: ("MMB", True), 0x0208: ("MMB", False),
}
RAW_INPUT = 0x10000003
RAW_INPUT_SINK = 0x100
RAW_INPUT_REMOVE = 0x1
UINT_ERROR = 0xFFFFFFFF


def _require(result, operation):
    if not result:
        raise OSError(ctypes.get_last_error(), f"{operation} failed")
    return result


class WindowsInputBackend:
    def __init__(self, sink: InputSink):
        self._sink = sink
        self._thread_id = None
        self._thread_lock = threading.Lock()

    def interrupt(self):
        with self._thread_lock:
            if self._thread_id is not None:
                _require(u32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0), "PostThreadMessageW")

    def run(self, ready, stopping):
        hinst = _require(k32.GetModuleHandleW(None), "GetModuleHandleW")
        class_name = "RewireRaw"
        hwnd = h1 = h2 = None
        registered_class = registered_raw = False
        callback_error = None
        header_size = ctypes.sizeof(RAWINPUTHEADER)
        buffer = ctypes.create_string_buffer(header_size + 24)

        def callback_failed(exc):
            nonlocal callback_error
            callback_error = exc
            u32.PostQuitMessage(1)

        def kb_proc(n, w, l):
            try:
                if n == 0 and not stopping.is_set() and callback_error is None:
                    ev = ctypes.cast(l, ctypes.POINTER(KBD)).contents
                    if not (ev.flags & 0x10):
                        if self._sink.on_key(ev.vk, w in KEY_DOWN_MESSAGES, bool(ev.flags & 0x20)):
                            return 1
            except Exception as exc:
                callback_failed(exc)
            return u32.CallNextHookEx(None, n, w, l)

        def ms_proc(n, w, l):
            try:
                if n == 0 and w != 0x0200 and not stopping.is_set() and callback_error is None:
                    ev = ctypes.cast(l, ctypes.POINTER(MSLL)).contents
                    if w in MOUSE_BUTTON_MESSAGES:
                        name, down = MOUSE_BUTTON_MESSAGES[w]
                    elif w in (0x020B, 0x020C):
                        name, down = ("Mouse4" if (ev.data >> 16) == 1 else "Mouse5"), w == 0x020B
                    elif w == 0x020A:
                        delta = ctypes.c_short(ev.data >> 16).value
                        name, down = ("WheelUp" if delta > 0 else "WheelDown"), True
                    else:
                        return u32.CallNextHookEx(None, n, w, l)
                    if self._sink.on_mouse(name, down):
                        return 1
            except Exception as exc:
                callback_failed(exc)
            return u32.CallNextHookEx(None, n, w, l)

        def wnd_proc(h, msg, w, l):
            try:
                if msg == WM_INPUT and not stopping.is_set() and callback_error is None:
                    size = wt.UINT(len(buffer))
                    count = u32.GetRawInputData(l, RAW_INPUT, buffer, ctypes.byref(size), header_size)
                    if count == UINT_ERROR:
                        raise OSError(ctypes.get_last_error(), "GetRawInputData failed")
                    if 0 < count <= len(buffer):
                        motion = decode_relative_mouse(buffer.raw[:count], header_size)
                        if motion is not None:
                            self._sink.on_raw(*motion)
            except Exception as exc:
                callback_failed(exc)
            return u32.DefWindowProcW(h, msg, w, l)

        kb_cb, ms_cb, wp_cb = HOOKPROC(kb_proc), HOOKPROC(ms_proc), WNDPROC(wnd_proc)
        wc = WNDCLASSEXW(cbSize=ctypes.sizeof(WNDCLASSEXW), lpfnWndProc=wp_cb,
                         hInstance=hinst, lpszClassName=class_name)
        try:
            _require(u32.RegisterClassExW(ctypes.byref(wc)), "RegisterClassExW")
            registered_class = True
            hwnd = _require(u32.CreateWindowExW(
                0, class_name, "rewire", 0, 0, 0, 0, 0, None, None, hinst, None
            ), "CreateWindowExW")
            rid = RAWINPUTDEVICE(1, 2, RAW_INPUT_SINK, hwnd)
            _require(u32.RegisterRawInputDevices(ctypes.byref(rid), 1, ctypes.sizeof(rid)),
                     "RegisterRawInputDevices")
            registered_raw = True
            h1 = _require(u32.SetWindowsHookExW(13, kb_cb, hinst, 0), "Keyboard hook")
            h2 = _require(u32.SetWindowsHookExW(14, ms_cb, hinst, 0), "Mouse hook")
            with self._thread_lock:
                self._thread_id = k32.GetCurrentThreadId()
            ready()
            msg = wt.MSG()
            while not stopping.is_set():
                result = u32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if result == -1:
                    raise OSError(ctypes.get_last_error(), "GetMessageW failed")
                if result == 0:
                    break
                u32.TranslateMessage(ctypes.byref(msg))
                u32.DispatchMessageW(ctypes.byref(msg))
            if callback_error is not None:
                raise RuntimeError("Input callback failed") from callback_error
        finally:
            with self._thread_lock:
                self._thread_id = None
            if h2:
                u32.UnhookWindowsHookEx(h2)
            if h1:
                u32.UnhookWindowsHookEx(h1)
            if registered_raw:
                rid = RAWINPUTDEVICE(1, 2, RAW_INPUT_REMOVE, None)
                u32.RegisterRawInputDevices(ctypes.byref(rid), 1, ctypes.sizeof(rid))
            if hwnd:
                u32.DestroyWindow(hwnd)
            if registered_class:
                u32.UnregisterClassW(class_name, hinst)
