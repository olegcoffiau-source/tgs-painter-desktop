"""Gradient page — apply animated/static Lottie gradients."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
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
from ...core.constants import GRADIENT_PRESETS
from ...core.pack import extract_pack_name
from ...workers import LocalRecolorJob, PackRecolorJob, RecolorJobConfig
from ..widgets import Card, GradientPreview


class GradientPage(QWidget):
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
        title = QLabel("Градиенты")
        title.setObjectName("H1")
        hb.addWidget(title)
        note = QLabel(
            "Заменяет flat fill/stroke на Lottie-градиент. Анимация включает "
            "ключевые кадры цвета и вектора — премиум-эффект как в оригинальном боте."
        )
        note.setObjectName("Muted")
        note.setWordWrap(True)
        hb.addWidget(note)
        self.preview = GradientPreview(
            list(GRADIENT_PRESETS[0][2]),
            animated=not config.low_end_mode,
        )
        self.preview.setFixedHeight(120)
        hb.addWidget(self.preview)
        root.addWidget(header)

        picker = Card()
        pb = picker.body()
        picker_title = QLabel("Пресет и настройки")
        picker_title.setObjectName("H2")
        pb.addWidget(picker_title)

        grid = QGridLayout()
        grid.setSpacing(10)
        self.preset_buttons = []
        for idx, (key, label, colors) in enumerate(GRADIENT_PRESETS):
            button = QPushButton(f"{label}")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(" · ".join(colors))
            button.clicked.connect(lambda _, k=key: self._select_preset(k))
            if key == config.gradient_key:
                button.setChecked(True)
            grid.addWidget(button, idx // 3, idx % 3)
            self.preset_buttons.append((key, button))
        pb.addLayout(grid)

        opts_row = QHBoxLayout()
        self.animate_check = QCheckBox("Анимированный градиент (только для premium emoji)")
        self.animate_check.setChecked(config.gradient_animated)
        self.animate_check.toggled.connect(self._toggle_animated)
        opts_row.addWidget(self.animate_check)
        opts_row.addStretch(1)
        pb.addLayout(opts_row)
        root.addWidget(picker)

        actions = Card()
        ab = actions.body()
        act_title = QLabel("Действия")
        act_title.setObjectName("H2")
        ab.addWidget(act_title)

        pack_row = QHBoxLayout()
        self.pack_edit = QLineEdit()
        self.pack_edit.setPlaceholderText(
            "t.me/addstickers/... · t.me/addemoji/... · или короткое имя"
        )
        self.pack_go = QPushButton("Применить градиент и залить в Telegram")
        self.pack_go.setObjectName("Primary")
        self.pack_go.clicked.connect(self._run_pack)
        pack_row.addWidget(self.pack_edit, 1)
        pack_row.addWidget(self.pack_go)
        ab.addLayout(pack_row)

        file_row = QHBoxLayout()
        self.tgs_path_edit = QLineEdit()
        self.tgs_path_edit.setPlaceholderText("Путь к .tgs (локально, без Telegram)")
        browse = QPushButton("Выбрать…")
        browse.clicked.connect(self._browse_tgs)
        local_go = QPushButton("Сохранить .tgs с градиентом")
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
        root.addWidget(actions)
        root.addStretch(1)

        self._select_preset(config.gradient_key, save=False)

    def refresh(self, config: AppConfig) -> None:
        self._config = config
        self.preview.set_animated(not config.low_end_mode)
        self._select_preset(config.gradient_key, save=False)
        self.animate_check.setChecked(config.gradient_animated)

    def _select_preset(self, key: str, save: bool = True) -> None:
        preset = next((p for p in GRADIENT_PRESETS if p[0] == key), GRADIENT_PRESETS[0])
        self.preview.set_colors(list(preset[2]))
        for preset_key, button in self.preset_buttons:
            button.setChecked(preset_key == key)
        self._config.paint_mode = "gradient"
        self._config.gradient_key = key
        if save:
            save_config(self._config)
            self.config_changed.emit()

    def _toggle_animated(self, enabled: bool) -> None:
        self._config.gradient_animated = enabled
        save_config(self._config)

    def _browse_tgs(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Выбери .tgs", "", "TGS (*.tgs)")
        if path:
            self.tgs_path_edit.setText(path)

    def _run_pack(self) -> None:
        if not self._config.is_valid_for_upload():
            QMessageBox.warning(
                self,
                "Нет токена",
                "Введите bot token и user id в Настройках для заливки в Telegram.",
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
            paint_mode="gradient",
            gradient_key=self._config.gradient_key,
            gradient_animated=self._config.gradient_animated,
        )
        job = PackRecolorJob(job_cfg, ref)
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
        input_path = Path(raw_path)
        if not input_path.exists():
            self.status.setText("⚠ Файл не найден.")
            return
        out_dir = Path(self._config.output_dir) if self._config.output_dir else input_path.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        output_path = out_dir / f"{input_path.stem}_grad_{self._config.gradient_key}.tgs"
        self._set_busy(True)
        job = LocalRecolorJob(
            str(input_path),
            str(output_path),
            self._config.color_hex,
            "gradient",
            self._config.gradient_key,
            self._config.gradient_animated,
        )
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
            f"✓ Пак готов: {result.link}    (добавлено {result.added}, пропущено {result.skipped})"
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
        self.pack_go.setEnabled(not busy)
