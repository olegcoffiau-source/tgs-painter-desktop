"""Qt workers that run async Telegram flows in a separate thread."""
from __future__ import annotations

import asyncio
import traceback
from dataclasses import dataclass
from typing import Any, Callable, Coroutine, List, Optional, Tuple

from PySide6.QtCore import QObject, QThread, Signal

from .core.constants import DEFAULT_GRADIENT
from .core.pack import extract_pack_name
from .telegram_service import PackResult, TelegramService


class _AsyncJob(QThread):
    progress = Signal(int, int, int, int)  # ready, processed, total, skipped
    result = Signal(object)
    error = Signal(str)
    log = Signal(str)

    def __init__(self, coro_factory: Callable[..., Coroutine[Any, Any, Any]]) -> None:
        super().__init__()
        self._factory = coro_factory

    def run(self) -> None:  # noqa: D401
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                value = loop.run_until_complete(self._factory())
            finally:
                loop.close()
        except Exception as exc:
            self.error.emit(f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}")
            return
        self.result.emit(value)


@dataclass
class RecolorJobConfig:
    bot_token: str
    user_id: int
    color_hex: str
    paint_mode: str = "solid"
    gradient_key: str = DEFAULT_GRADIENT
    gradient_animated: bool = False


class PackRecolorJob(QObject):
    """Download a Telegram pack by link/name, recolor all items, upload a new pack."""

    progress = Signal(int, int, int, int)
    finished = Signal(object)  # PackResult
    failed = Signal(str)

    def __init__(self, cfg: RecolorJobConfig, pack_ref: str) -> None:
        super().__init__()
        self._cfg = cfg
        self._pack_ref = pack_ref
        self._thread: Optional[_AsyncJob] = None

    def start(self) -> None:
        pack_name = extract_pack_name(self._pack_ref) or self._pack_ref.strip()
        cfg = self._cfg

        async def run() -> PackResult:
            async with TelegramService(cfg.bot_token, cfg.user_id) as svc:
                return await svc.process_pack_by_name(
                    pack_name,
                    cfg.color_hex,
                    cfg.paint_mode,
                    cfg.gradient_key,
                    cfg.gradient_animated,
                    progress_cb=lambda a, b, c, d: self.progress.emit(a, b, c, d),
                )

        self._thread = _AsyncJob(run)
        self._thread.result.connect(self.finished.emit)
        self._thread.error.connect(self.failed.emit)
        self._thread.start()


class CustomEmojiJob(QObject):
    progress = Signal(int, int, int, int)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, cfg: RecolorJobConfig, ids: List[str]) -> None:
        super().__init__()
        self._cfg = cfg
        self._ids = ids
        self._thread: Optional[_AsyncJob] = None

    def start(self) -> None:
        cfg = self._cfg
        ids = self._ids

        async def run() -> PackResult:
            async with TelegramService(cfg.bot_token, cfg.user_id) as svc:
                return await svc.process_custom_emoji_ids(
                    ids,
                    cfg.color_hex,
                    cfg.paint_mode,
                    cfg.gradient_key,
                    cfg.gradient_animated,
                    progress_cb=lambda a, b, c, d: self.progress.emit(a, b, c, d),
                )

        self._thread = _AsyncJob(run)
        self._thread.result.connect(self.finished.emit)
        self._thread.error.connect(self.failed.emit)
        self._thread.start()


class TextPackJob(QObject):
    progress = Signal(int, int, int, int)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, bot_token: str, user_id: int, text_value: str, pack_key: str, source_set: str) -> None:
        super().__init__()
        self._bot_token = bot_token
        self._user_id = user_id
        self._text_value = text_value
        self._pack_key = pack_key
        self._source_set = source_set
        self._thread: Optional[_AsyncJob] = None

    def start(self) -> None:
        token = self._bot_token
        user_id = self._user_id
        text_value = self._text_value
        pack_key = self._pack_key
        source_set = self._source_set

        async def run() -> PackResult:
            async with TelegramService(token, user_id) as svc:
                return await svc.process_text_pack(
                    text_value,
                    pack_key,
                    source_set,
                    progress_cb=lambda a, b, c, d: self.progress.emit(a, b, c, d),
                )

        self._thread = _AsyncJob(run)
        self._thread.result.connect(self.finished.emit)
        self._thread.error.connect(self.failed.emit)
        self._thread.start()


class VerifyCredentialsJob(QObject):
    finished = Signal(object)  # tuple (username, user_id)
    failed = Signal(str)

    def __init__(self, bot_token: str) -> None:
        super().__init__()
        self._bot_token = bot_token
        self._thread: Optional[_AsyncJob] = None

    def start(self) -> None:
        token = self._bot_token

        async def run() -> Tuple[str, int]:
            svc = TelegramService(token, user_id=1)  # user_id only used in pack ops
            async with svc:
                return await svc.verify()

        self._thread = _AsyncJob(run)
        self._thread.result.connect(self.finished.emit)
        self._thread.error.connect(self.failed.emit)
        self._thread.start()


class LocalRecolorJob(QObject):
    """Recolor a single local .tgs file without any Telegram interaction."""

    finished = Signal(object)  # tuple (output_path, bytes_len)
    failed = Signal(str)

    def __init__(
        self,
        input_path: str,
        output_path: str,
        color_hex: str,
        paint_mode: str,
        gradient_key: str,
        gradient_animated: bool,
    ) -> None:
        super().__init__()
        self._input_path = input_path
        self._output_path = output_path
        self._color_hex = color_hex
        self._paint_mode = paint_mode
        self._gradient_key = gradient_key
        self._gradient_animated = gradient_animated
        self._thread: Optional[_AsyncJob] = None

    def start(self) -> None:
        from pathlib import Path

        input_path = self._input_path
        output_path = self._output_path
        color_hex = self._color_hex
        paint_mode = self._paint_mode
        gradient_key = self._gradient_key
        gradient_animated = self._gradient_animated

        async def run() -> Tuple[str, int]:
            from .core.tgs import recolor_tgs_bytes

            raw = Path(input_path).read_bytes()
            payload, _ = recolor_tgs_bytes(raw, color_hex, paint_mode, gradient_key, gradient_animated)
            Path(output_path).write_bytes(payload)
            return output_path, len(payload)

        self._thread = _AsyncJob(run)
        self._thread.result.connect(self.finished.emit)
        self._thread.error.connect(self.failed.emit)
        self._thread.start()


class LocalTextJob(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, input_path: str, output_path: str, text_value: str, pack_key: str) -> None:
        super().__init__()
        self._input_path = input_path
        self._output_path = output_path
        self._text_value = text_value
        self._pack_key = pack_key
        self._thread: Optional[_AsyncJob] = None

    def start(self) -> None:
        from pathlib import Path

        input_path = self._input_path
        output_path = self._output_path
        text_value = self._text_value
        pack_key = self._pack_key

        async def run() -> Tuple[str, int]:
            from .core.tgs import replace_text_tgs_bytes

            raw = Path(input_path).read_bytes()
            payload, _ = replace_text_tgs_bytes(raw, text_value, pack_key)
            Path(output_path).write_bytes(payload)
            return output_path, len(payload)

        self._thread = _AsyncJob(run)
        self._thread.result.connect(self.finished.emit)
        self._thread.error.connect(self.failed.emit)
        self._thread.start()
