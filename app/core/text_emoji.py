"""Text emoji rendering via fontTools + svgpathtools — ported verbatim from bot.py."""
from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont, TTLibError
from fontTools.varLib.instancer import instantiateVariableFont
from svgpathtools import Arc, CubicBezier, Line, QuadraticBezier, parse_path

from .constants import TEXT_PACKS
from .lottie_utils import (
    is_style_item,
    is_text_node,
    is_transform_item,
    is_number,
)
from .recolor import bounds_from_shape_item, merge_bounds


TEXT_FONT_CACHE: Dict[str, TTFont] = {}


def get_text_pack_config(pack_key: str) -> Dict[str, Any]:
    pack = TEXT_PACKS.get(pack_key)
    if not pack:
        raise ValueError("Неизвестный текстовый пак.")
    return pack


def resolve_text_font_path(pack_key: str) -> Path:
    pack = get_text_pack_config(pack_key)
    custom_path = (os.getenv("TEXT_FONT_PATH") or "").strip()
    if custom_path:
        custom_font = Path(custom_path)
        if custom_font.exists():
            return custom_font
    for candidate in pack["font_candidates"]:
        path = Path(candidate)
        if path.exists():
            return path
    raise ValueError("text font missing")


def get_text_font(pack_key: str) -> TTFont:
    pack = get_text_pack_config(pack_key)
    font_weight = int(pack.get("font_weight") or 800)
    candidates: List[Path] = []
    custom_path = (os.getenv("TEXT_FONT_PATH") or "").strip()
    if custom_path:
        candidates.append(Path(custom_path))
    candidates.extend(Path(candidate) for candidate in pack["font_candidates"])

    saw_existing_invalid = False
    for path in candidates:
        if not path.exists():
            continue
        font_path = str(path)
        cache_key = f"{font_path}@wght={font_weight}"
        cached = TEXT_FONT_CACHE.get(cache_key)
        if cached is not None:
            return cached
        cached = TEXT_FONT_CACHE.get(font_path)
        if cached is not None:
            return cached
        try:
            base_font = TTFont(font_path)
        except (TTLibError, OSError):
            saw_existing_invalid = True
            continue
        try:
            if "fvar" in base_font:
                axis_values = {axis.axisTag: axis.defaultValue for axis in base_font["fvar"].axes}
                if "wght" in axis_values:
                    axis_values["wght"] = font_weight
                    cached = instantiateVariableFont(base_font, axis_values, inplace=False)
                    TEXT_FONT_CACHE[cache_key] = cached
                    return cached
        except Exception:
            pass
        TEXT_FONT_CACHE[font_path] = base_font
        return base_font

    if saw_existing_invalid:
        raise ValueError("text font invalid")
    raise ValueError("text font missing")


