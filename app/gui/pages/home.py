"""Home / dashboard page."""
from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..widgets import Card, GradientPreview


class HomePage(QWidget):
    nav_requested = Signal(str)

    def __init__(self, low_end_mode: bool = False, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(16)

        hero = Card()
        hero.add_shadow(not low_end_mode)
        body = hero.body()
        preview = GradientPreview(
            ["#FF7A18", "#FF3D77", "#7A5CFF", "#00D9F5"],
            animated=not low_end_mode,
        )
        preview.setFixedHeight(140)
        body.addWidget(preview)
        title = QLabel("TGS Painter — Desktop")
        title.setObjectName("H1")
        body.addWidget(title)
        subtitle = QLabel(
            "Перекрашивай анимированные TGS-стикеры и premium emoji, "
            "собирай новые паки в своём Telegram, меняй текст на premium emoji. "
            "Вся логика исходного бота сохранена."
        )
        subtitle.setObjectName("Muted")
        subtitle.setWordWrap(True)
        body.addWidget(subtitle)
        root.addWidget(hero)

        grid = QGridLayout()
        grid.setSpacing(14)

        def card(title_text: str, body_text: str, cta_text: str, page: str):
            card = Card()
            inner = card.body()
            header = QLabel(title_text)
            header.setObjectName("H2")
            inner.addWidget(header)
            desc = QLabel(body_text)
            desc.setObjectName("Muted")
            desc.setWordWrap(True)
            inner.addWidget(desc)
            inner.addStretch(1)
            button = QPushButton(cta_text)
            button.setObjectName("Primary")
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda: self.nav_requested.emit(page))
            row = QHBoxLayout()
            row.addStretch(1)
            row.addWidget(button)
            inner.addLayout(row)
            return card

        grid.addWidget(
            card(
                "Палитра цветов",
                "Перекрась TGS в любой сплошной цвет: выбери из пресетов или введи свой hex.",
                "Открыть палитру",
                "palette",
            ),
            0,
            0,
        )
        grid.addWidget(
            card(
                "Градиенты",
                "Shareable премиум-градиенты с плавными ключами цвета и вектора.",
                "Открыть градиенты",
                "gradient",
            ),
            0,
            1,
        )
        grid.addWidget(
            card(
                "Текстовые premium emoji",
                "Сгенерируй анимированные premium emoji с твоим текстом (до 8 символов).",
                "Открыть текст",
                "text",
            ),
            1,
            0,
        )
        grid.addWidget(
            card(
                "Настройки",
                "Смени bot token, user id, тему, акцентный цвет, оптимизацию под слабое железо.",
                "Открыть настройки",
                "settings",
            ),
            1,
            1,
        )
        root.addLayout(grid)
        root.addStretch(1)
