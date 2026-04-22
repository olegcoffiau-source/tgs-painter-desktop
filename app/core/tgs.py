"""Top-level TGS recolor / text-replace entry points — ported from bot.py."""
from __future__ import annotations

import gzip
import json
from typing import Tuple

from .colors import hex_to_rgb01
from .constants import DEFAULT_GRADIENT
from .gradient import apply_gradient_lottie
from .recolor import repaint_lottie_tree
from .text_emoji import (
    find_fallback_text_container,
    find_fallback_text_sequence,
    replace_text_group_sequence,
    replace_text_items,
    replace_text_nodes,
)


def recolor_tgs_bytes(
    raw_bytes: bytes,
    color_hex: str,
    paint_mode: str = "solid",
    gradient_key: str = DEFAULT_GRADIENT,
    gradient_animated: bool = False,
) -> Tuple[bytes, int]:
    payload = gzip.decompress(raw_bytes)
    data = json.loads(payload.decode("utf-8"))
    if paint_mode == "gradient":
        changed = apply_gradient_lottie(
            data, gradient_key, gradient_animated, float(data.get("op", 180))
        )
    else:
        changed = repaint_lottie_tree(data, hex_to_rgb01(color_hex))
    if changed == 0:
        raise ValueError("В TGS не нашлись fill/stroke/gradient-слои для перекраски.")
    compact_json = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return gzip.compress(compact_json), changed


def replace_text_tgs_bytes(raw_bytes: bytes, text: str, pack_key: str) -> Tuple[bytes, int]:
    payload = gzip.decompress(raw_bytes)
    data = json.loads(payload.decode("utf-8"))
    changed = replace_text_nodes(data, text, pack_key)
    if changed == 0:
        fallback_sequence = find_fallback_text_sequence(data)
        if fallback_sequence is not None:
            sequence_items, start, end, target_bounds = fallback_sequence
            changed = replace_text_group_sequence(
                sequence_items, start, end, target_bounds, text, pack_key
            )
    if changed == 0:
        fallback_items = find_fallback_text_container(data)
        if fallback_items is not None:
            changed = replace_text_items(fallback_items, text, pack_key)
    if changed == 0:
        raise ValueError("В выбранном premium emoji не нашёлся текстовый слой для замены.")
    compact_json = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return gzip.compress(compact_json), changed
