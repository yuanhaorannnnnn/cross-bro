"""Lightweight X11 global hotkey listener using libX11 via ctypes (zero external deps)."""
from __future__ import annotations

import ctypes
import ctypes.util
import select
from typing import Optional

from PyQt5.QtCore import QThread, pyqtSignal

# X11 constants
KEY_PRESS = 2
GRAB_MODE_ASYNC = 1
LOCK_MASK = 1 << 1      # CapsLock
CONTROL_MASK = 1 << 2   # Ctrl
MOD1_MASK = 1 << 3      # Alt
MOD2_MASK = 1 << 4      # NumLock

IGNORED_LOCK_MASKS = (0, LOCK_MASK, MOD2_MASK, LOCK_MASK | MOD2_MASK)


class _XKeyEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong),
        ("root", ctypes.c_ulong),
        ("subwindow", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("x_root", ctypes.c_int),
        ("y_root", ctypes.c_int),
        ("state", ctypes.c_uint),
        ("keycode", ctypes.c_uint),
        ("same_screen", ctypes.c_int),
    ]


class _XEvent(ctypes.Union):
    _fields_ = [
        ("type", ctypes.c_int),
        ("xkey", _XKeyEvent),
        ("pad", ctypes.c_long * 24),
    ]


class X11HotkeyListener(QThread):
    """Listens for system-wide X11 hotkeys on a dedicated X11 display connection."""

    hotkey_triggered = pyqtSignal(str)

    def __init__(self, bindings: list[tuple[str, str, int]]) -> None:
        """bindings: list of (action_name, keysym_name, base_modifier_mask)."""
        super().__init__()
        self._bindings = bindings
        self._stop_flag = False
        self.registered: dict[str, bool] = {}

    def stop(self) -> None:
        self._stop_flag = True

    def run(self) -> None:
        lib_name = ctypes.util.find_library("X11")
        if not lib_name:
            return
        try:
            x11 = ctypes.cdll.LoadLibrary(lib_name)
        except OSError:
            return

        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x11.XDefaultRootWindow.restype = ctypes.c_ulong
        x11.XConnectionNumber.argtypes = [ctypes.c_void_p]
        x11.XConnectionNumber.restype = ctypes.c_int
        x11.XStringToKeysym.argtypes = [ctypes.c_char_p]
        x11.XStringToKeysym.restype = ctypes.c_ulong
        x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        x11.XKeysymToKeycode.restype = ctypes.c_uint
        x11.XGrabKey.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_uint,
            ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ]
        x11.XUngrabKey.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_ulong,
        ]
        x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        x11.XPending.argtypes = [ctypes.c_void_p]
        x11.XPending.restype = ctypes.c_int
        x11.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.POINTER(_XEvent)]

        grab_errors: list[int] = []
        err_cb_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)

        def _on_x_error(_display, _err_event) -> int:
            grab_errors.append(1)
            return 0

        err_cb = err_cb_type(_on_x_error)
        x11.XSetErrorHandler(err_cb)

        dpy = x11.XOpenDisplay(None)
        if not dpy:
            return

        root = x11.XDefaultRootWindow(dpy)
        fd = x11.XConnectionNumber(dpy)
        lookup: dict[tuple[int, int], str] = {}
        grabbed: list[tuple[int, int]] = []

        for action, keysym_name, base_mod in self._bindings:
            ks = x11.XStringToKeysym(keysym_name.encode("ascii"))
            if not ks:
                self.registered[action] = False
                continue
            kc = int(x11.XKeysymToKeycode(dpy, ks))
            if not kc:
                self.registered[action] = False
                continue
            grab_errors.clear()
            for extra in IGNORED_LOCK_MASKS:
                mod = base_mod | extra
                x11.XGrabKey(dpy, kc, mod, root, 0, GRAB_MODE_ASYNC, GRAB_MODE_ASYNC)
            x11.XSync(dpy, 0)
            ok = len(grab_errors) == 0
            self.registered[action] = ok
            if ok:
                lookup[(kc, base_mod)] = action
                grabbed.append((kc, base_mod))

        ev = _XEvent()
        try:
            while not self._stop_flag:
                while x11.XPending(dpy) > 0:
                    x11.XNextEvent(dpy, ctypes.byref(ev))
                    if ev.type == KEY_PRESS:
                        kc = int(ev.xkey.keycode)
                        clean_state = int(ev.xkey.state) & ~(LOCK_MASK | MOD2_MASK)
                        action = lookup.get((kc, clean_state))
                        if action:
                            self.hotkey_triggered.emit(action)
                if self._stop_flag:
                    break
                try:
                    select.select([fd], [], [], 0.15)
                except (OSError, ValueError):
                    break
        finally:
            for kc, base_mod in grabbed:
                for extra in IGNORED_LOCK_MASKS:
                    x11.XUngrabKey(dpy, kc, base_mod | extra, root)
            x11.XSync(dpy, 0)
            x11.XCloseDisplay(dpy)
