"""Async Telegram layer — mirrors the bot's upload/download behaviour."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BufferedInputFile, InputSticker, Sticker

from .core.constants import DEFAULT_GRADIENT, MAX_CUSTOM_EMOJI_TGS_BYTES, PACK_LIMITS
from .core.pack import make_set_name, make_set_title, pack_url
from .core.tgs import recolor_tgs_bytes, replace_text_tgs_bytes


@dataclass
class PackResult:
    set_name: str
    link: str
    added: int
    skipped: int
    sticker_type: str


def is_bad_sticker_payload_error(exc: TelegramBadRequest) -> bool:
    text = str(exc).lower()
    return any(
        marker in text
        for marker in (
            "wrong file type",
            "sticker_file_invalid",
            "sticker_tgs_notgs",
            "file is too big",
            "sticker png dimensions",
        )
    )


class TelegramService:
    """Thin wrapper around aiogram.Bot for desktop-side sticker workflows."""

    def __init__(self, bot_token: str, user_id: int) -> None:
        if not bot_token:
            raise ValueError("Bot token не задан.")
        if not user_id:
            raise ValueError("Telegram user id не задан.")
        self._token = bot_token
        self._user_id = int(user_id)
        self._bot: Optional[Bot] = None
        self._username: Optional[str] = None

    async def __aenter__(self) -> "TelegramService":
        self._bot = Bot(
            token=self._token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        me = await self._bot.get_me()
        self._username = me.username or ""
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._bot is not None:
            try:
                await self._bot.session.close()
            finally:
                self._bot = None

    @property
    def bot(self) -> Bot:
        assert self._bot is not None, "TelegramService must be used as async context"
        return self._bot

    @property
    def username(self) -> str:
        return self._username or ""

    @property
    def user_id(self) -> int:
        return self._user_id

    async def verify(self) -> Tuple[str, int]:
        me = await self.bot.get_me()
        return me.username or "", me.id

    async def download_sticker_bytes(self, sticker: Sticker) -> bytes:
        buffer = await self.bot.download(sticker.file_id)
        if buffer is None:
            raise ValueError("Не удалось скачать файл из Telegram.")
        return buffer.getvalue()

    async def recolor_sticker_to_bytes(
        self,
        sticker: Sticker,
        color_hex: str,
        paint_mode: str = "solid",
        gradient_key: str = DEFAULT_GRADIENT,
        gradient_animated: bool = False,
    ) -> Tuple[bytes, int]:
        if not sticker.is_animated or sticker.is_video:
            raise ValueError("Поддерживаются только анимированные TGS-стикеры и premium emoji.")
        raw_bytes = await self.download_sticker_bytes(sticker)
        payload, changed = recolor_tgs_bytes(raw_bytes, color_hex, paint_mode, gradient_key, gradient_animated)
        if sticker.type == "custom_emoji":
            payload, changed = recolor_tgs_bytes(payload, color_hex, paint_mode, gradient_key, gradient_animated)
        if sticker.type == "custom_emoji" and len(payload) > MAX_CUSTOM_EMOJI_TGS_BYTES:
            if paint_mode == "gradient" and gradient_animated:
                payload, changed = recolor_tgs_bytes(raw_bytes, color_hex, paint_mode, gradient_key, False)
                payload, changed = recolor_tgs_bytes(payload, color_hex, paint_mode, gradient_key, False)
            if len(payload) > MAX_CUSTOM_EMOJI_TGS_BYTES:
                raise ValueError("Emoji не влез в лимит Telegram после перекраски.")
        return payload, changed

    async def render_text_sticker_to_bytes(
        self,
        sticker: Sticker,
        text_value: str,
        pack_key: str,
    ) -> Tuple[bytes, int]:
        if not sticker.is_animated or sticker.is_video or sticker.type != "custom_emoji":
            raise ValueError("Текстовый режим поддерживает только анимированные premium emoji.")
        raw_bytes = await self.download_sticker_bytes(sticker)
        payload, changed = replace_text_tgs_bytes(raw_bytes, text_value, pack_key)
        if len(payload) > MAX_CUSTOM_EMOJI_TGS_BYTES:
            raise ValueError("Готовый premium emoji не влез в лимит Telegram после замены текста.")
        return payload, changed

    async def create_set_from_items(
        self,
        sticker_type: str,
        color_hex: str,
        items: List[Tuple[bytes, str]],
    ) -> Tuple[str, int]:
        if not items:
            raise ValueError("Нет TGS-файлов для создания пака.")

        limit = PACK_LIMITS.get(sticker_type, 120)
        limited_items = items[:limit]
        set_name = make_set_name(self._user_id, sticker_type, self.username or "bot")
        title = make_set_title(color_hex, sticker_type, self.username or "bot")

        prepared: List[Tuple[int, InputSticker]] = []
        for index, (payload, emoji_value) in enumerate(limited_items, start=1):
            prepared.append(
                (
                    index,
                    InputSticker(
                        sticker=BufferedInputFile(payload, filename="sticker_%03d.tgs" % index),
                        format="animated",
                        emoji_list=[emoji_value or "🎨"],
                    ),
                )
            )

        created_index: Optional[int] = None
        added_count = 0

        for index, sticker in prepared:
            try:
                await self.bot.create_new_sticker_set(
                    user_id=self._user_id,
                    name=set_name,
                    title=title,
                    stickers=[sticker],
                    sticker_type=sticker_type,
                )
                created_index = index
                added_count = 1
                break
            except TelegramBadRequest as exc:
                if is_bad_sticker_payload_error(exc):
                    continue
                raise

        if created_index is None:
            raise ValueError("Telegram не принял ни один перекрашенный TGS для создания нового пака.")

        for index, sticker in prepared:
            if index == created_index:
                continue
            try:
                await self.bot.add_sticker_to_set(
                    user_id=self._user_id,
                    name=set_name,
                    sticker=sticker,
                )
                added_count += 1
            except TelegramBadRequest as exc:
                if is_bad_sticker_payload_error(exc):
                    continue
                raise

        return set_name, added_count

    async def process_pack_by_name(
        self,
        set_name: str,
        color_hex: str,
        paint_mode: str = "solid",
        gradient_key: str = DEFAULT_GRADIENT,
        gradient_animated: bool = False,
        progress_cb: Optional[Callable[[int, int, int, int], None]] = None,
    ) -> PackResult:
        source_set = await self.bot.get_sticker_set(name=set_name)
        source_type = source_set.sticker_type
        source_stickers = source_set.stickers[: PACK_LIMITS.get(source_type, len(source_set.stickers))]
        items: List[Tuple[bytes, str]] = []
        skipped = 0
        total = len(source_stickers)
        if progress_cb:
            progress_cb(0, 0, total, 0)
        for processed, sticker in enumerate(source_stickers, start=1):
            try:
                payload, _ = await self.recolor_sticker_to_bytes(
                    sticker,
                    color_hex,
                    paint_mode,
                    gradient_key,
                    gradient_animated and source_type == "custom_emoji",
                )
            except ValueError:
                skipped += 1
            else:
                items.append((payload, sticker.emoji or "🎨"))
            if progress_cb:
                progress_cb(len(items), processed, total, skipped)
        if not items:
            raise ValueError("В исходном паке нет TGS-элементов, которые можно перекрасить.")
        new_name, added = await self.create_set_from_items(source_type, color_hex, items)
        skipped += max(0, len(items) - added)
        return PackResult(new_name, pack_url(new_name, source_type), added, skipped, source_type)

    async def process_custom_emoji_ids(
        self,
        custom_emoji_ids: List[str],
        color_hex: str,
        paint_mode: str = "solid",
        gradient_key: str = DEFAULT_GRADIENT,
        gradient_animated: bool = False,
        progress_cb: Optional[Callable[[int, int, int, int], None]] = None,
    ) -> PackResult:
        stickers = await self.bot.get_custom_emoji_stickers(custom_emoji_ids=custom_emoji_ids[:200])
        if not stickers:
            raise ValueError("Telegram не вернул premium emoji для обработки.")
        items: List[Tuple[bytes, str]] = []
        skipped = 0
        total = len(stickers)
        if progress_cb:
            progress_cb(0, 0, total, 0)
        for processed, sticker in enumerate(stickers, start=1):
            try:
                payload, _ = await self.recolor_sticker_to_bytes(
                    sticker,
                    color_hex,
                    paint_mode,
                    gradient_key,
                    gradient_animated and sticker.type == "custom_emoji",
                )
            except ValueError:
                skipped += 1
            else:
                items.append((payload, sticker.emoji or "🎨"))
            if progress_cb:
                progress_cb(len(items), processed, total, skipped)
        if not items:
            raise ValueError("В сообщении нет TGS premium emoji, которые можно перекрасить.")
        new_name, added = await self.create_set_from_items("custom_emoji", color_hex, items)
        skipped += max(0, len(items) - added)
        return PackResult(new_name, pack_url(new_name, "custom_emoji"), added, skipped, "custom_emoji")

    async def process_text_pack(
        self,
        text_value: str,
        pack_key: str,
        source_set_name: str,
        progress_cb: Optional[Callable[[int, int, int, int], None]] = None,
    ) -> PackResult:
        source_set = await self.bot.get_sticker_set(name=source_set_name)
        source_stickers = source_set.stickers[: PACK_LIMITS.get("custom_emoji", 200)]
        items: List[Tuple[bytes, str]] = []
        skipped = 0
        total = len(source_stickers)
        if progress_cb:
            progress_cb(0, 0, total, 0)
        for processed, sticker in enumerate(source_stickers, start=1):
            try:
                payload, _ = await self.render_text_sticker_to_bytes(sticker, text_value, pack_key)
            except ValueError:
                skipped += 1
            else:
                items.append((payload, sticker.emoji or "🎨"))
            if progress_cb:
                progress_cb(len(items), processed, total, skipped)
        if not items:
            raise ValueError("В исходном паке нет подходящих TGS-элементов для замены текста.")
        new_name, added = await self.create_set_from_items("custom_emoji", text_value, items)
        skipped += max(0, len(items) - added)
        return PackResult(new_name, pack_url(new_name, "custom_emoji"), added, skipped, "custom_emoji")
