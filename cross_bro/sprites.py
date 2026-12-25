"""Hand-crafted crisp pixel-art sprites for Corgi and ISAE-SUPAERO Owl."""
from __future__ import annotations

from dataclasses import dataclass
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QColor, QImage, QPainter, QPixmap

from .models import PetMood


@dataclass(frozen=True)
class PetSpec:
    key: str
    display_name: str
    subtitle: str
    palette: dict[str, str]
    frames: dict[str, list[list[str]]]


# ---------------------------------------------------------------------------
# Pet 1: Pembroke Welsh Corgi (18x18 pixel grid)
# ---------------------------------------------------------------------------
CORGI_PALETTE: dict[str, str] = {
    "O": "#241914",  # dark espresso outline
    "G": "#DF862F",  # warm ginger coat
    "L": "#F4A94C",  # sunlit ginger highlight
    "D": "#B5601E",  # ginger shade
    "W": "#FFF6E8",  # creamy white fur
    "C": "#E8D7BE",  # cream fur shadow
    "P": "#F5A6A6",  # soft inner ear pink
    "B": "#F28D92",  # rosy cheek / blush
    "T": "#F26B7A",  # happy pink tongue
    "K": "#1A1412",  # eyes & nose
    "S": "#FFFFFF",  # eye sparkle
    "R": "#D94A4A",  # collar red
    "Y": "#F5CB4C",  # collar gold bell
}

CORGI_IDLE_1 = [
    "....OO......OO....",
    "...OGO......OGO...",
    "...OPGO....OGPO...",
    "..OGPPGOOOOGPPGO..",
    "..OGGGLGGGGGLGGO..",
    "..OGGGGGWWGGGGGO..",
    "..OGGGWWWWWWGGGO..",
    "..OGWKSWWWWKSWGO..",
    "..OGBWWWKKWWWBGO..",
    "...OWWWWWWWWWWO...",
    "...OORRRRRRRROO...",
    "..OGGGWWYYWWGGGO..",
    "..OGGGWWWWWWGGGOO.",
    "..OGGDWWWWWWGGGLGO",
    "..OGGDWWWWWWGGGDO.",
    "...OOCWWCCWWCCOO..",
    "...OWWO....OWWO...",
    "....OO......OO....",
]

CORGI_IDLE_2 = [
    "....OO......OO....",
    "...OGO......OGO...",
    "...OPGO....OGPO...",
    "..OGPPGOOOOGPPGO..",
    "..OGGGLGGGGGLGGO..",
    "..OGGGGGWWGGGGGO..",
    "..OGGGWWWWWWGGGO..",
    "..OGWKSWWWWKSWGO..",
    "..OGBWWWKKWWWBGO..",
    "...OWWWWWWWWWWO...",
    "...OORRRRRRRROO...",
    "..OGGGWWYYWWGGGO..",
    "..OGGGWWWWWWGGGO..",
    "..OGGDWWWWWWGGGOO.",
    "..OGGDWWWWWWGGGLGO",
    "...OOCWWCCWWCCOO..",
    "...OWWO....OWWO...",
    "....OO......OO....",
]

CORGI_BLINK = [
    "....OO......OO....",
    "...OGO......OGO...",
    "...OPGO....OGPO...",
    "..OGPPGOOOOGPPGO..",
    "..OGGGLGGGGGLGGO..",
    "..OGGGGGWWGGGGGO..",
    "..OGGGWWWWWWGGGO..",
    "..OGWKKWWWWKKWGO..",
    "..OGBWWWKKWWWBGO..",
    "...OWWWWWWWWWWO...",
    "...OORRRRRRRROO...",
    "..OGGGWWYYWWGGGO..",
    "..OGGGWWWWWWGGGOO.",
    "..OGGDWWWWWWGGGLGO",
    "..OGGDWWWWWWGGGDO.",
    "...OOCWWCCWWCCOO..",
    "...OWWO....OWWO...",
    "....OO......OO....",
]

