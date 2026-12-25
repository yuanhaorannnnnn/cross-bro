"""PyQt5 floating pixel pet widget, speech bubble, and session-level status drawer."""
from __future__ import annotations

import time
from typing import Optional

from PyQt5.QtCore import QPoint, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
)
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .models import (
    AlertEvent,
    HarnessSnapshot,
    HarnessStatus,
    PetMood,
    format_relative_time,
)
from .sprites import PETS, draw_pixel_particles, get_frame_pixmap


STATUS_META: dict[HarnessStatus, tuple[str, str, str]] = {
    HarnessStatus.WORKING: ("运行中", "#38BDF8", "#10283A"),
    HarnessStatus.WAITING: ("等你确认", "#F5A623", "#362712"),
    HarnessStatus.DONE: ("刚完成", "#34D399", "#103227"),
    HarnessStatus.IDLE: ("空闲", "#94A3B8", "#1F2633"),
    HarnessStatus.OFFLINE: ("未运行", "#64748B", "#1A1F2B"),
}


class ClickableRow(QFrame):
    """Individually selectable & clickable session row inside a harness card."""

    clicked = pyqtSignal(str, str)  # (harness_key, session_id)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.harness_key = ""
        self.session_id = ""
        self.setObjectName("sessionRow")
        self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit(self.harness_key, self.session_id)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class ClickableHeader(QWidget):
    """Clickable harness header that jumps to the harness's primary session."""

    clicked = pyqtSignal(str)

    def __init__(self, harness_key: str, parent=None) -> None:
        super().__init__(parent)
        self._harness_key = harness_key
        self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit(self._harness_key)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class StatusDrawer(QWidget):
    """Floating compact panel showing all 3 harnesses with session-level keyboard navigation."""

    pet_selected = pyqtSignal(str)
    demo_triggered = pyqtSignal(str)
    clear_alerts_requested = pyqtSignal()
    session_activated = pyqtSignal(str, str)  # (harness_key, session_id)

    CARD_ORDER = ("codex", "antigravity", "dsh")

    def __init__(self, initial_pet: str = "corgi") -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Dialog
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedWidth(364)

        self._pet_key = initial_pet
        self._demo_mode = False
        self._snapshots: list[HarnessSnapshot] = []
        self._cards: dict[str, dict] = {}
        self._pet_buttons: dict[str, QPushButton] = {}
        # Navigable entries: list of (harness_key, session_id, status, row_widget, jump_label)
        self._nav_items: list[tuple[str, str, HarnessStatus, Optional[ClickableRow], Optional[QLabel]]] = []
        self._selected_idx = 0

        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)

        self._panel = QFrame(self)
        self._panel.setObjectName("drawerPanel")
        outer.addWidget(self._panel)

        root = QVBoxLayout(self._panel)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        # Header row
        header = QHBoxLayout()
        header.setSpacing(8)

        self._avatar_label = QLabel()
        self._avatar_label.setFixedSize(30, 30)
        header.addWidget(self._avatar_label)

        self._title_label = QLabel("CrossBro")
        self._title_label.setObjectName("drawerTitle")
        header.addWidget(self._title_label)

        self._stats_pill = QLabel("今日 ✓ 0")
        self._stats_pill.setObjectName("statsPill")
        self._stats_pill.setVisible(False)
        header.addWidget(self._stats_pill)

        header.addStretch(1)

        self._demo_badge = QLabel("DEMO")
        self._demo_badge.setObjectName("demoBadge")
        self._demo_badge.setVisible(False)
        header.addWidget(self._demo_badge)

        close_btn = QPushButton("×")
        close_btn.setObjectName("closeBtn")
        close_btn.setFixedSize(24, 24)
        close_btn.setFocusPolicy(Qt.NoFocus)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.hide)
        header.addWidget(close_btn)
        root.addLayout(header)

        # Pet switcher segmented row
        pet_bar = QHBoxLayout()
        pet_bar.setSpacing(6)
        for key in ("corgi", "owl"):
            spec = PETS[key]
            btn = QPushButton(spec.display_name)
            btn.setObjectName("petSwitchBtn")
            btn.setCheckable(True)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self.pet_selected.emit(k))
            pet_bar.addWidget(btn, 1)
            self._pet_buttons[key] = btn
        root.addLayout(pet_bar)

        # 3 harness cards container
        self._cards_layout = QVBoxLayout()
        self._cards_layout.setSpacing(7)
        for key, default_name in (
            ("codex", "Codex Desktop"),
            ("antigravity", "Antigravity"),
            ("dsh", "DSH Web"),
        ):
            card_widgets = self._make_harness_card(key, default_name)
            self._cards[key] = card_widgets
            self._cards_layout.addWidget(card_widgets["frame"])
        root.addLayout(self._cards_layout)

        # Divider
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setObjectName("divider")
        root.addWidget(sep)

        hotkey_lbl = QLabel("↑↓ 选对话 · Enter 跳转 · Esc 关闭 · Ctrl+Alt+O 换宠")
        hotkey_lbl.setObjectName("hotkeyHint")
        hotkey_lbl.setAlignment(Qt.AlignCenter)
        root.addWidget(hotkey_lbl)

        self._apply_styles()
        self.set_pet(self._pet_key)

    def _make_harness_card(self, key: str, title: str) -> dict:
        frame = QFrame()
        frame.setObjectName("harnessCard")
        v = QVBoxLayout(frame)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(4)

        hdr = ClickableHeader(key)
        hdr.setToolTip(f"点击切换到 {title}")
        hdr.clicked.connect(self._on_header_clicked)
        top = QHBoxLayout(hdr)
        top.setContentsMargins(0, 0, 0, 2)
        top.setSpacing(6)

        dot = QLabel("●")
        dot.setObjectName("cardDot")
        dot.setFixedWidth(12)
        top.addWidget(dot)

        name_lbl = QLabel(title)
        name_lbl.setObjectName("cardName")
        top.addWidget(name_lbl, 1)

        chip = QLabel("空闲")
        chip.setObjectName("statusChip")
        top.addWidget(chip)
        v.addWidget(hdr)

        # Up to 3 individually clickable & keyboard-selectable session rows
        session_rows: list[tuple[ClickableRow, QLabel, QLabel, QLabel, QLabel]] = []
        for _ in range(3):
            row_w = ClickableRow()
            row_w.clicked.connect(self.session_activated.emit)
            row_l = QHBoxLayout(row_w)
            row_l.setContentsMargins(6, 4, 6, 4)
            row_l.setSpacing(5)
            s_dot = QLabel("●")
            s_dot.setFixedWidth(10)
            s_title = QLabel("")
            s_title.setObjectName("cardSession")
            s_meta = QLabel("")
            s_meta.setObjectName("cardMeta")
            s_meta.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            s_jump = QLabel("↗")
            s_jump.setObjectName("jumpIcon")
            s_jump.setFixedWidth(14)
            s_jump.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row_l.addWidget(s_dot)
            row_l.addWidget(s_title, 1)
            row_l.addWidget(s_meta)
            row_l.addWidget(s_jump)
            v.addWidget(row_w)
            session_rows.append((row_w, s_dot, s_title, s_meta, s_jump))

        footer_lbl = QLabel("—")
        footer_lbl.setObjectName("cardMeta")
        v.addWidget(footer_lbl)

        return {
            "frame": frame,
            "dot": dot,
            "name": name_lbl,
            "chip": chip,
            "rows": session_rows,
            "footer": footer_lbl,
            "status": HarnessStatus.OFFLINE,
            "primary_sid": "",
        }

    def _on_header_clicked(self, harness_key: str) -> None:
        card = self._cards.get(harness_key)
        sid = card["primary_sid"] if card else ""
        self.session_activated.emit(harness_key, sid)

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            #drawerPanel {
                background-color: rgba(18, 22, 31, 246);
                border: 1px solid rgba(148, 163, 184, 55);
                border-radius: 14px;
            }
            #drawerTitle {
                color: #F8FAFC;
                font-size: 13px;
                font-weight: 700;
            }
            #statsPill {
                color: #6EE7B7;
                background: rgba(16, 50, 39, 220);
                border: 1px solid rgba(52, 211, 153, 110);
                border-radius: 7px;
                padding: 1px 6px;
                font-size: 10px;
                font-weight: 600;
            }
            #demoBadge {
                color: #F5A623;
                background: #362712;
                border: 1px solid #F5A623;
                border-radius: 5px;
                padding: 1px 5px;
                font-size: 9px;
                font-weight: 700;
            }
            #closeBtn {
                background: transparent;
                color: #94A3B8;
                border: none;
                border-radius: 6px;
                font-size: 16px;
                font-weight: 600;
            }
            #closeBtn:hover {
                background: rgba(148, 163, 184, 30);
                color: #F8FAFC;
            }
            #petSwitchBtn {
                background: rgba(30, 37, 50, 220);
                color: #CBD5E1;
                border: 1px solid rgba(148, 163, 184, 35);
                border-radius: 8px;
                padding: 5px 8px;
                font-size: 11px;
                font-weight: 600;
            }
            #petSwitchBtn:hover {
                border-color: rgba(148, 163, 184, 90);
            }
            #petSwitchBtn:checked {
                background: rgba(56, 189, 248, 34);
                color: #E0F2FE;
                border: 1px solid rgba(56, 189, 248, 155);
            }
            #harnessCard {
                background: rgba(25, 31, 43, 224);
                border: 1px solid rgba(148, 163, 184, 30);
                border-radius: 10px;
            }
            #cardName {
                color: #F1F5F9;
                font-size: 12px;
                font-weight: 700;
            }
            #jumpIcon {
                color: #64748B;
                font-size: 11px;
                font-weight: 700;
            }
            #cardSession {
                color: #DCE4F0;
                font-size: 11px;
            }
            #cardMeta {
                color: #7E8CA3;
                font-size: 10px;
            }
            #divider {
                background-color: rgba(148, 163, 184, 30);
                max-height: 1px;
            }
            #hotkeyHint {
                color: #64748B;
                font-size: 10px;
                padding-top: 2px;
            }
            """
        )

    def set_pet(self, pet_key: str) -> None:
        self._pet_key = pet_key
        for k, btn in self._pet_buttons.items():
            btn.setChecked(k == pet_key)
        px = get_frame_pixmap(pet_key, PetMood.IDLE, 0, scale=2)
        self._avatar_label.setPixmap(px.scaled(30, 30, Qt.KeepAspectRatio, Qt.FastTransformation))

    def set_demo_mode(self, enabled: bool) -> None:
        self._demo_mode = enabled
        self._demo_badge.setVisible(enabled)

    def set_daily_stats(self, total: int, tooltip: str) -> None:
        if total > 0:
            self._stats_pill.setText(f"今日 ✓ {total}")
            self._stats_pill.setToolTip(tooltip)
            self._stats_pill.setVisible(True)
        else:
            self._stats_pill.setVisible(False)

    def update_snapshots(self, snapshots: list[HarnessSnapshot]) -> None:
        self._snapshots = snapshots
        now = time.time()
        by_key = {s.key: s for s in snapshots}

        # Preserve current selection target if still present
        prev_target = (
            (self._nav_items[self._selected_idx][0], self._nav_items[self._selected_idx][1])
            if 0 <= self._selected_idx < len(self._nav_items)
            else None
        )
        new_nav: list[tuple[str, str, HarnessStatus, Optional[ClickableRow], Optional[QLabel]]] = []

        for key in self.CARD_ORDER:
            snap = by_key.get(key)
            card = self._cards.get(key)
            if not snap or not card:
                continue

            label_text, fg, bg = STATUS_META[snap.status]
            if snap.waiting_count > 0 and snap.active_count > 0:
                label_text = f"等确认 {snap.waiting_count} · 运行 {snap.active_count}"
            elif snap.status == HarnessStatus.WORKING and snap.active_count > 1:
                label_text = f"运行中 ×{snap.active_count}"
            elif snap.status == HarnessStatus.WAITING and snap.waiting_count > 1:
                label_text = f"等确认 ×{snap.waiting_count}"

            card["name"].setText(snap.name)
            card["dot"].setStyleSheet(f"color: {fg}; font-size: 10px;")
            card["chip"].setText(label_text)
            card["chip"].setStyleSheet(
                f"color: {fg}; background: {bg}; border: 1px solid {fg}; "
                f"border-radius: 6px; padding: 1px 6px; font-size: 10px; font-weight: 700;"
            )
            card["status"] = snap.status
            primary = snap.primary_session
            card["primary_sid"] = primary.session_id if primary else ""

            border_col = "rgba(148, 163, 184, 34)"
            if snap.status == HarnessStatus.WAITING:
                border_col = "rgba(245, 166, 35, 165)"
            elif snap.status == HarnessStatus.DONE:
                border_col = "rgba(52, 211, 153, 145)"
            elif snap.status == HarnessStatus.WORKING:
                border_col = "rgba(56, 189, 248, 120)"
            card["frame"].setStyleSheet(
                f"#harnessCard {{ background: rgba(25, 31, 43, 224); border: 1px solid {border_col}; border-radius: 10px; }}"
            )

            waiting_s = [s for s in snap.sessions if s.status == HarnessStatus.WAITING]
            working_s = [s for s in snap.sessions if s.status == HarnessStatus.WORKING]
            idle_s = [s for s in snap.sessions if s.status not in (HarnessStatus.WAITING, HarnessStatus.WORKING)]

            displayed = (waiting_s + working_s)[:3]
            if not displayed and idle_s:
                displayed = idle_s[:1]

            rows = card["rows"]
            for idx, (row_w, s_dot, s_title, s_meta, s_jump) in enumerate(rows):
                if idx < len(displayed):
                    sess = displayed[idx]
                    eff_status = HarnessStatus.DONE if (snap.status == HarnessStatus.DONE and idx == 0 and sess.status == HarnessStatus.IDLE) else sess.status
                    _, s_fg, _ = STATUS_META[eff_status]
                    s_dot.setStyleSheet(f"color: {s_fg}; font-size: 8px;")
                    title_short = sess.title if len(sess.title) <= 22 else sess.title[:21] + "…"
                    s_title.setText(title_short)
                    right_parts = []
                    if sess.workspace:
                        right_parts.append(sess.workspace)
                    if sess.updated_at:
                        right_parts.append(format_relative_time(sess.updated_at, now))
                    s_meta.setText(" · ".join(right_parts))
                    row_w.harness_key = snap.key
                    row_w.session_id = sess.session_id
                    row_w.setToolTip(f"跳转到 {snap.name} · {sess.title}")
                    row_w.setVisible(True)
                    new_nav.append((snap.key, sess.session_id, eff_status, row_w, s_jump))
                else:
                    row_w.setVisible(False)

            if not displayed:
                new_nav.append((snap.key, "", snap.status, None, None))

            hidden_active = max(0, len(waiting_s) + len(working_s) - len(displayed))
            if snap.error:
                card["footer"].setText(f"读取异常: {snap.error}")
                card["footer"].setVisible(True)
            elif not snap.sessions:
                card["footer"].setText("无会话记录")
                card["footer"].setVisible(True)
            elif hidden_active > 0:
                card["footer"].setText(f"+{hidden_active} 个其他活跃会话")
                card["footer"].setVisible(True)
            else:
                card["footer"].setVisible(False)

        self._nav_items = new_nav
        if prev_target and new_nav:
            matched = next((i for i, it in enumerate(new_nav) if (it[0], it[1]) == prev_target), None)
            self._selected_idx = matched if matched is not None else min(self._selected_idx, len(new_nav) - 1)
        elif new_nav:
            self._selected_idx = min(self._selected_idx, len(new_nav) - 1)
        else:
            self._selected_idx = 0

        self._refresh_selection_styles()
        self.adjustSize()

    def _refresh_selection_styles(self) -> None:
        for idx, (_hk, _sid, _st, row_w, jump_lbl) in enumerate(self._nav_items):
            if row_w is None or jump_lbl is None:
                continue
            selected = (idx == self._selected_idx)
            if selected:
                row_w.setStyleSheet(
                    "#sessionRow { background: rgba(56, 189, 248, 38); "
                    "border: 1px solid rgba(125, 211, 252, 210); border-radius: 7px; }"
                )
                jump_lbl.setText("↵")
                jump_lbl.setStyleSheet("color: #7DD3FC; font-size: 12px; font-weight: 700;")
            else:
                row_w.setStyleSheet(
                    "#sessionRow { background: transparent; border: 1px solid transparent; border-radius: 7px; }"
                    "#sessionRow:hover { background: rgba(148, 163, 184, 24); }"
                )
                jump_lbl.setText("↗")
                jump_lbl.setStyleSheet("color: #64748B; font-size: 11px; font-weight: 700;")

    def select_default_session(self) -> None:
        """Highlight the most urgent session (waiting > done > working > first)."""
        if not self._nav_items:
            return
        priority = {
            HarnessStatus.WAITING: 0,
            HarnessStatus.DONE: 1,
            HarnessStatus.WORKING: 2,
            HarnessStatus.IDLE: 3,
            HarnessStatus.OFFLINE: 4,
        }
        best_idx = 0
        best_rank = 99
        for idx, (_hk, _sid, status, _row, _jump) in enumerate(self._nav_items):
            rank = priority.get(status, 4)
            if rank < best_rank:
                best_rank = rank
                best_idx = idx
        self.set_selected_index(best_idx)

    def set_selected_index(self, idx: int) -> None:
        if not self._nav_items:
            self._selected_idx = 0
            return
        self._selected_idx = idx % len(self._nav_items)
        self._refresh_selection_styles()

    def move_selection(self, delta: int) -> None:
        self.set_selected_index(self._selected_idx + delta)

    @property
    def selected_target(self) -> tuple[str, str]:
        if 0 <= self._selected_idx < len(self._nav_items):
            hk, sid, *_ = self._nav_items[self._selected_idx]
            return hk, sid
        return self.CARD_ORDER[0], ""

    @property
    def selected_harness_key(self) -> str:
        return self.selected_target[0]

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key_Up, Qt.Key_K):
            self.move_selection(-1)
            event.accept()
        elif key in (Qt.Key_Down, Qt.Key_J):
            self.move_selection(1)
            event.accept()
        elif key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            hk, sid = self.selected_target
            self.session_activated.emit(hk, sid)
            event.accept()
        elif key in (Qt.Key_1, Qt.Key_2, Qt.Key_3):
            idx = key - Qt.Key_1
            hk = self.CARD_ORDER[idx]
            card = self._cards.get(hk)
            self.session_activated.emit(hk, card["primary_sid"] if card else "")
            event.accept()
        elif key == Qt.Key_Escape:
            self.hide()
            event.accept()
        else:
            super().keyPressEvent(event)

    def position_near(self, anchor_rect) -> None:
        self.adjustSize()
        screen = QApplication.screenAt(anchor_rect.center()) or QApplication.primaryScreen()
        avail = screen.availableGeometry()

        w = self.width()
        h = self.height()
        x = anchor_rect.center().x() - w // 2
        y = anchor_rect.top() - h + 6
        if y < avail.top() + 8:
            y = anchor_rect.bottom() - 4
        if x + w > avail.right() - 8:
            x = avail.right() - w - 8
        if x < avail.left() + 8:
            x = avail.left() + 8
        if y + h > avail.bottom() - 8:
            y = avail.bottom() - h - 8
        self.move(x, y)


class PetWidget(QWidget):
    """Frameless transparent always-on-top 32x32 pixel pet with bubble, badge, and C·A·D LED bar."""

    pet_changed = pyqtSignal(str)
    demo_requested = pyqtSignal(str)
    position_changed = pyqtSignal(int, int)
    session_jump_requested = pyqtSignal(str, str)  # (harness_key, session_id)
    pet_patted = pyqtSignal()
    sound_toggled = pyqtSignal(bool)
    sound_test_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(self, pet_key: str = "corgi", drawer: Optional[StatusDrawer] = None) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setCursor(Qt.OpenHandCursor)
        self.setFixedSize(244, 200)

        self._pet_key = pet_key
        self._drawer = drawer
        self._mood = PetMood.IDLE
        self._snapshots: list[HarnessSnapshot] = []
        self._active_alert: Optional[AlertEvent] = None
        self._unread_count = 0
        self._tick = 0
        self._look_offset = 0
        self._always_on_top = True
        self._sound_enabled = True

        # Drag vs click state
        self._press_global: Optional[QPoint] = None
        self._window_start: Optional[QPoint] = None
        self._dragging = False

        # Animation timer (~4.5 FPS for lively crisp pixel cadence)
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._on_anim_tick)
        self._anim_timer.start(220)

    @property
    def pet_key(self) -> str:
        return self._pet_key

    def set_pet(self, pet_key: str) -> None:
        if pet_key in PETS:
            self._pet_key = pet_key
            self.update()

    def set_sound_enabled(self, enabled: bool) -> None:
        self._sound_enabled = enabled

    def set_state(
        self,
        snapshots: list[HarnessSnapshot],
        mood: PetMood,
        alert: Optional[AlertEvent],
        unread_count: int,
    ) -> None:
        self._snapshots = snapshots
        self._mood = mood
        self._active_alert = alert
        self._unread_count = unread_count
        self.update()

    def _on_anim_tick(self) -> None:
        self._tick = (self._tick + 1) % 10000
        # Gentle pointer-follow glance when cursor is nearby
        if self.isVisible() and self._mood in (PetMood.IDLE, PetMood.WORKING, PetMood.WAITING):
            try:
                cur = QCursor.pos()
                center = self.frameGeometry().center()
                dx = cur.x() - center.x()
                dy = cur.y() - center.y()
                if abs(dx) < 360 and abs(dy) < 280:
                    self._look_offset = -1 if dx < -48 else (1 if dx > 48 else 0)
                else:
                    self._look_offset = 0
            except Exception:
                self._look_offset = 0
        else:
            self._look_offset = 0

        if self._active_alert and not self._active_alert.sticky:
            ttl = 5.0 if self._active_alert.kind == "pat" else 12.0
            if (time.time() - self._active_alert.created_at) > ttl:
                self._active_alert = None
        self.update()

    def _pet_rect(self) -> QRectF:
        # 32x32 * 3 = 96x96 centered horizontally
        w = 96.0
        h = 96.0
        x = (self.width() - w) / 2.0
        y = 70.0
        if self._mood == PetMood.WAITING:
            y -= 5.0 if (self._tick % 2 == 0) else 0.0
        elif self._mood == PetMood.DONE:
            y -= 7.0 if (self._tick % 2 == 0) else 0.0
        elif self._mood == PetMood.WORKING:
            y -= 2.0 if (self._tick % 2 == 0) else 0.0
        return QRectF(x, y, w, h)

    def _bubble_rect(self) -> QRectF:
        return QRectF(8.0, 4.0, self.width() - 16.0, 52.0)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        pet_rect = self._pet_rect()

        if self._active_alert is not None:
            self._paint_bubble(painter, self._bubble_rect(), self._active_alert)

        # Ground contact shadow
        shadow_w = 64.0 if self._mood not in (PetMood.WAITING, PetMood.DONE) else 52.0
        shadow_x = (self.width() - shadow_w) / 2.0
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(10, 14, 22, 95))
        painter.drawEllipse(QRectF(shadow_x, 160.0, shadow_w, 11.0))

        # Crisp 32x32 pixel pet sprite (scale=3 -> 96x96)
        px = get_frame_pixmap(self._pet_key, self._mood, self._tick, scale=3, look_offset=self._look_offset)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
        painter.drawPixmap(int(pet_rect.x()), int(pet_rect.y()), px)
        painter.setRenderHint(QPainter.Antialiasing, True)

        is_milestone = bool(self._active_alert and self._active_alert.milestone)
        draw_pixel_particles(
            painter,
            self._mood,
            self._tick,
            pet_rect.x(),
            pet_rect.y(),
            pet_rect.width(),
            pet_rect.height(),
            milestone=is_milestone,
        )

        # Unread badge dot on top-right
        if self._unread_count > 0:
            badge_x = pet_rect.right() - 12.0
            badge_y = pet_rect.top() + 2.0
            badge_col = "#F5A623" if self._mood == PetMood.WAITING else "#F43F5E"
            painter.setPen(QPen(QColor("#111622"), 2.0))
            painter.setBrush(QColor(badge_col))
            painter.drawEllipse(QRectF(badge_x, badge_y, 18.0, 18.0))
            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(QFont("Sans Serif", 8, QFont.Bold))
            txt = str(self._unread_count) if self._unread_count < 10 else "9+"
            painter.drawText(QRectF(badge_x, badge_y, 18.0, 18.0), Qt.AlignCenter, txt)

        self._paint_harness_strip(painter)
        painter.end()

    def _paint_bubble(self, painter: QPainter, rect: QRectF, alert: AlertEvent) -> None:
        if alert.kind == "waiting":
            accent = QColor("#F5A623")
            border = QColor(245, 166, 35, 215)
        elif alert.kind == "milestone":
            accent = QColor("#F7CE46")
            border = QColor(247, 206, 70, 225)
        elif alert.kind == "pat":
            accent = QColor("#F472B6")
            border = QColor(244, 114, 182, 210)
        elif alert.kind == "done":
            accent = QColor("#34D399")
            border = QColor(52, 211, 153, 210)
        else:
            accent = QColor("#38BDF8")
            border = QColor(56, 189, 248, 195)

        path = QPainterPath()
        path.addRoundedRect(rect, 11.0, 11.0)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 75))
        painter.drawRoundedRect(rect.translated(0, 2), 11.0, 11.0)

        painter.setBrush(QColor(18, 22, 31, 242))
        painter.setPen(QPen(border, 1.5))
        painter.drawPath(path)

        cx = rect.center().x()
        tri = QPainterPath()
        tri.moveTo(cx - 6, rect.bottom() - 0.5)
        tri.lineTo(cx + 6, rect.bottom() - 0.5)
        tri.lineTo(cx, rect.bottom() + 7.5)
        tri.closeSubpath()
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(18, 22, 31, 242))
        painter.drawPath(tri)
        painter.setPen(QPen(border, 1.4))
        painter.drawLine(int(cx - 6), int(rect.bottom()), int(cx), int(rect.bottom() + 7))
        painter.drawLine(int(cx + 6), int(rect.bottom()), int(cx), int(rect.bottom() + 7))

        painter.setPen(Qt.NoPen)
        painter.setBrush(accent)
        painter.drawRoundedRect(QRectF(rect.left() + 6, rect.top() + 9, 3.5, rect.height() - 18), 2.0, 2.0)

        text_left = rect.left() + 16
        text_w = rect.width() - 24

        head_font = QFont("Sans Serif", 9, QFont.Bold)
        painter.setFont(head_font)
        painter.setPen(QColor("#F8FAFC"))
        fm_h = QFontMetrics(head_font)
        headline = fm_h.elidedText(alert.headline, Qt.ElideRight, int(text_w))
        painter.drawText(QRectF(text_left, rect.top() + 7, text_w, 18), Qt.AlignLeft | Qt.AlignVCenter, headline)

        sub_font = QFont("Sans Serif", 8)
        painter.setFont(sub_font)
        painter.setPen(QColor("#A3B3C9"))
        fm_s = QFontMetrics(sub_font)
        detail = fm_s.elidedText(alert.detail, Qt.ElideRight, int(text_w))
        painter.drawText(QRectF(text_left, rect.top() + 26, text_w, 18), Qt.AlignLeft | Qt.AlignVCenter, detail)

    def _paint_harness_strip(self, painter: QPainter) -> None:
        strip_w = 138.0
        strip_h = 22.0
        sx = (self.width() - strip_w) / 2.0
        sy = 172.0
        rect = QRectF(sx, sy, strip_w, strip_h)

        painter.setPen(QPen(QColor(148, 163, 184, 65), 1.0))
        painter.setBrush(QColor(16, 20, 29, 224))
        painter.drawRoundedRect(rect, 11.0, 11.0)

        items = self._snapshots or [
            HarnessSnapshot("codex", "Codex", "C", "#4FD1C5", False, HarnessStatus.OFFLINE),
            HarnessSnapshot("antigravity", "Antigravity", "A", "#7AA2F7", False, HarnessStatus.OFFLINE),
            HarnessSnapshot("dsh", "DSH", "D", "#F6AD55", False, HarnessStatus.OFFLINE),
        ]

        slot_w = strip_w / max(1, len(items))
        painter.setFont(QFont("Monospace", 8, QFont.Bold))

        for idx, snap in enumerate(items):
            cx = sx + idx * slot_w
            _, fg_hex, _ = STATUS_META[snap.status]
            dot_col = QColor(fg_hex)
            if snap.status in (HarnessStatus.WORKING, HarnessStatus.WAITING) and (self._tick % 2 == 1):
                dot_col = dot_col.lighter(135)

            painter.setPen(Qt.NoPen)
            painter.setBrush(dot_col)
            painter.drawEllipse(QRectF(cx + 10.0, sy + 7.5, 7.0, 7.0))

            label_col = QColor("#E2E8F0") if snap.online else QColor("#64748B")
            painter.setPen(label_col)
            painter.drawText(QRectF(cx + 20.0, sy, slot_w - 22.0, strip_h), Qt.AlignLeft | Qt.AlignVCenter, snap.short_label)

            if idx < len(items) - 1:
                painter.setPen(QPen(QColor(148, 163, 184, 38), 1.0))
                sep_x = int(cx + slot_w)
                painter.drawLine(sep_x, int(sy + 5), sep_x, int(sy + strip_h - 5))

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._pet_rect().contains(event.pos()):
            self.pet_patted.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._press_global = event.globalPos()
            self._window_start = self.pos()
            self._dragging = False
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
        elif event.button() == Qt.RightButton:
            self._show_context_menu(event.globalPos())
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._press_global is not None and self._window_start is not None:
            delta = event.globalPos() - self._press_global
            if not self._dragging and delta.manhattanLength() > 6:
                self._dragging = True
            if self._dragging:
                new_pos = self._window_start + delta
                self.move(new_pos)
                if self._drawer and self._drawer.isVisible():
                    self._drawer.position_near(self.frameGeometry())
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.setCursor(Qt.OpenHandCursor)
            was_drag = self._dragging
            self._press_global = None
            self._window_start = None
            self._dragging = False
            if was_drag:
                self.position_changed.emit(self.x(), self.y())
            else:
                if (
                    self._active_alert is not None
                    and self._active_alert.harness_key in ("codex", "antigravity", "dsh")
                    and self._bubble_rect().contains(event.pos())
                ):
                    target_key = self._active_alert.harness_key
                    target_sid = self._active_alert.session_id
                    if self._unread_count > 0:
                        self._unread_count = 0
                        if not self._active_alert.sticky:
                            self._active_alert = None
                        if self._drawer:
                            self._drawer.clear_alerts_requested.emit()
                        self.update()
                    self.session_jump_requested.emit(target_key, target_sid)
                else:
                    self.toggle_drawer()
            event.accept()

    def toggle_drawer(self) -> None:
        if not self._drawer:
            return
        if self._drawer.isVisible():
            self._drawer.hide()
        else:
            if self._unread_count > 0:
                self._unread_count = 0
                if self._active_alert and not self._active_alert.sticky:
                    self._active_alert = None
                self._drawer.clear_alerts_requested.emit()
                self.update()
            self._drawer.select_default_session()
            self._drawer.position_near(self.frameGeometry())
            self._drawer.show()
            self._drawer.raise_()
            self._drawer.activateWindow()
            self._drawer.setFocus(Qt.ActiveWindowFocusReason)

    def _toggle_on_top(self, checked: bool) -> None:
        self._always_on_top = checked
        pos = self.pos()
        flags = Qt.FramelessWindowHint | Qt.Tool
        if checked:
            flags |= Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.move(pos)
        self.show()

    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            """
            QMenu {
                background: #141923;
                color: #E2E8F0;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 4px;
                font-size: 12px;
            }
            QMenu::item {
                padding: 5px 14px;
                border-radius: 5px;
            }
            QMenu::item:selected {
                background: #253047;
            }
            """
        )

        act_drawer = menu.addAction("展开 / 收起状态面板  (Ctrl+Alt+P)")
        act_drawer.triggered.connect(self.toggle_drawer)

        act_pat = menu.addAction("摸摸头")
        act_pat.triggered.connect(self.pet_patted.emit)

        pet_menu = menu.addMenu("切换宠物  (Ctrl+Alt+O)")
        for key in ("corgi", "owl"):
            spec = PETS[key]
            a = QAction(spec.display_name, pet_menu)
            a.setCheckable(True)
            a.setChecked(self._pet_key == key)
            a.triggered.connect(lambda _c=False, k=key: self.pet_changed.emit(k))
            pet_menu.addAction(a)

        menu.addSeparator()
        act_sound = QAction("宠物提示音", menu)
        act_sound.setCheckable(True)
        act_sound.setChecked(self._sound_enabled)
        act_sound.triggered.connect(self.sound_toggled.emit)
        menu.addAction(act_sound)

        act_test_sound = menu.addAction("试听当前宠物声音")
        act_test_sound.triggered.connect(self.sound_test_requested.emit)

        menu.addSeparator()
        act_top = QAction("始终置顶", menu)
        act_top.setCheckable(True)
        act_top.setChecked(self._always_on_top)
        act_top.triggered.connect(self._toggle_on_top)
        menu.addAction(act_top)

        act_quit = menu.addAction("退出 CrossBro")
        act_quit.triggered.connect(self.quit_requested.emit)
        menu.exec_(global_pos)


def make_tray_icon(pet_key: str, mood: PetMood = PetMood.IDLE) -> QIcon:
    px = get_frame_pixmap(pet_key, mood, 0, scale=2)
    return QIcon(px.scaled(32, 32, Qt.KeepAspectRatio, Qt.FastTransformation))
