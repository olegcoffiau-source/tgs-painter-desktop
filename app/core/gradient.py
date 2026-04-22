"""Gradient application for Lottie trees — ported verbatim from bot.py."""
from __future__ import annotations

import math
from typing import List, Optional, Tuple

from .colors import hex_to_rgb01, interpolate_palette_rgb, remap_color_to_target
from .constants import DEFAULT_GRADIENT, GRADIENT_PRESET_MAP
from .lottie_utils import (
    has_direct_text_child,
    is_feature_node,
    is_hidden_node,
    is_number,
    is_style_item,
    is_text_node,
    is_text_only_style_scope,
)
from .recolor import bounds_from_shape_item, merge_bounds


def get_gradient_colors(gradient_key: str) -> List[List[float]]:
    preset = GRADIENT_PRESET_MAP.get(gradient_key) or GRADIENT_PRESET_MAP[DEFAULT_GRADIENT]
    return [hex_to_rgb01(color_hex) for color_hex in preset[2]]


def build_ease() -> Tuple[dict, dict]:
    return (
        {"x": [0.667], "y": [1]},
        {"x": [0.333], "y": [0]},
    )


def build_gradient_colors_for_phase(
    palette: List[List[float]],
    base_colors: List[List[float]],
    phase: float,
) -> List[List[float]]:
    colors: List[List[float]] = []
    count = max(1, len(base_colors))
    span = 0.88 if count > 1 else 0.0
    for index, source_rgb in enumerate(base_colors):
        position = 0.0 if count == 1 else index / (count - 1)
        sample_position = position * span + phase
        sample_position = sample_position - int(sample_position)
        target_rgb = interpolate_palette_rgb(palette, sample_position)
        colors.append(remap_color_to_target(source_rgb, target_rgb))
    return colors


def build_gradient_k(colors: List[List[float]]) -> List[float]:
    points = max(2, len(colors))
    gradient_values: List[float] = []
    for index, color in enumerate(colors):
        position = 0.0 if points == 1 else index / (points - 1)
        gradient_values.extend([position, color[0], color[1], color[2]])
    for index in range(points):
        position = 0.0 if points == 1 else index / (points - 1)
        gradient_values.extend([position, 1.0])
    return gradient_values


def build_gradient_keyframes(
    base_colors: List[List[float]],
    palette: List[List[float]],
    duration: float,
) -> List[dict]:
    phases = [0.0, 0.22, 0.48, 0.74]
    segment = max(1.0, duration / 4.0)
    ease_in, ease_out = build_ease()
    keyframes: List[dict] = []
    for index, phase in enumerate(phases):
        start_colors = build_gradient_colors_for_phase(palette, base_colors, phase)
        next_phase = phases[(index + 1) % len(phases)]
        end_colors = build_gradient_colors_for_phase(palette, base_colors, next_phase)
        keyframes.append(
            {
                "t": round(index * segment, 3),
                "s": [build_gradient_k(start_colors)],
                "e": [build_gradient_k(end_colors)],
                "i": ease_in,
                "o": ease_out,
            }
        )
    keyframes.append(
        {
            "t": round(duration, 3),
            "s": [build_gradient_k(build_gradient_colors_for_phase(palette, base_colors, phases[0]))],
        }
    )
    return keyframes


def build_gradient_points(
    bounds: Optional[Tuple[float, float, float, float]],
    seed: int,
) -> Tuple[List[float], List[float]]:
    if bounds:
        min_x, min_y, max_x, max_y = bounds
    else:
        min_x, min_y, max_x, max_y = 0.0, 0.0, 512.0, 512.0
    center_x = (min_x + max_x) / 2.0
    center_y = (min_y + max_y) / 2.0
    width = max(36.0, max_x - min_x)
    height = max(36.0, max_y - min_y)
    diagonal = max(width, height) * 0.75
    angle_deg = -55 + (seed % 7) * 18
    angle_rad = angle_deg * math.pi / 180.0
    delta_x = diagonal * 0.5 * math.cos(angle_rad)
    delta_y = diagonal * 0.5 * math.sin(angle_rad)
    return [center_x - delta_x, center_y - delta_y], [center_x + delta_x, center_y + delta_y]


