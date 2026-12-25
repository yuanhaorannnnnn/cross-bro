"""Application controller, polling, audio cues, daily stats, and CLI entry point."""
from __future__ import annotations

import argparse
import fcntl
import os
from pathlib import Path
import signal
import sys
import time
from typing import Optional

from PyQt5.QtCore import QObject, QThread, QTimer, pyqtSignal
from PyQt5.QtWidgets import QAction, QApplication, QSystemTrayIcon

from .hotkeys import CONTROL_MASK, MOD1_MASK, X11HotkeyListener
from .models import AlertEvent, HarnessSnapshot, HarnessStatus, TransitionTracker, compute_pet_mood
from .probes import probe_all
from .sounds import SoundPlayer
from .sprites import PETS, get_pet_spec
from .stats import DailyStats, format_duration, load_json, save_json
from .ui import PetWidget, StatusDrawer, build_pet_menu, make_tray_icon
from .window_focus import focus_harness, focus_window_id

CONFIG_PATH = Path.home() / ".config" / "cross-bro" / "config.json"
LEGACY_CONFIG_PATH = Path.home() / ".config" / "harness-pet" / "config.json"


def _acquire_lock():
    fh = (Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / f"cross-bro-{os.getuid()}.lock").open("a+")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    fh.seek(0)
    fh.truncate()
    fh.write(f"{os.getpid()}\n")
    fh.flush()
    return fh


def load_config() -> dict:
    return load_json(CONFIG_PATH if CONFIG_PATH.exists() else LEGACY_CONFIG_PATH)


def save_config(cfg: dict) -> None:
    save_json(CONFIG_PATH, cfg)


class _PollWorker(QObject):
    polled = pyqtSignal(list)

    def poll_once(self) -> None:
        try:
            self.polled.emit(probe_all())
        except Exception:
            self.polled.emit([])


