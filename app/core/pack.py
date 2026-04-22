"""Pack naming helpers — ported from bot.py."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

from .constants import PACK_LINK_RE, PACK_NAME_RE, SAFE_SLUG_RE


def slugify(value: str) -> str:
    lowered = value.lower()
    lowered = SAFE_SLUG_RE.sub("_", lowered)
    lowered = re.sub(r"_+", "_", lowered).strip("_")
    return lowered


def make_set_name(user_id: int, sticker_type: str, bot_username: str) -> str:
    suffix = f"_by_{bot_username.lower()}"
    source = "emoji" if sticker_type == "custom_emoji" else "stickers"
    timestamp = datetime.now(timezone.utc).strftime("%y%m%d%H%M%S")
    base = slugify(f"p_{source}_{user_id}_{timestamp}")
    max_base_len = 64 - len(suffix)
    base = (base[:max_base_len]).strip("_") or "p"
    if not base[0].isalpha():
        base = f"p_{base}"
        base = base[:max_base_len].strip("_")
    return f"{base}{suffix}"


def add_bot_name_to_pack_title(title: str, bot_username: str) -> str:
    if not bot_username:
        return title[:64]
    suffix = f" • @{bot_username}"
    max_title_len = 64 - len(suffix)
    if max_title_len <= 0:
        return suffix[-64:]
    branded_base = title[:max_title_len].rstrip(" -•")
    return f"{branded_base}{suffix}"


def make_set_title(color_hex: str, sticker_type: str, bot_username: str) -> str:
    kind = "Emoji" if sticker_type == "custom_emoji" else "Stickers"
    return add_bot_name_to_pack_title(f"Recolor {kind} {color_hex}", bot_username)


def pack_url(name: str, sticker_type: str) -> str:
    base = "https://t.me/addemoji/" if sticker_type == "custom_emoji" else "https://t.me/addstickers/"
    return f"{base}{name}"


def extract_pack_name(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    text = text.strip()
    link_match = PACK_LINK_RE.search(text)
    if link_match:
        return link_match.group("name")
    if PACK_NAME_RE.fullmatch(text):
        return text
    return None