def normalize_text_value(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    normalized = " ".join(text.replace("\n", " ").replace("\r", " ").split())
    if not normalized:
        return None
    if len(normalized) > 8:
        return None
    return normalized


def list_unsupported_text_chars(text: str, pack_key: str) -> List[str]:
    font = get_text_font(pack_key)
    cmap = font.getBestCmap() or {}
    unsupported: List[str] = []
    for char in text:
        if char == " ":
            continue
        if ord(char) not in cmap and char not in unsupported:
            unsupported.append(char)
    return unsupported


def segment_to_cubic_parts(segment: object) -> List[object]:
    if isinstance(segment, Arc):
        return list(segment.as_cubic_curves())
    return [segment]


def transform_complex_point(point: complex, scale: float, offset_x: float, offset_y: float) -> List[float]:
    return [
        float(point.real * scale + offset_x),
        float(-point.imag * scale + offset_y),
    ]


def segment_control_points(segment: object) -> Tuple[complex, complex, complex, complex]:
    start = complex(segment.start)
    end = complex(segment.end)
    if isinstance(segment, CubicBezier):
        return start, complex(segment.control1), complex(segment.control2), end
    if isinstance(segment, QuadraticBezier):
        control = complex(segment.control)
        return (
            start,
            start + (control - start) * (2.0 / 3.0),
            end + (control - end) * (2.0 / 3.0),
            end,
        )
    if isinstance(segment, Line):
        return start, start, end, end
    raise ValueError("Неподдерживаемый сегмент контура.")


def svg_path_to_lottie_shape(
    path: object,
    name: str,
    scale: float,
    offset_x: float,
    offset_y: float,
) -> Optional[Dict[str, Any]]:
    segments: List[object] = []
    for segment in path:
        segments.extend(segment_to_cubic_parts(segment))
    if not segments:
        return None

    closed = abs(segments[-1].end - segments[0].start) < 1e-6
    if closed:
        vertices = [transform_complex_point(complex(segment.start), scale, offset_x, offset_y) for segment in segments]
        in_tangents = [[0.0, 0.0] for _ in vertices]
        out_tangents = [[0.0, 0.0] for _ in vertices]
        for index, segment in enumerate(segments):
            start, control1, control2, end = segment_control_points(segment)
            next_index = (index + 1) % len(vertices)
            start_point = transform_complex_point(start, scale, offset_x, offset_y)
            control1_point = transform_complex_point(control1, scale, offset_x, offset_y)
            end_point = transform_complex_point(end, scale, offset_x, offset_y)
            control2_point = transform_complex_point(control2, scale, offset_x, offset_y)
            out_tangents[index] = [
                control1_point[0] - start_point[0],
                control1_point[1] - start_point[1],
            ]
            in_tangents[next_index] = [
                control2_point[0] - end_point[0],
                control2_point[1] - end_point[1],
            ]
    else:
        vertices = [transform_complex_point(complex(segments[0].start), scale, offset_x, offset_y)]
        in_tangents = [[0.0, 0.0]]
        out_tangents = [[0.0, 0.0]]
        for segment in segments:
            start, control1, control2, end = segment_control_points(segment)
            start_point = transform_complex_point(start, scale, offset_x, offset_y)
            control1_point = transform_complex_point(control1, scale, offset_x, offset_y)
            end_point = transform_complex_point(end, scale, offset_x, offset_y)
            control2_point = transform_complex_point(control2, scale, offset_x, offset_y)
            out_tangents[-1] = [
                control1_point[0] - start_point[0],
                control1_point[1] - start_point[1],
            ]
            vertices.append(end_point)
            in_tangents.append(
                [
                    control2_point[0] - end_point[0],
                    control2_point[1] - end_point[1],
                ]
            )
            out_tangents.append([0.0, 0.0])

    return {
        "ty": "sh",
        "d": 1,
        "nm": name,
        "ks": {
            "a": 0,
            "k": {
                "i": in_tangents,
                "o": out_tangents,
                "v": vertices,
                "c": closed,
            },
        },
    }


def build_text_paths(text: str, pack_key: str) -> Tuple[List[object], Tuple[float, float, float, float]]:
    font = get_text_font(pack_key)
    glyph_set = font.getGlyphSet()
    cmap = font.getBestCmap() or {}
    units_per_em = float(font["head"].unitsPerEm)
    hmtx = font["hmtx"].metrics
    advance_space = units_per_em * 0.38
    letter_spacing = units_per_em * 0.03
    x_cursor = 0.0
    paths: List[object] = []
    bounds_parts: List[Tuple[float, float, float, float]] = []

    for char in text:
        if char == " ":
            x_cursor += advance_space
            continue
        glyph_name = cmap.get(ord(char))
        if not glyph_name:
            raise ValueError(f"Символ {char!r} не поддерживается выбранным шрифтом.")
        pen = SVGPathPen(glyph_set)
        glyph_set[glyph_name].draw(pen)
        commands = pen.getCommands()
        if commands:
            glyph_path = parse_path(commands).translated(complex(x_cursor, 0.0))
            for subpath in glyph_path.continuous_subpaths():
                paths.append(subpath)
                xmin, xmax, ymin, ymax = subpath.bbox()
                bounds_parts.append((float(xmin), float(-ymax), float(xmax), float(-ymin)))
        advance_width = float(hmtx.get(glyph_name, (units_per_em, 0))[0])
        x_cursor += advance_width + letter_spacing

    if not paths or not bounds_parts:
        raise ValueError("Не удалось построить контуры текста для выбранного шаблона.")
    bounds = merge_bounds(bounds_parts)
    if not bounds:
        raise ValueError("Не удалось вычислить границы нового текста.")
    return paths, bounds


def build_text_shape_items(
    text: str,
    target_bounds: Tuple[float, float, float, float],
    pack_key: str,
) -> List[Dict[str, Any]]:
    paths, source_bounds = build_text_paths(text, pack_key)
    src_min_x, src_min_y, src_max_x, src_max_y = source_bounds
    dst_min_x, dst_min_y, dst_max_x, dst_max_y = target_bounds
    src_width = max(src_max_x - src_min_x, 1.0)
    src_height = max(src_max_y - src_min_y, 1.0)
    dst_width = max(dst_max_x - dst_min_x, 1.0)
    dst_height = max(dst_max_y - dst_min_y, 1.0)
    scale = min(dst_width / src_width, dst_height / src_height) * 0.9
    offset_x = ((dst_min_x + dst_max_x) / 2.0) - ((src_min_x + src_max_x) / 2.0) * scale
    offset_y = ((dst_min_y + dst_max_y) / 2.0) - ((src_min_y + src_max_y) / 2.0) * scale

    items: List[Dict[str, Any]] = []
    for index, path in enumerate(paths):
        shape = svg_path_to_lottie_shape(path, f"Text Path {index}", scale, offset_x, offset_y)
        if shape:
            items.append(shape)
    return items


def get_static_style_rgb(item: object) -> Optional[List[float]]:
    if not isinstance(item, dict):
        return None
    color_node = item.get("c")
    if not isinstance(color_node, dict):
        return None
    if color_node.get("a") == 0 and isinstance(color_node.get("k"), list):
        values = color_node["k"]
        if len(values) >= 3 and all(is_number(value) for value in values[:3]):
            return [float(values[0]), float(values[1]), float(values[2])]
    return None


def score_fallback_text_container(
    items: List[object],
    parent_bounds: Optional[Tuple[float, float, float, float]],
) -> float:
    bounds = merge_bounds([bounds_from_shape_item(item) for item in items if isinstance(item, dict)])
    if not bounds:
        return float("-inf")
    width = bounds[2] - bounds[0]
    height = bounds[3] - bounds[1]
    if width <= 0 or height <= 0:
        return float("-inf")
    path_count = sum(1 for item in items if isinstance(item, dict) and item.get("ty") == "sh")
    style_items = [item for item in items if is_style_item(item)]
    if path_count <= 0 or not style_items:
        return float("-inf")

    score = 0.0
    ratio = width / max(height, 1.0)
    area = width * height
    if 10.0 <= width <= 260.0:
        score += 2.0
    if 4.0 <= height <= 120.0:
        score += 2.0
    if 1.0 <= ratio <= 6.0:
        score += 2.0
    if path_count <= 8:
        score += 1.0
    if width >= 80.0 and height <= 45.0:
        score += 3.0
    if ratio >= 2.5:
        score += 2.0

    white_score = 0.0
    for item in style_items:
        rgb = get_static_style_rgb(item)
        if not rgb:
            continue
        if min(rgb) >= 0.85:
            white_score = max(white_score, 3.0)
        elif sum(rgb) / 3.0 >= 0.65:
            white_score = max(white_score, 1.5)
    score += white_score

    if parent_bounds:
        parent_area = max((parent_bounds[2] - parent_bounds[0]) * (parent_bounds[3] - parent_bounds[1]), 1.0)
        area_ratio = parent_area / max(area, 1.0)
        if 4.0 <= area_ratio <= 180.0:
            score += 3.0
        elif 180.0 < area_ratio <= 600.0:
            score += 1.0

    return score


def extract_nested_style_items(node: object) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []
    seen_types: Set[str] = set()

    def visit(value: object) -> None:
        if isinstance(value, dict):
            item_type = value.get("ty")
            if item_type in {"fl", "st", "gf", "gs"} and item_type not in seen_types:
                found.append(copy.deepcopy(value))
                seen_types.add(item_type)
                return
            for nested in value.values():
                visit(nested)
            return
        if isinstance(value, list):
            for nested in value:
                visit(nested)

    visit(node)
    return found


def extract_nested_transform_item(node: object) -> Optional[Dict[str, Any]]:
    found: Optional[Dict[str, Any]] = None

    def visit(value: object) -> None:
        nonlocal found
        if found is not None:
            return
        if isinstance(value, dict):
            if value.get("ty") == "tr":
                found = copy.deepcopy(value)
                return
            for nested in value.values():
                visit(nested)
            return
        if isinstance(value, list):
            for nested in value:
                visit(nested)

    visit(node)
    return found


def score_letter_group_item(item: object) -> float:
    if not isinstance(item, dict) or item.get("ty") != "gr" or not isinstance(item.get("it"), list):
        return float("-inf")
    bounds = bounds_from_shape_item(item)
    if not bounds:
        return float("-inf")
    width = bounds[2] - bounds[0]
    height = bounds[3] - bounds[1]
    if width <= 0 or height <= 0 or width > 42.0 or height > 52.0:
        return float("-inf")
    score = score_fallback_text_container(item["it"], None)
    if score == float("-inf"):
        return float("-inf")
    return score


def score_text_group_sequence(items: List[object]) -> float:
    if len(items) < 3:
        return float("-inf")
    bounds = merge_bounds([bounds_from_shape_item(item) for item in items if isinstance(item, dict)])
    if not bounds:
        return float("-inf")
    width = bounds[2] - bounds[0]
    height = bounds[3] - bounds[1]
    if width < 40.0 or height <= 0 or height > 48.0:
        return float("-inf")
    ratio = width / max(height, 1.0)
    score = float(len(items)) * 2.0
    if ratio >= 2.0:
        score += 3.0
    if ratio >= 3.5:
        score += 2.0
    if width >= 70.0:
        score += 2.0
    if height <= 30.0:
        score += 1.0
    return score


def find_fallback_text_sequence(
    node: object,
) -> Optional[Tuple[List[object], int, int, Tuple[float, float, float, float]]]:
    best_score = float("-inf")
    best_match: Optional[Tuple[List[object], int, int, Tuple[float, float, float, float]]] = None

    def consider_sequence(items: List[object]) -> None:
        nonlocal best_score, best_match
        index = 0
        while index < len(items):
            if score_letter_group_item(items[index]) == float("-inf"):
                index += 1
                continue
            end = index
            bounds_parts: List[Optional[Tuple[float, float, float, float]]] = []
            while end < len(items) and score_letter_group_item(items[end]) != float("-inf"):
                next_bounds = bounds_from_shape_item(items[end])
                if next_bounds is None:
                    break
                if bounds_parts:
                    current_bounds = merge_bounds(bounds_parts)
                    if current_bounds is None:
                        break
                    current_center_y = (current_bounds[1] + current_bounds[3]) / 2.0
                    next_center_y = (next_bounds[1] + next_bounds[3]) / 2.0
                    current_height = current_bounds[3] - current_bounds[1]
                    gap_x = next_bounds[0] - current_bounds[2]
                    if abs(next_center_y - current_center_y) > max(current_height * 0.8, 12.0) or gap_x > 24.0:
                        break
                bounds_parts.append(next_bounds)
                end += 1
            candidate = items[index:end]
            bounds = merge_bounds(bounds_parts)
            if bounds:
                score = score_text_group_sequence(candidate)
                if score > best_score:
                    best_score = score
                    best_match = (items, index, end, bounds)
            index = end

    def walk(value: object) -> None:
        if isinstance(value, dict):
            for key in ("shapes", "it"):
                nested = value.get(key)
                if isinstance(nested, list):
                    consider_sequence(nested)
                    walk(nested)
            for key, nested in value.items():
                if key in {"shapes", "it"}:
                    continue
                walk(nested)
            return
        if isinstance(value, list):
            consider_sequence(value)
            for nested in value:
                walk(nested)

    walk(node)
    return best_match


def replace_text_group_sequence(
    items: List[object],
    start: int,
    end: int,
    target_bounds: Tuple[float, float, float, float],
    text: str,
    pack_key: str,
) -> int:
    generated_shapes = build_text_shape_items(text, target_bounds, pack_key)
    if not generated_shapes:
        return 0

    style_items = extract_nested_style_items(items[start:end])
    transform_item = extract_nested_transform_item(items[start:end])
    if not style_items:
        style_items = [
            {"ty": "fl", "nm": "Fill", "c": {"a": 0, "k": [0.0, 0.0, 0.0, 1.0]}, "o": {"a": 0, "k": 100}, "r": 1}
        ]
    if transform_item is None:
        transform_item = {
            "ty": "tr",
            "a": {"a": 0, "k": [0, 0]},
            "p": {"a": 0, "k": [0, 0]},
            "s": {"a": 0, "k": [100, 100]},
            "r": {"a": 0, "k": 0},
            "o": {"a": 0, "k": 100},
        }
    items[start:end] = [{"ty": "gr", "nm": "Generated Text", "it": generated_shapes + style_items + [transform_item]}]
    return 1


def find_fallback_text_container(
    node: object,
    parent_bounds: Optional[Tuple[float, float, float, float]] = None,
) -> Optional[List[object]]:
    best_score = float("-inf")
    best_items: Optional[List[object]] = None

    if isinstance(node, dict):
        for key in ("shapes", "it"):
            items = node.get(key)
            if not isinstance(items, list):
                continue
            container_bounds = merge_bounds([bounds_from_shape_item(item) for item in items if isinstance(item, dict)])
            score = score_fallback_text_container(items, parent_bounds)
            if score > best_score:
                best_score = score
                best_items = items
            nested = find_fallback_text_container(items, container_bounds or parent_bounds)
            if nested is not None:
                nested_score = score_fallback_text_container(nested, parent_bounds)
                if nested_score > best_score:
                    best_score = nested_score
                    best_items = nested
        for key, value in node.items():
            if key in {"shapes", "it"}:
                continue
            nested = find_fallback_text_container(value, parent_bounds)
            if nested is not None:
                nested_score = score_fallback_text_container(nested, parent_bounds)
                if nested_score > best_score:
                    best_score = nested_score
                    best_items = nested
    elif isinstance(node, list):
        for item in node:
            nested = find_fallback_text_container(item, parent_bounds)
            if nested is not None:
                nested_score = score_fallback_text_container(nested, parent_bounds)
                if nested_score > best_score:
                    best_score = nested_score
                    best_items = nested

    return best_items


def replace_text_items(items: List[object], text: str, pack_key: str) -> int:
    bounds = merge_bounds([bounds_from_shape_item(item) for item in items if isinstance(item, dict)])
    if not bounds:
        return 0
    generated_shapes = build_text_shape_items(text, bounds, pack_key)
    if not generated_shapes:
        return 0
    style_items = [copy.deepcopy(item) for item in items if is_style_item(item) or is_transform_item(item)]
    if not style_items:
        style_items = [
            {"ty": "fl", "nm": "Fill", "c": {"a": 0, "k": [0.0, 0.0, 0.0, 1.0]}, "o": {"a": 0, "k": 100}, "r": 1}
        ]
    items[:] = generated_shapes + style_items
    return 1


def replace_text_nodes(node: object, text: str, pack_key: str) -> int:
    changed = 0
    if isinstance(node, dict):
        is_target = is_text_node(node)
        if is_target and isinstance(node.get("shapes"), list):
            changed += replace_text_items(node["shapes"], text, pack_key)
        if is_target and isinstance(node.get("it"), list):
            changed += replace_text_items(node["it"], text, pack_key)
        for key, value in node.items():
            if is_target and key in {"shapes", "it"}:
                continue
            changed += replace_text_nodes(value, text, pack_key)
    elif isinstance(node, list):
        for item in node:
            changed += replace_text_nodes(item, text, pack_key)
    return changed
