"""Theming helpers — produces Fluent-style QSS for PySide6."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    background: str
    surface: str
    surface_2: str
    border: str
    text: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_pressed: str
    danger: str
    success: str


DARK_BASE = ThemePalette(
    background="#0F1115",
    surface="#161922",
    surface_2="#1E222D",
    border="#2A2F3A",
    text="#ECEEF5",
    text_muted="#9198A8",
    accent="#7C4DFF",
    accent_hover="#9069FF",
    accent_pressed="#6035FF",
    danger="#FF4D6D",
    success="#34C759",
)

LIGHT_BASE = ThemePalette(
    background="#F5F6FA",
    surface="#FFFFFF",
    surface_2="#EEF0F6",
    border="#D5D9E2",
    text="#1A1D23",
    text_muted="#5A6173",
    accent="#6C3BFF",
    accent_hover="#8358FF",
    accent_pressed="#4E22DE",
    danger="#E5324B",
    success="#1F9A3A",
)


def with_accent(base: ThemePalette, accent_hex: str) -> ThemePalette:
    def shift(hex_color: str, amount: float) -> str:
        hex_color = hex_color.lstrip("#")
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        if amount >= 0:
            r = min(255, int(r + (255 - r) * amount))
            g = min(255, int(g + (255 - g) * amount))
            b = min(255, int(b + (255 - b) * amount))
        else:
            factor = 1.0 + amount
            r = max(0, int(r * factor))
            g = max(0, int(g * factor))
            b = max(0, int(b * factor))
        return f"#{r:02X}{g:02X}{b:02X}"

    return ThemePalette(
        background=base.background,
        surface=base.surface,
        surface_2=base.surface_2,
        border=base.border,
        text=base.text,
        text_muted=base.text_muted,
        accent=accent_hex,
        accent_hover=shift(accent_hex, 0.15),
        accent_pressed=shift(accent_hex, -0.18),
        danger=base.danger,
        success=base.success,
    )


def load_palette(theme: str, accent_hex: str) -> ThemePalette:
    base = DARK_BASE if theme == "dark" else LIGHT_BASE
    return with_accent(base, accent_hex)


def qss_for(palette: ThemePalette) -> str:
    return f"""
    QWidget {{
        background-color: {palette.background};
        color: {palette.text};
        font-family: "Segoe UI Variable", "Segoe UI", "Inter", "Arial", sans-serif;
        font-size: 14px;
    }}
    QFrame#Card {{
        background-color: {palette.surface};
        border: 1px solid {palette.border};
        border-radius: 14px;
    }}
    QFrame#CardSunken {{
        background-color: {palette.surface_2};
        border: 1px solid {palette.border};
        border-radius: 14px;
    }}
    QLabel#H1 {{
        font-size: 26px; font-weight: 700; color: {palette.text};
    }}
    QLabel#H2 {{
        font-size: 19px; font-weight: 600; color: {palette.text};
    }}
    QLabel#Muted {{
        color: {palette.text_muted};
    }}
    QPushButton {{
        background-color: {palette.surface_2};
        color: {palette.text};
        border: 1px solid {palette.border};
        border-radius: 10px;
        padding: 9px 16px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {palette.surface};
        border-color: {palette.accent_hover};
    }}
    QPushButton:pressed {{
        background-color: {palette.surface_2};
    }}
    QPushButton#Primary {{
        background-color: {palette.accent};
        color: white;
        border: 1px solid {palette.accent_pressed};
    }}
    QPushButton#Primary:hover {{
        background-color: {palette.accent_hover};
    }}
    QPushButton#Primary:pressed {{
        background-color: {palette.accent_pressed};
    }}
    QPushButton#Ghost {{
        background-color: transparent;
        border: 1px solid transparent;
    }}
    QPushButton#Ghost:hover {{
        background-color: {palette.surface_2};
        border-color: {palette.border};
    }}
    QPushButton#NavItem {{
        text-align: left;
        padding: 10px 14px;
        border-radius: 10px;
        background-color: transparent;
        border: 1px solid transparent;
        color: {palette.text_muted};
        font-weight: 600;
    }}
    QPushButton#NavItem:hover {{
        background-color: {palette.surface_2};
        color: {palette.text};
    }}
    QPushButton#NavItem:checked {{
        background-color: {palette.surface_2};
        color: {palette.text};
        border-color: {palette.accent};
    }}
    QLineEdit, QComboBox, QTextEdit, QPlainTextEdit {{
        background-color: {palette.surface_2};
        border: 1px solid {palette.border};
        border-radius: 10px;
        padding: 8px 12px;
        color: {palette.text};
        selection-background-color: {palette.accent};
        selection-color: white;
    }}
    QLineEdit:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
        border-color: {palette.accent};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 22px;
    }}
    QProgressBar {{
        background-color: {palette.surface_2};
        border: 1px solid {palette.border};
        border-radius: 8px;
        text-align: center;
        color: {palette.text};
    }}
    QProgressBar::chunk {{
        background-color: {palette.accent};
        border-radius: 7px;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
    }}
    QScrollBar::handle:vertical {{
        background: {palette.border};
        border-radius: 4px;
        min-height: 32px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {palette.accent};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QCheckBox, QRadioButton {{
        spacing: 8px;
    }}
    QToolTip {{
        background-color: {palette.surface};
        color: {palette.text};
        border: 1px solid {palette.border};
        padding: 6px 10px;
        border-radius: 8px;
    }}
    """
