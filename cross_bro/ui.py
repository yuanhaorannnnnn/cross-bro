"""PyQt5 floating pixel pet widget, speech bubble, and session-level status drawer."""
from __future__ import annotations

import time
from typing import Callable, Optional

from PyQt5.QtCore import QPoint, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QCursor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QAction, QApplication, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from .models import AlertEvent, HarnessSnapshot, HarnessStatus, PetMood, format_relative_time
from .sprites import PETS, draw_pixel_particles, get_frame_pixmap

STATUS_META = {
    HarnessStatus.WORKING: ("运行中", "#38BDF8", "#10283A"),
    HarnessStatus.WAITING: ("等你确认", "#F5A623", "#362712"),
    HarnessStatus.DONE: ("刚完成", "#34D399", "#103227"),
    HarnessStatus.IDLE: ("空闲", "#94A3B8", "#1F2633"),
    HarnessStatus.OFFLINE: ("未运行", "#64748B", "#1A1F2B"),
}
_DRAWER_QSS = (
    "#drawerPanel{background:rgba(18,22,31,246);border:1px solid rgba(148,163,184,55);border-radius:14px}"
    "#drawerTitle{color:#F8FAFC;font-size:13px;font-weight:700}#statsPill{color:#6EE7B7;background:rgba(16,50,39,220);border:1px solid rgba(52,211,153,110);border-radius:7px;padding:1px 6px;font-size:10px;font-weight:600}"
    "#closeBtn{background:transparent;color:#94A3B8;border:none;border-radius:6px;font-size:16px;font-weight:600}#closeBtn:hover{background:rgba(148,163,184,30);color:#F8FAFC}"
    "#petSwitchBtn{background:rgba(30,37,50,220);color:#CBD5E1;border:1px solid rgba(148,163,184,35);border-radius:8px;padding:5px 8px;font-size:11px;font-weight:600}"
    "#petSwitchBtn:hover{border-color:rgba(148,163,184,90)}#petSwitchBtn:checked{background:rgba(56,189,248,34);color:#E0F2FE;border:1px solid rgba(56,189,248,155)}"
    "#harnessCard{background:rgba(25,31,43,224);border:1px solid rgba(148,163,184,30);border-radius:10px}#cardName{color:#F1F5F9;font-size:12px;font-weight:700}"
    "#jumpIcon{color:#64748B;font-size:11px;font-weight:700}#cardSession{color:#DCE4F0;font-size:11px}#cardMeta{color:#7E8CA3;font-size:10px}"
    "#divider{background-color:rgba(148,163,184,30);max-height:1px}#hotkeyHint{color:#64748B;font-size:10px;padding-top:2px}"
)
_MENU_QSS = "QMenu{background:#141923;color:#E2E8F0;border:1px solid #334155;border-radius:8px;padding:4px;font-size:12px}QMenu::item{padding:5px 14px;border-radius:5px}QMenu::item:selected{background:#253047}"


def _txt_box(p: QPainter, r: QRectF, txt: str, col: str, font: QFont, align=Qt.AlignLeft | Qt.AlignVCenter, elide: bool = False) -> None:
    p.setFont(font)
    p.setPen(QColor(col))
    p.drawText(r, align, QFontMetrics(font).elidedText(txt, Qt.ElideRight, int(r.width())) if elide else txt)


