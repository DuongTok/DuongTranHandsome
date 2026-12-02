"""Domain models for Digital Photobooth."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class SessionStatus(str, Enum):
    """Lifecycle status of a capture session."""

    CREATED = "created"
    CAPTURING = "capturing"
    COMPOSING = "composing"
    COMPLETED = "completed"
    PARTIAL_ERROR = "partial_error"
    FAILED = "failed"
    RETAKEN = "retaken"


@dataclass
class CameraInfo:
    """Metadata describing the active camera device."""

    provider_type: str
    name: str
    device_id: str
    resolution: tuple[int, int]
    connected: bool
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_type": self.provider_type,
            "name": self.name,
            "device_id": self.device_id,
            "resolution": list(self.resolution),
            "connected": self.connected,
            "details": self.details,
        }


@dataclass
class PhotoSlot:
    """Normalized or pixel slot definition inside a template layout."""

    x: int
    y: int
    width: int
    height: int
    border_width: int = 0
    border_color: str = "#FFFFFF"
    fit_mode: str = "cover"  # "cover" (crop without distortion) or "contain"


@dataclass
class TemplateConfig:
    """Template layout configuration loaded from templates/<id>/template.json."""

    template_id: str
    name: str
    layout_type: str  # e.g., "photostrip" or "grid_2x2"
    canvas_width: int
    canvas_height: int
    background_color: str
    photo_count: int
    slots: list[PhotoSlot]
    overlay_path: str | None = None
    logo_box: tuple[int, int, int, int] | None = None  # x, y, w, h
    title_pos: tuple[int, int] | None = None
    title_font_size: int = 40
    title_color: str = "#0B192C"
    date_pos: tuple[int, int] | None = None
    date_font_size: int = 24
    date_color: str = "#334155"
    spacing: int = 24
    photo_border_width: int = 6
    photo_border_color: str = "#FFFFFF"
    source_dir: str = ""


@dataclass
class SessionMetadata:
    """Persistent metadata stored in each session's metadata.json."""

    session_id: str
    token: str
    event_name: str
    event_folder: str
    created_at: str
    camera: dict[str, Any]
    photo_count_target: int
    template_id: str
    template_name: str
    original_photos: list[str] = field(default_factory=list)
    final_photo: str = ""
    qr_code_path: str = ""
    share_url: str = ""
    status: str = SessionStatus.CREATED.value
    error_message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SessionMetadata":
        return cls(
            session_id=data["session_id"],
            token=data["token"],
            event_name=data.get("event_name", ""),
            event_folder=data.get("event_folder", ""),
            created_at=data.get("created_at", ""),
            camera=data.get("camera", {}),
            photo_count_target=int(data.get("photo_count_target", 4)),
            template_id=data.get("template_id", ""),
            template_name=data.get("template_name", ""),
            original_photos=list(data.get("original_photos", [])),
            final_photo=data.get("final_photo", ""),
            qr_code_path=data.get("qr_code_path", ""),
            share_url=data.get("share_url", ""),
            status=data.get("status", SessionStatus.CREATED.value),
            error_message=data.get("error_message", ""),
        )
