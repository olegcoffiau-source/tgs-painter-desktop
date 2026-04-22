"""Lottie node classification helpers — ported verbatim from bot.py."""
from __future__ import annotations

from typing import List, Optional

from .constants import FEATURE_NODE_RE, TEXT_NODE_RE


def is_number(value: object) -> bool:
    return isinstance(value, (int, float))


def is_color_vector(value: List[object]) -> bool:
    return len(value) in (3, 4) and all(is_number(item) for item in value[:3])


def is_text_node(node: object) -> bool:
    if not isinstance(node, dict):
        return False
    for key in ("nm", "mn"):
        value = node.get(key)
        if isinstance(value, str) and TEXT_NODE_RE.search(value):
            return True
    return False


def is_feature_node(node: object) -> bool:
    if not isinstance(node, dict):
        return False
    for key in ("nm", "mn"):
        value = node.get(key)
        if isinstance(value, str) and FEATURE_NODE_RE.search(value):
            return True
    return False


def has_direct_text_child(node: object) -> bool:
    if not isinstance(node, dict):
        return False
    items = node.get("it")
    return isinstance(items, list) and any(is_text_node(item) for item in items)


def is_style_item(node: object) -> bool:
    return isinstance(node, dict) and node.get("ty") in {"fl", "st", "gf", "gs"}


def is_transform_item(node: object) -> bool:
    return isinstance(node, dict) and node.get("ty") == "tr"


def is_text_scope_item(node: object) -> bool:
    return is_text_node(node) or has_direct_text_child(node)


def is_text_only_style_scope(items: object) -> bool:
    if not isinstance(items, list):
        return False
    drawables = [
        item
        for item in items
        if isinstance(item, dict) and not is_style_item(item) and not is_transform_item(item)
    ]
    return len(drawables) == 1 and is_text_scope_item(drawables[0])


def extract_static_animatable_scalar(node: object) -> Optional[float]:
    if isinstance(node, (int, float)):
        return float(node)
    if isinstance(node, list) and node and isinstance(node[0], (int, float)):
        return float(node[0])
    if isinstance(node, dict):
        if node.get("a") == 0:
            return extract_static_animatable_scalar(node.get("k"))
        if node.get("a") == 1 and isinstance(node.get("k"), list) and node["k"]:
            first = node["k"][0]
            if isinstance(first, dict) and "s" in first:
                return extract_static_animatable_scalar(first.get("s"))
    return None


def has_zero_static_opacity(node: object) -> bool:
    if not isinstance(node, dict):
        return False
    value = extract_static_animatable_scalar(node.get("o"))
    if value is not None and value <= 0:
        return True
    ks = node.get("ks")
    if isinstance(ks, dict):
        value = extract_static_animatable_scalar(ks.get("o"))
        if value is not None and value <= 0:
            return True
    return False


def is_hidden_node(node: object) -> bool:
    return isinstance(node, dict) and (node.get("hd") is True or has_zero_static_opacity(node))