CORGI_WORK_1 = [
    "...OO........OO...",
    "..OGGO......OGGO..",
    "..OGPGOOOOOOGPGO..",
    "..OGGGLGGGGGLGGO..",
    "..OGGGGGWWGGGGGO..",
    "..OGGGWWWWWWGGGO..",
    "..OGWKSWWWWKSWGO..",
    "..OGBWWWKKWWWBGO..",
    "...OWWWWTTWWWWO...",
    "...OORRRRRRRROO...",
    "..OGGGWWYYWWGGGOO.",
    "..OGGGWWWWWWGGGLGO",
    "..OGGDWWWWWWGGGDO.",
    "...OOCWWCCWWCCOO..",
    "..OWWO......OWWO..",
    "...OO........OO...",
    "..................",
    "..................",
]

CORGI_WORK_2 = [
    "....OO......OO....",
    "...OGO......OGO...",
    "...OPGO....OGPO...",
    "..OGPPGOOOOGPPGO..",
    "..OGGGLGGGGGLGGO..",
    "..OGGGGGWWGGGGGO..",
    "..OGGGWWWWWWGGGO..",
    "..OGWKSWWWWKSWGO..",
    "..OGBWWWKKWWWBGO..",
    "...OWWWWTTWWWWO...",
    "...OORRRRRRRROO...",
    "..OGGGWWYYWWGGGO..",
    "..OGGGWWWWWWGGGOO.",
    "..OGGDWWWWWWGGGLGO",
    "...OOCWWCCWWCCOO..",
    "....OWWO..OWWO....",
    ".....OO....OO.....",
    "..................",
]

CORGI_WAIT_1 = [
    "...OO........OO...",
    "..OGGO......OGGO..",
    "..OPGO......OGPO..",
    "..OGPGOOOOOOGPGO..",
    "..OGGGLGGGGGLGGO..",
    "..OGGGGGWWGGGGGO..",
    "..OGGGWWWWWWGGGO..",
    "..OGWKSWWWWKSWGO..",
    "..OGBWWWKKWWWBGO..",
    "...OWWWWWWWWWWO...",
    "...OORRRRRRRROO...",
    "..OGGGWWYYWWGGGO..",
    "..OGGGWWWWWWGGGOO.",
    "..OGGDWWWWWWGGGLGO",
    "...OOCWWCCWWCCOO..",
    "..OWWO......OWWO..",
    "...OO........OO...",
    "..................",
]

CORGI_WAIT_2 = [
    "....OO......OO....",
    "...OGGO....OGGO...",
    "...OPGO....OGPO...",
    "..OGPGOOOOOOGPGO..",
    "..OGGGLGGGGGLGGO..",
    "..OGGGGGWWGGGGGO..",
    "..OGGGWWWWWWGGGO..",
    "..OGWKSWWWWKSWGO..",
    "..OGBWWWKKWWWBGO..",
    "...OWWWWWWWWWWO...",
    "...OORRRRRRRROO...",
    "..OGGGWWYYWWGGGOO.",
    "..OGGGWWWWWWGGGLGO",
    "..OGGDWWWWWWGGGDO.",
    "...OOCWWCCWWCCOO..",
    "...OWWO....OWWO...",
    "....OO......OO....",
    "..................",
]

CORGI_DONE_1 = [
    "...OO........OO...",
    "..OGGO......OGGO..",
    "..OGPGOOOOOOGPGO..",
    "..OGGGLGGGGGLGGO..",
    "..OGGGGGWWGGGGGO..",
    "..OGGGWWWWWWGGGO..",
    "..OGWKKWWWWKKWGO..",
    "..OGBWWWKKWWWBGO..",
    "...OWWWWTTWWWWO...",
    "...OORRRRRRRROO...",
    "..OGGGWWYYWWGGGOO.",
    "..OGGGWWWWWWGGGLGO",
    "...OOCWWCCWWCCOO..",
    "..OWWO......OWWO..",
    "...OO........OO...",
    "..................",
    "..................",
    "..................",
]

CORGI_SLEEP_1 = [
    "..................",
    "..................",
    "..................",
    "..................",
    "..................",
    "....OO......OO....",
    "...OGGO....OGGO...",
    "..OGPGOOOOOOGPGO..",
    "..OGGGLGGGGGLGGO..",
    "..OGGGWWWWWWGGGOO.",
    "..OGWKKWWWWKKWGGLGO",
    "..OGBWWWKKWWWBGGDO",
    "..OGGGWWWWWWGGGO..",
    ".OGGGDWWWWWWGGGDO.",
    ".OGGGDWWWWWWGGGDO.",
    "..OOWWCCCCCCWWOO..",
    "...OOOOOOOOOOOO...",
    "..................",
]

