#!/usr/bin/env python3
"""Generate authentic README visual assets directly from CrossBro's PyQt5 widgets."""
from __future__ import annotations

import io
import os
from pathlib import Path
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from PIL import Image
from PyQt5.QtCore import QBuffer, QIODevice, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import QApplication

from cross_bro.models import AlertEvent, HarnessSnapshot, HarnessStatus, PetMood, SessionInfo
from cross_bro.sprites import get_frame_pixmap
from cross_bro.ui import PetWidget, StatusDrawer


def _qpixmap_to_pil(pm: QPixmap) -> Image.Image:
    buf = QBuffer()
    buf.open(QIODevice.ReadWrite)
    pm.save(buf, "PNG")
    buf.seek(0)
    return Image.open(io.BytesIO(bytes(buf.data()))).convert("RGBA")


def _sample_snapshots(now: float) -> list[HarnessSnapshot]:
    return [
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


def _draw_card_bg(painter: QPainter, rect: QRectF, title: str, subtitle: str, accent: str) -> None:
    path = QPainterPath()
    path.addRoundedRect(rect, 14.0, 14.0)
    painter.setPen(QPen(QColor("#242E42"), 1.2))
    painter.setBrush(QColor("#141925"))
    painter.drawPath(path)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(accent))
    painter.drawEllipse(QRectF(rect.left() + 14, rect.top() + 15, 8, 8))

    painter.setPen(QColor("#F1F5F9"))
    painter.setFont(QFont("Sans Serif", 10, QFont.Bold))
    painter.drawText(QRectF(rect.left() + 28, rect.top() + 9, rect.width() - 38, 20), Qt.AlignLeft | Qt.AlignVCenter, title)

    painter.setPen(QColor("#7E8CA3"))
    painter.setFont(QFont("Sans Serif", 8))
    painter.drawText(QRectF(rect.left() + 28, rect.top() + 27, rect.width() - 38, 16), Qt.AlignLeft | Qt.AlignVCenter, subtitle)


