"""Abstract CameraProvider interface shared across all camera implementations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np

from app.core.models import CameraInfo


class CameraError(RuntimeError):
    """Base exception for camera connection or capture failures."""


class CameraDisconnectedError(CameraError):
    """Raised when the camera disconnects before or during capture."""


class CameraProvider(ABC):
    """Abstract base class for camera backends (Webcam, Mock, Canon 650D)."""

    @abstractmethod
    def connect(self) -> bool:
        """Open connection to the camera device. Return True on success."""

    @abstractmethod
    def disconnect(self) -> None:
        """Release camera resources safely."""

    @abstractmethod
    def get_frame(self) -> np.ndarray | None:
        """Return the latest Live View frame as an RGB uint8 numpy array (H, W, 3), or None."""

    @abstractmethod
    def capture_photo(self, output_path: Path | None = None) -> np.ndarray:
        """Capture a full still photo as an RGB uint8 numpy array.

        If output_path is given, saves the captured photo as a high-quality JPEG.
        Raises CameraDisconnectedError or CameraError on failure.
        """

    @abstractmethod
    def is_connected(self) -> bool:
        """Return True if the camera is currently connected and ready."""

    @abstractmethod
    def get_camera_info(self) -> CameraInfo:
        """Return metadata about the active camera device."""