CORGI_SLEEP_2 = [
    "..................",
    "..................",
    "..................",
    "..................",
    "..................",
    "..................",
    "....OO......OO....",
    "...OGGO....OGGO...",
    "..OGPGOOOOOOGPGO..",
    "..OGGGLGGGGGLGGO..",
    "..OGGGWWWWWWGGGOO.",
    "..OGWKKWWWWKKWGGLGO",
    "..OGBWWWKKWWWBGGDO",
    ".OGGGDWWWWWWGGGDO.",
    ".OGGGDWWWWWWGGGDO.",
    "..OOWWCCCCCCWWOO..",
    "...OOOOOOOOOOOO...",
    "..................",
]


# ---------------------------------------------------------------------------
# Pet 2: ISAE-SUPAERO Mascot Owl — "La Chouette" (18x18 pixel grid)
# Aerospace cobalt-navy plumage + brass/sky-glass aviator goggles + amber eyes
# ---------------------------------------------------------------------------
OWL_PALETTE: dict[str, str] = {
    "O": "#0E1A2E",  # deep midnight outline
    "N": "#264E8F",  # ISAE-SUPAERO cobalt-navy primary plumage
    "M": "#4678C4",  # aerospace royal-blue feather highlight
    "D": "#183362",  # wing shadow
    "W": "#F2F5FA",  # crisp ivory facial disc & belly
    "E": "#C5D4E8",  # soft slate-blue belly feather speckles
    "A": "#D4963F",  # brass aviator goggle frame
    "C": "#7EE8FA",  # cockpit sky-glass goggle lens
    "S": "#FFFFFF",  # specular highlight
    "Y": "#F7C53B",  # wise golden-amber owl iris
    "K": "#111622",  # pupil
    "B": "#EE9B24",  # warm golden beak & talons
    "R": "#E05259",  # aerospace scarf accent
}

OWL_IDLE_1 = [
    "..OO..........OO..",
    "..OMO..OOOO..OMO..",
    "..OMMOOAAAAOOMMO..",
    "..OMACSAOOASCAMO..",
    "..OMACCAOOACCAMO..",
    "..ONMMOOOOOOMMNO..",
    "..ONWYYWNNWYYWNO..",
    "..ONWYKWNWWKYWNO..",
    "..ONWYYWBBWYYWNO..",
    "..ONWWWWBBWWWWNO..",
    "..OORRRRRRRRRROO..",
    ".ONMDWWWEWEWWDNMO.",
    ".ONNDWWEWEWEWWDNO.",
    ".ONMDWWWEWEWWDNMO.",
    "..ONDWWEWEWEWWDNO.",
    "...OODWWWWWWDDO...",
    "....OBB....BBO....",
    "....OO......OO....",
]

OWL_IDLE_2 = [
    "..OO..........OO..",
    "..OMO..OOOO..OMO..",
    "..OMMOOAAAAOOMMO..",
    "..OMACSAOOASCAMO..",
    "..OMACCAOOACCAMO..",
    "..ONMMOOOOOOMMNO..",
    "..ONWYYWNNWYYWNO..",
    "..ONWYKWNWWKYWNO..",
    "..ONWYYWBBWYYWNO..",
    "..ONWWWWBBWWWWNO..",
    "..OORRRRRRRRRROO..",
    ".ONNDWWWEWEWWWDNO.",
    ".ONMDWWEWEWEWWDMO.",
    ".ONNDWWWEWEWWWDNO.",
    "..ONDWWEWEWEWWDNO.",
    "...OODWWWWWWDDO...",
    "....OBB....BBO....",
    "....OO......OO....",
]

