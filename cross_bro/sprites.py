"""32x32 high-detail pixel-art sprites and multi-frame animations for CrossBro."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math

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
    """Crisp 32x32 integer-grid pixel canvas with clean auto-outline helper."""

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

    def ellipse(self, cx: float, cy: float, rx: float, ry: float, color: str) -> None:
        x0 = max(0, int(math.floor(cx - rx - 1)))
        x1 = min(self.w - 1, int(math.ceil(cx + rx + 1)))
        y0 = max(0, int(math.floor(cy - ry - 1)))
        y1 = min(self.h - 1, int(math.ceil(cy + ry + 1)))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                dx = (x - cx) / rx
                dy = (y - cy) / ry
                if dx * dx + dy * dy <= 1.0:
                    self.grid[y][x] = color

    def tri(self, x1: int, y1: int, x2: int, y2: int, x3: int, y3: int, color: str) -> None:
        min_x = max(0, min(x1, x2, x3))
        max_x = min(self.w - 1, max(x1, x2, x3))
        min_y = max(0, min(y1, y2, y3))
        max_y = min(self.h - 1, max(y1, y2, y3))

        def _sign(px: float, py: float, ax: int, ay: int, bx: int, by: int) -> float:
            return (px - bx) * (ay - by) - (ax - bx) * (py - by)

        for y in range(min_y, max_y + 1):
            for x in range(min_x, max_x + 1):
                d1 = _sign(x + 0.5, y + 0.5, x1, y1, x2, y2)
                d2 = _sign(x + 0.5, y + 0.5, x2, y2, x3, y3)
                d3 = _sign(x + 0.5, y + 0.5, x3, y3, x1, y1)
                has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
                has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
                if not (has_neg and has_pos):
                    self.grid[y][x] = color

    def outline(self, outline_color: str) -> None:
        """Add a crisp 1px dark contour around all filled pixels."""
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
# 32x32 Pembroke Welsh Corgi
# ---------------------------------------------------------------------------
def _draw_corgi(mood: PetMood, phase: int, look: int) -> _PixelCanvas:
    c = _PixelCanvas(32, 32)
    OUT = "#231712"
    G_DARK = "#B55D1C"
    G_MID = "#E0852E"
    G_HI = "#F5AC4E"
    G_TOP = "#FFD082"
    W_MAIN = "#FFF7EA"
    W_SHD = "#E8D7BE"
    EAR_IN = "#F5A3A6"
    EAR_DP = "#DF7C85"
    BLUSH = "#F38F96"
    TONGUE = "#F06478"
    TONGUE_HI = "#FF96A4"
    EYE = "#191210"
    SPARK = "#FFFFFF"
    COLLAR = "#D84444"
    COLLAR_D = "#A52B2B"
    BELL = "#F7CE46"
    BELL_HI = "#FFF3B0"

    # Curled sleeping loaf pose
    if mood in (PetMood.SLEEP, PetMood.OFFLINE):
        breath = 1 if (mood == PetMood.SLEEP and phase in (2, 3)) else 0
        by = 19 + breath
        # Fluffy tail curl on right
        c.ellipse(25.5, by + 4.5, 3.2, 2.3, G_MID)
        c.ellipse(26.2, by + 3.8, 1.8, 1.2, W_MAIN)
        # Curled loaf body
        c.ellipse(15.5, by + 4.5, 9.5, 5.2, G_MID)
        c.ellipse(15.5, by + 2.5, 7.6, 2.8, G_HI)
        c.ellipse(15.5, by + 7.5, 8.2, 2.0, G_DARK)
        # Soft tucked white belly & paws
        c.ellipse(12.5, by + 7.2, 4.8, 2.2, W_MAIN)
        c.rect(9, by + 8, 3, 2, W_SHD)
        c.rect(14, by + 8, 3, 2, W_SHD)
        # Resting head tilted slightly left
        hy = by - 1
        # Relaxed ears
        c.tri(6, hy - 4, 11, hy - 1, 7, hy + 2, G_MID)
        c.tri(7, hy - 2, 10, hy, 8, hy + 1, EAR_IN)
        c.tri(19, hy - 4, 15, hy - 1, 19, hy + 2, G_MID)
        c.tri(18, hy - 2, 16, hy, 18, hy + 1, EAR_IN)
        # Head dome
        c.ellipse(12.5, hy + 1.5, 6.2, 5.0, G_MID)
        c.ellipse(12.5, hy - 1.2, 4.6, 2.2, G_HI)
        # White muzzle & blaze
        c.ellipse(12.5, hy + 3.8, 5.2, 3.0, W_MAIN)
        c.rect(12, hy - 2, 2, 4, W_MAIN)
        # Closed peaceful eyes
        c.rect(8, hy + 2, 3, 1, EYE)
        c.px(9, hy + 3, EYE)
        c.rect(14, hy + 2, 3, 1, EYE)
        c.px(15, hy + 3, EYE)
        # Nose & blush
        c.rect(12, hy + 4, 2, 1, EYE)
        c.rect(7, hy + 4, 2, 1, BLUSH)
        c.rect(16, hy + 4, 2, 1, BLUSH)
        # Collar hint
        c.rect(9, hy + 6, 7, 1, COLLAR)
        c.px(12, hy + 7, BELL)
        c.outline(OUT)
        return c

    # Dynamic vertical offsets & ear / tail / paw choreography
    body_dy = 0
    head_dy = 0
    ear_l_dy = 0
    ear_r_dy = 0
    tail_dy = 0
    paw_l_dy = 0
    paw_r_dy = 0
    eyes_mode = "open"  # "open" | "blink" | "happy" | "wide"
    tongue_out = False

    if mood == PetMood.IDLE:
        if phase == 1:
            tail_dy = -1
        elif phase == 2:
            body_dy = 1
            head_dy = 1
            ear_r_dy = 1
        elif phase == 3:
            eyes_mode = "blink"
            tail_dy = -1
        elif phase == 4:
            ear_l_dy = -1
        elif phase == 5:
            tail_dy = 1
    elif mood == PetMood.WORKING:
        tongue_out = True
        if phase % 4 == 0:
            body_dy = -1
            head_dy = -1
            paw_l_dy = -2
            tail_dy = -1
        elif phase % 4 == 1:
            paw_r_dy = -1
            ear_l_dy = 1
        elif phase % 4 == 2:
            body_dy = -1
            head_dy = -1
            paw_r_dy = -2
            tail_dy = 1
        else:
            paw_l_dy = -1
            ear_r_dy = 1
    elif mood == PetMood.WAITING:
        eyes_mode = "wide"
        if phase % 2 == 0:
            body_dy = -2
            head_dy = -2
            ear_l_dy = -2
            ear_r_dy = -2
            paw_l_dy = -1
            paw_r_dy = -1
            tail_dy = -2
        else:
            ear_l_dy = -1
            ear_r_dy = -1
            tail_dy = 1
    elif mood == PetMood.DONE:
        eyes_mode = "happy"
        tongue_out = True
        if phase % 2 == 0:
            body_dy = -3
            head_dy = -3
            paw_l_dy = -2
            paw_r_dy = -2
            tail_dy = -2
        else:
            body_dy = -1
            head_dy = -1
            tail_dy = 1
    elif mood == PetMood.PAT:
        eyes_mode = "happy"
        tongue_out = True
        head_dy = 1 if (phase % 2 == 0) else 0
        ear_l_dy = 2
        ear_r_dy = 2
        tail_dy = -2 if (phase % 2 == 0) else 1

    # Tail (behind body on right side)
    ty = 22 + body_dy + tail_dy
    c.ellipse(24.5, ty, 3.0, 2.2, G_MID)
    c.ellipse(25.5, ty - 0.6, 1.6, 1.3, W_MAIN)
    c.px(23, ty + 1, G_DARK)

    # Plump Corgi loaf torso
    by = 21 + body_dy
    c.ellipse(15.5, by, 7.2, 5.2, G_MID)
    c.ellipse(15.5, by + 2.4, 6.2, 2.4, G_DARK)
    c.ellipse(15.5, by - 1.5, 5.8, 2.0, G_HI)
    # Snowy fluffy chest & belly
    c.ellipse(15.5, by + 1.0, 4.6, 4.4, W_MAIN)
    c.ellipse(15.5, by + 3.8, 4.0, 1.5, W_SHD)

    # Stubby Corgi paws
    c.ellipse(11.0, 26.8 + body_dy + paw_l_dy, 2.3, 1.8, W_MAIN)
    c.rect(10, 27 + body_dy + paw_l_dy, 3, 1, W_SHD)
    c.ellipse(20.0, 26.8 + body_dy + paw_r_dy, 2.3, 1.8, W_MAIN)
    c.rect(19, 27 + body_dy + paw_r_dy, 3, 1, W_SHD)

    # Crimson collar & gold bell
    cy_col = 17 + body_dy
    c.rect(10, cy_col, 12, 2, COLLAR)
    c.rect(10, cy_col + 1, 12, 1, COLLAR_D)
    c.rect(15, cy_col + 1, 2, 2, BELL)
    c.px(15, cy_col + 1, BELL_HI)

    # Head base
    hy = 11 + head_dy
    # Big iconic Corgi upright triangular ears
    c.tri(6, hy - 8 + ear_l_dy, 13, hy - 3, 8, hy + 1, G_MID)
    c.tri(7, hy - 7 + ear_l_dy, 11, hy - 4, 8, hy - 1, G_HI)
    c.tri(8, hy - 5 + ear_l_dy, 11, hy - 2, 9, hy, EAR_IN)
    c.px(9, hy - 2 + ear_l_dy // 2, EAR_DP)

    c.tri(25, hy - 8 + ear_r_dy, 18, hy - 3, 23, hy + 1, G_MID)
    c.tri(24, hy - 7 + ear_r_dy, 20, hy - 4, 23, hy - 1, G_HI)
    c.tri(23, hy - 5 + ear_r_dy, 20, hy - 2, 22, hy, EAR_IN)
    c.px(22, hy - 2 + ear_r_dy // 2, EAR_DP)

    # Fluffy head silhouette
    c.ellipse(15.5, hy + 0.5, 7.6, 5.8, G_MID)
    c.ellipse(15.5, hy - 2.6, 5.8, 2.4, G_HI)
    c.rect(13, hy - 4, 5, 1, G_TOP)

    # Wide creamy cheeks + forehead blaze
    c.ellipse(15.5, hy + 3.0, 6.8, 3.4, W_MAIN)
    c.ellipse(15.5, hy + 5.0, 5.4, 1.3, W_SHD)
    c.rect(14, hy - 3, 4, 5, W_MAIN)
    c.rect(15, hy - 4, 2, 2, W_MAIN)

    # Eyes (shift subtly left/right with `look`)
    lx = 11 + look
    rx = 19 + look
    ey = hy + 1
    if eyes_mode == "blink":
        c.rect(lx, ey + 1, 3, 1, EYE)
        c.rect(rx - 1, ey + 1, 3, 1, EYE)
    elif eyes_mode == "happy":
        # Joyful curved ^ ^ eyes
        c.px(lx, ey + 1, EYE)
        c.px(lx + 1, ey, EYE)
        c.px(lx + 2, ey + 1, EYE)
        c.px(rx - 1, ey + 1, EYE)
        c.px(rx, ey, EYE)
        c.px(rx + 1, ey + 1, EYE)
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

    # Rosy cheeks
    c.rect(9, hy + 3, 2, 1, BLUSH)
    c.rect(21, hy + 3, 2, 1, BLUSH)

    # Cute button nose & mouth
    nx = 15 + look
    c.rect(nx, hy + 2, 2, 2, EYE)
    c.px(nx, hy + 2, "#4A3A34")
    c.px(nx - 1, hy + 4, EYE)
    c.px(nx + 2, hy + 4, EYE)

    # Happy pink tongue
    if tongue_out:
        c.rect(nx, hy + 4, 2, 3, TONGUE)
        c.px(nx, hy + 5, TONGUE_HI)

    c.outline(OUT)
    return c


# ---------------------------------------------------------------------------
# 32x32 ISAE-SUPAERO Mascot Owl ("La Chouette")
# Aerospace cobalt-navy plumage + brass/sky-glass aviator goggles + golden eyes
# ---------------------------------------------------------------------------
def _draw_owl(mood: PetMood, phase: int, look: int) -> _PixelCanvas:
    c = _PixelCanvas(32, 32)
    OUT = "#0C1629"
    N_DARK = "#17305C"
    N_MID = "#285094"
    N_HI = "#4478C7"
    N_TOP = "#699CE5"
    W_MAIN = "#F3F6FB"
    W_SHD = "#CCD8EA"
    SPECK = "#7B96BD"
    BRASS_D = "#9A641E"
    BRASS = "#D89A3C"
    BRASS_HI = "#F8CD78"
    GLASS = "#6CE2F9"
    GLASS_D = "#3AB6D8"
    SPARK = "#FFFFFF"
    IRIS = "#F9CC3E"
    IRIS_D = "#D8961C"
    PUPIL = "#111623"
    BEAK = "#F09E24"
    BEAK_D = "#BE6E10"
    SCARF = "#DC4B54"
    SCARF_D = "#A52C36"
    TALON = "#EB9A24"

    # Sleep / offline perched owl
    if mood in (PetMood.SLEEP, PetMood.OFFLINE):
        breath = 1 if (mood == PetMood.SLEEP and phase in (2, 3)) else 0
        dy = 2 + breath
        # Tucked owl body
        c.ellipse(15.5, 20 + dy, 7.6, 6.8, N_MID)
        c.ellipse(15.5, 22 + dy, 7.0, 4.0, N_DARK)
        c.ellipse(15.5, 21 + dy, 5.2, 5.0, W_MAIN)
        for sx, sy in ((13, 19), (17, 19), (15, 21), (13, 23), (17, 23)):
            c.rect(sx, sy + dy, 2, 1, SPECK)
        # Scarf
        c.rect(10, 15 + dy, 12, 2, SCARF)
        # Head + ear tufts
        c.tri(8, 6 + dy, 12, 9 + dy, 9, 12 + dy, N_MID)
        c.tri(23, 6 + dy, 19, 9 + dy, 22, 12 + dy, N_MID)
        c.ellipse(15.5, 11 + dy, 7.2, 5.4, N_MID)
        c.ellipse(15.5, 8.5 + dy, 5.5, 2.0, N_HI)
        # Aviator goggles resting on brow
        c.rect(9, 7 + dy, 14, 3, BRASS)
        c.rect(10, 8 + dy, 4, 2, GLASS_D)
        c.rect(18, 8 + dy, 4, 2, GLASS_D)
        c.rect(14, 8 + dy, 4, 1, BRASS_D)
        # Closed sleepy facial disc
        c.ellipse(12.2, 12.8 + dy, 3.0, 2.5, W_MAIN)
        c.ellipse(18.8, 12.8 + dy, 3.0, 2.5, W_MAIN)
        c.rect(10, 13 + dy, 4, 1, PUPIL)
        c.rect(18, 13 + dy, 4, 1, PUPIL)
        c.rect(15, 13 + dy, 2, 2, BEAK)
        # Talons
        c.rect(11, 26 + dy, 3, 2, TALON)
        c.rect(18, 26 + dy, 3, 2, TALON)
        c.outline(OUT)
        return c

    body_dy = 0
    wing_mode = "tucked"  # "tucked" | "flap_up" | "flap_mid" | "flap_down" | "wave"
    eyes_mode = "open"
    scarf_wave = 0

    if mood == PetMood.IDLE:
        if phase == 2:
            body_dy = 1
        elif phase == 3:
            eyes_mode = "blink"
        elif phase == 5:
            scarf_wave = 1
    elif mood == PetMood.WORKING:
        cycle = phase % 4
        if cycle == 0:
            body_dy = -2
            wing_mode = "flap_up"
            scarf_wave = -1
        elif cycle == 1:
            body_dy = -1
            wing_mode = "flap_mid"
            scarf_wave = 0
        elif cycle == 2:
            body_dy = 0
            wing_mode = "flap_down"
            scarf_wave = 1
        else:
            body_dy = -1
            wing_mode = "flap_mid"
            scarf_wave = 0
    elif mood == PetMood.WAITING:
        eyes_mode = "wide"
        if phase % 2 == 0:
            body_dy = -2
            wing_mode = "wave"
            scarf_wave = -1
        else:
            body_dy = 0
            wing_mode = "flap_mid"
            scarf_wave = 1
    elif mood == PetMood.DONE:
        eyes_mode = "happy"
        if phase % 2 == 0:
            body_dy = -3
            wing_mode = "flap_up"
            scarf_wave = -1
        else:
            body_dy = -1
            wing_mode = "flap_down"
            scarf_wave = 1
    elif mood == PetMood.PAT:
        eyes_mode = "happy"
        body_dy = 1 if (phase % 2 == 0) else 0
        wing_mode = "flap_down" if (phase % 2 == 0) else "tucked"
        scarf_wave = 1

    by = 20 + body_dy

    # Articulated wings (drawn behind torso edges for clean layering)
    if wing_mode == "flap_up":
        c.tri(2, by - 7, 10, by - 3, 8, by + 2, N_MID)
        c.tri(3, by - 6, 9, by - 3, 7, by - 1, N_HI)
        c.tri(29, by - 7, 21, by - 3, 23, by + 2, N_MID)
        c.tri(28, by - 6, 22, by - 3, 24, by - 1, N_HI)
    elif wing_mode == "flap_mid":
        c.tri(2, by - 1, 10, by - 3, 9, by + 3, N_MID)
        c.tri(4, by - 1, 9, by - 2, 8, by + 1, N_HI)
        c.tri(29, by - 1, 21, by - 3, 22, by + 3, N_MID)
        c.tri(27, by - 1, 22, by - 2, 23, by + 1, N_HI)
    elif wing_mode == "flap_down":
        c.tri(3, by + 4, 10, by - 2, 9, by + 5, N_MID)
        c.tri(5, by + 3, 9, by, 8, by + 4, N_DARK)
        c.tri(28, by + 4, 21, by - 2, 22, by + 5, N_MID)
        c.tri(26, by + 3, 22, by, 23, by + 4, N_DARK)
    elif wing_mode == "wave":
        c.tri(2, by - 8, 10, by - 4, 9, by + 1, N_HI)
        c.tri(29, by - 8, 21, by - 4, 22, by + 1, N_HI)
    else:
        c.ellipse(8.2, by + 1.0, 2.4, 4.8, N_DARK)
        c.ellipse(8.5, by, 1.5, 3.2, N_HI)
        c.ellipse(22.8, by + 1.0, 2.4, 4.8, N_DARK)
        c.ellipse(22.5, by, 1.5, 3.2, N_HI)

    # Torso & speckled ivory belly
    c.ellipse(15.5, by + 0.5, 7.2, 6.4, N_MID)
    c.ellipse(15.5, by + 3.4, 6.4, 3.2, N_DARK)
    c.ellipse(15.5, by + 1.4, 5.2, 4.8, W_MAIN)
    c.ellipse(15.5, by + 4.8, 4.2, 1.4, W_SHD)
    # Feather chevrons on belly
    for sx, sy in ((13, by - 1), (17, by - 1), (15, by + 1), (12, by + 3), (18, by + 3), (15, by + 4)):
        c.rect(sx, sy, 2, 1, SPECK)

    # Golden talons
    c.rect(11, by + 6, 3, 2, TALON)
    c.px(12, by + 7, BEAK_D)
    c.rect(18, by + 6, 3, 2, TALON)
    c.px(19, by + 7, BEAK_D)

    # Aerospace crimson scarf + fluttering tail on right
    c.rect(10, by - 5, 12, 2, SCARF)
    c.rect(10, by - 4, 12, 1, SCARF_D)
    c.rect(21, by - 4 + scarf_wave, 4, 2, SCARF)
    c.px(24, by - 3 + scarf_wave, SCARF_D)

    # Head & iconic feathered ear tufts
    hy = 10 + body_dy
    c.tri(7, hy - 6, 12, hy - 2, 8, hy + 1, N_MID)
    c.tri(8, hy - 5, 11, hy - 3, 9, hy - 1, N_HI)
    c.tri(24, hy - 6, 19, hy - 2, 23, hy + 1, N_MID)
    c.tri(23, hy - 5, 20, hy - 3, 22, hy - 1, N_HI)

    c.ellipse(15.5, hy + 0.5, 7.6, 5.8, N_MID)
    c.ellipse(15.5, hy - 2.6, 5.8, 2.2, N_HI)
    c.rect(13, hy - 4, 6, 1, N_TOP)

    # Signature ISAE-SUPAERO brass & sky-glass aviator goggles on brow!
    gy = hy - 4
    c.rect(9, gy, 14, 4, BRASS)
    c.rect(9, gy, 14, 1, BRASS_HI)
    c.rect(14, gy + 1, 4, 2, BRASS_D)
    # Left lens
    c.rect(10, gy + 1, 4, 2, GLASS)
    c.px(13, gy + 2, GLASS_D)
    c.px(10, gy + 1, SPARK)
    # Right lens
    c.rect(18, gy + 1, 4, 2, GLASS)
    c.px(21, gy + 2, GLASS_D)
    c.px(18, gy + 1, SPARK)
    # Dark brow separation line between goggles and eyes
    c.rect(9, gy + 4, 14, 1, N_DARK)

    # Heart-shaped ivory facial disc
    c.ellipse(12.2, hy + 2.6, 3.4, 2.9, W_MAIN)
    c.ellipse(18.8, hy + 2.6, 3.4, 2.9, W_MAIN)
    c.rect(13, hy + 3, 6, 2, W_MAIN)

    # Large expressive golden owl eyes (track mouse horizontally via `look`)
    ey = hy + 2
    if eyes_mode == "blink":
        c.rect(10, ey + 1, 4, 1, PUPIL)
        c.rect(18, ey + 1, 4, 1, PUPIL)
    elif eyes_mode == "happy":
        c.px(10, ey + 1, PUPIL)
        c.rect(11, ey, 2, 1, PUPIL)
        c.px(13, ey + 1, PUPIL)
        c.px(18, ey + 1, PUPIL)
        c.rect(19, ey, 2, 1, PUPIL)
        c.px(21, ey + 1, PUPIL)
    else:
        # Left golden iris
        c.rect(10, ey - 1, 4, 3, IRIS)
        c.px(10, ey + 1, IRIS_D)
        # Right golden iris
        c.rect(18, ey - 1, 4, 3, IRIS)
        c.px(21, ey + 1, IRIS_D)
        # Pupils shifted by look (-1, 0, +1)
        pl = max(10, min(12, 11 + look))
        pr = max(18, min(20, 19 + look))
        p_h = 3 if eyes_mode == "wide" else 2
        c.rect(pl, ey - (1 if eyes_mode == "wide" else 0), 2, p_h, PUPIL)
        c.px(pl, ey - (1 if eyes_mode == "wide" else 0), SPARK)
        c.rect(pr, ey - (1 if eyes_mode == "wide" else 0), 2, p_h, PUPIL)
        c.px(pr, ey - (1 if eyes_mode == "wide" else 0), SPARK)

    # Sharp golden diamond beak centered below eyes
    c.rect(15, hy + 3, 2, 2, BEAK)
    c.px(15, hy + 5, BEAK_D)
    c.px(16, hy + 5, BEAK_D)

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
        # 6-phase calm idle cadence with periodic blink & subtle ear/tail micro-motion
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
        # Floating pink pixel hearts!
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
