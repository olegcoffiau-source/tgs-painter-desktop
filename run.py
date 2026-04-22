"""Top-level entrypoint for frozen (PyInstaller) and source builds.

This wrapper ensures ``app.main`` is imported as a real package module,
so relative imports inside the package resolve correctly when PyInstaller
runs the entrypoint as ``__main__``.
"""
from __future__ import annotations

import sys


if __name__ == "__main__":
    from app.main import main

    main()
else:  # pragma: no cover - imported, not expected
    sys.stderr.write("run.py is meant to be executed, not imported\n")
