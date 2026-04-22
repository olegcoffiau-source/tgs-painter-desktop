"""Text emoji page — generate premium emoji from user text."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...config import AppConfig, save_config
from ...core.constants import TEXT_PACKS
from ...core.text_emoji import get_text_font, list_unsupported_text_chars, normalize_text_value
from ...workers import LocalTextJob, TextPackJob
from ..widgets import Card


class TextPage(QWidget):
    config_changed = Signal()

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._job = None
        self._local_job = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(14)

        header = Card()
        hb = header.body()
        title = QLabel("Текстовые premium emoji")
        title.setObjectName("H1")
        hb.addWidget(title)
        note = QLabel(
            "Генерирует анимированные premium emoji с твоим текстом (до 8 символов). "
            "Использует fontTools → SVG → Lottie shapes, логика идентична боту."
        )
        note.setObjectName("Muted")
        note.setWordWrap(True)
        hb.addWidget(note)
        root.addWidget(header)

        form = Card()
        fb = form.body()

        fb.addWidget(self._labeled("Текст", 0))
        self.text_edit = QLineEdit()
        self.text_edit.setMaxLength(8)
        self.text_edit.setPlaceholderText("до 8 символов")
        self.text_edit.textChanged.connect(self._validate)
        fb.addWidget(self.text_edit)

        fb.addWidget(self._labeled("Шаблонный пак", 8))
        self.pack_combo = QComboBox()
        for key, cfg in TEXT_PACKS.items():
            self.pack_combo.addItem(f"{cfg['title_ru']}  ·  @{cfg['set_name']}", key)
        current_idx = self.pack_combo.findData(config.last_text_pack)
        if current_idx >= 0:
            self.pack_combo.setCurrentIndex(current_idx)
        self.pack_combo.currentIndexChanged.connect(self._on_pack_changed)
        fb.addWidget(self.pack_combo)

        self.font_label = QLabel("Шрифт: не загружен")
        self.font_label.setObjectName("Muted")
        fb.addWidget(self.font_label)

        self.status = QLabel("")
        self.status.setObjectName("Muted")
        self.status.setWordWrap(True)
        fb.addWidget(self.status)
        root.addWidget(form)

        actions = Card()
        ab = actions.body()
        ab.addWidget(self._labeled("Действия", 0))

        tg_row = QHBoxLayout()
        self.tg_button = QPushButton("Создать premium emoji pack в Telegram")
        self.tg_button.setObjectName("Primary")
        self.tg_button.clicked.connect(self._run_pack)
        tg_row.addStretch(1)
        tg_row.addWidget(self.tg_button)
        ab.addLayout(tg_row)

        file_row = QHBoxLayout()
        self.tgs_path_edit = QLineEdit()
        self.tgs_path_edit.setPlaceholderText("Один .tgs для локальной генерации (без Telegram)")
        browse = QPushButton("Выбрать…")
        browse.clicked.connect(self._browse_tgs)
        local_go = QPushButton("Сохранить локально")
        local_go.clicked.connect(self._run_local)
        file_row.addWidget(self.tgs_path_edit, 1)
        file_row.addWidget(browse)
        file_row.addWidget(local_go)
        ab.addLayout(file_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        ab.addWidget(self.progress)
        root.addWidget(actions)
        root.addStretch(1)

        self._refresh_font()

    def refresh(self, config: AppConfig) -> None:
        self._config = config
        self._refresh_font()

    def _labeled(self, text: str, space: int) -> QLabel:
        label = QLabel(text)
        label.setObjectName("H2")
        return label

    def _on_pack_changed(self) -> None:
        key = self.pack_combo.currentData()
        if key:
            self._config.last_text_pack = key
            save_config(self._config)
        self._refresh_font()
        self._validate()

    def _refresh_font(self) -> None:
        key = self.pack_combo.currentData() or self._config.last_text_pack
        try:
            font = get_text_font(key)
            family = font["name"].getDebugName(1) if "name" in font else "неизвестно"
            self.font_label.setText(f"Шрифт: {family}")
        except ValueError as exc:
            self.font_label.setText(
                f"⚠ Шрифт для пака «{key}» не найден: {exc}. Помести .ttf в папку fonts/ рядом с .exe."
            )

    def _validate(self) -> None:
        key = self.pack_combo.currentData() or self._config.last_text_pack
        text = normalize_text_value(self.text_edit.text() or "")
        if not text:
            self.status.setText("Введи 1–8 символов без переводов строк.")
            self.tg_button.setEnabled(False)
            return
        try:
            unsupported = list_unsupported_text_chars(text, key)
        except ValueError as exc:
            self.status.setText(f"⚠ {exc}")
            self.tg_button.setEnabled(False)
            return
        if unsupported:
            self.status.setText(f"⚠ Шрифт не содержит символов: {' '.join(unsupported)}")
            self.tg_button.setEnabled(False)
            return
        self.status.setText("Готово к генерации.")
        self.tg_button.setEnabled(True)

    def _browse_tgs(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Выбери .tgs", "", "TGS (*.tgs)")
        if path:
            self.tgs_path_edit.setText(path)

    def _run_pack(self) -> None:
        if not self._config.is_valid_for_upload():
            QMessageBox.warning(
                self,
                "Нет токена",
                "Введи bot token и user id в Настройках.",
            )
            return
        key = self.pack_combo.currentData() or self._config.last_text_pack
        text = normalize_text_value(self.text_edit.text() or "")
        if not text:
            return
        source_set = TEXT_PACKS[key]["set_name"]
        self._set_busy(True)
        job = TextPackJob(
            self._config.bot_token,
            self._config.user_id,
            text,
            key,
            source_set,
        )
        job.progress.connect(self._on_progress)
        job.finished.connect(self._on_done)
        job.failed.connect(self._on_failed)
        self._job = job
        job.start()

    def _run_local(self) -> None:
        raw_path = self.tgs_path_edit.text().strip()
        if not raw_path:
            self.status.setText("⚠ Укажи путь к .tgs")
            return
        text = normalize_text_value(self.text_edit.text() or "")
        if not text:
            self.status.setText("⚠ Текст пуст или длиннее 8 символов.")
            return
        input_path = Path(raw_path)
        if not input_path.exists():
            self.status.setText("⚠ Файл не найден.")
            return
        out_dir = Path(self._config.output_dir) if self._config.output_dir else input_path.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        safe = "".join(ch if ch.isalnum() else "_" for ch in text)[:16]
        output_path = out_dir / f"{input_path.stem}_{safe}.tgs"
        key = self.pack_combo.currentData() or self._config.last_text_pack
        self._set_busy(True)
        job = LocalTextJob(str(input_path), str(output_path), text, key)
        job.finished.connect(self._on_local_done)
        job.failed.connect(self._on_failed)
        self._local_job = job
        job.start()

    def _on_progress(self, ready, processed, total, skipped) -> None:
        if total <= 0:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, total)
            self.progress.setValue(processed)
        self.status.setText(
            f"Обработано {processed}/{total}   |   готово {ready}   |   пропущено {skipped}"
        )

    def _on_done(self, result) -> None:
        self._set_busy(False)
        self.progress.setValue(self.progress.maximum())
        self.status.setText(
            f"✓ Пак готов: {result.link}   (добавлено {result.added}, пропущено {result.skipped})"
        )

    def _on_local_done(self, result) -> None:
        self._set_busy(False)
        path, size = result
        self.status.setText(f"✓ Сохранено: {path}   ({size} bytes)")

    def _on_failed(self, message: str) -> None:
        self._set_busy(False)
        first = message.splitlines()[0] if message else "Ошибка"
        self.status.setText(f"✗ {first}")

    def _set_busy(self, busy: bool) -> None:
        self.progress.setVisible(busy)
        self.tg_button.setEnabled(not busy)
