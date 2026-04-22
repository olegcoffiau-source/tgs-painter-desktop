"""Color utilities — ported verbatim from bot.py."""
from __future__ import annotations

import colorsys
from typing import List, Optional

from .constants import HEX_COLOR_TOKEN_RE


def normalize_hex_color(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    stripped = text.strip()
    candidate: Optional[str] = None
    for token in stripped.split():
        if token.startswith("#") and HEX_COLOR_TOKEN_RE.fullmatch(token):
            candidate = token
            break
    if candidate is None and HEX_COLOR_TOKEN_RE.fullmatch(stripped):
        candidate = stripped
    if candidate is None:
        return None
    value = candidate.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return f"#{value.upper()}"


def hex_to_rgb01(color_hex: str) -> List[float]:
    color = color_hex.lstrip("#")
    return [
        int(color[0:2], 16) / 255,
        int(color[2:4], 16) / 255,
        int(color[4:6], 16) / 255,
    ]


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def mix_rgb(left: List[float], right: List[float], factor: float) -> List[float]:
    return [
        clamp01(left[0] + (right[0] - left[0]) * factor),
        clamp01(left[1] + (right[1] - left[1]) * factor),
        clamp01(left[2] + (right[2] - left[2]) * factor),
    ]


def interpolate_palette_rgb(palette: List[List[float]], position: float) -> List[float]:
    if len(palette) == 1:
        return palette[0][:]
    position = clamp01(position)
    scaled = position * (len(palette) - 1)
    left_index = int(scaled)
    right_index = min(left_index + 1, len(palette) - 1)
    factor = scaled - left_index
    return mix_rgb(palette[left_index], palette[right_index], factor)


def remap_color_to_target(source_rgb: List[float], target_rgb: List[float]) -> List[float]:
    _, source_l, source_s = colorsys.rgb_to_hls(source_rgb[0], source_rgb[1], source_rgb[2])
    target_h, target_l, target_s = colorsys.rgb_to_hls(target_rgb[0], target_rgb[1], target_rgb[2])

    mapped_l = clamp01(source_l * 0.84 + target_l * 0.16)
    if source_l <= 0.04:
        mapped_l = max(mapped_l, target_l * 0.12)
    elif source_l >= 0.96:
        mapped_l = min(0.995, mapped_l + 0.04)

    if source_s < 0.08:
        saturation = clamp01(target_s * (0.18 + source_l * 0.24))
    else:
        saturation = clamp01(target_s * (0.42 + source_s * 0.38))

    red, green, blue = colorsys.hls_to_rgb(target_h, mapped_l, saturation)
    return [red, green, blue]


def rgb01_to_hex(rgb: List[float]) -> str:
    r = int(round(clamp01(rgb[0]) * 255))
    g = int(round(clamp01(rgb[1]) * 255))
    b = int(round(clamp01(rgb[2]) * 255))
    return f"#{r:02X}{g:02X}{b:02X}"
