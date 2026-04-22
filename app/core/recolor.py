"""Solid-color Lottie recoloring — ported verbatim from bot.py."""
from __future__ import annotations

from typing import List, Optional, Tuple

from .colors import remap_color_to_target
from .lottie_utils import (
    has_direct_text_child,
    is_color_vector,
    is_feature_node,
    is_hidden_node,
    is_number,
    is_style_item,
    is_text_node,
    is_text_only_style_scope,
)


def repaint_color_animatable(node: object, target_rgb: List[float]) -> int:
    if isinstance(node, list):
        if is_color_vector(node):
            source_rgb = [float(node[0]), float(node[1]), float(node[2])]
            recolored = remap_color_to_target(source_rgb, target_rgb)
            alpha = node[3] if len(node) == 4 and is_number(node[3]) else 1
            node[:] = recolored + [alpha] if len(node) == 4 else recolored[:]
            return 1
        return sum(repaint_color_animatable(item, target_rgb) for item in node)

    if isinstance(node, dict):
        changed = 0
        for key in ("k", "s", "e"):
            if key in node:
                changed += repaint_color_animatable(node[key], target_rgb)
        return changed

    return 0


def repaint_gradient_animatable(node: object, points: Optional[int], target_rgb: List[float]) -> int:
    if isinstance(node, list):
        if points and len(node) >= points * 4 and all(is_number(item) for item in node[: points * 4]):
            for index in range(points):
                base = index * 4
                source_rgb = [
                    float(node[base + 1]),
                    float(node[base + 2]),
                    float(node[base + 3]),
                ]
                recolored = remap_color_to_target(source_rgb, target_rgb)
                node[base + 1] = recolored[0]
                node[base + 2] = recolored[1]
                node[base + 3] = recolored[2]
            return 1
        return sum(repaint_gradient_animatable(item, points, target_rgb) for item in node)

    if isinstance(node, dict):
        changed = 0
        for key in ("k", "s", "e"):
            if key in node:
                changed += repaint_gradient_animatable(node[key], points, target_rgb)
        return changed

    return 0


def repaint_lottie_tree(node: object, rgb: List[float]) -> int:
    if isinstance(node, list):
        text_only_scope = is_text_only_style_scope(node)
        total = 0
        for item in node:
            if text_only_scope and is_style_item(item):
                continue
            total += repaint_lottie_tree(item, rgb)
        return total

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
    sticker_type = node.get("ty")

    if sticker_type in {"fl", "st"} and isinstance(node.get("c"), dict):
        changed += repaint_color_animatable(node["c"], rgb)
    elif sticker_type in {"gf", "gs"} and isinstance(node.get("g"), dict):
        changed += repaint_gradient_animatable(node["g"], node["g"].get("p"), rgb)

    for value in node.values():
        changed += repaint_lottie_tree(value, rgb)

    return changed


def get_animatable_vector(node: object, size: int) -> Optional[List[float]]:
    if isinstance(node, dict):
        if node.get("a") == 0 and isinstance(node.get("k"), list):
            values = node["k"]
            if len(values) >= size and all(is_number(item) for item in values[:size]):
                return [float(item) for item in values[:size]]
        if node.get("a") == 1 and isinstance(node.get("k"), list) and node["k"]:
            first = node["k"][0]
            if isinstance(first, dict) and isinstance(first.get("s"), list) and first["s"]:
                source = first["s"][0]
                if isinstance(source, list) and len(source) >= size and all(is_number(item) for item in source[:size]):
                    return [float(item) for item in source[:size]]
    return None


def merge_bounds(parts: List[Optional[Tuple[float, float, float, float]]]) -> Optional[Tuple[float, float, float, float]]:
    filtered = [part for part in parts if part]
    if not filtered:
        return None
    return (
        min(part[0] for part in filtered),
        min(part[1] for part in filtered),
        max(part[2] for part in filtered),
        max(part[3] for part in filtered),
    )


def bounds_from_path_geometry(path_node: object) -> Optional[Tuple[float, float, float, float]]:
    if not isinstance(path_node, dict):
        return None
    vertices = path_node.get("v")
    if not isinstance(vertices, list) or not vertices:
        return None
    xs = [float(point[0]) for point in vertices if isinstance(point, list) and len(point) >= 2]
    ys = [float(point[1]) for point in vertices if isinstance(point, list) and len(point) >= 2]
    if not xs or not ys:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def bounds_from_shape_item(item: object) -> Optional[Tuple[float, float, float, float]]:
    if not isinstance(item, dict):
        return None
    if is_hidden_node(item):
        return None

    item_type = item.get("ty")
    if item_type == "sh" and isinstance(item.get("ks"), dict):
        shape_ks = item["ks"]
        if shape_ks.get("a") == 0:
            return bounds_from_path_geometry(shape_ks.get("k"))
        if shape_ks.get("a") == 1 and isinstance(shape_ks.get("k"), list):
            return merge_bounds(
                [
                    bounds_from_path_geometry(frame["s"][0])
                    for frame in shape_ks["k"]
                    if isinstance(frame, dict) and isinstance(frame.get("s"), list) and frame["s"]
                ]
            )

    if item_type in {"el", "rc"}:
        center = get_animatable_vector(item.get("p"), 2) or [0.0, 0.0]
        size = get_animatable_vector(item.get("s"), 2)
        if size:
            half_w = float(size[0]) / 2.0
            half_h = float(size[1]) / 2.0
            return (
                float(center[0]) - half_w,
                float(center[1]) - half_h,
                float(center[0]) + half_w,
                float(center[1]) + half_h,
            )

    if item_type == "gr" and isinstance(item.get("it"), list):
        return merge_bounds([bounds_from_shape_item(child) for child in item["it"]])

    return None