def build_pet_menu(parent, pet_key: str, sound_on: bool, on_panel: Callable, on_pat: Callable, on_pet: Callable, on_sound: Callable, on_test: Callable, on_quit: Callable, *, on_vis: Optional[Callable] = None, on_top: Optional[Callable] = None, always_on_top: bool = True) -> tuple[QMenu, QAction]:
    m = QMenu(parent)
    m.setStyleSheet(_MENU_QSS)
    m.addAction("呼出面板 / 隐藏  (Ctrl+Alt+B)").triggered.connect(on_panel)
    m.addAction("摸摸头").triggered.connect(on_pat)
    if on_vis:
        m.addAction("显示 / 隐藏宠物").triggered.connect(on_vis)
    pm = m.addMenu("切换宠物  (Ctrl+Alt+O)")
    for k, spec in PETS.items():
        a = QAction(spec.display_name, pm, checkable=True, checked=(pet_key == k))
        a.triggered.connect(lambda _c=False, key=k: on_pet(key))
        pm.addAction(a)
    m.addSeparator()
    asnd = QAction("宠物提示音", m, checkable=True, checked=sound_on)
    asnd.triggered.connect(on_sound)
    m.addAction(asnd)
    m.addAction("试听当前宠物声音").triggered.connect(on_test)
    m.addSeparator()
    if on_top:
        atop = QAction("始终置顶", m, checkable=True, checked=always_on_top)
        atop.triggered.connect(on_top)
        m.addAction(atop)
    m.addAction("退出 CrossBro").triggered.connect(on_quit)
    return m, asnd


class _ClickBox(QFrame):
    clicked = pyqtSignal(str, str)

    def __init__(self, hk: str = "", sid: str = "", obj: str = "") -> None:
        super().__init__()
        self.harness_key, self.session_id = hk, sid
        if obj:
            self.setObjectName(obj)
        self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self, ev) -> None:
        if ev.button() == Qt.LeftButton and self.rect().contains(ev.pos()):
            self.clicked.emit(self.harness_key, self.session_id)
            return ev.accept()
        super().mouseReleaseEvent(ev)


