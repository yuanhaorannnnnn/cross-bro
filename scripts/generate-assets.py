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


def _to_pil(pm: QPixmap) -> Image.Image:
    buf = QBuffer()
    buf.open(QIODevice.ReadWrite)
    pm.save(buf, "PNG")
    return Image.open(io.BytesIO(bytes(buf.data()))).convert("RGBA")


def _txt(p: QPainter, r: QRectF, text: str, col: str, sz: int, bold: bool = False, mono: bool = False, align=Qt.AlignLeft | Qt.AlignVCenter) -> None:
    p.setPen(QColor(col))
    p.setFont(QFont("Monospace" if mono else "Sans Serif", sz, QFont.Bold if bold else QFont.Normal))
    p.drawText(r, align, text)


def _card(p: QPainter, r: QRectF, title: str, sub: str, acc: str) -> None:
    path = QPainterPath()
    path.addRoundedRect(r, 14.0, 14.0)
    p.setPen(QPen(QColor("#242E42"), 1.2))
    p.setBrush(QColor("#141925"))
    p.drawPath(path)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(acc))
    p.drawEllipse(QRectF(r.left() + 14, r.top() + 15, 8, 8))
    _txt(p, QRectF(r.left() + 28, r.top() + 9, r.width() - 38, 20), title, "#F1F5F9", 10, True)
    _txt(p, QRectF(r.left() + 28, r.top() + 27, r.width() - 38, 16), sub, "#7E8CA3", 8)