def generate_live_gif(out_path: Path, app: QApplication) -> Path:
    """Render a 900x294 animated GIF showcasing Corgi, ISAE-SUPAERO Owl, and Pikachu side by side."""
    now = time.time()
    snaps_work = [
        HarnessSnapshot("codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.WORKING, 1, 0),
        HarnessSnapshot("antigravity", "Antigravity", "A", "#7AA2F7", True, HarnessStatus.WORKING, 1, 0),
        HarnessSnapshot("dsh", "DSH Web", "D", "#F6AD55", True, HarnessStatus.IDLE, 0, 0),
    ]
    snaps_done = [
        HarnessSnapshot("codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.DONE, 0, 0),
        HarnessSnapshot("antigravity", "Antigravity", "A", "#7AA2F7", True, HarnessStatus.IDLE, 0, 0),
        HarnessSnapshot("dsh", "DSH Web", "D", "#F6AD55", True, HarnessStatus.IDLE, 0, 0),
    ]
    snaps_wait = [
        HarnessSnapshot("codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.IDLE, 0, 0),
        HarnessSnapshot("antigravity", "Antigravity", "A", "#7AA2F7", True, HarnessStatus.WORKING, 1, 0),
        HarnessSnapshot("dsh", "DSH Web", "D", "#F6AD55", True, HarnessStatus.WAITING, 0, 1),
    ]

    widgets = {
        "corgi": PetWidget(pet_key="corgi"),
        "owl": PetWidget(pet_key="owl"),
        "pikachu": PetWidget(pet_key="pikachu"),
    }
    for w in widgets.values():
        w._anim_timer.stop()
        w.show()

    frames: list[Image.Image] = []
    W, H = 900, 294
    card_w = 278

    for i in range(18):
        phase_group = i // 6
        if phase_group == 0:
            cfg = [
                ("corgi", PetMood.WORKING, snaps_work, AlertEvent("codex", "Codex", "info", "Codex 干活中…", "Refactor probes", now), 0),
                ("owl", PetMood.WORKING, snaps_work, AlertEvent("antigravity", "Antigravity", "info", "Antigravity 巡航…", "Update layout", now), 0),
                ("pikachu", PetMood.WORKING, snaps_work, AlertEvent("dsh", "DSH Web", "info", "DSH 充能中…", "Run benchmark", now), 0),
            ]
        elif phase_group == 1:
            cfg = [
                ("corgi", PetMood.DONE, snaps_done, AlertEvent("codex", "Codex", "milestone", "长程拿下 (12m)", "Codex Desktop", now, milestone=True), 1),
                ("owl", PetMood.WAITING, snaps_wait, AlertEvent("dsh", "DSH Web", "waiting", "DSH 需要确认", "Confirm deploy", now, sticky=True), 1),
                ("pikachu", PetMood.DONE, snaps_done, AlertEvent("antigravity", "Antigravity", "done", "Antigravity 完成", "Build passed", now), 1),
            ]
        else:
            cfg = [
                ("corgi", PetMood.PAT, snaps_done, AlertEvent("pet", "柯基", "pat", "柯基 开心！", "今日已完成 6 轮~", now), 0),
                ("owl", PetMood.PAT, snaps_done, AlertEvent("pet", "猫头鹰", "pat", "猫头鹰 开心！", "Hoo~ 航程顺利", now), 0),
                ("pikachu", PetMood.PAT, snaps_done, AlertEvent("pet", "皮卡丘", "pat", "皮卡丘 开心！", "皮卡皮！满电啦", now), 0),
            ]

        pm = QPixmap(W, H)
        pm.fill(QColor("#0B0F17"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)

        headers = {
            "corgi": ("Corgi · 柯基", "32×32 · puppy yip", "#F5AC4E"),
            "owl": ("SUPAERO Owl · 猫头鹰", "32×32 · owl hoot", "#4D82D1"),
            "pikachu": ("Pikachu · 皮卡丘", "32×32 · electric chirp", "#F9D030"),
        }

        for idx, (key, mood, snaps, alert, unread) in enumerate(cfg):
            w = widgets[key]
            w._tick = i
            w._look_offset = (-1 if (i % 4 < 2) else 1) if phase_group == 0 else 0
            w.set_state(snaps, mood, alert, unread)
            app.processEvents()

            card_r = QRectF(16 + idx * (card_w + 17), 16, card_w, H - 32)
            title, sub, accent = headers[key]
            _draw_card_bg(p, card_r, title, sub, accent)
            grab = w.grab()
            p.drawPixmap(int(card_r.center().x() - grab.width() / 2), 62, grab)

        p.end()
        frames.append(_qpixmap_to_pil(pm).convert("P", palette=Image.Palette.ADAPTIVE, colors=256))

    for w in widgets.values():
        w.close()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        str(out_path),
        save_all=True,
        append_images=frames[1:],
        duration=240,
        loop=0,
        optimize=True,
    )
    return out_path


def generate_overview_png(out_path: Path, app: QApplication) -> Path:
    """Render a 900x486 overview PNG: keyboard panel on left + 3 pets × 4 iconic moods on right."""
    now = time.time()
    sample = _sample_snapshots(now)

    drawer = StatusDrawer(initial_pet="pikachu")
    drawer.set_daily_stats(6, "今日已完成 6 轮")
    drawer.update_snapshots(sample)
    drawer.select_default_session()
    drawer.show()
    app.processEvents()
    d_grab = drawer.grab()
    drawer.close()

    W, H = 900, max(486, d_grab.height() + 56)
    pm = QPixmap(W, H)
    pm.fill(QColor("#0B0F17"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)

    p.setPen(QColor("#94A3B8"))
    p.setFont(QFont("Monospace", 8, QFont.Bold))
    p.drawText(28, 28, "CTRL+ALT+B · KEYBOARD SESSION SWITCHER")
    p.drawPixmap(16, 40, d_grab)

    right_x = d_grab.width() + 24
    right_w = W - right_x - 16
    card = QRectF(right_x, 20, right_w, H - 40)
    _draw_card_bg(p, card, "3 Pets · 32×32 Chunky Pixel Art", "Idle · Working · Pat · Sleep (plus Waiting & Milestone)", "#38BDF8")

    moods = [
        ("Idle", PetMood.IDLE, 0),
        ("Working", PetMood.WORKING, 0),
        ("Pat", PetMood.PAT, 0),
        ("Sleep", PetMood.SLEEP, 0),
    ]
    row_configs = [
        ("CORGI · 柯基", "corgi", card.top() + 56),
        ("ISAE-SUPAERO OWL · 猫头鹰", "owl", card.top() + 186),
        ("PIKACHU · 皮卡丘", "pikachu", card.top() + 316),
    ]

    col_w = (right_w - 28) / 4.0
    for row_title, pet_key, base_y in row_configs:
        p.setPen(QColor("#94A3B8"))
        p.setFont(QFont("Monospace", 8, QFont.Bold))
        p.drawText(QRectF(card.left() + 16, base_y, right_w - 32, 16), Qt.AlignLeft | Qt.AlignVCenter, row_title)

        for idx, (label, mood, tick) in enumerate(moods):
            cx = card.left() + 14 + idx * col_w
            cy = base_y + 20
            cell = QRectF(cx + 3, cy, col_w - 6, 94)
            p.setPen(QPen(QColor("#232C3F"), 1.0))
            p.setBrush(QColor("#1A2131"))
            p.drawRoundedRect(cell, 8.0, 8.0)

            sprite = get_frame_pixmap(pet_key, mood, tick, scale=2)  # 64x64
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)
            p.drawPixmap(int(cell.center().x() - sprite.width() / 2), int(cell.top() + 6), sprite)
            p.setRenderHint(QPainter.Antialiasing, True)

            p.setPen(QColor("#CBD5E1"))
            p.setFont(QFont("Sans Serif", 8, QFont.Bold))
            p.drawText(QRectF(cell.left(), cell.bottom() - 20, cell.width(), 16), Qt.AlignCenter, label)

    p.end()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pm.save(str(out_path))
    return out_path


def main() -> int:
    app = QApplication(["cross-bro-assets"])
    assets_dir = REPO_ROOT / "docs" / "assets"
    gif_path = generate_live_gif(assets_dir / "pets-live.gif", app)
    png_path = generate_overview_png(assets_dir / "overview.png", app)
    print(f"Generated: {gif_path} ({gif_path.stat().st_size // 1024} KB)")
    print(f"Generated: {png_path} ({png_path.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