class StatusDrawer(QWidget):
    pet_selected, clear_alerts_requested, session_activated = pyqtSignal(str), pyqtSignal(), pyqtSignal(str, str)
    CARD_ORDER = ("codex", "antigravity", "dsh")

    def __init__(self, initial_pet: str = "corgi") -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedWidth(364)
        self._pet_key, self._cards, self._pet_btns, self._nav, self._sel = initial_pet, {}, {}, [], 0

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        panel = QFrame(self, objectName="drawerPanel")
        outer.addWidget(panel)
        root = QVBoxLayout(panel)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        hdr = QHBoxLayout(spacing=8)
        self._avatar = QLabel()
        self._avatar.setFixedSize(30, 30)
        self._stats_pill = QLabel("今日 ✓ 0", objectName="statsPill", visible=False)
        cbtn = QPushButton("×", objectName="closeBtn", focusPolicy=Qt.NoFocus)
        cbtn.setFixedSize(24, 24)
        cbtn.setCursor(Qt.PointingHandCursor)
        cbtn.clicked.connect(self.hide)
        for w in (self._avatar, QLabel("CrossBro", objectName="drawerTitle"), self._stats_pill):
            hdr.addWidget(w)
        hdr.addStretch(1)
        hdr.addWidget(cbtn)
        root.addLayout(hdr)

        pbar = QHBoxLayout(spacing=6)
        for key, spec in PETS.items():
            b = QPushButton(spec.display_name, objectName="petSwitchBtn", checkable=True, focusPolicy=Qt.NoFocus)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _c=False, k=key: self.pet_selected.emit(k))
            pbar.addWidget(b, 1)
            self._pet_btns[key] = b
        root.addLayout(pbar)

        cl = QVBoxLayout(spacing=7)
        for key, name in (("codex", "Codex Desktop"), ("antigravity", "Antigravity"), ("dsh", "DSH Web")):
            c = self._make_card(key, name)
            self._cards[key] = c
            cl.addWidget(c["frame"])
        root.addLayout(cl)
        root.addWidget(QFrame(frameShape=QFrame.HLine, objectName="divider"))
        root.addWidget(QLabel("↑↓ 选对话 · Enter 跳转 · Esc 关面板 · Ctrl+Alt+B 隐藏", objectName="hotkeyHint", alignment=Qt.AlignCenter))
        self.setStyleSheet(_DRAWER_QSS)
        self.set_pet(initial_pet)

    def _make_card(self, key: str, title: str) -> dict:
        frame = QFrame(objectName="harnessCard")
        v = QVBoxLayout(frame)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(4)
        hdr = _ClickBox(key)
        hdr.setToolTip(f"点击切换到 {title}")
        hdr.clicked.connect(lambda hk, _s: self.session_activated.emit(hk, self._cards[hk]["primary_sid"]))
        top = QHBoxLayout(hdr)
        top.setContentsMargins(0, 0, 0, 2)
        top.setSpacing(6)
        dot, nlbl, chip = QLabel("●"), QLabel(title, objectName="cardName"), QLabel("空闲")
        dot.setFixedWidth(12)
        for w, s in ((dot, 0), (nlbl, 1), (chip, 0)):
            top.addWidget(w, s)
        v.addWidget(hdr)

        rows = []
        for _ in range(3):
            rw = _ClickBox(obj="sessionRow")
            rw.clicked.connect(self.session_activated.emit)
            rl = QHBoxLayout(rw)
            rl.setContentsMargins(6, 4, 6, 4)
            rl.setSpacing(5)
            sd, st, sm, sj = QLabel("●"), QLabel(objectName="cardSession"), QLabel(objectName="cardMeta", alignment=Qt.AlignRight | Qt.AlignVCenter), QLabel("↗", objectName="jumpIcon", alignment=Qt.AlignRight | Qt.AlignVCenter)
            sd.setFixedWidth(10)
            sj.setFixedWidth(14)
            for w, stretch in ((sd, 0), (st, 1), (sm, 0), (sj, 0)):
                rl.addWidget(w, stretch)
            v.addWidget(rw)
            rows.append((rw, sd, st, sm, sj))
        foot = QLabel("—", objectName="cardMeta")
        v.addWidget(foot)
        return {"frame": frame, "dot": dot, "name": nlbl, "chip": chip, "rows": rows, "footer": foot, "primary_sid": ""}

    def set_pet(self, pet_key: str) -> None:
        self._pet_key = pet_key
        for k, b in self._pet_btns.items():
            b.setChecked(k == pet_key)
        self._avatar.setPixmap(get_frame_pixmap(pet_key, PetMood.IDLE, 0, scale=2).scaled(30, 30, Qt.KeepAspectRatio, Qt.FastTransformation))

    def set_daily_stats(self, total: int, tooltip: str) -> None:
        self._stats_pill.setVisible(total > 0)
        if total > 0:
            self._stats_pill.setText(f"今日 ✓ {total}")
            self._stats_pill.setToolTip(tooltip)

    def update_snapshots(self, snapshots: list[HarnessSnapshot]) -> None:
        now, by_k = time.time(), {s.key: s for s in snapshots}
        prev = (self._nav[self._sel][0], self._nav[self._sel][1]) if 0 <= self._sel < len(self._nav) else None
        nav, borders = [], {HarnessStatus.WAITING: "rgba(245,166,35,165)", HarnessStatus.DONE: "rgba(52,211,153,145)", HarnessStatus.WORKING: "rgba(56,189,248,120)"}
        for key in self.CARD_ORDER:
            snap, card = by_k.get(key), self._cards.get(key)
            if not snap or not card:
                continue
            lbl, fg, bg = STATUS_META[snap.status]
            if snap.waiting_count and snap.active_count:
                lbl = f"等确认 {snap.waiting_count} · 运行 {snap.active_count}"
            elif snap.status == HarnessStatus.WORKING and snap.active_count > 1:
                lbl = f"运行中 ×{snap.active_count}"
            elif snap.status == HarnessStatus.WAITING and snap.waiting_count > 1:
                lbl = f"等确认 ×{snap.waiting_count}"
            card["name"].setText(snap.name)
            card["dot"].setStyleSheet(f"color:{fg};font-size:10px")
            card["chip"].setText(lbl)
            card["chip"].setStyleSheet(f"color:{fg};background:{bg};border:1px solid {fg};border-radius:6px;padding:1px 6px;font-size:10px;font-weight:700")
            card["primary_sid"] = snap.primary_session.session_id if snap.primary_session else ""
            card["frame"].setStyleSheet(f"#harnessCard{{background:rgba(25,31,43,224);border:1px solid {borders.get(snap.status, 'rgba(148,163,184,34)')};border-radius:10px}}")

            ws = [s for s in snap.sessions if s.status == HarnessStatus.WAITING]
            ks = [s for s in snap.sessions if s.status == HarnessStatus.WORKING]
            shown = (ws + ks)[:3] or [s for s in snap.sessions if s.status not in (HarnessStatus.WAITING, HarnessStatus.WORKING)][:1]
            for i, (rw, sd, st, sm, sj) in enumerate(card["rows"]):
                if i < len(shown):
                    s = shown[i]
                    eff = HarnessStatus.DONE if (snap.status == HarnessStatus.DONE and i == 0 and s.status == HarnessStatus.IDLE) else s.status
                    sd.setStyleSheet(f"color:{STATUS_META[eff][1]};font-size:8px")
                    st.setText(s.title if len(s.title) <= 22 else s.title[:21] + "…")
                    sm.setText(" · ".join(p for p in (s.workspace, format_relative_time(s.updated_at, now) if s.updated_at else "") if p))
                    rw.harness_key, rw.session_id = snap.key, s.session_id
                    rw.setToolTip(f"跳转到 {snap.name} · {s.title}")
                    rw.setVisible(True)
                    nav.append((snap.key, s.session_id, eff, rw, sj))
                else:
                    rw.setVisible(False)
            if not shown:
                nav.append((snap.key, "", snap.status, None, None))
            hid = max(0, len(ws) + len(ks) - len(shown))
            ft = f"读取异常: {snap.error}" if snap.error else ("无会话记录" if not snap.sessions else (f"+{hid} 个其他活跃会话" if hid else ""))
            card["footer"].setText(ft)
            card["footer"].setVisible(bool(ft))
        self._nav = nav
        self._sel = next((i for i, it in enumerate(nav) if prev and (it[0], it[1]) == prev), min(self._sel, len(nav) - 1) if nav else 0)
        self._refresh_sel()
        self.adjustSize()

    def _refresh_sel(self) -> None:
        for i, (_hk, _sid, _st, rw, sj) in enumerate(self._nav):
            if rw and sj:
                on = i == self._sel
                rw.setStyleSheet("#sessionRow{background:rgba(56,189,248,38);border:1px solid rgba(125,211,252,210);border-radius:7px}" if on else "#sessionRow{background:transparent;border:1px solid transparent;border-radius:7px}#sessionRow:hover{background:rgba(148,163,184,24)}")
                sj.setText("↵" if on else "↗")
                sj.setStyleSheet("color:#7DD3FC;font-size:12px;font-weight:700" if on else "color:#64748B;font-size:11px;font-weight:700")

    def select_default_session(self) -> None:
        if self._nav:
            prio = {HarnessStatus.WAITING: 0, HarnessStatus.DONE: 1, HarnessStatus.WORKING: 2, HarnessStatus.IDLE: 3, HarnessStatus.OFFLINE: 4}
            self.set_selected_index(min(range(len(self._nav)), key=lambda i: prio.get(self._nav[i][2], 4)))

    def set_selected_index(self, idx: int) -> None:
        self._sel = idx % len(self._nav) if self._nav else 0
        self._refresh_sel()

    move_selection = lambda self, delta: self.set_selected_index(self._sel + delta)
    selected_target = property(lambda self: (self._nav[self._sel][0], self._nav[self._sel][1]) if 0 <= self._sel < len(self._nav) else (self.CARD_ORDER[0], ""))

    def keyPressEvent(self, ev) -> None:
        k = ev.key()
        if k in (Qt.Key_Up, Qt.Key_K):
            self.move_selection(-1)
        elif k in (Qt.Key_Down, Qt.Key_J):
            self.move_selection(1)
        elif k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.session_activated.emit(*self.selected_target)
        elif k in (Qt.Key_1, Qt.Key_2, Qt.Key_3):
            hk = self.CARD_ORDER[k - Qt.Key_1]
            self.session_activated.emit(hk, self._cards[hk]["primary_sid"])
        elif k == Qt.Key_Escape:
            self.hide()
        else:
            return super().keyPressEvent(ev)
        ev.accept()

    def position_near(self, anchor) -> None:
        self.adjustSize()
        av = (QApplication.screenAt(anchor.center()) or QApplication.primaryScreen()).availableGeometry()
        w, h = self.width(), self.height()
        x = max(av.left() + 8, min(anchor.center().x() - w // 2, av.right() - w - 8))
        y = anchor.top() - h + 6
        self.move(x, min(anchor.bottom() - 4, av.bottom() - h - 8) if y < av.top() + 8 else y)


class PetWidget(QWidget):
    pet_changed, position_changed, session_jump_requested = pyqtSignal(str), pyqtSignal(int, int), pyqtSignal(str, str)
    pet_patted, sound_toggled, sound_test_requested, quit_requested = pyqtSignal(), pyqtSignal(bool), pyqtSignal(), pyqtSignal()

    def __init__(self, pet_key: str = "corgi", drawer: Optional[StatusDrawer] = None) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setCursor(Qt.OpenHandCursor)
        self.setFixedSize(244, 200)
        self._pet_key, self._drawer, self._mood, self._snapshots, self._active_alert = pet_key, drawer, PetMood.IDLE, [], None
        self._unread_count = self._tick = self._look_offset = 0
        self._always_on_top, self._sound_enabled, self._dragging, self._press_global, self._window_start = True, True, False, None, None
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._on_tick)
        self._anim_timer.start(220)

    pet_key = property(lambda self: self._pet_key)

    def set_pet(self, pet_key: str) -> None:
        if pet_key in PETS:
            self._pet_key = pet_key
            self.update()

    def set_sound_enabled(self, enabled: bool) -> None:
        self._sound_enabled = enabled

    def set_state(self, snapshots: list[HarnessSnapshot], mood: PetMood, alert: Optional[AlertEvent], unread: int) -> None:
        self._snapshots, self._mood, self._active_alert, self._unread_count = snapshots, mood, alert, unread
        self.update()

    def _on_tick(self) -> None:
        self._tick, self._look_offset = (self._tick + 1) % 10000, 0
        if self.isVisible() and self._mood in (PetMood.IDLE, PetMood.WORKING, PetMood.WAITING):
            try:
                dx, dy = QCursor.pos().x() - self.frameGeometry().center().x(), QCursor.pos().y() - self.frameGeometry().center().y()
                if abs(dx) < 360 and abs(dy) < 280:
                    self._look_offset = -1 if dx < -48 else (1 if dx > 48 else 0)
            except Exception:
                pass
        if self._active_alert and not self._active_alert.sticky and time.time() - self._active_alert.created_at > (5.0 if self._active_alert.kind == "pat" else 12.0):
            self._active_alert = None
        self.update()

    def _pet_rect(self) -> QRectF:
        bob = {PetMood.WAITING: 5.0, PetMood.DONE: 7.0, PetMood.WORKING: 2.0}.get(self._mood, 0.0) if self._tick % 2 == 0 else 0.0
        return QRectF((self.width() - 96.0) / 2.0, 70.0 - bob, 96.0, 96.0)

    def _bubble_rect(self) -> QRectF:
        return QRectF(8.0, 4.0, self.width() - 16.0, 52.0)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        pr = self._pet_rect()
        if self._active_alert:
            self._paint_bubble(p, self._bubble_rect(), self._active_alert)
        sw = 52.0 if self._mood in (PetMood.WAITING, PetMood.DONE) else 64.0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(10, 14, 22, 95))
        p.drawEllipse(QRectF((self.width() - sw) / 2.0, 160.0, sw, 11.0))
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.drawPixmap(int(pr.x()), int(pr.y()), get_frame_pixmap(self._pet_key, self._mood, self._tick, scale=3, look_offset=self._look_offset))
        p.setRenderHint(QPainter.Antialiasing, True)
        draw_pixel_particles(p, self._mood, self._tick, pr.x(), pr.y(), pr.width(), pr.height(), milestone=bool(self._active_alert and self._active_alert.milestone))
        if self._unread_count > 0:
            br = QRectF(pr.right() - 12.0, pr.top() + 2.0, 18.0, 18.0)
            p.setPen(QPen(QColor("#111622"), 2.0))
            p.setBrush(QColor("#F5A623" if self._mood == PetMood.WAITING else "#F43F5E"))
            p.drawEllipse(br)
            _txt_box(p, br, str(self._unread_count) if self._unread_count < 10 else "9+", "#FFFFFF", QFont("Sans Serif", 8, QFont.Bold), Qt.AlignCenter)
        self._paint_strip(p)
        p.end()

    def _paint_bubble(self, p: QPainter, r: QRectF, al: AlertEvent) -> None:
        acc, bc = {"waiting": ("#F5A623", QColor(245, 166, 35, 215)), "milestone": ("#F7CE46", QColor(247, 206, 70, 225)), "pat": ("#F472B6", QColor(244, 114, 182, 210)), "done": ("#34D399", QColor(52, 211, 153, 210))}.get(al.kind, ("#38BDF8", QColor(56, 189, 248, 195)))
        bg = QColor(18, 22, 31, 242)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 75))
        p.drawRoundedRect(r.translated(0, 2), 11.0, 11.0)
        p.setBrush(bg)
        p.setPen(QPen(bc, 1.5))
        p.drawRoundedRect(r, 11.0, 11.0)
        cx, tri = r.center().x(), QPainterPath()
        tri.moveTo(cx - 6, r.bottom() - 0.5)
        tri.lineTo(cx + 6, r.bottom() - 0.5)
        tri.lineTo(cx, r.bottom() + 7.5)
        tri.closeSubpath()
        p.fillPath(tri, bg)
        p.setPen(QPen(bc, 1.4))
        p.drawLine(int(cx - 6), int(r.bottom()), int(cx), int(r.bottom() + 7))
        p.drawLine(int(cx + 6), int(r.bottom()), int(cx), int(r.bottom() + 7))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(acc))
        p.drawRoundedRect(QRectF(r.left() + 6, r.top() + 9, 3.5, r.height() - 18), 2.0, 2.0)
        _txt_box(p, QRectF(r.left() + 16, r.top() + 7, r.width() - 24, 18), al.headline, "#F8FAFC", QFont("Sans Serif", 9, QFont.Bold), elide=True)
        _txt_box(p, QRectF(r.left() + 16, r.top() + 26, r.width() - 24, 18), al.detail, "#A3B3C9", QFont("Sans Serif", 8), elide=True)

    def _paint_strip(self, p: QPainter) -> None:
        sx, sy, sw, sh = (self.width() - 138.0) / 2.0, 172.0, 138.0, 22.0
        p.setPen(QPen(QColor(148, 163, 184, 65), 1.0))
        p.setBrush(QColor(16, 20, 29, 224))
        p.drawRoundedRect(QRectF(sx, sy, sw, sh), 11.0, 11.0)
        items = self._snapshots or [HarnessSnapshot(k, k, k[0].upper(), "#fff", False, HarnessStatus.OFFLINE) for k in ("codex", "antigravity", "dsh")]
        slot = sw / max(1, len(items))
        p.setFont(QFont("Monospace", 8, QFont.Bold))
        for i, s in enumerate(items):
            cx = sx + i * slot
            dc = QColor(STATUS_META[s.status][1])
            p.setPen(Qt.NoPen)
            p.setBrush(dc.lighter(135) if s.status in (HarnessStatus.WORKING, HarnessStatus.WAITING) and self._tick % 2 else dc)
            p.drawEllipse(QRectF(cx + 10.0, sy + 7.5, 7.0, 7.0))
            p.setPen(QColor("#E2E8F0" if s.online else "#64748B"))
            p.drawText(QRectF(cx + 20.0, sy, slot - 22.0, sh), Qt.AlignLeft | Qt.AlignVCenter, s.short_label)
            if i < len(items) - 1:
                p.setPen(QPen(QColor(148, 163, 184, 38), 1.0))
                p.drawLine(int(cx + slot), int(sy + 5), int(cx + slot), int(sy + sh - 5))

    def mouseDoubleClickEvent(self, ev) -> None:
        if ev.button() == Qt.LeftButton and self._pet_rect().contains(ev.pos()):
            self.pet_patted.emit()
            return ev.accept()
        super().mouseDoubleClickEvent(ev)

    def mousePressEvent(self, ev) -> None:
        if ev.button() == Qt.LeftButton:
            self._press_global, self._window_start, self._dragging = ev.globalPos(), self.pos(), False
            self.setCursor(Qt.ClosedHandCursor)
        elif ev.button() == Qt.RightButton:
            build_pet_menu(self, self._pet_key, self._sound_enabled, self.toggle_drawer, self.pet_patted.emit, self.pet_changed.emit, self.sound_toggled.emit, self.sound_test_requested.emit, self.quit_requested.emit, on_vis=lambda: (self._drawer.hide() if self._drawer else None, self.hide()), on_top=self._toggle_on_top, always_on_top=self._always_on_top)[0].exec_(ev.globalPos())
        ev.accept()

    def mouseMoveEvent(self, ev) -> None:
        if self._press_global is not None and self._window_start is not None:
            d = ev.globalPos() - self._press_global
            if not self._dragging and d.manhattanLength() > 6:
                self._dragging = True
            if self._dragging:
                self.move(self._window_start + d)
                if self._drawer and self._drawer.isVisible():
                    self._drawer.position_near(self.frameGeometry())
            ev.accept()

    def _ack_unread(self) -> None:
        if self._unread_count > 0:
            self._unread_count = 0
            if self._active_alert and not self._active_alert.sticky:
                self._active_alert = None
            if self._drawer:
                self._drawer.clear_alerts_requested.emit()
            self.update()

    def mouseReleaseEvent(self, ev) -> None:
        if ev.button() != Qt.LeftButton:
            return
        self.setCursor(Qt.OpenHandCursor)
        drag, self._press_global, self._window_start, self._dragging = self._dragging, None, None, False
        if drag:
            self.position_changed.emit(self.x(), self.y())
        elif self._active_alert and self._active_alert.harness_key in ("codex", "antigravity", "dsh") and self._bubble_rect().contains(ev.pos()):
            hk, sid = self._active_alert.harness_key, self._active_alert.session_id
            self._ack_unread()
            self.session_jump_requested.emit(hk, sid)
        else:
            self.toggle_drawer()
        ev.accept()

    def toggle_drawer(self) -> None:
        if not self._drawer:
            return
        if self._drawer.isVisible():
            return self._drawer.hide()
        self._ack_unread()
        self._drawer.select_default_session()
        self._drawer.position_near(self.frameGeometry())
        self._drawer.show()
        self._drawer.raise_()
        self._drawer.activateWindow()
        self._drawer.setFocus(Qt.ActiveWindowFocusReason)

    def _toggle_on_top(self, checked: bool) -> None:
        self._always_on_top, pos = checked, self.pos()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | (Qt.WindowStaysOnTopHint if checked else Qt.WindowFlags()))
        self.move(pos)
        self.show()


def make_tray_icon(pet_key: str, mood: PetMood = PetMood.IDLE) -> QIcon:
    return QIcon(get_frame_pixmap(pet_key, mood, 0, scale=2).scaled(32, 32, Qt.KeepAspectRatio, Qt.FastTransformation))
