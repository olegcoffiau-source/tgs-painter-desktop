"""First-launch onboarding wizard: Bot Token + Telegram user id."""
from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..config import AppConfig
from ..workers import VerifyCredentialsJob
from .widgets import Card, GradientPreview


HELP_URL_BOT = "https://t.me/BotFather"
HELP_URL_USER = "https://t.me/userinfobot"


class OnboardingDialog(QDialog):
    """Simple two-field dialog (token + user id). Cannot be dismissed without input."""

    accepted_config = Signal(AppConfig)

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("TGS Painter — первый запуск")
        self.setModal(True)
        self.setMinimumSize(620, 620)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self._config = config

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(18)

        preview = GradientPreview(
            ["#7C4DFF", "#FF3D77", "#FF7A18"], animated=not config.low_end_mode
        )
        preview.setFixedHeight(120)
        root.addWidget(preview)

        title = QLabel("Добро пожаловать в TGS Painter")
        title.setObjectName("H1")
        subtitle = QLabel(
            "Чтобы приложение могло создавать sticker- и emoji-паки в твоём Telegram, "
            "введи токен своего бота и свой Telegram user id. Токен хранится локально "
            "и шифруется ключом, привязанным к этому ПК."
        )
        subtitle.setWordWrap(True)
        subtitle.setObjectName("Muted")
        root.addWidget(title)
        root.addWidget(subtitle)

        form_card = Card()
        form = form_card.body()

        token_label = QLabel("Bot token")
        token_label.setObjectName("H2")
        self.token_edit = QLineEdit()
        self.token_edit.setPlaceholderText("123456789:AA...")
        self.token_edit.setEchoMode(QLineEdit.Password)
        self.token_edit.setText(config.bot_token)
        show_token = QCheckBox("Показать токен")
        show_token.toggled.connect(
            lambda checked: self.token_edit.setEchoMode(
                QLineEdit.Normal if checked else QLineEdit.Password
            )
        )
        token_help = QPushButton("Как получить токен?  →  @BotFather")
        token_help.setObjectName("Ghost")
        token_help.setCursor(Qt.PointingHandCursor)
        token_help.clicked.connect(lambda: QDesktopServices.openUrl(HELP_URL_BOT))

        form.addWidget(token_label)
        form.addWidget(self.token_edit)
        token_row = QHBoxLayout()
        token_row.addWidget(show_token)
        token_row.addStretch(1)
        token_row.addWidget(token_help)
        form.addLayout(token_row)

        uid_label = QLabel("Telegram user id")
        uid_label.setObjectName("H2")
        self.uid_edit = QLineEdit()
        self.uid_edit.setPlaceholderText("например, 1234567890")
        self.uid_edit.setText(str(config.user_id) if config.user_id else "")
        uid_help = QPushButton("Узнать свой user id → @userinfobot")
        uid_help.setObjectName("Ghost")
        uid_help.setCursor(Qt.PointingHandCursor)
        uid_help.clicked.connect(lambda: QDesktopServices.openUrl(HELP_URL_USER))
        form.addSpacing(6)
        form.addWidget(uid_label)
        form.addWidget(self.uid_edit)
        form.addWidget(uid_help, alignment=Qt.AlignLeft)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setObjectName("Muted")
        form.addSpacing(8)
        form.addWidget(self.status_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        self.progress.setMaximumHeight(6)
        self.progress.setTextVisible(False)
        form.addWidget(self.progress)

        root.addWidget(form_card)
        root.addStretch(1)

        buttons = QHBoxLayout()
        self.skip_button = QPushButton("Работать оффлайн (без токена)")
        self.skip_button.setObjectName("Ghost")
        self.skip_button.setCursor(Qt.PointingHandCursor)
        self.skip_button.clicked.connect(self._skip)

        self.ok_button = QPushButton("Проверить и продолжить")
        self.ok_button.setObjectName("Primary")
        self.ok_button.setCursor(Qt.PointingHandCursor)
        self.ok_button.clicked.connect(self._verify)

        buttons.addWidget(self.skip_button)
        buttons.addStretch(1)
        buttons.addWidget(self.ok_button)
        root.addLayout(buttons)

        self._verify_job: Optional[VerifyCredentialsJob] = None

    # ---- helpers ----

    def _set_busy(self, busy: bool, message: str = "") -> None:
        self.progress.setVisible(busy)
        self.token_edit.setEnabled(not busy)
        self.uid_edit.setEnabled(not busy)
        self.ok_button.setEnabled(not busy)
        self.skip_button.setEnabled(not busy)
        if message:
            self.status_label.setText(message)

    def _skip(self) -> None:
        self._config.completed_onboarding = True
        self._config.bot_token = ""
        self._config.user_id = 0
        self.accepted_config.emit(self._config)
        self.accept()

    def _verify(self) -> None:
        token = self.token_edit.text().strip()
        uid_text = self.uid_edit.text().strip()
        if not token:
            self.status_label.setText("⚠ Введите bot token или используйте оффлайн-режим.")
            return
        try:
            uid = int(uid_text)
            if uid <= 0:
                raise ValueError
        except ValueError:
            self.status_label.setText("⚠ User id должен быть положительным числом.")
            return

        self._set_busy(True, "Проверяю токен через Telegram API...")
        job = VerifyCredentialsJob(token)
        job.finished.connect(lambda res: self._on_verified(res, token, uid))
        job.failed.connect(self._on_verify_failed)
        self._verify_job = job
        job.start()

    def _on_verified(self, res, token: str, uid: int) -> None:
        username, bot_id = res if isinstance(res, tuple) else ("", 0)
        self._set_busy(False, f"Готово. Бот: @{username}")
        self._config.bot_token = token
        self._config.user_id = uid
        self._config.completed_onboarding = True
        self.accepted_config.emit(self._config)
        QTimer.singleShot(250, self.accept)

    def _on_verify_failed(self, message: str) -> None:
        self._set_busy(False, f"✗ Не удалось подключиться: {message.splitlines()[0]}")
