"""Application controller, polling, audio cues, daily stats, and preview renderer."""
from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import random
import signal
import sys
import time
from typing import Optional

from PyQt5.QtCore import QObject, QThread, QTimer, pyqtSignal
from PyQt5.QtWidgets import QAction, QApplication, QMenu, QSystemTrayIcon

from .hotkeys import CONTROL_MASK, MOD1_MASK, X11HotkeyListener
from .models import (
    AlertEvent,
    HarnessSnapshot,
    HarnessStatus,
    PetMood,
    SessionInfo,
    TransitionTracker,
    compute_pet_mood,
)
from .probes import probe_all
from .sounds import SoundPlayer
from .sprites import PETS, get_pet_spec
from .stats import DailyStats, format_duration
from .ui import PetWidget, StatusDrawer, make_tray_icon
from .window_focus import focus_harness, focus_window_id


CONFIG_PATH = Path.home() / ".config" / "cross-bro" / "config.json"
LEGACY_CONFIG_PATH = Path.home() / ".config" / "harness-pet" / "config.json"


def _acquire_instance_lock():
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp")
    lock_path = runtime / f"cross-bro-{os.getuid()}.lock"
    fh = lock_path.open("a+")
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
    source = CONFIG_PATH if CONFIG_PATH.exists() else LEGACY_CONFIG_PATH
    if not source.exists():
        return {}
    try:
        return json.loads(source.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_config(cfg: dict) -> None:
    try:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(CONFIG_PATH)
    except OSError:
        pass


class PollWorker(QObject):
    """Runs read-only local probes off the UI thread."""

    polled = pyqtSignal(list)

    def poll_once(self) -> None:
        try:
            snapshots = probe_all()
        except Exception:
            snapshots = []
        self.polled.emit(snapshots)


class CrossBroController(QObject):
    trigger_poll = pyqtSignal()

    def __init__(self, initial_pet: Optional[str] = None, start_demo: bool = False) -> None:
        super().__init__()
        self._cfg = load_config()
        pet_key = initial_pet if initial_pet in PETS else self._cfg.get("pet", "corgi")
        if pet_key not in PETS:
            pet_key = "corgi"
        sound_enabled = bool(self._cfg.get("sound_enabled", True))

        self._tracker = TransitionTracker(done_highlight_seconds=20.0)
        self._sound = SoundPlayer(enabled=sound_enabled)
        self._stats = DailyStats()
        self._demo_mode = False
        self._last_active_ts = time.time()
        self._pat_until = 0.0
        self._quip_index = 0
        self._snapshots: list[HarnessSnapshot] = []
        self._active_alert: Optional[AlertEvent] = None
        self._unread_count = 0

        self._drawer = StatusDrawer(initial_pet=pet_key)
        self._drawer.set_daily_stats(self._stats.today_total, self._stats.tooltip_summary())
        self._pet = PetWidget(pet_key=pet_key, drawer=self._drawer)
        self._pet.set_sound_enabled(sound_enabled)

        self._place_initial_position()

        # Connect UI signals
        self._drawer.pet_selected.connect(self.switch_pet)
        self._drawer.demo_triggered.connect(self.handle_demo)
        self._drawer.clear_alerts_requested.connect(self.acknowledge_alerts)
        self._drawer.session_activated.connect(self.jump_to_session)
        self._pet.pet_changed.connect(self.switch_pet)
        self._pet.demo_requested.connect(self.handle_demo)
        self._pet.position_changed.connect(self._save_position)
        self._pet.session_jump_requested.connect(self.jump_to_session)
        self._pet.pet_patted.connect(self.on_pet_patted)
        self._pet.sound_toggled.connect(self.set_sound_enabled)
        self._pet.sound_test_requested.connect(self.test_pet_sound)
        self._pet.quit_requested.connect(self.shutdown)

        # System tray icon
        self._tray: Optional[QSystemTrayIcon] = None
        self._tray_sound_action: Optional[QAction] = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._setup_tray()

        # Background polling thread
        self._poll_thread = QThread(self)
        self._worker = PollWorker()
        self._worker.moveToThread(self._poll_thread)
        self.trigger_poll.connect(self._worker.poll_once)
        self._worker.polled.connect(self._on_polled)
        self._poll_thread.start()

        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._request_poll)
        self._poll_timer.start(2500)

        # Global X11 hotkeys: Ctrl+Alt+P (toggle panel), Ctrl+Alt+O (switch pet in place)
        self._hotkeys = X11HotkeyListener([
            ("toggle_panel", "p", CONTROL_MASK | MOD1_MASK),
            ("cycle_pet", "o", CONTROL_MASK | MOD1_MASK),
        ])
        self._hotkeys.hotkey_triggered.connect(self._on_hotkey)
        self._hotkeys.start()

        if start_demo:
            self.handle_demo("working")
        else:
            self._request_poll()

    def _place_initial_position(self) -> None:
        screen = QApplication.primaryScreen()
        if not screen:
            return
        avail = screen.availableGeometry()
        saved_x = self._cfg.get("x")
        saved_y = self._cfg.get("y")
        if isinstance(saved_x, int) and isinstance(saved_y, int):
            x = max(avail.left(), min(saved_x, avail.right() - self._pet.width()))
            y = max(avail.top(), min(saved_y, avail.bottom() - self._pet.height()))
            self._pet.move(x, y)
        else:
            x = avail.right() - self._pet.width() - 28
            y = avail.bottom() - self._pet.height() - 24
            self._pet.move(x, y)

    def _save_position(self, x: int, y: int) -> None:
        self._cfg["x"] = x
        self._cfg["y"] = y
        save_config(self._cfg)

    def _setup_tray(self) -> None:
        tray = QSystemTrayIcon(make_tray_icon(self._pet.pet_key), self)
        tray.setToolTip("CrossBro — Codex / Antigravity / DSH")
        menu = QMenu()
        a_drawer = menu.addAction("展开 / 收起状态面板  (Ctrl+Alt+P)")
        a_drawer.triggered.connect(self.summon_or_toggle_panel)
        a_pat = menu.addAction("摸摸头")
        a_pat.triggered.connect(self.on_pet_patted)
        a_show = menu.addAction("显示 / 隐藏宠物")
        a_show.triggered.connect(self.toggle_visibility)
        menu.addSeparator()
        for key in ("corgi", "owl"):
            a = menu.addAction(f"切换宠物：{PETS[key].display_name}")
            a.triggered.connect(lambda _c=False, k=key: self.switch_pet(k))
        menu.addSeparator()
        a_sound = QAction("宠物提示音", menu)
        a_sound.setCheckable(True)
        a_sound.setChecked(self._sound.enabled)
        a_sound.triggered.connect(self.set_sound_enabled)
        menu.addAction(a_sound)
        self._tray_sound_action = a_sound
        a_test = menu.addAction("试听当前宠物声音")
        a_test.triggered.connect(self.test_pet_sound)
        menu.addSeparator()
        a_quit = menu.addAction("退出")
        a_quit.triggered.connect(self.shutdown)
        tray.setContextMenu(menu)
        tray.activated.connect(lambda reason: self._pet.toggle_drawer() if reason == QSystemTrayIcon.Trigger else None)
        tray.show()
        self._tray = tray

    def show(self) -> None:
        self._pet.show()
        QTimer.singleShot(60, self._place_initial_position)

    def _on_hotkey(self, action: str) -> None:
        if action == "toggle_panel":
            self.summon_or_toggle_panel()
        elif action == "cycle_pet":
            self.cycle_pet()

    def summon_or_toggle_panel(self) -> None:
        if not self._pet.isVisible():
            self._pet.show()
            self._pet.raise_()
            if not self._drawer.isVisible():
                self._pet.toggle_drawer()
        else:
            self._pet.raise_()
            self._pet.toggle_drawer()
        if self._drawer.isVisible():
            QTimer.singleShot(30, self._focus_drawer)

    def _focus_drawer(self) -> None:
        if self._drawer.isVisible():
            self._drawer.raise_()
            self._drawer.activateWindow()
            self._drawer.setFocus()
            focus_window_id(int(self._drawer.winId()))

    def toggle_visibility(self) -> None:
        if self._pet.isVisible():
            self._drawer.hide()
            self._pet.hide()
        else:
            self._pet.show()
            self._pet.raise_()

    def cycle_pet(self) -> None:
        order = ["corgi", "owl"]
        idx = (order.index(self._pet.pet_key) + 1) % len(order) if self._pet.pet_key in order else 0
        self.switch_pet(order[idx])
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
        if self._tray_sound_action:
            self._tray_sound_action.setChecked(bool(enabled))
        self._cfg["sound_enabled"] = bool(enabled)
        save_config(self._cfg)

    def test_pet_sound(self) -> None:
        self._sound.play(self._pet.pet_key, "done", force=True)

    def on_pet_patted(self) -> None:
        now = time.time()
        self._pat_until = now + 2.6
        self._last_active_ts = now
        spec = get_pet_spec(self._pet.pet_key)
        quip_tpl = spec.quips[self._quip_index % len(spec.quips)]
        self._quip_index += 1
        quip = quip_tpl.format(today=self._stats.today_total)
        # Do not override a sticky waiting alert
        if not (self._active_alert and self._active_alert.sticky):
            self._active_alert = AlertEvent(
                "pet", spec.display_name, "pat", f"{spec.display_name} 开心！", quip, now, sticky=False
            )
        self._sound.play(self._pet.pet_key, "pat")
        self._push_ui()
        QTimer.singleShot(2700, self._push_ui)

    def acknowledge_alerts(self) -> None:
        self._unread_count = 0
        if self._active_alert and not self._active_alert.sticky:
            self._active_alert = None
        self._push_ui()

    def jump_to_session(self, harness_key: str, session_id: str = "") -> None:
        self._drawer.hide()
        ok, msg = focus_harness(harness_key, session_id=session_id)
        if not ok:
            self._active_alert = AlertEvent(
                harness_key, harness_key, "info", "无法切换窗口", msg, time.time(), sticky=False
            )
            self._push_ui()

    def _request_poll(self) -> None:
        if not self._demo_mode:
            self.trigger_poll.emit()

    def _on_polled(self, snapshots: list[HarnessSnapshot]) -> None:
        if self._demo_mode or not snapshots:
            return
        now = time.time()
        processed, alerts = self._tracker.ingest(snapshots, now=now)
        self._snapshots = processed

        if any(s.status in (HarnessStatus.WORKING, HarnessStatus.WAITING, HarnessStatus.DONE) for s in processed):
            self._last_active_ts = now

        if self._active_alert and self._active_alert.sticky:
            if not any(s.status == HarnessStatus.WAITING for s in processed):
                self._active_alert = None

        if alerts:
            # Record completion stats and detect long-task milestones (>= 5 min)
            for al in alerts:
                if al.kind == "done":
                    total, is_long = self._stats.record_completion(al.harness_key, al.duration_sec)
                    self._drawer.set_daily_stats(total, self._stats.tooltip_summary())
                    if is_long:
                        al.kind = "milestone"
                        al.milestone = True
                        al.headline = f"长程拿下 ({format_duration(al.duration_sec)}) · {al.harness_name}"

            alerts.sort(key=lambda a: 0 if a.kind == "waiting" else (1 if a.kind == "milestone" else 2))
            top_alert = alerts[0]
            self._active_alert = top_alert
            self._unread_count += len(alerts)

            sound_kind = "waiting" if top_alert.kind == "waiting" else ("milestone" if top_alert.milestone else "done")
            self._sound.play(self._pet.pet_key, sound_kind)

        self._push_ui()

    def handle_demo(self, mode: str) -> None:
        now = time.time()
        if mode == "live":
            self._demo_mode = False
            self._drawer.set_demo_mode(False)
            self._active_alert = None
            self._unread_count = 0
            self._tracker.reset()
            self._request_poll()
            return

        self._demo_mode = True
        self._drawer.set_demo_mode(True)
        self._last_active_ts = now

        if mode == "working":
            self._snapshots = [
                HarnessSnapshot(
                    "codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.WORKING, 1, 0,
                    [SessionInfo("demo-c", "Refactor status probe pipeline", HarnessStatus.WORKING, "cross-bro", now, "执行命令中")],
                    "demo",
                ),
                HarnessSnapshot(
                    "antigravity", "Antigravity", "A", "#7AA2F7", True, HarnessStatus.WORKING, 1, 0,
                    [SessionInfo("demo-a", "Design floating widget layout", HarnessStatus.WORKING, "workspace", now, "运行中")],
                    "demo",
                ),
                HarnessSnapshot(
                    "dsh", "DSH Web", "D", "#F6AD55", True, HarnessStatus.IDLE, 0, 0,
                    [SessionInfo("demo-d", "Check local API benchmarks", HarnessStatus.IDLE, "lab", now - 180, "idle")],
                    "demo",
                ),
            ]
            self._active_alert = AlertEvent("codex", "Codex + Antigravity", "info", "双端正在干活中…", "Codex · Antigravity 并行推进", now, sticky=False)
            self._unread_count = 0
        elif mode == "done":
            self._snapshots = [
                HarnessSnapshot(
                    "codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.DONE, 0, 0,
                    [SessionInfo("demo-c", "Refactor status probe pipeline", HarnessStatus.IDLE, "cross-bro", now, "刚刚完成")],
                    "demo",
                ),
                HarnessSnapshot(
                    "antigravity", "Antigravity", "A", "#7AA2F7", True, HarnessStatus.IDLE, 0, 0,
                    [SessionInfo("demo-a", "Design floating widget layout", HarnessStatus.IDLE, "workspace", now - 40, "空闲")],
                    "demo",
                ),
                HarnessSnapshot(
                    "dsh", "DSH Web", "D", "#F6AD55", True, HarnessStatus.IDLE, 0, 0,
                    [SessionInfo("demo-d", "Check local API benchmarks", HarnessStatus.IDLE, "lab", now - 240, "idle")],
                    "demo",
                ),
            ]
            self._active_alert = AlertEvent("codex", "Codex Desktop", "milestone", "长程拿下 (12m) · Codex", "Refactor status probe pipeline", now, sticky=False, milestone=True)
            self._unread_count = 1
            self._sound.play(self._pet.pet_key, "milestone")
        elif mode == "waiting":
            self._snapshots = [
                HarnessSnapshot(
                    "codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.IDLE, 0, 0,
                    [SessionInfo("demo-c", "Refactor status probe pipeline", HarnessStatus.IDLE, "cross-bro", now - 120, "idle")],
                    "demo",
                ),
                HarnessSnapshot(
                    "antigravity", "Antigravity", "A", "#7AA2F7", True, HarnessStatus.WORKING, 1, 0,
                    [SessionInfo("demo-a", "Design floating widget layout", HarnessStatus.WORKING, "workspace", now, "运行中")],
                    "demo",
                ),
                HarnessSnapshot(
                    "dsh", "DSH Web", "D", "#F6AD55", True, HarnessStatus.WAITING, 0, 1,
                    [SessionInfo("demo-d", "Confirm deployment parameters", HarnessStatus.WAITING, "infra", now, "等待提问/卡片确认")],
                    "demo",
                ),
            ]
            self._active_alert = AlertEvent("dsh", "DSH Web", "waiting", "DSH Web 需要确认", "Confirm deployment parameters", now, sticky=True)
            self._unread_count = 1
            self._sound.play(self._pet.pet_key, "waiting")

        self._push_ui()

    def _push_ui(self) -> None:
        now = time.time()
        idle_s = max(0.0, now - self._last_active_ts)
        patting = now < self._pat_until
        mood = compute_pet_mood(self._snapshots, idle_s, patting=patting)
        self._pet.set_state(self._snapshots, mood, self._active_alert, self._unread_count)
        self._drawer.update_snapshots(self._snapshots)
        if self._tray:
            self._tray.setIcon(make_tray_icon(self._pet.pet_key, mood))

    def shutdown(self) -> None:
        self._poll_timer.stop()
        if hasattr(self, "_hotkeys") and self._hotkeys.isRunning():
            self._hotkeys.stop()
            self._hotkeys.wait(1000)
        self._poll_thread.quit()
        self._poll_thread.wait(1500)
        if self._tray:
            self._tray.hide()
        self._drawer.close()
        self._pet.close()
        QApplication.quit()


