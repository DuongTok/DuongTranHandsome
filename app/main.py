"""Application bootstrap for Digital Photobooth."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from app.core.config import AppConfig
from app.core.logger import get_logger
from app.imaging.template_loader import ensure_default_assets
from app.ui.controller import PhotoboothController

logger = get_logger("main")


def main() -> int:
    ensure_default_assets()
    config = AppConfig.load()
    logger.info("Starting Digital Photobooth (event=%s)", config.event_name)

    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName("Digital Photobooth")

    controller = PhotoboothController(config)
    controller.show_windows()
    exit_code = qt_app.exec()
    controller.shutdown()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
