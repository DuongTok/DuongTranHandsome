"""Application configuration loader, saver, and relative-path resolver."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any


def get_project_root() -> Path:
    """Return the root directory of the project without hardcoding absolute paths."""
    return Path(__file__).resolve().parents[2]


def sanitize_folder_name(name: str) -> str:
    """Sanitize event folder name to prevent invalid filesystem characters."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name.strip())
    cleaned = re.sub(r"\s+", "_", cleaned).strip("._")
    return cleaned or "Default_Event"


@dataclass
class CameraConfig:
    provider_type: str = "webcam"  # "webcam", "mock", or "canon650d" (Stage 2)
    device_index: int = 0
    frame_width: int = 1280
    frame_height: int = 720
    mirror_preview: bool = True


@dataclass
class CaptureConfig:
    photo_count: int = 4
    initial_countdown_sec: int = 3
    interval_sec: int = 5
    allow_retake: bool = True
    auto_return_sec: int = 45
    sound_enabled: bool = True


@dataclass
class SharingConfig:
    mode: str = "lan"
    port: int = 8080
    manual_ip: str = ""
    wifi_ssid: str = ""
    wifi_password: str = ""


@dataclass
class UIConfig:
    fullscreen: bool = False
    admin_pin: str = "1234"
    accent_color: str = "#0EA5E9"
    primary_dark: str = "#0B192C"


@dataclass
class AppConfig:
    event_name: str = "DIGITAL PHOTOBOOTH 2026"
    event_folder: str = "NITC_Event_2026"
    event_date: str = field(default_factory=lambda: date.today().isoformat())
    storage_root: str = "Photobooth"
    templates_dir: str = "templates"
    logo_path: str = "assets/logo_default.png"
    active_template_id: str = "photostrip_classic"
    camera: CameraConfig = field(default_factory=CameraConfig)
    capture: CaptureConfig = field(default_factory=CaptureConfig)
    sharing: SharingConfig = field(default_factory=SharingConfig)
    ui: UIConfig = field(default_factory=UIConfig)

    def resolve_path(self, raw_path: str, base_dir: Path | None = None) -> Path:
        """Resolve a config path relative to base_dir (defaults to project root)."""
        root = base_dir or get_project_root()
        p = Path(raw_path)
        return p if p.is_absolute() else (root / p)

    def validate(self) -> None:
        """Clamp and validate configuration constraints."""
        self.capture.photo_count = max(1, min(10, int(self.capture.photo_count)))
        self.capture.initial_countdown_sec = max(1, min(30, int(self.capture.initial_countdown_sec)))
        self.capture.interval_sec = max(1, min(30, int(self.capture.interval_sec)))
        self.capture.auto_return_sec = max(5, min(300, int(self.capture.auto_return_sec)))
        self.sharing.port = max(1024, min(65535, int(self.sharing.port)))
        self.camera.device_index = max(0, int(self.camera.device_index))
        self.event_folder = sanitize_folder_name(self.event_folder or self.event_name)
        if not self.ui.admin_pin:
            self.ui.admin_pin = "1234"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        cfg = cls(
            event_name=data.get("event_name", cls.event_name),
            event_folder=data.get("event_folder", cls.event_folder),
            event_date=data.get("event_date", date.today().isoformat()),
            storage_root=data.get("storage_root", cls.storage_root),
            templates_dir=data.get("templates_dir", cls.templates_dir),
            logo_path=data.get("logo_path", cls.logo_path),
            active_template_id=data.get("active_template_id", cls.active_template_id),
            camera=CameraConfig(**data.get("camera", {})),
            capture=CaptureConfig(**data.get("capture", {})),
            sharing=SharingConfig(**data.get("sharing", {})),
            ui=UIConfig(**data.get("ui", {})),
        )
        cfg.validate()
        return cfg

    @classmethod
    def load(cls, config_path: Path | None = None) -> "AppConfig":
        """Load config from JSON, creating defaults if missing."""
        path = config_path or (get_project_root() / "config.json")
        if not path.exists():
            cfg = cls()
            cfg.validate()
            cfg.save(path)
            return cfg
        with path.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        return cls.from_dict(raw)

    def save(self, config_path: Path | None = None) -> Path:
        """Persist current configuration atomically to JSON."""
        self.validate()
        path = config_path or (get_project_root() / "config.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".json.tmp")
        with tmp_path.open("w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        tmp_path.replace(path)
        return path
