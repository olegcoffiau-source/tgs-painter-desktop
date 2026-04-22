"""Main application window with animated left nav and fade-between pages."""
from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..config import AppConfig, save_config
from .pages.gradient import GradientPage
from .pages.home import HomePage
from .pages.palette import PalettePage
from .pages.settings import SettingsPage
from .pages.text import TextPage
from .theme import load_palette, qss_for
from .widgets import FadeStackedWidget


NAV_ITEMS = [
    ("home", "Главная"),
    ("palette", "Палитра"),
    ("gradient", "Градиенты"),
    ("text", "Текст"),
    ("settings", "Настройки"),
]


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self._config = config
        self.setWindowTitle("TGS Painter")
        self.resize(1180, 780)
        self.setMinimumSize(940, 640)

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Side navigation
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(14, 18, 14, 18)
        side_layout.setSpacing(6)

        brand = QLabel("TGS Painter")
        brand.setObjectName("H1")
        brand.setContentsMargins(6, 0, 6, 18)
        side_layout.addWidget(brand)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: Dict[str, QPushButton] = {}
        for idx, (key, label) in enumerate(NAV_ITEMS):
            button = QPushButton(label)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setObjectName("NavItem")
            button.clicked.connect(lambda _, k=key: self._navigate(k))
            side_layout.addWidget(button)
            self._nav_group.addButton(button, idx)
            self._nav_buttons[key] = button

        side_layout.addStretch(1)

        bottom = QLabel("v1.0 · PySide6 · Qt 6")
        bottom.setObjectName("Muted")
        bottom.setAlignment(Qt.AlignCenter)
        side_layout.addWidget(bottom)

        root.addWidget(sidebar)

        # Content area
        content_wrap = QFrame()
        content_wrap.setObjectName("ContentWrap")
        wrap_layout = QVBoxLayout(content_wrap)
        wrap_layout.setContentsMargins(22, 22, 22, 22)
        wrap_layout.setSpacing(0)

        self._stack = FadeStackedWidget()
        wrap_layout.addWidget(self._stack, 1)
        root.addWidget(content_wrap, 1)

        # Pages
        self._pages: Dict[str, QWidget] = {}
        self._page_order: Dict[str, int] = {}

        low_end = config.low_end_mode or not config.animations_enabled

        self._home = HomePage(low_end_mode=low_end)
        self._home.nav_requested.connect(self._navigate)
        self._pages["home"] = self._home

        self._palette = PalettePage(config)
        self._palette.config_changed.connect(self._propagate_config)
        self._pages["palette"] = self._palette

        self._gradient = GradientPage(config)
        self._gradient.config_changed.connect(self._propagate_config)
        self._pages["gradient"] = self._gradient

        self._text = TextPage(config)
        self._text.config_changed.connect(self._propagate_config)
        self._pages["text"] = self._text

        self._settings = SettingsPage(config)
        self._settings.config_changed.connect(self._propagate_config)
        self._settings.theme_changed.connect(self._on_theme_changed)
        self._settings.low_end_changed.connect(self._on_low_end_changed)
        self._pages["settings"] = self._settings

        for key, _ in NAV_ITEMS:
            self._page_order[key] = self._stack.add_page(self._pages[key])

        self._apply_theme()
        self._navigate("home")

    # ---- navigation ----

    def _navigate(self, key: str) -> None:
        if key not in self._page_order:
            return
        idx = self._page_order[key]
        self._stack.set_current_index(idx, animated=self._config.animations_enabled and not self._config.low_end_mode)
        button = self._nav_buttons.get(key)
        if button and not button.isChecked():
            button.setChecked(True)

    # ---- config propagation ----

    def _propagate_config(self) -> None:
        for page in (self._palette, self._gradient, self._text):
            if hasattr(page, "refresh"):
                page.refresh(self._config)

    def _on_theme_changed(self, theme: str, accent: str) -> None:
        self._config.theme = theme
        self._config.accent = accent
        save_config(self._config)
        self._apply_theme()

    def _on_low_end_changed(self, low_end: bool) -> None:
        self._config.low_end_mode = low_end
        save_config(self._config)
        self._propagate_config()

    def _apply_theme(self) -> None:
        palette = load_palette(self._config.theme, self._config.accent)
        self.setStyleSheet(qss_for(palette))
