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
    provider_type: str = "canon"  # "canon" (production) or "mock" (automated tests)
    canon_backend: str = "digicamcontrol"  # "digicamcontrol" or "edsdk"
    digicam_url: str = "http://127.0.0.1:5513"
    digicam_exe_dir: str = ""
    live_view_enabled: bool = True
    use_autofocus: bool = False  # False = capturenoaf (khuyên dùng cùng MF cho Photobooth, không bị xoay lens/lỗi 8D01)
    capture_timeout_sec: int = 15
    mirror_preview: bool = False
    frame_width: int = 1280
    frame_height: int = 720


@dataclass
class CaptureConfig:
    photo_count: int = 6
    initial_countdown_sec: int = 3
    interval_sec: int = 5
    allow_retake: bool = True
    select_frame_after_capture: bool = True
    auto_return_sec: int = 45
    sound_enabled: bool = True


@dataclass
class SharingConfig:
    mode: str = "public"  # "public" (Cloudflare Tunnel HTTPS) or "lan"
    port: int = 8080
    fallback_to_lan: bool = True
    cloudflared_path: str = "tools/cloudflared.exe"
    manual_ip: str = ""
    wifi_ssid: str = ""
    wifi_password: str = ""


@dataclass
class UIConfig:
    fullscreen: bool = False
    admin_pin: str = "1234"
    accent_color: str = "#E5B34B"
    primary_dark: str = "#2B0409"


def _filter_dataclass_fields(cls, raw: dict[str, Any]) -> dict[str, Any]:
    valid_keys = set(cls.__dataclass_fields__.keys())
    return {k: v for k, v in raw.items() if k in valid_keys}


@dataclass
class AppConfig:
    event_name: str = "THE LAST DANCE • PROM NIGHT NITC 2026"
    event_folder: str = "NITC_Event_2026"
    # Để trống = mỗi lượt chụp tự in ngày hôm nay (xem effective_event_date).
    # Không lưu ngày cụ thể làm mặc định, kẻo config.json giữ mãi ngày đầu tiên mở app.
    event_date: str = ""
    storage_root: str = "Photobooth"
    templates_dir: str = "templates"
    logo_path: str = "assets/logo_default.png"
    active_template_id: str = "prom_night_1"
    camera: CameraConfig = field(default_factory=CameraConfig)
    capture: CaptureConfig = field(default_factory=CaptureConfig)
    sharing: SharingConfig = field(default_factory=SharingConfig)
    ui: UIConfig = field(default_factory=UIConfig)

    def resolve_path(self, raw_path: str, base_dir: Path | None = None) -> Path:
        """Resolve a config path relative to base_dir (defaults to project root)."""
        root = base_dir or get_project_root()
        p = Path(raw_path)
        return p if p.is_absolute() else (root / p)

    def effective_event_date(self) -> str:
        """Ngày in lên ảnh: ngày Admin nhập, hoặc hôm nay nếu ô ngày để trống."""
        return self.event_date.strip() or date.today().isoformat()

    def validate(self) -> None:
        """Clamp and validate configuration constraints."""
        self.capture.photo_count = max(1, min(10, int(self.capture.photo_count)))
        self.capture.initial_countdown_sec = max(1, min(30, int(self.capture.initial_countdown_sec)))
        self.capture.interval_sec = max(1, min(30, int(self.capture.interval_sec)))
        self.capture.auto_return_sec = max(5, min(300, int(self.capture.auto_return_sec)))
        self.camera.capture_timeout_sec = max(5, min(60, int(self.camera.capture_timeout_sec)))
        self.sharing.port = max(0, min(65535, int(self.sharing.port)))
        if self.sharing.port and self.sharing.port < 1024:
            self.sharing.port = 8080
        if self.sharing.mode not in ("public", "lan"):
            self.sharing.mode = "public"
        if self.camera.provider_type not in ("canon", "mock"):
            self.camera.provider_type = "canon"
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
            event_date=str(data.get("event_date", "") or ""),
            storage_root=data.get("storage_root", cls.storage_root),
            templates_dir=data.get("templates_dir", cls.templates_dir),
            logo_path=data.get("logo_path", cls.logo_path),
            active_template_id=data.get("active_template_id", cls.active_template_id),
            camera=CameraConfig(**_filter_dataclass_fields(CameraConfig, data.get("camera", {}))),
            capture=CaptureConfig(**_filter_dataclass_fields(CaptureConfig, data.get("capture", {}))),
            sharing=SharingConfig(**_filter_dataclass_fields(SharingConfig, data.get("sharing", {}))),
            ui=UIConfig(**_filter_dataclass_fields(UIConfig, data.get("ui", {}))),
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
