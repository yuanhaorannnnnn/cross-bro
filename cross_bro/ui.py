"""PyQt5 floating pixel pet widget, speech bubble, and 3-harness status drawer."""
from __future__ import annotations

import time
from typing import Callable, Optional

from PyQt5.QtCore import QPoint, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSystemTrayIcon,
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
from .sprites import PETS, draw_pixel_particles, get_frame_pixmap, get_pet_spec


STATUS_META: dict[HarnessStatus, tuple[str, str, str]] = {
    HarnessStatus.WORKING: ("运行中", "#38BDF8", "#10283A"),
    HarnessStatus.WAITING: ("等你确认", "#F5A623", "#362712"),
    HarnessStatus.DONE: ("刚完成", "#34D399", "#103227"),
    HarnessStatus.IDLE: ("空闲", "#94A3B8", "#1F2633"),
    HarnessStatus.OFFLINE: ("未运行", "#64748B", "#1A1F2B"),
}


class ClickableCard(QFrame):
    """Clickable harness card with pointer cursor that jumps to the target harness window."""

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
    """Floating compact panel showing all 3 harnesses with full keyboard navigation."""

    pet_selected = pyqtSignal(str)
    demo_triggered = pyqtSignal(str)  # "working" | "done" | "waiting" | "live"
    clear_alerts_requested = pyqtSignal()
    harness_clicked = pyqtSignal(str)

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
        self.setFixedWidth(356)

        self._pet_key = initial_pet
        self._demo_mode = False
        self._snapshots: list[HarnessSnapshot] = []
        self._cards: dict[str, dict] = {}
        self._pet_buttons: dict[str, QPushButton] = {}
        self._demo_buttons: dict[str, QPushButton] = {}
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
        self._avatar_label.setFixedSize(28, 28)
        header.addWidget(self._avatar_label)

        self._title_label = QLabel("CrossBro")
        self._title_label.setObjectName("drawerTitle")
        header.addWidget(self._title_label, 1)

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

        hotkey_lbl = QLabel("↑↓ 选择 · Enter 跳转 · Esc 关闭 · Ctrl+Alt+O 换宠")
        hotkey_lbl.setObjectName("hotkeyHint")
        hotkey_lbl.setAlignment(Qt.AlignCenter)
        root.addWidget(hotkey_lbl)

        self._apply_styles()
        self.set_pet(self._pet_key)

    def _make_harness_card(self, key: str, title: str) -> dict:
        frame = ClickableCard(key)
        frame.setObjectName("harnessCard")
        frame.setToolTip(f"点击跳转到 {title} 窗口")
        frame.clicked.connect(self.harness_clicked.emit)
        v = QVBoxLayout(frame)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(5)

        top = QHBoxLayout()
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

        jump_lbl = QLabel("↗")
        jump_lbl.setObjectName("jumpIcon")
        top.addWidget(jump_lbl)
        v.addLayout(top)

        # Up to 3 session rows (prioritizing waiting & working sessions, then most recent)
        session_rows: list[tuple[QWidget, QLabel, QLabel, QLabel]] = []
        for _ in range(3):
            row_w = QWidget()
            row_l = QHBoxLayout(row_w)
            row_l.setContentsMargins(0, 0, 0, 0)
            row_l.setSpacing(5)
            s_dot = QLabel("●")
            s_dot.setFixedWidth(10)
            s_title = QLabel("")
            s_title.setObjectName("cardSession")
            s_meta = QLabel("")
            s_meta.setObjectName("cardMeta")
            s_meta.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row_l.addWidget(s_dot)
            row_l.addWidget(s_title, 1)
            row_l.addWidget(s_meta)
            v.addWidget(row_w)
            session_rows.append((row_w, s_dot, s_title, s_meta))

        footer_lbl = QLabel("—")
        footer_lbl.setObjectName("cardMeta")
        v.addWidget(footer_lbl)

        return {
            "frame": frame,
            "dot": dot,
            "name": name_lbl,
            "chip": chip,
            "jump": jump_lbl,
            "rows": session_rows,
            "footer": footer_lbl,
            "status": HarnessStatus.OFFLINE,
        }

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            #drawerPanel {
                background-color: rgba(18, 22, 31, 244);
                border: 1px solid rgba(148, 163, 184, 52);
                border-radius: 14px;
            }
            #drawerTitle {
                color: #F8FAFC;
                font-size: 13px;
                font-weight: 700;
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
                background: rgba(26, 32, 44, 220);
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
                font-size: 12px;
                font-weight: 700;
                padding-left: 2px;
            }
            #cardSession {
                color: #CBD5E1;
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
            #sectionLabel {
                color: #94A3B8;
                font-size: 11px;
                font-weight: 600;
            }
            #sectionHint {
                color: #64748B;
                font-size: 10px;
            }
            #hotkeyHint {
                color: #64748B;
                font-size: 10px;
                padding-top: 2px;
            }
            #demoBtn {
                background: rgba(30, 37, 50, 220);
                color: #CBD5E1;
                border: 1px solid rgba(148, 163, 184, 35);
                border-radius: 7px;
                padding: 5px 4px;
                font-size: 11px;
            }
            #demoBtn:hover {
                background: rgba(51, 65, 85, 230);
                color: #F8FAFC;
                border-color: rgba(148, 163, 184, 90);
            }
            """
        )

    def set_pet(self, pet_key: str) -> None:
        self._pet_key = pet_key
        for k, btn in self._pet_buttons.items():
            btn.setChecked(k == pet_key)
        px = get_frame_pixmap(pet_key, PetMood.IDLE, 0, scale=2)
        self._avatar_label.setPixmap(px.scaled(28, 28, Qt.KeepAspectRatio, Qt.FastTransformation))

    def set_demo_mode(self, enabled: bool) -> None:
        self._demo_mode = enabled
        self._demo_badge.setVisible(enabled)

    def update_snapshots(self, snapshots: list[HarnessSnapshot]) -> None:
        self._snapshots = snapshots
        now = time.time()
        for snap in snapshots:
            card = self._cards.get(snap.key)
            if not card:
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
            self._style_card(snap.key)

            # Pick up to 3 representative sessions: waiting -> working -> newest idle
            waiting_s = [s for s in snap.sessions if s.status == HarnessStatus.WAITING]
            working_s = [s for s in snap.sessions if s.status == HarnessStatus.WORKING]
            idle_s = [s for s in snap.sessions if s.status not in (HarnessStatus.WAITING, HarnessStatus.WORKING)]

            displayed = (waiting_s + working_s)[:3]
            if not displayed and idle_s:
                displayed = idle_s[:1]

            rows = card["rows"]
            for idx, (row_w, s_dot, s_title, s_meta) in enumerate(rows):
                if idx < len(displayed):
                    sess = displayed[idx]
                    _, s_fg, _ = STATUS_META[sess.status]
                    s_dot.setStyleSheet(f"color: {s_fg}; font-size: 8px;")
                    title_short = sess.title if len(sess.title) <= 23 else sess.title[:22] + "…"
                    s_title.setText(title_short)
                    right_parts = []
                    if sess.workspace:
                        right_parts.append(sess.workspace)
                    if sess.updated_at:
                        right_parts.append(format_relative_time(sess.updated_at, now))
                    s_meta.setText(" · ".join(right_parts))
                    row_w.setVisible(True)
                else:
                    row_w.setVisible(False)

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

        self.adjustSize()

    def _style_card(self, key: str) -> None:
        card = self._cards.get(key)
        if not card:
            return
        status = card["status"]
        selected = (self.CARD_ORDER[self._selected_idx] == key)

        border_col = "rgba(148, 163, 184, 34)"
        hover_border = "rgba(148, 163, 184, 120)"
        if status == HarnessStatus.WAITING:
            border_col = "rgba(245, 166, 35, 165)"
            hover_border = "rgba(245, 166, 35, 235)"
        elif status == HarnessStatus.DONE:
            border_col = "rgba(52, 211, 153, 150)"
            hover_border = "rgba(52, 211, 153, 230)"
        elif status == HarnessStatus.WORKING:
            border_col = "rgba(56, 189, 248, 125)"
            hover_border = "rgba(56, 189, 248, 220)"

        if selected:
            bg = "rgba(42, 54, 76, 245)"
            border = "2px solid #7DD3FC"
            card["jump"].setText("↵")
            card["jump"].setStyleSheet("color: #7DD3FC; font-size: 13px; font-weight: 700; padding-left: 2px;")
        else:
            bg = "rgba(26, 32, 44, 220)"
            border = f"1px solid {border_col}"
            card["jump"].setText("↗")
            card["jump"].setStyleSheet("color: #64748B; font-size: 12px; font-weight: 700; padding-left: 2px;")

        card["frame"].setStyleSheet(
            f"#harnessCard {{ background: {bg}; border: {border}; border-radius: 10px; }}"
            f"#harnessCard:hover {{ background: rgba(38, 49, 68, 242); border: 1px solid {hover_border}; }}"
        )

    def select_default_harness(self) -> None:
        """Highlight the most urgent harness (waiting > done > working > first)."""
        priority = {
            HarnessStatus.WAITING: 0,
            HarnessStatus.DONE: 1,
            HarnessStatus.WORKING: 2,
            HarnessStatus.IDLE: 3,
            HarnessStatus.OFFLINE: 4,
        }
        best_idx = 0
        best_rank = 99
        for idx, key in enumerate(self.CARD_ORDER):
            card = self._cards.get(key)
            rank = priority.get(card["status"], 4) if card else 4
            if rank < best_rank:
                best_rank = rank
                best_idx = idx
        self.set_selected_index(best_idx)

    def set_selected_index(self, idx: int) -> None:
        self._selected_idx = idx % len(self.CARD_ORDER)
        for key in self.CARD_ORDER:
            self._style_card(key)

    def move_selection(self, delta: int) -> None:
        self.set_selected_index(self._selected_idx + delta)

    @property
    def selected_harness_key(self) -> str:
        return self.CARD_ORDER[self._selected_idx]

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key_Up, Qt.Key_K):
            self.move_selection(-1)
            event.accept()
        elif key in (Qt.Key_Down, Qt.Key_J):
            self.move_selection(1)
            event.accept()
        elif key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.harness_clicked.emit(self.selected_harness_key)
            event.accept()
        elif key == Qt.Key_1:
            self.harness_clicked.emit(self.CARD_ORDER[0])
            event.accept()
        elif key == Qt.Key_2:
            self.harness_clicked.emit(self.CARD_ORDER[1])
            event.accept()
        elif key == Qt.Key_3:
            self.harness_clicked.emit(self.CARD_ORDER[2])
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
        # Prefer placing directly above the pet, horizontally aligned
        x = anchor_rect.center().x() - w // 2
        y = anchor_rect.top() - h + 6
        if y < avail.top() + 8:
            # Place to the left or right, or below
            y = anchor_rect.bottom() - 4
        if x + w > avail.right() - 8:
            x = avail.right() - w - 8
        if x < avail.left() + 8:
            x = avail.left() + 8
        if y + h > avail.bottom() - 8:
            y = avail.bottom() - h - 8
        self.move(x, y)


class PetWidget(QWidget):
    """Frameless transparent always-on-top pixel pet with bubble, badge, and 3-harness LED bar."""

    pet_changed = pyqtSignal(str)
    demo_requested = pyqtSignal(str)
    position_changed = pyqtSignal(int, int)
    harness_jump_requested = pyqtSignal(str)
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
        self.setFixedSize(236, 178)

        self._pet_key = pet_key
        self._drawer = drawer
        self._mood = PetMood.IDLE
        self._snapshots: list[HarnessSnapshot] = []
        self._active_alert: Optional[AlertEvent] = None
        self._unread_count = 0
        self._tick = 0
        self._always_on_top = True

        # Drag vs click state
        self._press_global: Optional[QPoint] = None
        self._window_start: Optional[QPoint] = None
        self._dragging = False

        # Animation timer (~4 FPS for crisp retro pixel cadence)
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._on_anim_tick)
        self._anim_timer.start(260)

    @property
    def pet_key(self) -> str:
        return self._pet_key

    def set_pet(self, pet_key: str) -> None:
        if pet_key in PETS:
            self._pet_key = pet_key
            self.update()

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
        # Expire non-sticky bubbles smoothly after 12 seconds
        if self._active_alert and not self._active_alert.sticky:
            if (time.time() - self._active_alert.created_at) > 12.0:
                self._active_alert = None
        self.update()

    def _pet_rect(self) -> QRectF:
        # 18x18 * 4 = 72x72 centered horizontally in lower half
        w = 72.0
        h = 72.0
        x = (self.width() - w) / 2.0
        y = 70.0
        # Subtle bounce on working/waiting/done
        if self._mood == PetMood.WAITING:
            y -= 6.0 if (self._tick % 2 == 0) else 0.0
        elif self._mood == PetMood.DONE:
            y -= 8.0 if (self._tick % 2 == 0) else 0.0
        elif self._mood == PetMood.WORKING:
            y -= 2.0 if (self._tick % 2 == 0) else 0.0
        return QRectF(x, y, w, h)

    def _bubble_rect(self) -> QRectF:
        return QRectF(10.0, 4.0, self.width() - 20.0, 52.0)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        pet_rect = self._pet_rect()

        # 1) Speech bubble when alert is active
        if self._active_alert is not None:
            self._paint_bubble(painter, self._bubble_rect(), self._active_alert)

        # 2) Soft ground contact shadow under the pet
        shadow_w = 54.0 if self._mood not in (PetMood.WAITING, PetMood.DONE) else 44.0
        shadow_x = (self.width() - shadow_w) / 2.0
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(10, 14, 22, 95))
        painter.drawEllipse(QRectF(shadow_x, 138.0, shadow_w, 10.0))

        # 3) Crisp pixel pet sprite
        px = get_frame_pixmap(self._pet_key, self._mood, self._tick, scale=4)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
        painter.drawPixmap(int(pet_rect.x()), int(pet_rect.y()), px)
        painter.setRenderHint(QPainter.Antialiasing, True)

        # 4) Pixel particles (zZz / code sparks / ! sign / stars)
        draw_pixel_particles(
            painter,
            self._mood,
            self._tick,
            pet_rect.x(),
            pet_rect.y(),
            pet_rect.width(),
            pet_rect.height(),
        )

        # 5) Unread badge dot on top-right of pet
        if self._unread_count > 0:
            badge_x = pet_rect.right() - 10.0
            badge_y = pet_rect.top() - 2.0
            badge_col = "#F5A623" if self._mood == PetMood.WAITING else "#F43F5E"
            painter.setPen(QPen(QColor("#111622"), 2.0))
            painter.setBrush(QColor(badge_col))
            painter.drawEllipse(QRectF(badge_x, badge_y, 18.0, 18.0))
            painter.setPen(QColor("#FFFFFF"))
            f = QFont("Sans Serif", 8, QFont.Bold)
            painter.setFont(f)
            txt = str(self._unread_count) if self._unread_count < 10 else "9+"
            painter.drawText(QRectF(badge_x, badge_y, 18.0, 18.0), Qt.AlignCenter, txt)

        # 6) Compact 3-harness LED strip directly under pet's paws
        self._paint_harness_strip(painter)
        painter.end()

    def _paint_bubble(self, painter: QPainter, rect: QRectF, alert: AlertEvent) -> None:
        if alert.kind == "waiting":
            accent = QColor("#F5A623")
            border = QColor(245, 166, 35, 210)
        elif alert.kind == "done":
            accent = QColor("#34D399")
            border = QColor(52, 211, 153, 210)
        else:
            accent = QColor("#38BDF8")
            border = QColor(56, 189, 248, 195)

        path = QPainterPath()
        path.addRoundedRect(rect, 11.0, 11.0)

        # Shadow
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 75))
        painter.drawRoundedRect(rect.translated(0, 2), 11.0, 11.0)

        # Body
        painter.setBrush(QColor(18, 22, 31, 242))
        painter.setPen(QPen(border, 1.5))
        painter.drawPath(path)

        # Speech pointer triangle pointing down toward pet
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

        # Left accent bar
        painter.setPen(Qt.NoPen)
        painter.setBrush(accent)
        painter.drawRoundedRect(QRectF(rect.left() + 6, rect.top() + 9, 3.5, rect.height() - 18), 2.0, 2.0)

        # Headline & detail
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
        strip_w = 136.0
        strip_h = 22.0
        sx = (self.width() - strip_w) / 2.0
        sy = 150.0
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
        font = QFont("Monospace", 8, QFont.Bold)
        painter.setFont(font)

        for idx, snap in enumerate(items):
            cx = sx + idx * slot_w
            _, fg_hex, _ = STATUS_META[snap.status]
            dot_col = QColor(fg_hex)
            # Gentle pulse when working or waiting
            if snap.status in (HarnessStatus.WORKING, HarnessStatus.WAITING) and (self._tick % 2 == 1):
                dot_col = dot_col.lighter(135)

            # Status dot
            painter.setPen(Qt.NoPen)
            painter.setBrush(dot_col)
            painter.drawEllipse(QRectF(cx + 10.0, sy + 7.5, 7.0, 7.0))

            # Harness letter
            label_col = QColor("#E2E8F0") if snap.online else QColor("#64748B")
            painter.setPen(label_col)
            painter.drawText(QRectF(cx + 20.0, sy, slot_w - 22.0, strip_h), Qt.AlignLeft | Qt.AlignVCenter, snap.short_label)

            # Vertical separator
            if idx < len(items) - 1:
                painter.setPen(QPen(QColor(148, 163, 184, 38), 1.0))
                sep_x = int(cx + slot_w)
                painter.drawLine(sep_x, int(sy + 5), sep_x, int(sy + strip_h - 5))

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
                # Clicking directly on an active speech bubble jumps straight to that harness!
                if self._active_alert is not None and self._bubble_rect().contains(event.pos()):
                    target_key = self._active_alert.harness_key
                    if self._unread_count > 0:
                        self._unread_count = 0
                        if not self._active_alert.sticky:
                            self._active_alert = None
                        if self._drawer:
                            self._drawer.clear_alerts_requested.emit()
                        self.update()
                    self.harness_jump_requested.emit(target_key)
                else:
                    self.toggle_drawer()
            event.accept()

    def toggle_drawer(self) -> None:
        if not self._drawer:
            return
        if self._drawer.isVisible():
            self._drawer.hide()
        else:
            # Clicking acknowledges non-sticky alerts
            if self._unread_count > 0:
                self._unread_count = 0
                if self._active_alert and not self._active_alert.sticky:
                    self._active_alert = None
                self._drawer.clear_alerts_requested.emit()
                self.update()
            self._drawer.select_default_harness()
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

        pet_menu = menu.addMenu("切换宠物  (Ctrl+Alt+O)")
        for key in ("corgi", "owl"):
            spec = PETS[key]
            a = QAction(spec.display_name, pet_menu)
            a.setCheckable(True)
            a.setChecked(self._pet_key == key)
            a.triggered.connect(lambda _c=False, k=key: self.pet_changed.emit(k))
            pet_menu.addAction(a)

        demo_menu = menu.addMenu("模拟提醒测试")
        for key, lbl in (
            ("working", "模拟：干活中"),
            ("done", "模拟：任务完成"),
            ("waiting", "模拟：等待你确认"),
            ("live", "切回：实时只读监控"),
        ):
            a = demo_menu.addAction(lbl)
            a.triggered.connect(lambda _c=False, k=key: self.demo_requested.emit(k))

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
