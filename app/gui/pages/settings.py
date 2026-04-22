"""Settings page: edit bot token, user id, theme, accent, low-end mode, output dir."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...config import AppConfig, reset_config, save_config
from ...workers import VerifyCredentialsJob
from ..widgets import Card


class SettingsPage(QWidget):
    config_changed = Signal()
    theme_changed = Signal(str, str)  # theme, accent
    low_end_changed = Signal(bool)

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._verify_job: Optional[VerifyCredentialsJob] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(14)

        header = Card()
        hb = header.body()
        title = QLabel("Настройки")
        title.setObjectName("H1")
        hb.addWidget(title)
        note = QLabel(
            "Токен бота и user id шифруются и хранятся в профиле пользователя. "
            "Смена темы и анимации применяется мгновенно."
        )
        note.setWordWrap(True)
        note.setObjectName("Muted")
        hb.addWidget(note)
        root.addWidget(header)

        tokens = Card()
        tb = tokens.body()
        tb.addWidget(self._h2("Telegram"))

        tb.addWidget(QLabel("Bot token"))
        token_row = QHBoxLayout()
        self.token_edit = QLineEdit(config.bot_token)
        self.token_edit.setEchoMode(QLineEdit.Password)
        self.show_token = QCheckBox("Показать")
        self.show_token.toggled.connect(
            lambda checked: self.token_edit.setEchoMode(
                QLineEdit.Normal if checked else QLineEdit.Password
            )
        )
        token_row.addWidget(self.token_edit, 1)
        token_row.addWidget(self.show_token)
        tb.addLayout(token_row)

        tb.addWidget(QLabel("Telegram user id"))
        self.uid_edit = QLineEdit(str(config.user_id) if config.user_id else "")
        tb.addWidget(self.uid_edit)

        buttons = QHBoxLayout()
        save_btn = QPushButton("Сохранить")
        save_btn.setObjectName("Primary")
        save_btn.clicked.connect(self._save_tokens)
        verify_btn = QPushButton("Проверить токен")
        verify_btn.clicked.connect(self._verify)
        reset_btn = QPushButton("Очистить профиль")
        reset_btn.setObjectName("Ghost")
        reset_btn.clicked.connect(self._reset_profile)
        buttons.addWidget(save_btn)
        buttons.addWidget(verify_btn)
        buttons.addStretch(1)
        buttons.addWidget(reset_btn)
        tb.addLayout(buttons)

        self.tokens_status = QLabel("")
        self.tokens_status.setObjectName("Muted")
        self.tokens_status.setWordWrap(True)
        tb.addWidget(self.tokens_status)
        root.addWidget(tokens)

        look = Card()
        lb = look.body()
        lb.addWidget(self._h2("Внешний вид"))

        theme_row = QHBoxLayout()
        theme_row.addWidget(QLabel("Тема"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Тёмная", "dark")
        self.theme_combo.addItem("Светлая", "light")
        idx = 0 if config.theme == "dark" else 1
        self.theme_combo.setCurrentIndex(idx)
        self.theme_combo.currentIndexChanged.connect(self._apply_theme)
        theme_row.addWidget(self.theme_combo)
        theme_row.addStretch(1)
        lb.addLayout(theme_row)

        accent_row = QHBoxLayout()
        accent_row.addWidget(QLabel("Акцент"))
        self.accent_preview = QLabel()
        self.accent_preview.setFixedSize(28, 28)
        self._update_accent_preview()
        accent_btn = QPushButton("Выбрать цвет")
        accent_btn.clicked.connect(self._pick_accent)
        accent_row.addWidget(self.accent_preview)
        accent_row.addWidget(accent_btn)
        accent_row.addStretch(1)
        lb.addLayout(accent_row)

        self.anim_check = QCheckBox("Плавные анимации")
        self.anim_check.setChecked(config.animations_enabled)
        self.anim_check.toggled.connect(self._toggle_animations)
        lb.addWidget(self.anim_check)

        self.lowend_check = QCheckBox("Режим слабого железа (отключить анимации, тени)")
        self.lowend_check.setChecked(config.low_end_mode)
        self.lowend_check.toggled.connect(self._toggle_lowend)
        lb.addWidget(self.lowend_check)
        root.addWidget(look)

        output = Card()
        ob = output.body()
        ob.addWidget(self._h2("Выходные файлы"))
        ob.addWidget(QLabel("Папка для сохранения локально перекрашенных .tgs"))
        out_row = QHBoxLayout()
        self.output_edit = QLineEdit(config.output_dir)
        browse = QPushButton("Выбрать…")
        browse.clicked.connect(self._browse_output)
        out_row.addWidget(self.output_edit, 1)
        out_row.addWidget(browse)
        ob.addLayout(out_row)
        save_out = QPushButton("Сохранить папку")
        save_out.clicked.connect(self._save_output)
        ob.addWidget(save_out, alignment=Qt.AlignLeft)
        root.addWidget(output)
        root.addStretch(1)

    def _h2(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("H2")
        return label

    # ---- handlers ----

    def _save_tokens(self) -> None:
        token = self.token_edit.text().strip()
        uid_text = self.uid_edit.text().strip()
        try:
            uid = int(uid_text) if uid_text else 0
        except ValueError:
            self.tokens_status.setText("⚠ User id должен быть числом.")
            return
        self._config.bot_token = token
        self._config.user_id = uid
        save_config(self._config)
        self.tokens_status.setText("✓ Сохранено.")
        self.config_changed.emit()

    def _verify(self) -> None:
        token = self.token_edit.text().strip()
        if not token:
            self.tokens_status.setText("⚠ Введите токен.")
            return
        self.tokens_status.setText("Проверяю...")
        job = VerifyCredentialsJob(token)
        job.finished.connect(self._on_verified)
        job.failed.connect(lambda m: self.tokens_status.setText(f"✗ {m.splitlines()[0]}"))
        self._verify_job = job
        job.start()

    def _on_verified(self, result) -> None:
        username, _ = result if isinstance(result, tuple) else ("", 0)
        self.tokens_status.setText(f"✓ Бот: @{username}")

    def _reset_profile(self) -> None:
        reset_config()
        self.tokens_status.setText("Профиль очищен. Перезапусти приложение.")

    def _apply_theme(self) -> None:
        theme = self.theme_combo.currentData()
        self._config.theme = theme
        save_config(self._config)
        self.theme_changed.emit(theme, self._config.accent)

    def _pick_accent(self) -> None:
        color = QColorDialog.getColor(QColor(self._config.accent), self, "Акцентный цвет")
        if color.isValid():
            self._config.accent = color.name().upper()
            save_config(self._config)
            self._update_accent_preview()
            self.theme_changed.emit(self._config.theme, self._config.accent)

    def _update_accent_preview(self) -> None:
        self.accent_preview.setStyleSheet(
            f"background: {self._config.accent}; border-radius: 6px;"
        )

    def _toggle_animations(self, enabled: bool) -> None:
        self._config.animations_enabled = enabled
        save_config(self._config)
        self.low_end_changed.emit(self._config.low_end_mode or not enabled)

    def _toggle_lowend(self, enabled: bool) -> None:
        self._config.low_end_mode = enabled
        save_config(self._config)
        self.low_end_changed.emit(enabled)

    def _browse_output(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Папка вывода")
        if path:
            self.output_edit.setText(path)

    def _save_output(self) -> None:
        self._config.output_dir = self.output_edit.text().strip()
        save_config(self._config)
        self.tokens_status.setText("✓ Папка сохранена.")
