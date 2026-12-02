"""Centralized logging configuration for Digital Photobooth."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.core.config import get_project_root

_LOG_INITIALIZED = False


def setup_logging(log_dir: Path | None = None, level: int = logging.INFO) -> logging.Logger:
    """Configure rotating file and console handlers once."""
    global _LOG_INITIALIZED
    root_logger = logging.getLogger("photobooth")
    if _LOG_INITIALIZED:
        return root_logger

    target_dir = log_dir or (get_project_root() / "logs")
    target_dir.mkdir(parents=True, exist_ok=True)
    log_file = target_dir / "photobooth.log"

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        log_file, maxBytes=2 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(level)

    root_logger.setLevel(level)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    _LOG_INITIALIZED = True
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the photobooth namespace."""
    setup_logging()
    return logging.getLogger(f"photobooth.{name}")