def main() -> int:
    app = QApplication(["cross-bro-assets"])
    now, assets = time.time(), REPO_ROOT / "docs" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    mk = lambda c, a, d: [HarnessSnapshot("codex", "Codex Desktop", "C", "#4FD1C5", True, c), HarnessSnapshot("antigravity", "Antigravity", "A", "#7AA2F7", True, a), HarnessSnapshot("dsh", "DSH Web", "D", "#F6AD55", True, d)]
    s_work, s_done, s_wait = mk(HarnessStatus.WORKING, HarnessStatus.WORKING, HarnessStatus.IDLE), mk(HarnessStatus.DONE, HarnessStatus.IDLE, HarnessStatus.IDLE), mk(HarnessStatus.IDLE, HarnessStatus.WORKING, HarnessStatus.WAITING)

    ws = {k: PetWidget(k) for k in ("corgi", "owl", "pikachu")}
    for w in ws.values():
        w._anim_timer.stop()
        w.show()
    hdrs = {"corgi": ("Corgi · 柯基", "32×32 · puppy yip", "#F5AC4E"), "owl": ("SUPAERO Owl · 猫头鹰", "32×32 · owl hoot", "#4D82D1"), "pikachu": ("Pikachu · 皮卡丘", "32×32 · electric chirp", "#F9D030")}
    scenes = (
        [("corgi", PetMood.WORKING, s_work, AlertEvent("codex", "Codex", "info", "Codex 干活中…", "Refactor probes", now), 0), ("owl", PetMood.WORKING, s_work, AlertEvent("antigravity", "Antigravity", "info", "Antigravity 巡航…", "Update layout", now), 0), ("pikachu", PetMood.WORKING, s_work, AlertEvent("dsh", "DSH Web", "info", "DSH 充能中…", "Run benchmark", now), 0)],
        [("corgi", PetMood.DONE, s_done, AlertEvent("codex", "Codex", "milestone", "长程拿下 (12m)", "Codex Desktop", now, milestone=True), 1), ("owl", PetMood.WAITING, s_wait, AlertEvent("dsh", "DSH Web", "waiting", "DSH 需要确认", "Confirm deploy", now, sticky=True), 1), ("pikachu", PetMood.DONE, s_done, AlertEvent("antigravity", "Antigravity", "done", "Antigravity 完成", "Build passed", now), 1)],
        [("corgi", PetMood.PAT, s_done, AlertEvent("pet", "柯基", "pat", "柯基 开心！", "今日已完成 6 轮~", now), 0), ("owl", PetMood.PAT, s_done, AlertEvent("pet", "猫头鹰", "pat", "猫头鹰 开心！", "Hoo~ 航程顺利", now), 0), ("pikachu", PetMood.PAT, s_done, AlertEvent("pet", "皮卡丘", "pat", "皮卡丘 开心！", "皮卡皮！满电啦", now), 0)],
    )
    frames = []
    for i in range(18):
        pm = QPixmap(900, 294)
        pm.fill(QColor("#0B0F17"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        for idx, (k, md, sn, al, ur) in enumerate(scenes[i // 6]):
            w = ws[k]
            w._tick, w._look_offset = i, ((-1 if i % 4 < 2 else 1) if i < 6 else 0)
            w.set_state(sn, md, al, ur)
            app.processEvents()
            cr = QRectF(16 + idx * 295, 16, 278, 262)
            _card(p, cr, *hdrs[k])
            gb = w.grab()
            p.drawPixmap(int(cr.center().x() - gb.width() / 2), 62, gb)
        p.end()
        frames.append(_to_pil(pm).convert("P", palette=Image.Palette.ADAPTIVE, colors=256))
    for w in ws.values():
        w.close()
    gif_p = assets / "pets-live.gif"
    frames[0].save(str(gif_p), save_all=True, append_images=frames[1:], duration=240, loop=0, optimize=True)

    dr = StatusDrawer("pikachu")
    dr.set_daily_stats(6, "今日已完成 6 轮")
    dr.update_snapshots([
        HarnessSnapshot("codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.DONE, 0, 0, [SessionInfo("c1", "Refactor status probe pipeline", HarnessStatus.IDLE, "cross-bro", now - 15)], "state_5.sqlite"),
        HarnessSnapshot("antigravity", "Antigravity", "A", "#7AA2F7", True, HarnessStatus.WORKING, 1, 0, [SessionInfo("a1", "Design floating widget layout", HarnessStatus.WORKING, "workspace", now)], "conversation_summaries.db"),
        HarnessSnapshot("dsh", "DSH Web", "D", "#F6AD55", True, HarnessStatus.WAITING, 1, 1, [SessionInfo("d1", "Confirm deployment parameters", HarnessStatus.WAITING, "infra", now), SessionInfo("d2", "Benchmark simulation pipeline", HarnessStatus.WORKING, "sim", now - 40)], "session_projcache"),
    ])
    dr.select_default_session()
    dr.show()
    app.processEvents()
    dg = dr.grab()
    dr.close()

    H = max(486, dg.height() + 56)
    pm = QPixmap(900, H)
    pm.fill(QColor("#0B0F17"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    _txt(p, QRectF(28, 14, 400, 18), "CTRL+ALT+B · KEYBOARD SESSION SWITCHER", "#94A3B8", 8, True, True)
    p.drawPixmap(16, 40, dg)
    rx, rw = dg.width() + 24, 900 - dg.width() - 40
    cr = QRectF(rx, 20, rw, H - 40)
    _card(p, cr, "3 Pets · 32×32 Chunky Pixel Art", "Idle · Working · Pat · Sleep (plus Waiting & Milestone)", "#38BDF8")
    col_w = (rw - 28) / 4.0
    for rt, pk, by in (("CORGI · 柯基", "corgi", cr.top() + 56), ("ISAE-SUPAERO OWL · 猫头鹰", "owl", cr.top() + 186), ("PIKACHU · 皮卡丘", "pikachu", cr.top() + 316)):
        _txt(p, QRectF(cr.left() + 16, by, rw - 32, 16), rt, "#94A3B8", 8, True, True)
        for idx, (lbl, md) in enumerate((("Idle", PetMood.IDLE), ("Working", PetMood.WORKING), ("Pat", PetMood.PAT), ("Sleep", PetMood.SLEEP))):
            cell = QRectF(cr.left() + 14 + idx * col_w + 3, by + 20, col_w - 6, 94)
            p.setPen(QPen(QColor("#232C3F"), 1.0))
            p.setBrush(QColor("#1A2131"))
            p.drawRoundedRect(cell, 8.0, 8.0)
            sp = get_frame_pixmap(pk, md, 0, scale=2)
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)
            p.drawPixmap(int(cell.center().x() - sp.width() / 2), int(cell.top() + 6), sp)
            p.setRenderHint(QPainter.Antialiasing, True)
            _txt(p, QRectF(cell.left(), cell.bottom() - 20, cell.width(), 16), lbl, "#CBD5E1", 8, True, align=Qt.AlignCenter)
    p.end()
    png_p = assets / "overview.png"
    pm.save(str(png_p))
    print(f"Generated: {gif_p} ({gif_p.stat().st_size // 1024} KB), {png_p} ({png_p.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
