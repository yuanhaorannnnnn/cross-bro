#!/usr/bin/env python3
"""Generate authentic README visual assets directly from CrossBro's PyQt5 widgets."""
from __future__ import annotations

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
    import io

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

    # Subtle accent dot + header
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(accent))
    painter.drawEllipse(QRectF(rect.left() + 16, rect.top() + 16, 8, 8))

    painter.setPen(QColor("#F1F5F9"))
    painter.setFont(QFont("Sans Serif", 11, QFont.Bold))
    painter.drawText(QRectF(rect.left() + 30, rect.top() + 10, rect.width() - 44, 20), Qt.AlignLeft | Qt.AlignVCenter, title)

    painter.setPen(QColor("#7E8CA3"))
    painter.setFont(QFont("Sans Serif", 9))
    painter.drawText(QRectF(rect.left() + 30, rect.top() + 28, rect.width() - 44, 16), Qt.AlignLeft | Qt.AlignVCenter, subtitle)


def generate_live_gif(out_path: Path, app: QApplication) -> Path:
    """Render an 880x286 animated GIF showcasing Corgi & ISAE-SUPAERO Owl side by side."""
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

    # 18 frames (~4.0s loop): 6 working -> 6 milestone/waiting -> 6 pat
    corgi_w = PetWidget(pet_key="corgi")
    owl_w = PetWidget(pet_key="owl")
    corgi_w._anim_timer.stop()
    owl_w._anim_timer.stop()
    corgi_w.show()
    owl_w.show()

    frames: list[Image.Image] = []
    W, H = 880, 290

    for i in range(18):
        phase_group = i // 6
        if phase_group == 0:
            c_mood, c_snaps = PetMood.WORKING, snaps_work
            c_alert = AlertEvent("codex", "Codex Desktop", "info", "Codex 正在干活中…", "Refactor status probe pipeline", now)
            c_unread = 0
            o_mood, o_snaps = PetMood.WORKING, snaps_work
            o_alert = AlertEvent("antigravity", "Antigravity", "info", "Antigravity 巡航中…", "Design floating widget layout", now)
            o_unread = 0
            tag_c, tag_o = "WORKING · 干活中", "WORKING · 巡航中"
        elif phase_group == 1:
            c_mood, c_snaps = PetMood.DONE, snaps_done
            c_alert = AlertEvent("codex", "Codex Desktop", "milestone", "长程拿下 (12m) · Codex", "Refactor status probe pipeline", now, milestone=True)
            c_unread = 1
            o_mood, o_snaps = PetMood.WAITING, snaps_wait
            o_alert = AlertEvent("dsh", "DSH Web", "waiting", "DSH Web 需要确认", "Confirm deployment parameters", now, sticky=True)
            o_unread = 1
            tag_c, tag_o = "MILESTONE · 长程完成", "WAITING · 等你确认"
        else:
            c_mood, c_snaps = PetMood.PAT, snaps_done
            c_alert = AlertEvent("pet", "柯基", "pat", "柯基 开心！", "汪！今天已经一起搞定 6 轮啦~", now)
            c_unread = 0
            o_mood, o_snaps = PetMood.PAT, snaps_done
            o_alert = AlertEvent("pet", "SUPAERO 猫头鹰", "pat", "SUPAERO 猫头鹰 开心！", "Hoo~ 今日已完成 6 次航程。", now)
            o_unread = 0
            tag_c, tag_o = "PAT · 摸头彩蛋", "PAT · 摸头彩蛋"

        corgi_w._tick = i
        owl_w._tick = i
        corgi_w._look_offset = -1 if (phase_group == 0 and i % 4 in (0, 1)) else (1 if phase_group == 0 else 0)
        owl_w._look_offset = 1 if (phase_group == 0 and i % 4 in (0, 1)) else (-1 if phase_group == 0 else 0)
        corgi_w.set_state(c_snaps, c_mood, c_alert, c_unread)
        owl_w.set_state(o_snaps, o_mood, o_alert, o_unread)
        app.processEvents()

        pm = QPixmap(W, H)
        pm.fill(QColor("#0B0F17"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)

        left_card = QRectF(16, 16, 416, H - 32)
        right_card = QRectF(448, 16, 416, H - 32)
        _draw_card_bg(p, left_card, "Corgi · 柯基", "32×32 pixel · puppy yip audio", "#F5AC4E")
        _draw_card_bg(p, right_card, "ISAE-SUPAERO Owl · 猫头鹰", "32×32 pixel · La Chouette · owl hoot audio", "#4D82D1")

        # Draw live widget grabs centered in each card
        c_grab = corgi_w.grab()
        o_grab = owl_w.grab()
        p.drawPixmap(int(left_card.center().x() - c_grab.width() / 2), 62, c_grab)
        p.drawPixmap(int(right_card.center().x() - o_grab.width() / 2), 62, o_grab)

        # Crisp state pill top-right of each card
        for card_r, tag in ((left_card, tag_c), (right_card, tag_o)):
            p.setPen(QColor("#94A3B8"))
            p.setFont(QFont("Monospace", 8, QFont.Bold))
            p.drawText(QRectF(card_r.right() - 170, card_r.top() + 14, 156, 20), Qt.AlignRight | Qt.AlignVCenter, tag)

        p.end()
        frames.append(_qpixmap_to_pil(pm).convert("P", palette=Image.Palette.ADAPTIVE, colors=256))

    corgi_w.close()
    owl_w.close()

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
    """Render an 880x448 overview PNG: keyboard panel on left + 6 mood poses for both pets on right."""
    now = time.time()
    sample = _sample_snapshots(now)

    drawer = StatusDrawer(initial_pet="corgi")
    drawer.set_daily_stats(6, "今日已完成 6 轮")
    drawer.update_snapshots(sample)
    drawer.select_default_session()
    drawer.show()
    app.processEvents()
    d_grab = drawer.grab()
    drawer.close()

    W, H = 880, max(448, d_grab.height() + 48)
    pm = QPixmap(W, H)
    pm.fill(QColor("#0B0F17"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)

    # Left: Keyboard Panel card
    p.setPen(QColor("#94A3B8"))
    p.setFont(QFont("Monospace", 8, QFont.Bold))
    p.drawText(28, 28, "CTRL+ALT+P · KEYBOARD SESSION SWITCHER")
    p.drawPixmap(16, 36, d_grab)

    # Right: All 6 moods gallery for both pets
    right_x = d_grab.width() + 28
    right_w = W - right_x - 16
    card = QRectF(right_x, 20, right_w, H - 40)
    _draw_card_bg(p, card, "All 6 Moods · 32×32 Pixel Art", "Idle · Working · Milestone · Waiting · Pat · Sleep", "#38BDF8")

    moods = [
        ("Idle", PetMood.IDLE, 0),
        ("Working", PetMood.WORKING, 0),
        ("Done", PetMood.DONE, 0),
        ("Waiting", PetMood.WAITING, 0),
        ("Pat", PetMood.PAT, 0),
        ("Sleep", PetMood.SLEEP, 0),
    ]

    col_w = (right_w - 28) / 3.0
    row_configs = [
        ("CORGI · 柯基", "corgi", card.top() + 58),
        ("ISAE-SUPAERO OWL · 猫头鹰", "owl", card.top() + 236),
    ]

    for row_title, pet_key, base_y in row_configs:
        p.setPen(QColor("#94A3B8"))
        p.setFont(QFont("Monospace", 8, QFont.Bold))
        p.drawText(QRectF(card.left() + 16, base_y, right_w - 32, 16), Qt.AlignLeft | Qt.AlignVCenter, row_title)

        for idx, (label, mood, tick) in enumerate(moods):
            col = idx % 3
            sub_row = idx // 3
            cx = card.left() + 14 + col * col_w
            cy = base_y + 20 + sub_row * 74
            cell = QRectF(cx + 4, cy, col_w - 8, 68)
            p.setPen(QPen(QColor("#232C3F"), 1.0))
            p.setBrush(QColor("#1A2131"))
            p.drawRoundedRect(cell, 8.0, 8.0)

            sprite = get_frame_pixmap(pet_key, mood, tick, scale=2)  # 64x64 crisp
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)
            p.drawPixmap(int(cell.left() + 6), int(cell.top() + 2), sprite)
            p.setRenderHint(QPainter.Antialiasing, True)

            p.setPen(QColor("#CBD5E1"))
            p.setFont(QFont("Sans Serif", 9, QFont.Bold))
            p.drawText(QRectF(cell.left() + 72, cell.top() + 20, cell.width() - 78, 24), Qt.AlignLeft | Qt.AlignVCenter, label)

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
