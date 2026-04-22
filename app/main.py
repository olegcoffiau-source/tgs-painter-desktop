"""Application entry point."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _setup_environment() -> None:
    """Make bundled resources discoverable when frozen by PyInstaller."""
    if getattr(sys, "frozen", False):
        bundle_dir = Path(sys._MEIPASS)  # type: ignore[attr-defined]
        os.environ.setdefault("TGS_PAINTER_FONTS", str(bundle_dir / "fonts"))


def run() -> int:
    _setup_environment()

    # Ensure the Qt plugin path is set before QApplication import on frozen Windows builds.
    try:
        from PySide6.QtCore import QCoreApplication, Qt
    except Exception as exc:  # pragma: no cover - fatal import
        sys.stderr.write(f"PySide6 import failed: {exc}\n")
        return 1

    QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from .config import AppConfig, load_config, save_config
    from .gui.main_window import MainWindow
    from .gui.onboarding import OnboardingDialog
    from .gui.theme import load_palette, qss_for

    app = QApplication(sys.argv)
    app.setApplicationName("TGS Painter")
    app.setOrganizationName("TGS Painter")
    app.setApplicationDisplayName("TGS Painter")

    config = load_config()
    # Apply initial theme globally so onboarding also looks right.
    palette = load_palette(config.theme, config.accent)
    app.setStyleSheet(qss_for(palette))

    if not config.completed_onboarding:
        dialog = OnboardingDialog(config)

        def accept_config(new_cfg: AppConfig) -> None:
            save_config(new_cfg)

        dialog.accepted_config.connect(accept_config)
        if dialog.exec() == 0:  # QDialog.Rejected
            return 0
        config = new_cfg if (new_cfg := getattr(dialog, "_config", None)) else config
        save_config(config)

    window = MainWindow(config)
    window.show()
    return app.exec()


def main() -> None:  # pragma: no cover
    sys.exit(run())


if __name__ == "__main__":  # pragma: no cover
    main()
