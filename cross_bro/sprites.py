"""Faithful high-density 32x32 pixel-art sprites for CrossBro (preserving chunky chibi proportions)."""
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
    "corgi": PetSpec(
        key="corgi",
        display_name="柯基",
        subtitle="短腿精力搭子",
        quips=(
            "汪！今天已经一起搞定 {today} 轮啦~",
            "尾巴摇起来，三个端我都盯着呢！",
            "摸摸头充电完成，继续干活！",
            "汪呜~ 有动静我第一时间叫你！",
        ),
    ),
    "owl": PetSpec(
        key="owl",
        display_name="SUPAERO 猫头鹰",
        subtitle="ISAE-SUPAERO La Chouette",
        quips=(
            "Hoo~ 飞行日志：今日已完成 {today} 次航程。",
            "护目镜擦亮，三端航线全部在雷达内。",
            "静音巡航中，等你确认时我会轻声叫你。",
            "Toulouse 塔台汇报：摸头手感极佳！",
        ),
    ),
}


def get_pet_spec(pet_key: str) -> PetSpec:
    return PETS.get(pet_key, PETS["corgi"])


class _PixelCanvas:
    """Crisp 32x32 integer pixel grid with rounded-box & crisp 1px contour helpers."""

    def __init__(self, width: int = 32, height: int = 32) -> None:
        self.w = width
        self.h = height
        self.grid: list[list[str | None]] = [[None] * width for _ in range(height)]

    def px(self, x: int, y: int, color: str | None) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.grid[y][x] = color

    def rect(self, x: int, y: int, w: int, h: int, color: str) -> None:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.px(xx, yy, color)

    def rrect(self, x: int, y: int, w: int, h: int, color: str, cut: int = 1) -> None:
        """Draw a chunky pixel rounded rectangle (corners shaved by `cut` pixels)."""
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                dx = min(xx - x, x + w - 1 - xx)
                dy = min(yy - y, y + h - 1 - yy)
                if dx + dy < cut:
                    continue
                self.px(xx, yy, color)

    def outline(self, outline_color: str) -> None:
        to_mark: list[tuple[int, int]] = []
        for y in range(self.h):
            for x in range(self.w):
                if self.grid[y][x] is not None:
                    continue
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < self.w and 0 <= ny < self.h and self.grid[ny][nx] is not None:
                        to_mark.append((x, y))
                        break
        for x, y in to_mark:
            self.grid[y][x] = outline_color

    def to_pixmap(self, scale: int = 3, dimmed: bool = False) -> QPixmap:
        img = QImage(self.w * scale, self.h * scale, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        painter = QPainter(img)
        painter.setPen(Qt.NoPen)
        for y, row in enumerate(self.grid):
            for x, hex_col in enumerate(row):
                if not hex_col:
                    continue
                col = QColor(hex_col)
                if dimmed:
                    col.setAlpha(155)
                painter.fillRect(x * scale, y * scale, scale, scale, col)
        painter.end()
        return QPixmap.fromImage(img)


# ---------------------------------------------------------------------------
# 32x32 Chunky Chibi Corgi (faithful 2x pixel refinement of the v0.1 Corgi)
# ---------------------------------------------------------------------------
def _draw_corgi(mood: PetMood, phase: int, look: int) -> _PixelCanvas:
    c = _PixelCanvas(32, 32)
    OUT = "#241914"
    G_D = "#B8601E"
    G_M = "#E0862F"
    G_H = "#F5AC4E"
    W_M = "#FFF6E8"
    W_S = "#E8D7BE"
    EAR_P = "#F5A6A6"
    EAR_D = "#E2838B"
    BLUSH = "#F28D92"
    TONGUE = "#F26B7A"
    TONGUE_H = "#FF98A6"
    EYE = "#1A1412"
    SPARK = "#FFFFFF"
    COLLAR = "#D94A4A"
    COLLAR_D = "#B03232"
    BELL = "#F5CB4C"
    BELL_H = "#FFF2A8"

    # Sleep / offline: cozy chunky loaf matching v0.1 proportions
    if mood in (PetMood.SLEEP, PetMood.OFFLINE):
        breath = 1 if (mood == PetMood.SLEEP and phase in (2, 3)) else 0
        by = 12 + breath
        # Fluffy bob-tail on right
        c.rrect(25, by + 8, 5, 4, G_M, cut=1)
        c.rect(27, by + 8, 2, 2, G_H)
        # Wide chunky loaf body
        c.rrect(4, by + 6, 22, 11, G_M, cut=2)
        c.rect(6, by + 6, 18, 2, G_H)
        c.rect(5, by + 15, 20, 2, G_D)
        # Cream tummy & tucked stubby paws
        c.rrect(8, by + 13, 14, 4, W_M, cut=1)
        c.rect(9, by + 16, 12, 1, W_S)
        # Chunky wide head resting snugly
        # Ears slightly relaxed
        c.rrect(6, by - 2, 6, 6, G_M, cut=1)
        c.rect(8, by, 3, 3, EAR_P)
        c.rrect(19, by - 2, 6, 6, G_M, cut=1)
        c.rect(20, by, 3, 3, EAR_P)
        # Wide blocky-round head
        c.rrect(5, by + 2, 21, 11, G_M, cut=2)
        c.rect(8, by + 2, 15, 2, G_H)
        # Wide white blaze & chubby cheeks
        c.rect(14, by + 4, 3, 4, W_M)
        c.rrect(6, by + 7, 19, 6, W_M, cut=2)
        # Closed sleepy eyes
        c.rect(9, by + 9, 4, 1, EYE)
        c.rect(18, by + 9, 4, 1, EYE)
        # Rosy cheeks & button nose
        c.rect(7, by + 10, 2, 1, BLUSH)
        c.rect(22, by + 10, 2, 1, BLUSH)
        c.rect(14, by + 10, 3, 2, EYE)
        # Red collar + bell
        c.rect(9, by + 13, 13, 1, COLLAR)
        c.rect(15, by + 14, 2, 1, BELL)
        c.outline(OUT)
        return c

    # Dynamic choreography (keeping the exact chunky chibi proportions!)
    dy = 0
    ear_l = 0
    ear_r = 0
    tail_dy = 0
    paw_spread = 0
    paw_l_dy = 0
    paw_r_dy = 0
    eyes_mode = "open"
    tongue = False

    if mood == PetMood.IDLE:
        if phase == 1:
            tail_dy = -1
        elif phase == 2:
            dy = 1
            ear_r = 1
        elif phase == 3:
            eyes_mode = "blink"
        elif phase == 4:
            ear_l = -1
            tail_dy = -1
    elif mood == PetMood.WORKING:
        tongue = True
        paw_spread = 1
        if phase % 4 == 0:
            dy = -1
            paw_l_dy = -2
            tail_dy = -1
        elif phase % 4 == 1:
            paw_r_dy = -1
            ear_l = 1
        elif phase % 4 == 2:
            dy = -1
            paw_r_dy = -2
            tail_dy = 1
        else:
            paw_l_dy = -1
            ear_r = 1
    elif mood == PetMood.WAITING:
        eyes_mode = "wide"
        paw_spread = 1
        if phase % 2 == 0:
            dy = -2
            ear_l = -1
            ear_r = -1
            tail_dy = -1
        else:
            tail_dy = 1
    elif mood == PetMood.DONE:
        eyes_mode = "happy"
        tongue = True
        paw_spread = 2
        if phase % 2 == 0:
            dy = -2
            paw_l_dy = -1
            paw_r_dy = -1
            tail_dy = -2
        else:
            tail_dy = 1
    elif mood == PetMood.PAT:
        eyes_mode = "happy"
        tongue = True
        dy = 1 if (phase % 2 == 0) else 0
        ear_l = 2
        ear_r = 2
        tail_dy = -2 if (phase % 2 == 0) else 1

    # Tail (chunky fluffy bob-tail on right, matching v0.1)
    ty = 23 + dy + tail_dy
    c.rrect(25, ty, 5, 4, G_M, cut=1)
    c.rect(27, ty, 2, 2, G_H)
    c.rect(25, ty + 3, 4, 1, G_D)

    # Chunky square-round loaf body (exact v0.1 proportions!)
    by = 19 + dy
    c.rrect(6, by, 20, 9, G_M, cut=2)
    c.rect(7, by + 6, 18, 3, G_D)
    # Wide creamy chest & belly
    c.rrect(11, by + 1, 10, 8, W_M, cut=1)
    c.rect(11, by + 7, 10, 2, W_S)

    # Stubby wide-set white paws
    pl_x = 8 - paw_spread
    pr_x = 20 + paw_spread
    c.rrect(pl_x, by + 8 + paw_l_dy, 4, 3, W_M, cut=1)
    c.rect(pl_x + 1, by + 10 + paw_l_dy, 2, 1, W_S)
    c.rrect(pr_x, by + 8 + paw_r_dy, 4, 3, W_M, cut=1)
    c.rect(pr_x + 1, by + 10 + paw_r_dy, 2, 1, W_S)

    # Crisp red collar + gold bell right across the neck (exact v0.1 signature!)
    c.rect(8, by, 16, 2, COLLAR)
    c.rect(8, by + 1, 16, 1, COLLAR_D)
    c.rect(15, by + 1, 2, 2, BELL)
    c.px(15, by + 1, BELL_H)

    # Big chunky upright Corgi ears (exact v0.1 silhouette, smoothed corners)
    hy = 7 + dy
    # Left ear
    el_y = hy - 5 + ear_l
    c.rect(6, el_y + 1, 6, 6, G_M)
    c.rect(7, el_y, 3, 2, G_M)
    c.px(8, el_y, G_H)
    c.rect(7, el_y + 2, 4, 4, EAR_P)
    c.rect(8, el_y + 4, 2, 2, EAR_D)
    # Right ear
    er_y = hy - 5 + ear_r
    c.rect(20, er_y + 1, 6, 6, G_M)
    c.rect(22, er_y, 3, 2, G_M)
    c.px(23, er_y, G_H)
    c.rect(21, er_y + 2, 4, 4, EAR_P)
    c.rect(22, er_y + 4, 2, 2, EAR_D)

    # Wide chubby square-rounded head (width 22, height 12!)
    c.rrect(5, hy, 22, 12, G_M, cut=2)
    c.rect(8, hy, 16, 2, G_H)

    # Classic v0.1 white forehead blaze & wide chubby white cheeks
    c.rect(14, hy + 2, 4, 4, W_M)
    c.rect(15, hy + 1, 2, 2, W_M)
    c.rrect(7, hy + 5, 18, 7, W_M, cut=2)
    c.rect(9, hy + 11, 14, 1, W_S)

    # Wide-set glossy eyes (shift gently left/right with `look`)
    lx = 10 + look
    rx = 20 + look
    ey = hy + 6
    if eyes_mode == "blink":
        c.rect(lx - 1, ey + 1, 3, 1, EYE)
        c.rect(rx, ey + 1, 3, 1, EYE)
    elif eyes_mode == "happy":
        c.px(lx - 1, ey + 1, EYE)
        c.rect(lx, ey, 2, 1, EYE)
        c.px(lx + 2, ey + 1, EYE)
        c.px(rx - 1, ey + 1, EYE)
        c.rect(rx, ey, 2, 1, EYE)
        c.px(rx + 2, ey + 1, EYE)
    elif eyes_mode == "wide":
        c.rect(lx, ey - 1, 2, 3, EYE)
        c.px(lx, ey - 1, SPARK)
        c.rect(rx, ey - 1, 2, 3, EYE)
        c.px(rx, ey - 1, SPARK)
    else:
        c.rect(lx, ey, 2, 2, EYE)
        c.px(lx, ey, SPARK)
        c.rect(rx, ey, 2, 2, EYE)
        c.px(rx, ey, SPARK)

    # Rosy cheeks tucked cleanly beside the eyes (exact v0.1 charm!)
    c.rect(7, hy + 8, 2, 2, BLUSH)
    c.rect(23, hy + 8, 2, 2, BLUSH)

    # Simple cute 2px button nose (clean, no messy whisker pixels!)
    nx = 15 + look
    c.rect(nx, hy + 8, 2, 2, EYE)

    # Happy bouncing pink tongue
    if tongue:
        c.rect(nx - 1, hy + 10, 4, 2, TONGUE)
        c.rect(nx, hy + 10, 2, 1, TONGUE_H)

    c.outline(OUT)
    return c


# ---------------------------------------------------------------------------
# 32x32 Chunky Chibi ISAE-SUPAERO Owl (faithful 2x refinement of v0.1 Owl)
# ---------------------------------------------------------------------------
def _draw_owl(mood: PetMood, phase: int, look: int) -> _PixelCanvas:
    c = _PixelCanvas(32, 32)
    OUT = "#0E1A2E"
    N_D = "#183362"
    N_M = "#264E8F"
    N_H = "#4678C4"
    W_M = "#F2F5FA"
    W_S = "#D0DCEF"
    SPECK = "#9BB1CE"
    BRASS_D = "#A56E22"
    BRASS = "#D4963F"
    BRASS_H = "#F5C976"
    GLASS = "#7EE8FA"
    GLASS_D = "#48C2DF"
    SPARK = "#FFFFFF"
    IRIS = "#F7C53B"
    IRIS_D = "#DB9D1E"
    PUPIL = "#111622"
    BEAK = "#EE9B24"
    BEAK_D = "#C47312"
    SCARF = "#E05259"
    SCARF_D = "#B3353D"
    TALON = "#EE9B24"

    # Sleep / offline: cozy chunky perched owl matching v0.1
    if mood in (PetMood.SLEEP, PetMood.OFFLINE):
        breath = 1 if (mood == PetMood.SLEEP and phase in (2, 3)) else 0
        dy = 2 + breath
        # Tucked side wings
        c.rrect(5, 19 + dy, 4, 8, N_D, cut=1)
        c.rrect(23, 19 + dy, 4, 8, N_D, cut=1)
        # Plump square-round owl torso
        c.rrect(7, 17 + dy, 18, 10, N_M, cut=2)
        c.rrect(10, 19 + dy, 12, 8, W_M, cut=2)
        for sx, sy in ((12, 20), (17, 20), (14, 22), (19, 22), (12, 24), (17, 24)):
            c.rect(sx, sy + dy, 2, 1, SPECK)
        # Red collar
        c.rect(8, 17 + dy, 16, 2, SCARF)
        # Ear tufts + wide blocky-round head
        c.rect(6, 5 + dy, 4, 5, N_M)
        c.rect(7, 6 + dy, 2, 2, N_H)
        c.rect(22, 5 + dy, 4, 5, N_M)
        c.rect(23, 6 + dy, 2, 2, N_H)
        c.rrect(6, 7 + dy, 20, 11, N_M, cut=2)
        # Chunky goggles
        c.rect(10, 6 + dy, 12, 4, BRASS)
        c.rect(10, 6 + dy, 12, 1, BRASS_H)
        c.rect(11, 7 + dy, 4, 2, GLASS_D)
        c.rect(17, 7 + dy, 4, 2, GLASS_D)
        c.rect(15, 7 + dy, 2, 2, BRASS_D)
        # Closed sleepy eyes on white face
        c.rrect(8, 11 + dy, 16, 6, W_M, cut=1)
        c.rect(10, 13 + dy, 4, 1, PUPIL)
        c.rect(18, 13 + dy, 4, 1, PUPIL)
        c.rect(15, 14 + dy, 2, 3, BEAK)
        # Talons
        c.rect(10, 27 + dy, 4, 2, TALON)
        c.rect(18, 27 + dy, 4, 2, TALON)
        c.outline(OUT)
        return c

    dy = 0
    wing_mode = "tucked"
    eyes_mode = "open"
    scarf_wave = 0

    if mood == PetMood.IDLE:
        if phase == 2:
            dy = 1
        elif phase == 3:
            eyes_mode = "blink"
        elif phase == 5:
            scarf_wave = 1
    elif mood == PetMood.WORKING:
        cycle = phase % 4
        if cycle == 0:
            dy = -2
            wing_mode = "up"
            scarf_wave = -1
        elif cycle == 1:
            dy = -1
            wing_mode = "mid"
        elif cycle == 2:
            dy = 0
            wing_mode = "down"
            scarf_wave = 1
        else:
            dy = -1
            wing_mode = "mid"
    elif mood == PetMood.WAITING:
        eyes_mode = "wide"
        if phase % 2 == 0:
            dy = -2
            wing_mode = "up"
            scarf_wave = -1
        else:
            wing_mode = "mid"
            scarf_wave = 1
    elif mood == PetMood.DONE:
        eyes_mode = "happy"
        if phase % 2 == 0:
            dy = -2
            wing_mode = "up"
            scarf_wave = -1
        else:
            wing_mode = "down"
            scarf_wave = 1
    elif mood == PetMood.PAT:
        eyes_mode = "happy"
        dy = 1 if (phase % 2 == 0) else 0
        wing_mode = "down" if (phase % 2 == 0) else "tucked"
        scarf_wave = 1

    by = 18 + dy

    # Cute stubby plush wings (compact & chunky like v0.1, NOT giant spikes!)
    if wing_mode == "up":
        c.rrect(2, by - 2, 6, 5, N_M, cut=1)
        c.rect(3, by - 1, 3, 2, N_H)
        c.rrect(24, by - 2, 6, 5, N_M, cut=1)
        c.rect(26, by - 1, 3, 2, N_H)
    elif wing_mode == "mid":
        c.rrect(2, by + 1, 6, 5, N_M, cut=1)
        c.rect(3, by + 2, 3, 2, N_H)
        c.rrect(24, by + 1, 6, 5, N_M, cut=1)
        c.rect(26, by + 2, 3, 2, N_H)
    elif wing_mode == "down":
        c.rrect(3, by + 3, 5, 6, N_D, cut=1)
        c.rect(4, by + 4, 2, 3, N_M)
        c.rrect(24, by + 3, 5, 6, N_D, cut=1)
        c.rect(26, by + 4, 2, 3, N_M)
    else:
        c.rrect(5, by + 1, 4, 8, N_D, cut=1)
        c.rect(6, by + 2, 2, 4, N_H)
        c.rrect(23, by + 1, 4, 8, N_D, cut=1)
        c.rect(24, by + 2, 2, 4, N_H)

    # Plump chunky owl body & speckled white belly (exact v0.1 silhouette!)
    c.rrect(7, by, 18, 10, N_M, cut=2)
    c.rect(8, by + 8, 16, 2, N_D)
    c.rrect(10, by + 1, 12, 8, W_M, cut=2)
    c.rect(11, by + 8, 10, 1, W_S)
    for sx, sy in ((12, by + 2), (17, by + 2), (14, by + 4), (19, by + 4), (12, by + 6), (17, by + 6)):
        c.rect(sx, sy, 2, 1, SPECK)

    # Cute stubby golden talons
    c.rect(10, by + 10, 4, 2, TALON)
    c.rect(18, by + 10, 4, 2, TALON)

    # Crisp red scarf collar + tiny fluttering scarf tip
    c.rect(8, by, 16, 2, SCARF)
    c.rect(8, by + 1, 16, 1, SCARF_D)
    c.rect(23, by + 1 + scarf_wave, 3, 2, SCARF)

    # Head & stubby ear tufts (exact v0.1 boxy-cute head!)
    hy = 6 + dy
    c.rect(6, hy - 3, 4, 5, N_M)
    c.rect(7, hy - 2, 2, 3, N_H)
    c.rect(22, hy - 3, 4, 5, N_M)
    c.rect(23, hy - 2, 2, 3, N_H)

    c.rrect(6, hy, 20, 12, N_M, cut=2)
    c.rect(8, hy, 16, 2, N_H)

    # Signature chunky brass & sky-blue goggles nestled snugly between the ear tufts!
    gy = hy - 2
    c.rect(10, gy, 12, 4, BRASS)
    c.rect(10, gy, 12, 1, BRASS_H)
    c.rect(15, gy + 1, 2, 2, BRASS_D)
    # Left lens
    c.rect(11, gy + 1, 4, 2, GLASS)
    c.px(11, gy + 1, SPARK)
    c.px(14, gy + 2, GLASS_D)
    # Right lens
    c.rect(17, gy + 1, 4, 2, GLASS)
    c.px(17, gy + 1, SPARK)
    c.px(20, gy + 2, GLASS_D)
    # Clean dark brow line separating goggles from the big round eyes
    c.rect(9, gy + 4, 14, 1, N_D)

    # Wide ivory facial disc
    c.rrect(8, hy + 4, 16, 8, W_M, cut=1)
    c.rect(15, hy + 4, 2, 2, N_M)

    # Big friendly golden-amber owl eyes (exact v0.1 warmth + smooth look tracking!)
    ey = hy + 5
    if eyes_mode == "blink":
        c.rect(10, ey + 2, 4, 1, PUPIL)
        c.rect(18, ey + 2, 4, 1, PUPIL)
    elif eyes_mode == "happy":
        c.px(10, ey + 2, PUPIL)
        c.rect(11, ey + 1, 2, 1, PUPIL)
        c.px(13, ey + 2, PUPIL)
        c.px(18, ey + 2, PUPIL)
        c.rect(19, ey + 1, 2, 1, PUPIL)
        c.px(21, ey + 2, PUPIL)
    else:
        c.rrect(9, ey, 5, 4, IRIS, cut=1)
        c.px(9, ey + 3, IRIS_D)
        c.rrect(18, ey, 5, 4, IRIS, cut=1)
        c.px(22, ey + 3, IRIS_D)
        pl = max(10, min(12, 11 + look))
        pr = max(19, min(21, 20 + look))
        p_h = 3 if eyes_mode == "wide" else 2
        py = ey if eyes_mode == "wide" else ey + 1
        c.rect(pl, py, 2, p_h, PUPIL)
        c.px(pl, py, SPARK)
        c.rect(pr, py, 2, p_h, PUPIL)
        c.px(pr, py, SPARK)

    # Centered neat golden beak
    c.rect(15, hy + 8, 2, 3, BEAK)
    c.rect(15, hy + 10, 2, 1, BEAK_D)

    c.outline(OUT)
    return c


@lru_cache(maxsize=256)
def _cached_frame(pet_key: str, mood_val: str, phase: int, look: int, scale: int) -> QPixmap:
    mood = PetMood(mood_val)
    if pet_key == "owl":
        canvas = _draw_owl(mood, phase, look)
    else:
        canvas = _draw_corgi(mood, phase, look)
    return canvas.to_pixmap(scale=scale, dimmed=(mood == PetMood.OFFLINE))


def get_frame_pixmap(
    pet_key: str,
    mood: PetMood,
    tick: int,
    scale: int = 3,
    look_offset: int = 0,
) -> QPixmap:
    look = max(-1, min(1, int(look_offset)))
    if mood == PetMood.IDLE:
        if tick % 18 == 17:
            phase = 3  # blink
        else:
            phase = (tick // 2) % 6
            if phase == 3:
                phase = 0
    elif mood == PetMood.SLEEP:
        phase = (tick // 3) % 4
        look = 0
    elif mood == PetMood.OFFLINE:
        phase = 0
        look = 0
    elif mood == PetMood.PAT:
        phase = tick % 2
        look = 0
    else:
        phase = tick % 4
    return _cached_frame(pet_key, mood.value, phase, look, scale)


def draw_pixel_particles(
    painter: QPainter,
    mood: PetMood,
    tick: int,
    origin_x: float,
    origin_y: float,
    sprite_w: float,
    sprite_h: float,
    milestone: bool = False,
) -> None:
    """Draw crisp pixel accents around the pet (sparks, ! sign, stars, hearts, zZz)."""
    painter.save()
    painter.setPen(Qt.NoPen)

    if mood == PetMood.WORKING:
        phase = tick % 4
        sparks = [
            (origin_x - 10, origin_y + 22 - phase * 3, "#4FD1C5"),
            (origin_x + sprite_w + 5, origin_y + 28 - ((phase + 2) % 4) * 3, "#F6AD55"),
            (origin_x + sprite_w + 11, origin_y + 14 + (phase % 2) * 3, "#7AA2F7"),
        ]
        for sx, sy, col in sparks:
            painter.fillRect(QRectF(sx, sy, 4, 4), QColor(col))
            painter.fillRect(QRectF(sx + 4, sy - 4, 3, 3), QColor(col).lighter(125))

    elif mood == PetMood.WAITING:
        bob = -3 if (tick % 2 == 0) else 0
        bx = origin_x - 18
        by = origin_y + 16 + bob
        painter.fillRect(QRectF(bx - 2, by - 2, 14, 24), QColor("#151923"))
        painter.fillRect(QRectF(bx, by, 10, 20), QColor("#F5A623"))
        painter.fillRect(QRectF(bx + 3, by + 3, 4, 9), QColor("#151923"))
        painter.fillRect(QRectF(bx + 3, by + 14, 4, 4), QColor("#151923"))

    elif mood == PetMood.DONE:
        bob = -3 if (tick % 2 == 0) else 1
        stars = [
            (origin_x - 14, origin_y + 14 + bob, "#38D39F"),
            (origin_x - 8, origin_y + 44 - bob, "#7EE3F7"),
            (origin_x + sprite_w + 8, origin_y + 34 - bob, "#F5CB4C"),
        ]
        if milestone:
            stars.append((origin_x + sprite_w + 12, origin_y + 14 + bob, "#F472B6"))
        for sx, sy, col in stars:
            c = QColor(col)
            painter.fillRect(QRectF(sx + 3, sy, 3, 9), c)
            painter.fillRect(QRectF(sx, sy + 3, 9, 3), c)

    elif mood == PetMood.PAT:
        bob = -4 if (tick % 2 == 0) else 0
        hearts = [
            (origin_x - 10, origin_y + 16 + bob, "#F472B6"),
            (origin_x + sprite_w + 4, origin_y + 12 - bob, "#FB7185"),
        ]
        for hx, hy, col in hearts:
            c = QColor(col)
            painter.fillRect(QRectF(hx, hy, 3, 3), c)
            painter.fillRect(QRectF(hx + 6, hy, 3, 3), c)
            painter.fillRect(QRectF(hx, hy + 3, 9, 3), c)
            painter.fillRect(QRectF(hx + 3, hy + 6, 3, 3), c)

    elif mood == PetMood.SLEEP:
        phase = tick % 6
        z_color = QColor("#A0AEC0")
        for idx, (dx, dy, sz) in enumerate([(sprite_w + 2, 22, 6), (sprite_w + 10, 10, 8)]):
            y_off = dy - (phase % 3) * 2
            z_color.setAlpha(210 if idx == 0 else 150)
            x0 = origin_x + dx
            y0 = origin_y + y_off
            painter.fillRect(QRectF(x0, y0, sz, 2), z_color)
            painter.fillRect(QRectF(x0 + sz // 2 - 1, y0 + 2, 2, 2), z_color)
            painter.fillRect(QRectF(x0, y0 + 4, sz, 2), z_color)

    painter.restore()
