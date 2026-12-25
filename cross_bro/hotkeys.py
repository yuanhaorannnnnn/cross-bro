"""Lightweight X11 global hotkey listener using libX11 via ctypes."""
from __future__ import annotations

import ctypes
import ctypes.util
import select

from PyQt5.QtCore import QThread, pyqtSignal

KEY_PRESS, GRAB_MODE_ASYNC = 2, 1
LOCK_MASK, CONTROL_MASK, MOD1_MASK, MOD2_MASK = 1 << 1, 1 << 2, 1 << 3, 1 << 4
_LOCK_MASKS = (0, LOCK_MASK, MOD2_MASK, LOCK_MASK | MOD2_MASK)


class _XKeyEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("root", ctypes.c_ulong),
        ("subwindow", ctypes.c_ulong), ("time", ctypes.c_ulong), ("x", ctypes.c_int),
        ("y", ctypes.c_int), ("x_root", ctypes.c_int), ("y_root", ctypes.c_int),
        ("state", ctypes.c_uint), ("keycode", ctypes.c_uint), ("same_screen", ctypes.c_int),
    ]


class _XEvent(ctypes.Union):
    _fields_ = [("type", ctypes.c_int), ("xkey", _XKeyEvent), ("pad", ctypes.c_long * 24)]


class X11HotkeyListener(QThread):
    hotkey_triggered = pyqtSignal(str)

    def __init__(self, bindings: list[tuple[str, str, int]]) -> None:
        super().__init__()
        self._bindings = bindings
        self._stop = False
        self.registered: dict[str, bool] = {}

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:
        lib = ctypes.util.find_library("X11")
        if not lib:
            return
        try:
            x11 = ctypes.cdll.LoadLibrary(lib)
        except OSError:
            return

        vp, ul, ui, ci, cp = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_uint, ctypes.c_int, ctypes.c_char_p
        for name, args, res in (
            ("XOpenDisplay", [cp], vp), ("XCloseDisplay", [vp], None), ("XDefaultRootWindow", [vp], ul),
            ("XConnectionNumber", [vp], ci), ("XStringToKeysym", [cp], ul), ("XKeysymToKeycode", [vp, ul], ui),
            ("XGrabKey", [vp, ci, ui, ul, ci, ci, ci], None), ("XUngrabKey", [vp, ci, ui, ul], None),
            ("XSync", [vp, ci], None), ("XPending", [vp], ci), ("XNextEvent", [vp, ctypes.POINTER(_XEvent)], None),
        ):
            fn = getattr(x11, name)
            fn.argtypes = args
            if res is not None:
                fn.restype = res

        errs: list[int] = []
        cb = ctypes.CFUNCTYPE(ci, vp, vp)(lambda _d, _e: (errs.append(1), 0)[1])
        x11.XSetErrorHandler(cb)
        dpy = x11.XOpenDisplay(None)
        if not dpy:
            return

        root, fd = x11.XDefaultRootWindow(dpy), x11.XConnectionNumber(dpy)
        lookup: dict[tuple[int, int], str] = {}
        grabbed: list[tuple[int, int]] = []
        for action, sym, base in self._bindings:
            ks = x11.XStringToKeysym(sym.encode("ascii"))
            kc = int(x11.XKeysymToKeycode(dpy, ks)) if ks else 0
            if not kc:
                self.registered[action] = False
                continue
            errs.clear()
            for m in _LOCK_MASKS:
                x11.XGrabKey(dpy, kc, base | m, root, 0, GRAB_MODE_ASYNC, GRAB_MODE_ASYNC)
            x11.XSync(dpy, 0)
            self.registered[action] = not errs
            if not errs:
                lookup[(kc, base)] = action
                grabbed.append((kc, base))

        ev = _XEvent()
        try:
            while not self._stop:
                while x11.XPending(dpy) > 0:
                    x11.XNextEvent(dpy, ctypes.byref(ev))
                    if ev.type == KEY_PRESS:
                        act = lookup.get((int(ev.xkey.keycode), int(ev.xkey.state) & ~(LOCK_MASK | MOD2_MASK)))
                        if act:
                            self.hotkey_triggered.emit(act)
                if self._stop:
                    break
                try:
                    select.select([fd], [], [], 0.15)
                except (OSError, ValueError):
                    break
        finally:
            for kc, base in grabbed:
                for m in _LOCK_MASKS:
                    x11.XUngrabKey(dpy, kc, base | m, root)
            x11.XSync(dpy, 0)
            x11.XCloseDisplay(dpy)
