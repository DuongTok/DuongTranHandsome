"""Session directory lifecycle, metadata persistence, and token lookup."""

from __future__ import annotations

import json
import secrets
import threading
from datetime import datetime
from pathlib import Path
from typing import Iterable

from app.core.config import AppConfig, sanitize_folder_name
from app.core.logger import get_logger
from app.core.models import CameraInfo, SessionMetadata, SessionStatus

logger = get_logger("session_manager")


class SessionManager:
    """Creates isolated session directories and prevents overwrites or data leaks."""

    def __init__(self, config: AppConfig, base_dir: Path | None = None) -> None:
        self.config = config
        self.base_dir = base_dir
        self._lock = threading.Lock()

    @property
    def storage_root(self) -> Path:
        return self.config.resolve_path(self.config.storage_root, self.base_dir)

    @property
    def events_root(self) -> Path:
        return self.storage_root / "events"

    @property
    def current_event_dir(self) -> Path:
        folder = sanitize_folder_name(self.config.event_folder or self.config.event_name)
        return self.events_root / folder

    def create_session(
        self,
        camera_info: CameraInfo,
        template_id: str,
        template_name: str,
        photo_count_target: int,
    ) -> tuple[SessionMetadata, Path]:
        """Atomically allocate a new session_XXX directory and metadata.json."""
        with self._lock:
            event_dir = self.current_event_dir
            event_dir.mkdir(parents=True, exist_ok=True)

            next_num = self._next_session_number(event_dir)
            while True:
                session_id = f"session_{next_num:03d}"
                session_dir = event_dir / session_id
                try:
                    session_dir.mkdir(parents=False, exist_ok=False)
                    break
                except FileExistsError:
                    next_num += 1

            token = secrets.token_urlsafe(18)
            metadata = SessionMetadata(
                session_id=session_id,
                token=token,
                event_name=self.config.event_name,
                event_folder=event_dir.name,
                created_at=datetime.now().isoformat(timespec="seconds"),
                camera=camera_info.to_dict(),
                photo_count_target=photo_count_target,
                template_id=template_id,
                template_name=template_name,
                status=SessionStatus.CREATED.value,
            )
            self.save_metadata(session_dir, metadata)
            logger.info("Created session %s in %s", session_id, session_dir)
            return metadata, session_dir

    def _next_session_number(self, event_dir: Path) -> int:
        highest = 0
        if not event_dir.exists():
            return 1
        for child in event_dir.iterdir():
            if child.is_dir() and child.name.startswith("session_"):
                suffix = child.name.removeprefix("session_")
                if suffix.isdigit():
                    highest = max(highest, int(suffix))
        return highest + 1

    def save_metadata(self, session_dir: Path, metadata: SessionMetadata) -> Path:
        """Atomically write metadata.json inside session_dir."""
        meta_path = session_dir / "metadata.json"
        tmp_path = session_dir / "metadata.json.tmp"
        with tmp_path.open("w", encoding="utf-8") as f:
            json.dump(metadata.to_dict(), f, ensure_ascii=False, indent=2)
        tmp_path.replace(meta_path)
        return meta_path

    def load_metadata(self, session_dir: Path) -> SessionMetadata | None:
        meta_path = session_dir / "metadata.json"
        if not meta_path.is_file():
            return None
        try:
            with meta_path.open("r", encoding="utf-8") as f:
                return SessionMetadata.from_dict(json.load(f))
        except Exception as exc:
            logger.warning("Failed to read metadata in %s: %s", session_dir, exc)
            return None

    def iter_all_sessions(self) -> Iterable[tuple[SessionMetadata, Path]]:
        """Yield all (SessionMetadata, session_dir) pairs newest-first."""
        if not self.events_root.exists():
            return []
        collected: list[tuple[SessionMetadata, Path]] = []
        for event_dir in sorted(self.events_root.iterdir(), reverse=True):
            if not event_dir.is_dir():
                continue
            for session_dir in sorted(event_dir.iterdir(), reverse=True):
                if not session_dir.is_dir():
                    continue
                meta = self.load_metadata(session_dir)
                if meta is not None:
                    collected.append((meta, session_dir))
        collected.sort(key=lambda item: item[0].created_at, reverse=True)
        return collected

    def find_by_token(self, token: str) -> tuple[SessionMetadata, Path] | None:
        """Securely resolve a session strictly by exact constant-time token match."""
        if not token or len(token) < 8:
            return None
        for meta, session_dir in self.iter_all_sessions():
            if secrets.compare_digest(meta.token, token):
                return meta, session_dir
        return None