class CrossBroController(QObject):
    trigger_poll = pyqtSignal()

    def __init__(self, initial_pet: Optional[str] = None) -> None:
        super().__init__()
        self._cfg = load_config()
        pet = initial_pet if initial_pet in PETS else (self._cfg.get("pet") if self._cfg.get("pet") in PETS else "corgi")
        sound_on = bool(self._cfg.get("sound_enabled", True))
        self._tracker, self._sound, self._stats = TransitionTracker(20.0), SoundPlayer(sound_on), DailyStats()
        self._last_active, self._pat_until, self._quip_i, self._unread = time.time(), 0.0, 0, 0
        self._snapshots: list[HarnessSnapshot] = []
        self._alert: Optional[AlertEvent] = None

        self._drawer = StatusDrawer(pet)
        self._drawer.set_daily_stats(self._stats.today_total, self._stats.tooltip_summary())
        self._pet = PetWidget(pet, self._drawer)
        self._pet.set_sound_enabled(sound_on)
        self._place_initial()

        self._drawer.pet_selected.connect(self.switch_pet)
        self._drawer.clear_alerts_requested.connect(self.acknowledge_alerts)
        self._drawer.session_activated.connect(self.jump_to_session)
        self._pet.pet_changed.connect(self.switch_pet)
        self._pet.position_changed.connect(lambda x, y: (self._cfg.update(x=x, y=y), save_config(self._cfg)))
        self._pet.session_jump_requested.connect(self.jump_to_session)
        self._pet.pet_patted.connect(self.on_pet_patted)
        self._pet.sound_toggled.connect(self.set_sound_enabled)
        self._pet.sound_test_requested.connect(lambda: self._sound.play(self._pet.pet_key, "done", force=True))
        self._pet.quit_requested.connect(self.shutdown)

        self._tray: Optional[QSystemTrayIcon] = None
        self._tray_snd: Optional[QAction] = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            tray = QSystemTrayIcon(make_tray_icon(pet), self)
            tray.setToolTip("CrossBro — Codex / Antigravity / DSH")
            menu, self._tray_snd = build_pet_menu(None, pet, sound_on, self.summon_or_toggle_panel, self.on_pet_patted, self.switch_pet, self.set_sound_enabled, lambda: self._sound.play(self._pet.pet_key, "done", force=True), self.shutdown, on_vis=self.toggle_visibility)
            tray.setContextMenu(menu)
            tray.activated.connect(lambda r: self.summon_or_toggle_panel() if r == QSystemTrayIcon.Trigger else None)
            tray.show()
            self._tray = tray

        self._poll_thread = QThread(self)
        self._worker = _PollWorker()
        self._worker.moveToThread(self._poll_thread)
        self.trigger_poll.connect(self._worker.poll_once)
        self._worker.polled.connect(self._on_polled)
        self._poll_thread.start()

        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self.trigger_poll.emit)
        self._poll_timer.start(2500)

        self._hotkeys = X11HotkeyListener([("toggle_panel", "b", CONTROL_MASK | MOD1_MASK), ("cycle_pet", "o", CONTROL_MASK | MOD1_MASK)])
        self._hotkeys.hotkey_triggered.connect(lambda a: self.summon_or_toggle_panel() if a == "toggle_panel" else self.cycle_pet())
        self._hotkeys.start()
        self.trigger_poll.emit()

    def _place_initial(self) -> None:
        if scr := QApplication.primaryScreen():
            av = scr.availableGeometry()
            sx, sy = self._cfg.get("x"), self._cfg.get("y")
            self._pet.move(max(av.left(), min(sx, av.right() - self._pet.width())) if isinstance(sx, int) else av.right() - self._pet.width() - 28, max(av.top(), min(sy, av.bottom() - self._pet.height())) if isinstance(sy, int) else av.bottom() - self._pet.height() - 24)

    def show(self) -> None:
        self._pet.show()
        QTimer.singleShot(60, self._place_initial)

    def summon_or_toggle_panel(self) -> None:
        if self._pet.isVisible() and self._drawer.isVisible():
            self._drawer.hide()
            self._pet.hide()
            return
        if not self._pet.isVisible():
            self._pet.show()
        self._pet.raise_()
        if not self._drawer.isVisible():
            self._pet.toggle_drawer()
        if self._drawer.isVisible():
            QTimer.singleShot(30, lambda: (self._drawer.raise_(), self._drawer.activateWindow(), self._drawer.setFocus(), focus_window_id(int(self._drawer.winId()))) if self._drawer.isVisible() else None)

    def toggle_visibility(self) -> None:
        if self._pet.isVisible():
            self._drawer.hide()
            self._pet.hide()
        else:
            self._pet.show()
            self._pet.raise_()

    def cycle_pet(self) -> None:
        order = list(PETS)
        self.switch_pet(order[(order.index(self._pet.pet_key) + 1) % len(order)] if self._pet.pet_key in order else order[0])
        if not self._pet.isVisible():
            self._pet.show()
        self._pet.raise_()

    def switch_pet(self, pet_key: str) -> None:
        if pet_key not in PETS:
            return
        self._pet.set_pet(pet_key)
        self._drawer.set_pet(pet_key)
        self._cfg["pet"] = pet_key
        save_config(self._cfg)
        if self._tray:
            self._tray.setIcon(make_tray_icon(pet_key))

    def set_sound_enabled(self, enabled: bool) -> None:
        self._sound.enabled = bool(enabled)
        self._pet.set_sound_enabled(bool(enabled))
        if self._tray_snd:
            self._tray_snd.setChecked(bool(enabled))
        self._cfg["sound_enabled"] = bool(enabled)
        save_config(self._cfg)

    def on_pet_patted(self) -> None:
        now = time.time()
        self._pat_until, self._last_active = now + 2.6, now
        spec = get_pet_spec(self._pet.pet_key)
        quip = spec.quips[self._quip_i % len(spec.quips)].format(today=self._stats.today_total)
        self._quip_i += 1
        if not (self._alert and self._alert.sticky):
            self._alert = AlertEvent("pet", spec.display_name, "pat", f"{spec.display_name} 开心！", quip, now)
        self._sound.play(self._pet.pet_key, "pat")
        self._push_ui()
        QTimer.singleShot(2700, self._push_ui)

    def acknowledge_alerts(self) -> None:
        self._unread = 0
        if self._alert and not self._alert.sticky:
            self._alert = None
        self._push_ui()

    def jump_to_session(self, hk: str, sid: str = "") -> None:
        self._drawer.hide()
        ok, msg = focus_harness(hk, session_id=sid)
        if not ok:
            self._alert = AlertEvent(hk, hk, "info", "无法切换窗口", msg, time.time())
            self._push_ui()

    def _on_polled(self, snapshots: list[HarnessSnapshot]) -> None:
        if not snapshots:
            return
        now = time.time()
        proc, alerts = self._tracker.ingest(snapshots, now=now)
        self._snapshots = proc
        if any(s.status in (HarnessStatus.WORKING, HarnessStatus.WAITING, HarnessStatus.DONE) for s in proc):
            self._last_active = now
        if self._alert and self._alert.sticky and not any(s.status == HarnessStatus.WAITING for s in proc):
            self._alert = None
        if alerts:
            for al in alerts:
                if al.kind == "done":
                    total, is_long = self._stats.record_completion(al.harness_key, al.duration_sec)
                    self._drawer.set_daily_stats(total, self._stats.tooltip_summary())
                    if is_long:
                        al.kind, al.milestone, al.headline = "milestone", True, f"长程拿下 ({format_duration(al.duration_sec)}) · {al.harness_name}"
            alerts.sort(key=lambda a: 0 if a.kind == "waiting" else (1 if a.kind == "milestone" else 2))
            self._alert, self._unread = alerts[0], self._unread + len(alerts)
            self._sound.play(self._pet.pet_key, "waiting" if self._alert.kind == "waiting" else ("milestone" if self._alert.milestone else "done"))
        self._push_ui()

    def _push_ui(self) -> None:
        now = time.time()
        mood = compute_pet_mood(self._snapshots, max(0.0, now - self._last_active), patting=(now < self._pat_until))
        self._pet.set_state(self._snapshots, mood, self._alert, self._unread)
        self._drawer.update_snapshots(self._snapshots)
        if self._tray:
            self._tray.setIcon(make_tray_icon(self._pet.pet_key, mood))

    def shutdown(self) -> None:
        self._poll_timer.stop()
        if self._hotkeys.isRunning():
            self._hotkeys.stop()
            self._hotkeys.wait(1000)
        self._poll_thread.quit()
        self._poll_thread.wait(1500)
        if self._tray:
            self._tray.hide()
        self._drawer.close()
        self._pet.close()
        QApplication.quit()


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CrossBro — multi-harness floating pixel companion.")
    ap.add_argument("--pet", choices=sorted(PETS))
    args = ap.parse_args(argv)
    lock_fh = _acquire_lock()
    if lock_fh is None:
        sys.stderr.write("CrossBro is already running.\n")
        return 0
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("CrossBro")
    ctrl = CrossBroController(initial_pet=args.pet)
    ctrl.show()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: ctrl.shutdown())
    t = QTimer()
    t.start(250)
    t.timeout.connect(lambda: None)
    try:
        return app.exec_()
    finally:
        lock_fh.close()
