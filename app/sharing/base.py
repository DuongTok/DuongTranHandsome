"""Abstract ShareProvider interface for LAN and future cloud sharing backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from app.core.models import SessionMetadata


class ShareProvider(ABC):
    """Base contract for photo sharing providers (LAN Server, future Google Drive/Cloud)."""

    @abstractmethod
    def start(self) -> None:
        """Start any background server or client connection."""

    @abstractmethod
    def stop(self) -> None:
        """Stop sharing service cleanly."""

    @abstractmethod
    def is_running(self) -> bool:
        """Return True if the sharing service is active."""

    @abstractmethod
    def build_session_url(self, metadata: SessionMetadata, session_dir: Path) -> str:
        """Return the unique share URL for a specific capture session."""

    @abstractmethod
    def get_status(self) -> dict[str, Any]:
        """Return diagnostic information for the Admin Mode dashboard."""