OWL_BLINK = [
    "..OO..........OO..",
    "..OMO..OOOO..OMO..",
    "..OMMOOAAAAOOMMO..",
    "..OMACSAOOASCAMO..",
    "..OMACCAOOACCAMO..",
    "..ONMMOOOOOOMMNO..",
    "..ONWWWNWWWNWWNO..",
    "..ONWKKWWWWKKWNO..",
    "..ONWWWWBBWWWWNO..",
    "..ONWWWWBBWWWWNO..",
    "..OORRRRRRRRRROO..",
    ".ONMDWWWEWEWWDNMO.",
    ".ONNDWWEWEWEWWDNO.",
    ".ONMDWWWEWEWWDNMO.",
    "..ONDWWEWEWEWWDNO.",
    "...OODWWWWWWDDO...",
    "....OBB....BBO....",
    "....OO......OO....",
]

OWL_WORK_1 = [
    "..OO..........OO..",
    "..OMO..OOOO..OMO..",
    "..OMMOOAAAAOOMMO..",
    "..OMACSAOOASCAMO..",
    "..OMACCAOOACCAMO..",
    "..ONMMOOOOOOMMNO..",
    "..ONWYYWNNWYYWNO..",
    "..ONWYKWNWWKYWNO..",
    "..ONWYYWBBWYYWNO..",
    ".OONWWWWBBWWWWNOO.",
    "OMMOORRRRRRRROOMMO",
    "OMNDWWWEWEWEWWWDNO",
    ".OODWWEWEWEWEWDDO.",
    "..ONDWWWEWEWWWDNO.",
    "...OODWWWWWWDDO...",
    "....OBB....BBO....",
    "..................",
    "..................",
]

OWL_WORK_2 = [
    "..................",
    "..OO..........OO..",
    "..OMO..OOOO..OMO..",
    "..OMMOOAAAAOOMMO..",
    "..OMACSAOOASCAMO..",
    "..OMACCAOOACCAMO..",
    "..ONMMOOOOOOMMNO..",
    "..ONWYYWNNWYYWNO..",
    "..ONWYKWNWWKYWNO..",
    "..ONWYYWBBWYYWNO..",
    "..OORRRRRRRRRROO..",
    "OMNDWWWEWEWEWWWDNO",
    "OMMDWWEWEWEWEWDMMO",
    ".OONDWWWEWEWWWDNOO",
    "...OODWWWWWWDDO...",
    "....OBB....BBO....",
    ".....OO....OO.....",
    "..................",
]

OWL_WAIT_1 = [
    ".OO............OO.",
    ".OMMO..OOOO..OMMO.",
    "..OMMOOAAAAOOMMO..",
    "..OMACSAOOASCAMO..",
    "..OMACCAOOACCAMO..",
    "..ONMMOOOOOOMMNO..",
    "..ONWYSWNNWSYWNO..",
    "..ONWYKWNWWKYWNO..",
    "..ONWYYWBBWYYWNO..",
    "OOONWWWWBBWWWWNOOO",
    "OMMOORRRRRRRROOMMO",
    ".OMNDWWEWEWEWWDNO.",
    "..ONDWWWEWEWWWDNO.",
    "...OODWWWWWWDDO...",
    "....OBB....BBO....",
    "....OO......OO....",
    "..................",
    "..................",
]

OWL_WAIT_2 = [
    "..OO..........OO..",
    "..OMO..OOOO..OMO..",
    "..OMMOOAAAAOOMMO..",
    "..OMACSAOOASCAMO..",
    "..OMACCAOOACCAMO..",
    "..ONMMOOOOOOMMNO..",
    "..ONWYSWNNWSYWNO..",
    "..ONWYKWNWWKYWNO..",
    "..ONWYYWBBWYYWNO..",
    "..ONWWWWBBWWWWNO..",
    ".OMOORRRRRRRROOMO.",
    ".OMNDWWWEWEWWWDNO.",
    "..ONDWWEWEWEWWDNO.",
    "...OODWWWWWWDDO...",
    "....OBB....BBO....",
    "....OO......OO....",
    "..................",
    "..................",
]

OWL_DONE_1 = [
    "..OO..........OO..",
    "..OMO..OOOO..OMO..",
    "..OMMOOAAAAOOMMO..",
    "..OMACSAOOASCAMO..",
    "..OMACCAOOACCAMO..",
    "..ONMMOOOOOOMMNO..",
    "..ONWWWNWWWNWWNO..",
    "..ONWKKWWWWKKWNO..",
    "OOONWWWWBBWWWWNOOO",
    "OMMOORRRRRRRROOMMO",
    ".OMNDWWEWEWEWWDNO.",
    "..ONDWWWEWEWWWDNO.",
    "...OODWWWWWWDDO...",
    "....OBB....BBO....",
    "..................",
    "..................",
    "..................",
    "..................",
]

