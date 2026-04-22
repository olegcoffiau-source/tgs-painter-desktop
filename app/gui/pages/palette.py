"""Solid-color palette page: recolor a Telegram pack or a local .tgs."""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QFileDialog,
    QGridLayout,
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
from ...core.colors import normalize_hex_color
from ...core.constants import PRESET_COLORS
from ...core.pack import extract_pack_name
from ...workers import LocalRecolorJob, PackRecolorJob, RecolorJobConfig
from ..widgets import Card, GradientPreview, SwatchButton


class PalettePage(QWidget):
    config_changed = Signal()

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._swatches: List[SwatchButton] = []
        self._job = None
        self._local_job = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(14)

        header = Card()
        hb = header.body()
        title = QLabel("Палитра цветов")
        title.setObjectName("H1")
        hb.addWidget(title)
        hint = QLabel(
            "Выбери готовый цвет или введи свой hex (#RRGGBB). "
            "Перекраска использует тот же алгоритм remap_color_to_target, "
            "что и оригинальный бот."
        )
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        hb.addWidget(hint)

        preview_row = QHBoxLayout()
        self.preview = GradientPreview(
            [config.color_hex, config.color_hex],
            animated=not config.low_end_mode,
        )
        self.preview.setFixedHeight(72)
        preview_row.addWidget(self.preview, 1)
        self.current_label = QLabel(config.color_hex)
        self.current_label.setObjectName("H2")
        preview_row.addWidget(self.current_label)
        hb.addLayout(preview_row)
        root.addWidget(header)

        # Swatches
        swatch_card = Card()
        sb = swatch_card.body()
        swatch_title = QLabel("Популярные цвета")
        swatch_title.setObjectName("H2")
        sb.addWidget(swatch_title)
        grid = QGridLayout()
        grid.setSpacing(10)
        for idx, (name, hex_code) in enumerate(PRESET_COLORS):
            button = SwatchButton(hex_code, name)
            button.setToolTip(f"{name}  {hex_code}")
            button.clicked.connect(lambda _, h=hex_code: self._select_color(h))
            grid.addWidget(button, idx // 5, idx % 5)
            self._swatches.append(button)
        sb.addLayout(grid)

        custom_row = QHBoxLayout()
        self.hex_edit = QLineEdit()
        self.hex_edit.setPlaceholderText("#RRGGBB (например, #AF52DE)")
        self.hex_edit.setText(config.color_hex)
        self.hex_edit.returnPressed.connect(self._apply_hex)
        apply_btn = QPushButton("Применить hex")
        apply_btn.clicked.connect(self._apply_hex)
        pick_btn = QPushButton("Палитра Qt…")
        pick_btn.clicked.connect(self._pick_via_dialog)
        custom_row.addWidget(self.hex_edit, 1)
        custom_row.addWidget(apply_btn)
        custom_row.addWidget(pick_btn)
        sb.addLayout(custom_row)
        root.addWidget(swatch_card)

        action_card = Card()
        ab = action_card.body()
        act_title = QLabel("Действия")
        act_title.setObjectName("H2")
        ab.addWidget(act_title)

        pack_row = QHBoxLayout()
        self.pack_edit = QLineEdit()
        self.pack_edit.setPlaceholderText(
            "t.me/addstickers/... · t.me/addemoji/... · или короткое имя"
        )
        self.pack_go = QPushButton("Перекрасить пак и залить в Telegram")
        self.pack_go.setObjectName("Primary")
        self.pack_go.clicked.connect(self._run_pack)
        pack_row.addWidget(self.pack_edit, 1)
        pack_row.addWidget(self.pack_go)
        ab.addLayout(pack_row)

        file_row = QHBoxLayout()
        self.tgs_path_edit = QLineEdit()
        self.tgs_path_edit.setPlaceholderText("Путь к .tgs файлу (перекраска локально, без Telegram)")
        browse = QPushButton("Выбрать…")
        browse.clicked.connect(self._browse_tgs)
        local_go = QPushButton("Сохранить перекрашенный .tgs")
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
        self.status = QLabel("")
        self.status.setObjectName("Muted")
        self.status.setWordWrap(True)
        ab.addWidget(self.status)
        root.addWidget(action_card)
        root.addStretch(1)

    # ---- helpers ----

    def refresh(self, config: AppConfig) -> None:
        self._config = config
        self.preview.set_animated(not config.low_end_mode)
        self._select_color(config.color_hex)

    def _select_color(self, hex_code: str) -> None:
        normalized = normalize_hex_color(hex_code) or hex_code
        self._config.color_hex = normalized
        self._config.paint_mode = "solid"
        self.current_label.setText(normalized)
        self.hex_edit.setText(normalized)
        self.preview.set_colors([normalized, normalized])
        for swatch in self._swatches:
            swatch.setChecked(swatch.color().name().upper() == normalized.upper())
        save_config(self._config)
        self.config_changed.emit()

    def _apply_hex(self) -> None:
        normalized = normalize_hex_color(self.hex_edit.text())
        if not normalized:
            self.status.setText("⚠ Hex невалиден. Используй формат #RRGGBB.")
            return
        self._select_color(normalized)
        self.status.setText(f"Выбран цвет {normalized}")

    def _pick_via_dialog(self) -> None:
        current = QColor(self._config.color_hex)
        color = QColorDialog.getColor(current, self, "Выбор цвета")
        if color.isValid():
            self._select_color(color.name().upper())

    def _browse_tgs(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Выбери .tgs", "", "TGS (*.tgs)")
        if path:
            self.tgs_path_edit.setText(path)

    # ---- actions ----

    def _run_pack(self) -> None:
        if not self._config.is_valid_for_upload():
            QMessageBox.warning(
                self,
                "Нет токена",
                "Чтобы заливать паки в Telegram, введи bot token и user id в Настройках.",
            )
            return
        ref = (extract_pack_name(self.pack_edit.text()) or self.pack_edit.text()).strip()
        if not ref:
            self.status.setText("⚠ Укажи ссылку или имя пака.")
            return
        self._set_busy(True)
        job_cfg = RecolorJobConfig(
            bot_token=self._config.bot_token,
            user_id=self._config.user_id,
            color_hex=self._config.color_hex,
            paint_mode="solid",
        )
        job = PackRecolorJob(job_cfg, ref)
        job.progress.connect(self._on_progress)
        job.finished.connect(self._on_pack_done)
        job.failed.connect(self._on_failed)
        self._job = job
        job.start()

    def _run_local(self) -> None:
        raw_path = self.tgs_path_edit.text().strip()
        if not raw_path:
            self.status.setText("⚠ Укажи путь к .tgs")
            return
        input_path = Path(raw_path)
        if not input_path.exists():
            self.status.setText("⚠ Файл не найден.")
            return
        out_dir = Path(self._config.output_dir) if self._config.output_dir else input_path.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        output_path = out_dir / f"{input_path.stem}_{self._config.color_hex.lstrip('#')}.tgs"
        self._set_busy(True)
        job = LocalRecolorJob(
            str(input_path),
            str(output_path),
            self._config.color_hex,
            "solid",
            self._config.gradient_key,
            False,
        )
        job.finished.connect(self._on_local_done)
        job.failed.connect(self._on_failed)
        self._local_job = job
        job.start()

    def _on_progress(self, ready: int, processed: int, total: int, skipped: int) -> None:
        if total <= 0:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, total)
            self.progress.setValue(processed)
        self.status.setText(
            f"Обработано {processed}/{total}   |   готово {ready}   |   пропущено {skipped}"
        )

    def _on_pack_done(self, result) -> None:
        self._set_busy(False)
        self.progress.setValue(self.progress.maximum())
        self.status.setText(
            f"✓ Пак готов: {result.link}    (добавлено {result.added}, пропущено {result.skipped})"
        )

    def _on_local_done(self, result) -> None:
        self._set_busy(False)
        path, size = result
        self.status.setText(f"✓ Сохранено: {path}   ({size} bytes)")

    def _on_failed(self, message: str) -> None:
        self._set_busy(False)
        first_line = message.splitlines()[0] if message else "Ошибка"
        self.status.setText(f"✗ {first_line}")

    def _set_busy(self, busy: bool) -> None:
        self.progress.setVisible(busy)
        self.pack_go.setEnabled(not busy)
