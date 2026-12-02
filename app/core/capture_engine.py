"""Automated multi-shot capture engine with strict session locking and error safety."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from app.camera.base import CameraDisconnectedError, CameraError, CameraProvider
from app.core.logger import get_logger
from app.core.models import SessionMetadata, SessionStatus
from app.core.session_manager import SessionManager

logger = get_logger("capture_engine")


@dataclass
class CaptureCallbacks:
    """Optional hooks invoked during automated capture."""

    on_countdown: Callable[[int, int, int], None] | None = None  # (shot_index, total_shots, seconds_left)
    on_shutter: Callable[[int, int], None] | None = None  # (shot_index, total_shots)
    on_photo_saved: Callable[[int, int, Path], None] | None = None  # (shot_index, total_shots, path)
    on_waiting_next: Callable[[int, int, int], None] | None = None  # (next_shot_index, total_shots, seconds_left)
    on_error: Callable[[str, list[Path]], None] | None = None


@dataclass
class CaptureResult:
    """Outcome of an automated capture sequence."""

    success: bool
    metadata: SessionMetadata
    session_dir: Path
    photo_paths: list[Path] = field(default_factory=list)
    error_message: str = ""


class CaptureEngine:
    """Coordinates countdown, sequential photo capture, and safe partial preservation."""

    def __init__(
        self,
        session_manager: SessionManager,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.session_manager = session_manager
        self._sleep_fn = sleep_fn
        self._run_lock = threading.Lock()
        self._active = False

    @property
    def is_running(self) -> bool:
        return self._active

    def _countdown(
        self,
        seconds: int,
        shot_idx: int,
        total_shots: int,
        is_initial: bool,
        callbacks: CaptureCallbacks,
        cancel_event: threading.Event | None,
    ) -> bool:
        for sec in range(seconds, 0, -1):
            if cancel_event is not None and cancel_event.is_set():
                return False
            if is_initial:
                if callbacks.on_countdown:
                    callbacks.on_countdown(shot_idx, total_shots, sec)
            else:
                if callbacks.on_waiting_next:
                    callbacks.on_waiting_next(shot_idx, total_shots, sec)
            self._sleep_fn(1.0)
        return True

    def run_session(
        self,
        camera: CameraProvider,
        template_id: str,
        template_name: str,
        photo_count: int = 4,
        initial_countdown_sec: int = 3,
        interval_sec: int = 5,
        callbacks: CaptureCallbacks | None = None,
        cancel_event: threading.Event | None = None,
    ) -> CaptureResult:
        """Execute a full capture session. Rejects concurrent invocations."""
        if not self._run_lock.acquire(blocking=False):
            raise RuntimeError("Một phiên chụp đang diễn ra. Không thể bấm START nhiều lần.")

        self._active = True
        cb = callbacks or CaptureCallbacks()
        saved_paths: list[Path] = []

        try:
            if not camera.is_connected():
                raise CameraDisconnectedError("Camera chưa kết nối. Không thể bắt đầu phiên chụp.")

            cam_info = camera.get_camera_info()
            metadata, session_dir = self.session_manager.create_session(
                camera_info=cam_info,
                template_id=template_id,
                template_name=template_name,
                photo_count_target=photo_count,
            )
            metadata.status = SessionStatus.CAPTURING.value
            self.session_manager.save_metadata(session_dir, metadata)

            try:
                for shot_num in range(1, photo_count + 1):
                    if shot_num == 1:
                        proceed = self._countdown(
                            initial_countdown_sec,
                            shot_num,
                            photo_count,
                            is_initial=True,
                            callbacks=cb,
                            cancel_event=cancel_event,
                        )
                    else:
                        proceed = self._countdown(
                            interval_sec,
                            shot_num,
                            photo_count,
                            is_initial=False,
                            callbacks=cb,
                            cancel_event=cancel_event,
                        )
                        # Final 3-2-1 cue if interval >= 3? Keep explicit countdown cue via on_waiting_next
                    if not proceed:
                        raise CameraError("Phiên chụp đã bị hủy.")

                    if cb.on_shutter:
                        cb.on_shutter(shot_num, photo_count)

                    photo_path = session_dir / f"original_{shot_num:02d}.jpg"
                    camera.capture_photo(photo_path)
                    saved_paths.append(photo_path)
                    metadata.original_photos.append(photo_path.name)
                    self.session_manager.save_metadata(session_dir, metadata)

                    if cb.on_photo_saved:
                        cb.on_photo_saved(shot_num, photo_count, photo_path)

                metadata.status = SessionStatus.COMPOSING.value
                self.session_manager.save_metadata(session_dir, metadata)
                return CaptureResult(
                    success=True,
                    metadata=metadata,
                    session_dir=session_dir,
                    photo_paths=saved_paths,
                )

            except Exception as exc:
                # Preserve all captured photos on error — NEVER delete saved_paths
                err_msg = str(exc)
                metadata.status = (
                    SessionStatus.PARTIAL_ERROR.value if saved_paths else SessionStatus.FAILED.value
                )
                metadata.error_message = err_msg
                self.session_manager.save_metadata(session_dir, metadata)
                logger.error(
                    "Session %s interrupted (%d/%d saved): %s",
                    metadata.session_id,
                    len(saved_paths),
                    photo_count,
                    err_msg,
                )
                if cb.on_error:
                    cb.on_error(err_msg, list(saved_paths))
                return CaptureResult(
                    success=False,
                    metadata=metadata,
                    session_dir=session_dir,
                    photo_paths=saved_paths,
                    error_message=err_msg,
                )
        finally:
            self._active = False
            self._run_lock.release()