OWL_SLEEP_1 = [
    "..................",
    "..................",
    "..OO..........OO..",
    "..OMO..OOOO..OMO..",
    "..OMMOOAAAAOOMMO..",
    "..OMACCAOOACCAMO..",
    "..ONMMOOOOOOMMNO..",
    "..ONWWWNWWWNWWNO..",
    "..ONWKKWWWWKKWNO..",
    "..ONWWWWBBWWWWNO..",
    "..OORRRRRRRRRROO..",
    ".ONMDWWWEWEWWDNMO.",
    ".ONNDWWEWEWEWWDNO.",
    ".ONMDWWWEWEWWDNMO.",
    "..ONDWWEWEWEWWDNO.",
    "...OODWWWWWWDDO...",
    "....OBB....BBO....",
    "....OO......OO....",
]

OWL_SLEEP_2 = [
    "..................",
    "..................",
    "..................",
    "..OO..........OO..",
    "..OMO..OOOO..OMO..",
    "..OMMOOAAAAOOMMO..",
    "..OMACCAOOACCAMO..",
    "..ONMMOOOOOOMMNO..",
    "..ONWWWNWWWNWWNO..",
    "..ONWKKWWWWKKWNO..",
    "..ONWWWWBBWWWWNO..",
    "..OORRRRRRRRRROO..",
    ".ONMDWWWEWEWWDNMO.",
    ".ONNDWWEWEWEWWDNO.",
    "..ONDWWEWEWEWWDNO.",
    "...OODWWWWWWDDO...",
    "....OBB....BBO....",
    "....OO......OO....",
]


PETS: dict[str, PetSpec] = {
    "corgi": PetSpec(
        key="corgi",
        display_name="柯基",
        subtitle="短腿精力小助手",
        palette=CORGI_PALETTE,
        frames={
            "idle": [CORGI_IDLE_1, CORGI_IDLE_2, CORGI_IDLE_1, CORGI_BLINK],
            "sleep": [CORGI_SLEEP_1, CORGI_SLEEP_2],
            "working": [CORGI_WORK_1, CORGI_WORK_2],
            "waiting": [CORGI_WAIT_1, CORGI_WAIT_2],
            "done": [CORGI_DONE_1, CORGI_IDLE_1],
            "offline": [CORGI_SLEEP_1],
        },
    ),
    "owl": PetSpec(
        key="owl",
        display_name="SUPAERO 猫头鹰",
        subtitle="ISAE-SUPAERO La Chouette",
        palette=OWL_PALETTE,
        frames={
            "idle": [OWL_IDLE_1, OWL_IDLE_2, OWL_IDLE_1, OWL_BLINK],
            "sleep": [OWL_SLEEP_1, OWL_SLEEP_2],
            "working": [OWL_WORK_1, OWL_WORK_2],
            "waiting": [OWL_WAIT_1, OWL_WAIT_2],
            "done": [OWL_DONE_1, OWL_IDLE_1],
            "offline": [OWL_SLEEP_1],
        },
    ),
}


def get_pet_spec(pet_key: str) -> PetSpec:
    return PETS.get(pet_key, PETS["corgi"])