def build_vector_keyframes(
    start: List[float],
    end: List[float],
    duration: float,
    seed: int,
) -> Tuple[List[dict], List[dict]]:
    center_x = (start[0] + end[0]) / 2.0
    center_y = (start[1] + end[1]) / 2.0
    vec_x = end[0] - start[0]
    vec_y = end[1] - start[1]
    half_x = vec_x / 2.0
    half_y = vec_y / 2.0
    orbit_x = max(8.0, abs(vec_y) * 0.16 + 6.0)
    orbit_y = max(8.0, abs(vec_x) * 0.16 + 6.0)
    phase = (seed % 5) * 0.42
    segment = max(1.0, duration / 4.0)
    ease_in, ease_out = build_ease()
    starts: List[dict] = []
    ends: List[dict] = []

    for index in range(4):
        angle = phase + index * (math.pi / 2.0)
        offset_x = math.cos(angle) * orbit_x
        offset_y = math.sin(angle) * orbit_y
        current_start = [center_x - half_x + offset_x, center_y - half_y + offset_y]
        current_end = [center_x + half_x + offset_x, center_y + half_y + offset_y]

        next_angle = phase + (index + 1) * (math.pi / 2.0)
        next_offset_x = math.cos(next_angle) * orbit_x
        next_offset_y = math.sin(next_angle) * orbit_y
        next_start = [center_x - half_x + next_offset_x, center_y - half_y + next_offset_y]
        next_end = [center_x + half_x + next_offset_x, center_y + half_y + next_offset_y]

        starts.append(
            {
                "t": round(index * segment, 3),
                "s": current_start,
                "e": next_start,
                "h": 0,
                "i": ease_in,
                "o": ease_out,
                "to": [0, 0],
                "ti": [0, 0],
            }
        )
        ends.append(
            {
                "t": round(index * segment, 3),
                "s": current_end,
                "e": next_end,
                "h": 0,
                "i": ease_in,
                "o": ease_out,
                "to": [0, 0],
                "ti": [0, 0],
            }
        )

    starts.append({"t": round(duration, 3), "s": starts[0]["s"]})
    ends.append({"t": round(duration, 3), "s": ends[0]["s"]})
    return starts, ends


