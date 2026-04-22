"""Bot constants preserved verbatim."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple


import sys as _sys


def _resolve_base_dir() -> Path:
    if getattr(_sys, "frozen", False):
        # PyInstaller onefile extracts to a temp dir referenced by _MEIPASS.
        meipass = getattr(_sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(_sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


BASE_DIR = _resolve_base_dir()
FONTS_DIR = BASE_DIR / "fonts"

DEFAULT_COLOR = "#FFFFFF"
DEFAULT_GRADIENT = "sunset"
DEFAULT_GRADIENT_ANIMATED = 0
MAX_CUSTOM_EMOJI_TGS_BYTES = 64000

HEX_COLOR_TOKEN_RE = re.compile(r"(?i)^#?(?:[0-9a-f]{6}|[0-9a-f]{3})$")
PACK_LINK_RE = re.compile(
    r"(?i)(?:https?://)?t\.me/(?:(?:addstickers)|(?:addemoji))/(?P<name>[A-Za-z0-9_]+)"
)
PACK_NAME_RE = re.compile(r"^[A-Za-z0-9_]{1,64}$")
SAFE_SLUG_RE = re.compile(r"[^a-z0-9_]+")
TEXT_NODE_RE = re.compile(r"(?i)\btext(?:group| shape)?\b")
FEATURE_NODE_RE = re.compile(
    r"(?i)\b(eyes?|lips?|mouth|nose|brows?|eyebrows?|lashes?|pupil|pupils|iris|blush|cheek|cheeks|"
    r"глаз|глаза|губ|губы|рот|нос|бров|ресниц|щёк|щек|румян)\b"
)

TEXT_PACK_BLACKHOLE = "blackhole"
TEXT_PACK_COLOR = "color"

TEXT_PACKS: Dict[str, Dict[str, Any]] = {
    TEXT_PACK_BLACKHOLE: {
        "title_ru": 'Пак "Черная Дыра"',
        "title_en": 'Pack "Black Hole"',
        "set_name": "main_by_emojicreationbot",
        "example_url": "https://t.me/addemoji/main_by_emojicreationbot",
        "font_weight": 800,
        "font_candidates": [
            str(FONTS_DIR / "Montserrat-SemiBold.ttf"),
            str(FONTS_DIR / "Montserrat-Bold.ttf"),
            str(FONTS_DIR / "Montserrat-ExtraBold.ttf"),
            str(FONTS_DIR / "Montserrat[wght].ttf"),
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\ARLRDBD.TTF",
            r"C:\Windows\Fonts\seguisb.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        ],
    },
    TEXT_PACK_COLOR: {
        "title_ru": 'Пак "Цветной"',
        "title_en": 'Pack "Color"',
        "set_name": "main2_by_emojimakers_bot",
        "example_url": "https://t.me/addemoji/main2_by_emojimakers_bot",
        "font_weight": 800,
        "font_candidates": [
            str(FONTS_DIR / "Montserrat-SemiBold.ttf"),
            str(FONTS_DIR / "Montserrat-Bold.ttf"),
            str(FONTS_DIR / "Montserrat-ExtraBold.ttf"),
            str(FONTS_DIR / "Montserrat[wght].ttf"),
            r"C:\Windows\Fonts\bahnschrift.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\seguisb.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        ],
    },
}

PACK_LIMITS = {
    "regular": 120,
    "mask": 120,
    "custom_emoji": 200,
}

PRESET_COLORS: List[Tuple[str, str]] = [
    ("Красный", "#FF3B30"),
    ("Фиолетовый", "#AF52DE"),
    ("Голубой", "#64D2FF"),
    ("Синий", "#0A84FF"),
    ("Чёрный", "#111111"),
    ("Белый", "#FFFFFF"),
    ("Зелёный", "#34C759"),
    ("Жёлтый", "#FFD60A"),
    ("Оранжевый", "#FF9F0A"),
    ("Розовый", "#FF2D55"),
]

GRADIENT_PRESETS: List[Tuple[str, str, Tuple[str, str, str]]] = [
    ("sunset", "Закат", ("#FF7A18", "#FF3D77", "#7A5CFF")),
    ("ocean", "Океан", ("#00C6FF", "#0072FF", "#001B6B")),
    ("aurora", "Аврора", ("#00F5A0", "#00D9F5", "#7B61FF")),
    ("berry", "Ягоды", ("#FF4D6D", "#C9184A", "#5A189A")),
    ("gold", "Золото", ("#FFF2B2", "#F5C451", "#B7791F")),
    ("neon", "Неон", ("#7DFFB3", "#38BDF8", "#D946EF")),
]
GRADIENT_PRESET_MAP: Dict[str, Tuple[str, str, Tuple[str, str, str]]] = {
    item[0]: item for item in GRADIENT_PRESETS
}