def render_grid_pixmap(
    grid: list[str],
    palette: dict[str, str],
    scale: int = 4,
    dimmed: bool = False,
) -> QPixmap:
    rows = len(grid)
    cols = max(len(r) for r in grid) if rows else 0
    img = QImage(cols * scale, rows * scale, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    painter = QPainter(img)
    painter.setPen(Qt.NoPen)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == "." or ch == " ":
                continue
            hex_color = palette.get(ch)
            if not hex_color:
                continue
            color = QColor(hex_color)
            if dimmed:
                color.setAlpha(155)
            painter.fillRect(x * scale, y * scale, scale, scale, color)
    painter.end()
    return QPixmap.fromImage(img)


def get_frame_pixmap(pet_key: str, mood: PetMood, tick: int, scale: int = 4) -> QPixmap:
    spec = get_pet_spec(pet_key)
    key = mood.value
    seq = spec.frames.get(key) or spec.frames["idle"]
    if mood == PetMood.IDLE:
        # Mostly open eyes, occasional blink + tail wag
        idx = 3 if (tick % 14 == 13) else (1 if (tick % 6 in (2, 3)) else 0)
    elif mood == PetMood.SLEEP:
        idx = (tick // 4) % len(seq)
    elif mood == PetMood.WORKING:
        idx = tick % len(seq)
    elif mood == PetMood.WAITING:
        idx = tick % len(seq)
    elif mood == PetMood.DONE:
        idx = tick % len(seq)
    else:
        idx = 0
    return render_grid_pixmap(seq[idx], spec.palette, scale=scale, dimmed=(mood == PetMood.OFFLINE))


def draw_pixel_particles(
    painter: QPainter,
    mood: PetMood,
    tick: int,
    origin_x: float,
    origin_y: float,
    sprite_w: float,
    sprite_h: float,
) -> None:
    """Draw crisp pixel accents (zZz, code sparks, ! alert sign, stars) around the pet."""
    painter.save()
    painter.setPen(Qt.NoPen)

    if mood == PetMood.WORKING:
        # Floating cyan & gold pixel sparks
        phase = tick % 4
        sparks = [
            (origin_x - 10, origin_y + 14 - phase * 2, "#4FD1C5"),
            (origin_x + sprite_w + 5, origin_y + 20 - ((phase + 2) % 4) * 2, "#F6AD55"),
            (origin_x + sprite_w + 10, origin_y + 8 + (phase % 2) * 3, "#7AA2F7"),
        ]
        for sx, sy, col in sparks:
            painter.fillRect(QRectF(sx, sy, 4, 4), QColor(col))
            painter.fillRect(QRectF(sx + 4, sy - 4, 3, 3), QColor(col).lighter(125))

    elif mood == PetMood.WAITING:
        # Crisp amber pixel "!" alert sign on the left side (cleanly separated from top-right unread badge)
        bob = -3 if (tick % 2 == 0) else 0
        bx = origin_x - 18
        by = origin_y + 10 + bob
        painter.fillRect(QRectF(bx - 2, by - 2, 14, 24), QColor("#151923"))
        painter.fillRect(QRectF(bx, by, 10, 20), QColor("#F5A623"))
        painter.fillRect(QRectF(bx + 3, by + 3, 4, 9), QColor("#151923"))
        painter.fillRect(QRectF(bx + 3, by + 14, 4, 4), QColor("#151923"))

    elif mood == PetMood.DONE:
        # Mint & gold celebratory pixel stars cleanly flanking the pet (no overlap with bubble tip or badge)
        bob = -3 if (tick % 2 == 0) else 1
        stars = [
            (origin_x - 14, origin_y + 10 + bob, "#38D39F"),
            (origin_x - 8, origin_y + 34 - bob, "#7EE3F7"),
            (origin_x + sprite_w + 8, origin_y + 26 - bob, "#F5CB4C"),
        ]
        for sx, sy, col in stars:
            c = QColor(col)
            painter.fillRect(QRectF(sx + 3, sy, 3, 9), c)
            painter.fillRect(QRectF(sx, sy + 3, 9, 3), c)

    elif mood == PetMood.SLEEP:
        # Gentle rising pixel "z" shapes
        phase = tick % 6
        z_color = QColor("#A0AEC0")
        for idx, (dx, dy, sz) in enumerate([(sprite_w + 2, 16, 6), (sprite_w + 10, 4, 8)]):
            y_off = dy - (phase % 3) * 2
            alpha = 210 if idx == 0 else 150
            z_color.setAlpha(alpha)
            x0 = origin_x + dx
            y0 = origin_y + y_off
            painter.fillRect(QRectF(x0, y0, sz, 2), z_color)
            painter.fillRect(QRectF(x0 + sz // 2 - 1, y0 + 2, 2, 2), z_color)
            painter.fillRect(QRectF(x0, y0 + 4, sz, 2), z_color)

    painter.restore()