def convert_style_item_to_gradient(
    item: dict,
    bounds: Optional[Tuple[float, float, float, float]],
    gradient_key: str,
    seed: int,
    animate_gradient: bool,
    duration: float,
) -> int:
    if is_hidden_node(item):
        return 0
    item_type = item.get("ty")
    if item_type not in {"fl", "st", "gf", "gs"}:
        return 0

    palette = get_gradient_colors(gradient_key)
    start, end = build_gradient_points(bounds, seed)

    if item_type in {"gf", "gs"} and isinstance(item.get("g"), dict):
        existing = item["g"].get("k", {}).get("k")
        points = item["g"].get("p") or len(palette)
        if isinstance(existing, list) and points and len(existing) >= points * 4:
            base_colors = []
            for index in range(points):
                base = index * 4
                base_colors.append([
                    float(existing[base + 1]),
                    float(existing[base + 2]),
                    float(existing[base + 3]),
                ])
        else:
            base_colors = [
                interpolate_palette_rgb(palette, index / (len(palette) - 1))
                for index in range(len(palette))
            ]

        item["g"]["p"] = len(base_colors)
        if animate_gradient:
            colors = build_gradient_colors_for_phase(palette, base_colors, 0.0)
            item["g"]["k"] = {"a": 0, "k": build_gradient_k(colors)}
            start_keys, end_keys = build_vector_keyframes(start, end, duration, seed)
            item["s"] = {"a": 1, "k": start_keys}
            item["e"] = {"a": 1, "k": end_keys}
        else:
            colors = build_gradient_colors_for_phase(palette, base_colors, 0.0)
            item["g"]["k"] = {"a": 0, "k": build_gradient_k(colors)}
            item["s"] = {"a": 0, "k": start}
            item["e"] = {"a": 0, "k": end}
        item["r"] = item.get("r", 1)
        item["t"] = item.get("t", 1)
        item["h"] = item.get("h", {"a": 0, "k": 0})
        item["a"] = item.get("a", {"a": 0, "k": 0})
        return 1

    if not isinstance(item.get("c"), dict):
        return 0

    source = item["c"].get("k")
    if isinstance(source, list) and len(source) >= 3 and all(is_number(value) for value in source[:3]):
        source_rgb = [float(source[0]), float(source[1]), float(source[2])]
    else:
        source_rgb = [0.5, 0.5, 0.5]

    base_colors = [source_rgb[:] for _ in palette]
    gradient_colors = build_gradient_colors_for_phase(palette, base_colors, 0.0)

    gradient_item = {
        "ty": "gf" if item_type == "fl" else "gs",
        "nm": item.get("nm", ""),
        "mn": item.get("mn", ""),
        "o": item.get("o", {"a": 0, "k": 100}),
        "r": item.get("r", 1),
        "t": 1,
        "h": {"a": 0, "k": 0},
        "a": {"a": 0, "k": 0},
        "g": {"p": len(gradient_colors), "k": {"a": 0, "k": build_gradient_k(gradient_colors)}},
    }

    if animate_gradient:
        gradient_item["g"]["k"] = {"a": 0, "k": build_gradient_k(gradient_colors)}
        start_keys, end_keys = build_vector_keyframes(start, end, duration, seed)
        gradient_item["s"] = {"a": 1, "k": start_keys}
        gradient_item["e"] = {"a": 1, "k": end_keys}
    else:
        gradient_item["s"] = {"a": 0, "k": start}
        gradient_item["e"] = {"a": 0, "k": end}

    if item_type == "st":
        for key in ("w", "lc", "lj", "ml", "bm", "d"):
            if key in item:
                gradient_item[key] = item[key]

    item.clear()
    item.update(gradient_item)
    return 1


def apply_gradient_to_groups(
    items: object,
    gradient_key: str,
    animate_gradient: bool,
    duration: float,
    seed: int = 0,
) -> int:
    if not isinstance(items, list):
        return 0
    text_only_scope = is_text_only_style_scope(items)
    bounds = merge_bounds([bounds_from_shape_item(item) for item in items])
    changed = 0
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        if is_hidden_node(item):
            continue
        if is_feature_node(item):
            continue
        if text_only_scope and is_style_item(item):
            continue
        if is_text_node(item) or has_direct_text_child(item):
            continue
        local_seed = seed * 17 + index + 1
        changed += convert_style_item_to_gradient(
            item, bounds, gradient_key, local_seed, animate_gradient, duration
        )
        if isinstance(item.get("it"), list):
            changed += apply_gradient_to_groups(
                item["it"], gradient_key, animate_gradient, duration, local_seed
            )
    return changed


def apply_gradient_lottie(
    node: object,
    gradient_key: str,
    animate_gradient: bool,
    duration: float,
    seed: int = 0,
) -> int:
    if isinstance(node, list):
        return sum(
            apply_gradient_lottie(item, gradient_key, animate_gradient, duration, seed + index + 1)
            for index, item in enumerate(node)
        )
    if not isinstance(node, dict):
        return 0
    if is_hidden_node(node):
        return 0
    if is_feature_node(node):
        return 0
    if is_text_node(node):
        return 0
    if has_direct_text_child(node):
        return 0

    changed = 0
    if isinstance(node.get("it"), list):
        changed += apply_gradient_to_groups(node["it"], gradient_key, animate_gradient, duration, seed + 1)
    if isinstance(node.get("shapes"), list):
        changed += apply_gradient_to_groups(node["shapes"], gradient_key, animate_gradient, duration, seed + 1)

    for key, value in node.items():
        if key in {"it", "shapes"}:
            continue
        changed += apply_gradient_lottie(value, gradient_key, animate_gradient, duration, seed + 1)

    return changed
