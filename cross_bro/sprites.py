"""Faithful 32x32 chunky pixel-art sprites for CrossBro (Corgi, ISAE-SUPAERO Owl, Blue-Cape Pikachu)."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPixmap

from .models import PetMood


@dataclass(frozen=True)
class PetSpec:
    key: str
    display_name: str
    subtitle: str
    quips: tuple[str, ...]


PETS: dict[str, PetSpec] = {
    "corgi": PetSpec("corgi", "柯基", "短腿精力搭子", ("汪！今天已经一起搞定 {today} 轮啦~", "尾巴摇起来，三个端我都盯着呢！", "摸摸头充电完成，继续干活！", "汪呜~ 有动静我第一时间叫你！")),
    "owl": PetSpec("owl", "猫头鹰", "ISAE-SUPAERO La Chouette", ("Hoo~ 飞行日志：今日已完成 {today} 次航程。", "护目镜擦亮，三端航线全部在雷达内。", "静音巡航中，等你确认时我会轻声叫你。", "Toulouse 塔台汇报：摸头手感极佳！")),
    "pikachu": PetSpec("pikachu", "皮卡丘", "Pokémon 电力小搭子", ("皮卡皮！今天已经充满电搞定 {today} 轮啦~", "十万伏特待命中，三个端我都帮你盯着！", "皮卡~ 摸摸脸颊小心被静电电到哦！", "皮卡丘！有任务完成我立刻放电叫你！")),
}


def get_pet_spec(pet_key: str) -> PetSpec:
    return PETS.get(pet_key, PETS["corgi"])


class _Canvas:
    __slots__ = ("w", "h", "g")

    def __init__(self, w: int = 32, h: int = 32) -> None:
        self.w, self.h = w, h
        self.g: list[list[str | None]] = [[None] * w for _ in range(h)]

    def px(self, x: int, y: int, col: str | None) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.g[y][x] = col

    def rect(self, x: int, y: int, w: int, h: int, col: str) -> None:
        for yy in range(max(0, y), min(self.h, y + h)):
            row = self.g[yy]
            for xx in range(max(0, x), min(self.w, x + w)):
                row[xx] = col

    def rrect(self, x: int, y: int, w: int, h: int, col: str, cut: int = 1) -> None:
        for yy in range(max(0, y), min(self.h, y + h)):
            row = self.g[yy]
            dy = min(yy - y, y + h - 1 - yy)
            for xx in range(max(0, x), min(self.w, x + w)):
                if min(xx - x, x + w - 1 - xx) + dy >= cut:
                    row[xx] = col

    def rects(self, items: tuple[tuple, ...]) -> None:
        for it in items:
            (self.px if len(it) == 3 else (self.rect if len(it) == 5 else self.rrect))(*it)

    def outline(self, col: str) -> None:
        g, w, h = self.g, self.w, self.h
        mark = [(x, y) for y in range(h) for x in range(w) if g[y][x] is None and any(0 <= x + dx < w and 0 <= y + dy < h and g[y + dy][x + dx] is not None for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)))]
        for x, y in mark:
            g[y][x] = col

    def to_pixmap(self, scale: int = 3, dimmed: bool = False) -> QPixmap:
        img = QImage(self.w * scale, self.h * scale, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setPen(Qt.NoPen)
        cols: dict[str, QColor] = {}
        for y, row in enumerate(self.g):
            for x, hx in enumerate(row):
                if not hx:
                    continue
                q = cols.get(hx)
                if q is None:
                    q = QColor(hx)
                    if dimmed:
                        q.setAlpha(155)
                    cols[hx] = q
                p.fillRect(x * scale, y * scale, scale, scale, q)
        p.end()
        return QPixmap.fromImage(img)


def _draw_dot_eyes(c: _Canvas, lx: int, rx: int, ey: int, mode: str, eye: str, spark: str) -> None:
    if mode == "blink":
        c.rects(((lx - 1, ey + 1, 3, 1, eye), (rx, ey + 1, 3, 1, eye)))
    elif mode == "happy":
        c.rects(((lx - 1, ey + 1, eye), (lx, ey, 2, 1, eye), (lx + 2, ey + 1, eye), (rx - 1, ey + 1, eye), (rx, ey, 2, 1, eye), (rx + 2, ey + 1, eye)))
    elif mode == "wide":
        c.rects(((lx, ey - 1, 2, 3, eye), (lx, ey - 1, spark), (rx, ey - 1, 2, 3, eye), (rx, ey - 1, spark)))
    else:
        c.rects(((lx, ey, 2, 2, eye), (lx, ey, spark), (rx, ey, 2, 2, eye), (rx, ey, spark)))


def _base_motion(mood: PetMood, phase: int) -> tuple[int, int, int, int, str, int]:
    """Return (dy, ear_l, ear_r, tail_dy, eyes_mode, spread)."""
    if mood == PetMood.IDLE:
        return {1: (0, 0, 0, -1, "open", 0), 2: (1, 0, 1, 0, "open", 0), 3: (0, 0, 0, 0, "blink", 0), 4: (0, -1, 0, -1, "open", 0)}.get(phase, (0, 0, 0, 0, "open", 0))
    if mood == PetMood.WORKING:
        return ((-1, 0, 0, -1, "open", 1), (0, 1, 0, 0, "open", 1), (-1, 0, 0, 1, "open", 1), (0, 0, 1, 0, "open", 1))[phase % 4]
    if mood == PetMood.WAITING:
        return (-2, -1, -1, -1, "wide", 1) if phase % 2 == 0 else (0, 0, 0, 1, "wide", 1)
    if mood == PetMood.DONE:
        return (-2, 0, 0, -2, "happy", 2) if phase % 2 == 0 else (0, 0, 0, 1, "happy", 2)
    if mood == PetMood.PAT:
        return (1, 2, 2, -2, "happy", 0) if phase % 2 == 0 else (0, 2, 2, 1, "happy", 0)
    return 0, 0, 0, 0, "open", 0


def _draw_corgi(mood: PetMood, phase: int, look: int) -> _Canvas:
    c = _Canvas()
    OUT, GD, GM, GH, WM, WS = "#241914", "#B8601E", "#E0862F", "#F5AC4E", "#FFF6E8", "#E8D7BE"
    EP, ED, BL, TG, TGH, EYE, SP = "#F5A6A6", "#E2838B", "#F28D92", "#F26B7A", "#FF98A6", "#1A1412", "#FFFFFF"
    COL, COLD, BEL, BELH = "#D94A4A", "#B03232", "#F5CB4C", "#FFF2A8"

    if mood in (PetMood.SLEEP, PetMood.OFFLINE):
        by = 12 + (1 if mood == PetMood.SLEEP and phase in (2, 3) else 0)
        c.rects((
            (25, by + 8, 5, 4, GM, 1), (27, by + 8, 2, 2, GH), (4, by + 6, 22, 11, GM, 2),
            (6, by + 6, 18, 2, GH), (5, by + 15, 20, 2, GD), (8, by + 13, 14, 4, WM, 1), (9, by + 16, 12, 1, WS),
            (6, by - 2, 6, 6, GM, 1), (8, by, 3, 3, EP), (19, by - 2, 6, 6, GM, 1), (20, by, 3, 3, EP),
            (5, by + 2, 21, 11, GM, 2), (8, by + 2, 15, 2, GH), (14, by + 4, 3, 4, WM), (6, by + 7, 19, 6, WM, 2),
            (9, by + 9, 4, 1, EYE), (18, by + 9, 4, 1, EYE), (7, by + 10, 2, 1, BL), (22, by + 10, 2, 1, BL),
            (14, by + 10, 3, 2, EYE), (9, by + 13, 13, 1, COL), (15, by + 14, 2, 1, BEL),
        ))
        c.outline(OUT)
        return c

    dy, ear_l, ear_r, tail_dy, eyes, spread = _base_motion(mood, phase)
    paw_l = (-2 if phase % 4 == 0 else (-1 if phase % 4 == 3 else 0)) if mood == PetMood.WORKING else (-1 if mood == PetMood.DONE and phase % 2 == 0 else 0)
    paw_r = (-1 if phase % 4 == 1 else (-2 if phase % 4 == 2 else 0)) if mood == PetMood.WORKING else (-1 if mood == PetMood.DONE and phase % 2 == 0 else 0)
    by, hy, ty = 19 + dy, 7 + dy, 23 + dy + tail_dy
    el_y, er_y = hy - 5 + ear_l, hy - 5 + ear_r
    pl_x, pr_x, nx = 8 - spread, 20 + spread, 15 + look

    c.rects((
        (25, ty, 5, 4, GM, 1), (27, ty, 2, 2, GH), (25, ty + 3, 4, 1, GD),
        (6, by, 20, 9, GM, 2), (7, by + 6, 18, 3, GD), (11, by + 1, 10, 8, WM, 1), (11, by + 7, 10, 2, WS),
        (pl_x, by + 8 + paw_l, 4, 3, WM, 1), (pl_x + 1, by + 10 + paw_l, 2, 1, WS),
        (pr_x, by + 8 + paw_r, 4, 3, WM, 1), (pr_x + 1, by + 10 + paw_r, 2, 1, WS),
        (8, by, 16, 2, COL), (8, by + 1, 16, 1, COLD), (15, by + 1, 2, 2, BEL), (15, by + 1, BELH),
        (6, el_y + 1, 6, 6, GM), (7, el_y, 3, 2, GM), (8, el_y, GH), (7, el_y + 2, 4, 4, EP), (8, el_y + 4, 2, 2, ED),
        (20, er_y + 1, 6, 6, GM), (22, er_y, 3, 2, GM), (23, er_y, GH), (21, er_y + 2, 4, 4, EP), (22, er_y + 4, 2, 2, ED),
        (5, hy, 22, 12, GM, 2), (8, hy, 16, 2, GH), (14, hy + 2, 4, 4, WM), (15, hy + 1, 2, 2, WM),
        (7, hy + 5, 18, 7, WM, 2), (9, hy + 11, 14, 1, WS),
        (7, hy + 8, 2, 2, BL), (23, hy + 8, 2, 2, BL), (nx, hy + 8, 2, 2, EYE),
    ))
    _draw_dot_eyes(c, 10 + look, 20 + look, hy + 6, eyes, EYE, SP)
    if mood in (PetMood.WORKING, PetMood.DONE, PetMood.PAT):
        c.rects(((nx - 1, hy + 10, 4, 2, TG), (nx, hy + 10, 2, 1, TGH)))
    c.outline(OUT)
    return c


def _draw_owl(mood: PetMood, phase: int, look: int) -> _Canvas:
    c = _Canvas()
    OUT, ND, NM, NH, WM, WS, SPK = "#0E1A2E", "#183362", "#264E8F", "#4678C4", "#F2F5FA", "#D0DCEF", "#9BB1CE"
    BD, BM, BH, GL, GLD, SP = "#A56E22", "#D4963F", "#F5C976", "#7EE8FA", "#48C2DF", "#FFFFFF"
    IR, IRD, PUP, BK, BKD, SC, SCD = "#F7C53B", "#DB9D1E", "#111622", "#EE9B24", "#C47312", "#E05259", "#B3353D"

    if mood in (PetMood.SLEEP, PetMood.OFFLINE):
        dy = 2 + (1 if mood == PetMood.SLEEP and phase in (2, 3) else 0)
        c.rects((
            (5, 19 + dy, 4, 8, ND, 1), (23, 19 + dy, 4, 8, ND, 1), (7, 17 + dy, 18, 10, NM, 2), (10, 19 + dy, 12, 8, WM, 2),
            *((sx, sy + dy, 2, 1, SPK) for sx, sy in ((12, 20), (17, 20), (14, 22), (19, 22), (12, 24), (17, 24))),
            (8, 17 + dy, 16, 2, SC), (6, 5 + dy, 4, 5, NM), (7, 6 + dy, 2, 2, NH), (22, 5 + dy, 4, 5, NM), (23, 6 + dy, 2, 2, NH),
            (6, 7 + dy, 20, 11, NM, 2), (10, 6 + dy, 12, 4, BM), (10, 6 + dy, 12, 1, BH),
            (11, 7 + dy, 4, 2, GLD), (17, 7 + dy, 4, 2, GLD), (15, 7 + dy, 2, 2, BD),
            (8, 11 + dy, 16, 6, WM, 1), (10, 13 + dy, 4, 1, PUP), (18, 13 + dy, 4, 1, PUP),
            (15, 14 + dy, 2, 3, BK), (10, 27 + dy, 4, 2, BK), (18, 27 + dy, 4, 2, BK),
        ))
        c.outline(OUT)
        return c

    if mood == PetMood.IDLE:
        dy, wing, eyes, scarf_w = (1 if phase == 2 else 0), "tucked", ("blink" if phase == 3 else "open"), (1 if phase == 5 else 0)
    elif mood == PetMood.WORKING:
        dy, wing, scarf_w = ((-2, "up", -1), (-1, "mid", 0), (0, "down", 1), (-1, "mid", 0))[phase % 4]
        eyes = "open"
    elif mood == PetMood.WAITING:
        dy, wing, eyes, scarf_w = (-2, "up", "wide", -1) if phase % 2 == 0 else (0, "mid", "wide", 1)
    elif mood == PetMood.DONE:
        dy, wing, eyes, scarf_w = (-2, "up", "happy", -1) if phase % 2 == 0 else (0, "down", "happy", 1)
    elif mood == PetMood.PAT:
        dy, wing, eyes, scarf_w = (1, "down", "happy", 1) if phase % 2 == 0 else (0, "tucked", "happy", 1)
    else:
        dy, wing, eyes, scarf_w = 0, "tucked", "open", 0

    by, hy = 18 + dy, 6 + dy
    wings = {
        "up": ((2, by - 2, 6, 5, NM, 1), (3, by - 1, 3, 2, NH), (24, by - 2, 6, 5, NM, 1), (26, by - 1, 3, 2, NH)),
        "mid": ((2, by + 1, 6, 5, NM, 1), (3, by + 2, 3, 2, NH), (24, by + 1, 6, 5, NM, 1), (26, by + 2, 3, 2, NH)),
        "down": ((3, by + 3, 5, 6, ND, 1), (4, by + 4, 2, 3, NM), (24, by + 3, 5, 6, ND, 1), (26, by + 4, 2, 3, NM)),
        "tucked": ((5, by + 1, 4, 8, ND, 1), (6, by + 2, 2, 4, NH), (23, by + 1, 4, 8, ND, 1), (24, by + 2, 2, 4, NH)),
    }[wing]
    gy = hy - 2
    c.rects((
        *wings,
        (7, by, 18, 10, NM, 2), (8, by + 8, 16, 2, ND), (10, by + 1, 12, 8, WM, 2), (11, by + 8, 10, 1, WS),
        *((sx, sy, 2, 1, SPK) for sx, sy in ((12, by + 2), (17, by + 2), (14, by + 4), (19, by + 4), (12, by + 6), (17, by + 6))),
        (10, by + 10, 4, 2, BK), (18, by + 10, 4, 2, BK),
        (8, by, 16, 2, SC), (8, by + 1, 16, 1, SCD), (23, by + 1 + scarf_w, 3, 2, SC),
        (6, hy - 3, 4, 5, NM), (7, hy - 2, 2, 3, NH), (22, hy - 3, 4, 5, NM), (23, hy - 2, 2, 3, NH),
        (6, hy, 20, 12, NM, 2), (8, hy, 16, 2, NH),
        (10, gy, 12, 4, BM), (10, gy, 12, 1, BH), (15, gy + 1, 2, 2, BD),
        (11, gy + 1, 4, 2, GL), (11, gy + 1, SP), (14, gy + 2, GLD),
        (17, gy + 1, 4, 2, GL), (17, gy + 1, SP), (20, gy + 2, GLD), (9, gy + 4, 14, 1, ND),
        (8, hy + 4, 16, 8, WM, 1), (15, hy + 4, 2, 2, NM),
    ))
    ey = hy + 5
    if eyes == "blink":
        c.rects(((10, ey + 2, 4, 1, PUP), (18, ey + 2, 4, 1, PUP)))
    elif eyes == "happy":
        c.rects(((10, ey + 2, PUP), (11, ey + 1, 2, 1, PUP), (13, ey + 2, PUP), (18, ey + 2, PUP), (19, ey + 1, 2, 1, PUP), (21, ey + 2, PUP)))
    else:
        pl, pr = max(10, min(12, 11 + look)), max(19, min(21, 20 + look))
        ph, py = (3, ey) if eyes == "wide" else (2, ey + 1)
        c.rects(((9, ey, 5, 4, IR, 1), (9, ey + 3, IRD), (18, ey, 5, 4, IR, 1), (22, ey + 3, IRD), (pl, py, 2, ph, PUP), (pl, py, SP), (pr, py, 2, ph, PUP), (pr, py, SP)))
    c.rects(((15, hy + 8, 2, 3, BK), (15, hy + 10, 2, 1, BKD)))
    c.outline(OUT)
    return c


def _draw_pikachu(mood: PetMood, phase: int, look: int) -> _Canvas:
    c = _Canvas()
    OUT, YD, YM, YH, TIP, BR = "#221910", "#D8A117", "#F9D030", "#FFEA78", "#1B1715", "#8C5223"
    CH, CHH, SPE, MTH, EYE, SP = "#EE3E3E", "#FF7E7E", "#FFF6A8", "#E8657A", "#191412", "#FFFFFF"
    CD, CM, CH2, CL, CLH = "#173780", "#255CE0", "#5B92FF", "#FACC15", "#FEF08A"

    if mood in (PetMood.SLEEP, PetMood.OFFLINE):
        by = 12 + (1 if mood == PetMood.SLEEP and phase in (2, 3) else 0)
        c.rects((
            (25, by + 11, 2, 2, BR), (26, by + 8, 3, 4, YM), (28, by + 6, 3, 4, YM), (29, by + 6, 2, 2, YH),
            (4, by + 6, 22, 11, CM, 2), (6, by + 6, 18, 2, CH2), (5, by + 15, 20, 2, CD),
            (8, by + 13, 14, 4, YM, 1), (9, by + 16, 12, 1, YD),
            (4, by - 1, 6, 5, YM, 1), (4, by - 1, 3, 2, TIP), (20, by - 1, 6, 5, YM, 1), (23, by - 1, 3, 2, TIP),
            (6, by + 2, 19, 11, YM, 2), (9, by + 2, 13, 2, YH), (9, by + 8, 4, 1, EYE), (18, by + 8, 4, 1, EYE),
            (7, by + 9, 3, 3, CH, 1), (21, by + 9, 3, 3, CH, 1), (15, by + 9, 1, 1, EYE),
            (9, by + 12, 13, 2, CM), (14, by + 12, 3, 2, CL), (15, by + 12, CLH),
        ))
        c.outline(OUT)
        return c

    dy, ear_l, ear_r, tail_dy, eyes, spread = _base_motion(mood, phase)
    billow = (1 if phase == 4 else 0) if mood == PetMood.IDLE else ((1 if phase % 2 == 0 else 0) if mood == PetMood.PAT else (2 if phase % 2 == 0 else 1))
    paw_up = mood in (PetMood.WAITING, PetMood.DONE)
    glow = (mood == PetMood.DONE) or (mood in (PetMood.WORKING, PetMood.WAITING) and phase % 2 == 0)
    by, hy, ty = 18 + dy, 7 + dy, 18 + dy + tail_dy
    el_y, er_y, fl_x, fr_x, nx = hy - 6 + ear_l, hy - 6 + ear_r, 8 - spread, 19 + spread, 15 + look
    paws = ((5, by + 1, 3, 3, YM, 1), (23, by + 1, 3, 3, YM, 1)) if paw_up else ((10, by + 4, 2, 3, YD), (19, by + 4, 2, 3, YD))

    c.rects((
        (24, ty + 5, 2, 2, BR), (25, ty + 2, 3, 4, YM), (27, ty - 2, 4, 5, YM), (28, ty - 2, 2, 2, YH), (27, ty + 2, YD),
        (5 - billow, by, 21 + billow * 2, 10, CM, 2), (6 - billow, by + 1, 3 + billow, 7, CH2), (22, by + 1, 3 + billow, 7, CH2), (6 - billow, by + 8, 19 + billow * 2, 2, CD),
        (8, by + 1, 15, 9, YM, 2), (9, by + 8, 13, 2, YD), *paws,
        (7, by, 17, 2, CM), (7, by, 17, 1, CH2), (8, by + 2, 3, 2, CM), (20, by + 2, 3, 2, CM), (14, by, 3, 3, CL), (15, by, CLH),
        (fl_x, by + 9, 4, 3, YM, 1), (fl_x + 1, by + 11, 2, 1, YD), (fr_x, by + 9, 4, 3, YM, 1), (fr_x + 1, by + 11, 2, 1, YD),
        (5, el_y, 3, 3, TIP), (6, el_y + 2, 4, 4, YM), (8, el_y + 4, 4, 3, YM), (7, el_y + 3, YH),
        (23, er_y, 3, 3, TIP), (21, er_y + 2, 4, 4, YM), (19, er_y + 4, 4, 3, YM), (23, er_y + 3, YH),
        (6, hy, 19, 12, YM, 2), (9, hy, 13, 2, YH), (8, hy + 10, 15, 2, YD),
        (7, hy + 7, 3, 3, CH, 1), (8, hy + 7, SPE if glow else CHH), (21, hy + 7, 3, 3, CH, 1), (22, hy + 7, SPE if glow else CHH),
        (nx, hy + 7, EYE),
    ))
    _draw_dot_eyes(c, 10 + look, 19 + look, hy + 5, eyes, EYE, SP)
    if mood in (PetMood.WORKING, PetMood.DONE, PetMood.PAT):
        c.rect(nx - 1, hy + 8, 3, 2, MTH)
    else:
        c.rects(((nx - 1, hy + 8, EYE), (nx + 1, hy + 8, EYE)))
    c.outline(OUT)
    return c


@lru_cache(maxsize=256)
def _cached_frame(pet_key: str, mood_val: str, phase: int, look: int, scale: int) -> QPixmap:
    fn = {"owl": _draw_owl, "pikachu": _draw_pikachu}.get(pet_key, _draw_corgi)
    mood = PetMood(mood_val)
    return fn(mood, phase, look).to_pixmap(scale=scale, dimmed=(mood == PetMood.OFFLINE))


def get_frame_pixmap(pet_key: str, mood: PetMood, tick: int, scale: int = 3, look_offset: int = 0) -> QPixmap:
    look = max(-1, min(1, int(look_offset)))
    if mood == PetMood.IDLE:
        phase = 3 if tick % 18 == 17 else (0 if (tick // 2) % 6 == 3 else (tick // 2) % 6)
    elif mood == PetMood.SLEEP:
        phase, look = (tick // 3) % 4, 0
    elif mood in (PetMood.OFFLINE, PetMood.PAT):
        phase, look = (tick % 2 if mood == PetMood.PAT else 0), 0
    else:
        phase = tick % 4
    return _cached_frame(pet_key, mood.value, phase, look, scale)


def draw_pixel_particles(painter: QPainter, mood: PetMood, tick: int, ox: float, oy: float, sw: float, _sh: float, milestone: bool = False) -> None:
    painter.save()
    painter.setPen(Qt.NoPen)
    if mood == PetMood.WORKING:
        ph = tick % 4
        for sx, sy, col in ((ox - 10, oy + 22 - ph * 3, "#4FD1C5"), (ox + sw + 5, oy + 28 - ((ph + 2) % 4) * 3, "#F6AD55"), (ox + sw + 11, oy + 14 + (ph % 2) * 3, "#7AA2F7")):
            painter.fillRect(QRectF(sx, sy, 4, 4), QColor(col))
            painter.fillRect(QRectF(sx + 4, sy - 4, 3, 3), QColor(col).lighter(125))
    elif mood == PetMood.WAITING:
        bx, by = ox - 18, oy + 16 + (-3 if tick % 2 == 0 else 0)
        for rx, ry, rw, rh, col in ((bx - 2, by - 2, 14, 24, "#151923"), (bx, by, 10, 20, "#F5A623"), (bx + 3, by + 3, 4, 9, "#151923"), (bx + 3, by + 14, 4, 4, "#151923")):
            painter.fillRect(QRectF(rx, ry, rw, rh), QColor(col))
    elif mood == PetMood.DONE:
        bob = -3 if tick % 2 == 0 else 1
        pts = [(ox - 14, oy + 14 + bob, "#38D39F"), (ox - 8, oy + 44 - bob, "#7EE3F7"), (ox + sw + 8, oy + 34 - bob, "#F5CB4C")]
        if milestone:
            pts.append((ox + sw + 12, oy + 14 + bob, "#F472B6"))
        for sx, sy, col in pts:
            painter.fillRect(QRectF(sx + 3, sy, 3, 9), QColor(col))
            painter.fillRect(QRectF(sx, sy + 3, 9, 3), QColor(col))
    elif mood == PetMood.PAT:
        bob = -4 if tick % 2 == 0 else 0
        for hx, hy, col in ((ox - 10, oy + 16 + bob, "#F472B6"), (ox + sw + 4, oy + 12 - bob, "#FB7185")):
            q = QColor(col)
            for rx, ry, rw, rh in ((0, 0, 3, 3), (6, 0, 3, 3), (0, 3, 9, 3), (3, 6, 3, 3)):
                painter.fillRect(QRectF(hx + rx, hy + ry, rw, rh), q)
    elif mood == PetMood.SLEEP:
        ph = tick % 6
        for i, (dx, dy, sz) in enumerate(((sw + 2, 22, 6), (sw + 10, 10, 8))):
            q = QColor("#A0AEC0")
            q.setAlpha(210 if i == 0 else 150)
            x0, y0 = ox + dx, oy + dy - (ph % 3) * 2
            for rx, ry, rw in ((0, 0, sz), (sz // 2 - 1, 2, 2), (0, 4, sz)):
                painter.fillRect(QRectF(x0 + rx, y0 + ry, rw, 2), q)
    painter.restore()