def render_preview_sheet(out_dir: Path) -> list[Path]:
    """Render clean offscreen preview PNGs of 32x32 pets across moods and the drawer."""
    out_dir.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(["cross-bro-preview"])
    now = time.time()
    saved: list[Path] = []

    sample = [
        HarnessSnapshot(
            "codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.DONE, 0, 0,
            [SessionInfo("c1", "Refactor status probe pipeline", HarnessStatus.IDLE, "cross-bro", now - 15, "idle")],
            "state_5.sqlite",
        ),
        HarnessSnapshot(
            "antigravity", "Antigravity", "A", "#7AA2F7", True, HarnessStatus.WORKING, 1, 0,
            [SessionInfo("a1", "Design floating widget layout", HarnessStatus.WORKING, "workspace", now, "运行中")],
            "conversation_summaries.db",
        ),
        HarnessSnapshot(
            "dsh", "DSH Web", "D", "#F6AD55", True, HarnessStatus.WAITING, 1, 1,
            [
                SessionInfo("d1", "Confirm deployment parameters", HarnessStatus.WAITING, "infra", now, "等待确认"),
                SessionInfo("d2", "Benchmark simulation pipeline", HarnessStatus.WORKING, "sim", now - 40, "运行中"),
            ],
            "session_projcache",
        ),
    ]

    drawer = StatusDrawer(initial_pet="corgi")
    drawer.set_daily_stats(6, "今日已完成 6 轮")
    drawer.update_snapshots(sample)
    drawer.select_default_session()
    drawer.show()
    app.processEvents()
    p_drawer = out_dir / "preview_drawer.png"
    drawer.grab().save(str(p_drawer))
    drawer.close()
    saved.append(p_drawer)

    states = [
        ("idle", PetMood.IDLE, None, 0),
        ("working", PetMood.WORKING, AlertEvent("antigravity", "Antigravity", "info", "Antigravity 正在干活", "Design floating widget layout", now), 0),
        ("milestone", PetMood.DONE, AlertEvent("codex", "Codex Desktop", "milestone", "长程拿下 (12m) · Codex", "Refactor status probe pipeline", now, milestone=True), 1),
        ("waiting", PetMood.WAITING, AlertEvent("dsh", "DSH Web", "waiting", "DSH Web 需要确认", "Confirm deployment parameters", now, sticky=True), 1),
        ("pat", PetMood.PAT, AlertEvent("pet", "CrossBro", "pat", "摸头充电中！", "今天已经一起搞定 6 轮啦~", now), 0),
        ("sleep", PetMood.SLEEP, None, 0),
    ]
    from PyQt5.QtGui import QColor, QFont, QPainter, QPixmap

    for pet_key in ("corgi", "owl"):
        sheet = QPixmap(244 * len(states) + 40, 248)
        sheet.fill(QColor("#11151E"))
        painter = QPainter(sheet)
        painter.setPen(QColor("#CBD5E1"))
        painter.setFont(QFont("Sans Serif", 10, QFont.Bold))
        spec = PETS[pet_key]
        painter.drawText(16, 22, f"{spec.display_name} 32×32 ({spec.subtitle})")

        for idx, (st_name, mood, alert, unread) in enumerate(states):
            w = PetWidget(pet_key=pet_key)
            w.set_state(sample, mood, alert, unread)
            w.show()
            app.processEvents()
            grab = w.grab()
            x = 20 + idx * 244
            painter.drawPixmap(x, 32, grab)
            painter.setPen(QColor("#94A3B8"))
            painter.setFont(QFont("Monospace", 9))
            painter.drawText(x + 90, 240, st_name)
            w.close()
        painter.end()
        out_path = out_dir / f"preview_{pet_key}.png"
        sheet.save(str(out_path))
        saved.append(out_path)

    return saved


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="CrossBro — multi-harness floating pixel companion.")
    parser.add_argument("--pet", choices=sorted(PETS.keys()), help="Initial pet character (corgi or owl)")
    parser.add_argument("--demo", action="store_true", help="Start in demo simulation mode")
    parser.add_argument("--screenshot", type=str, help="Render preview PNGs into directory and exit")
    args = parser.parse_args(argv)

    if args.screenshot:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        paths = render_preview_sheet(Path(args.screenshot))
        for p in paths:
            print(p)
        return 0

    lock_fh = _acquire_instance_lock()
    if lock_fh is None:
        sys.stderr.write("CrossBro is already running.\n")
        return 0

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("CrossBro")

    controller = CrossBroController(initial_pet=args.pet, start_demo=args.demo)
    controller.show()

    def _handle_signal(*_args) -> None:
        controller.shutdown()

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    sig_timer = QTimer()
    sig_timer.start(250)
    sig_timer.timeout.connect(lambda: None)

    try:
        return app.exec_()
    finally:
        lock_fh.close()
