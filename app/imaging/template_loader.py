"""Loads template definitions, auto-detects transparent PNG slots, and provides sample frames."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw

from app.core.config import get_project_root
from app.core.logger import get_logger
from app.core.models import PhotoSlot, TemplateConfig

logger = get_logger("imaging.templates")


def detect_transparent_slots(png_path: Path, min_area_ratio: float = 0.03) -> list[PhotoSlot]:
    """Detect rectangular transparent photo windows inside an RGBA PNG frame overlay.

    Useful when dropping custom designed PNG frames into templates/.
    Returns slots sorted top-to-bottom, then left-to-right.
    """
    with Image.open(png_path) as img:
        rgba = np.asarray(img.convert("RGBA"))
    h, w = rgba.shape[:2]
    alpha = rgba[:, :, 3]
    transparent_mask = (alpha < 128).astype(np.uint8)

    num_labels, _labels, stats, _centroids = cv2.connectedComponentsWithStats(transparent_mask, connectivity=8)
    min_area = int(w * h * min_area_ratio)
    raw_boxes: list[tuple[int, int, int, int]] = []
    for lbl in range(1, num_labels):
        x = int(stats[lbl, cv2.CC_STAT_LEFT])
        y = int(stats[lbl, cv2.CC_STAT_TOP])
        bw = int(stats[lbl, cv2.CC_STAT_WIDTH])
        bh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        # Exclude full-canvas outer border if it touches all 4 edges
        if area < min_area or (bw >= w - 4 and bh >= h - 4):
            continue
        raw_boxes.append((x, y, bw, bh))

    # Sort row-major (bucket y by 50px tolerance so 2x2 grid rows stay left-to-right)
    raw_boxes.sort(key=lambda b: (b[1] // 50, b[0]))
    return [
        PhotoSlot(x=x, y=y, width=bw, height=bh, border_width=0, fit_mode="cover")
        for x, y, bw, bh in raw_boxes
    ]


def ensure_default_assets(
    templates_dir: Path | None = None,
    assets_dir: Path | None = None,
) -> None:
    """Create default logo and 4 distinct sample frames if missing."""
    t_dir = templates_dir or (get_project_root() / "templates")
    a_dir = assets_dir or (get_project_root() / "assets")
    t_dir.mkdir(parents=True, exist_ok=True)
    a_dir.mkdir(parents=True, exist_ok=True)

    logo_path = a_dir / "logo_default.png"
    if not logo_path.exists():
        _create_default_logo(logo_path)

    _ensure_photostrip_template(
        t_dir / "photostrip_classic",
        template_id="photostrip_classic",
        name="Khung Dọc Xanh Navy (Classic)",
        bg_color="#0B192C",
        border_color="#FFFFFF",
        accent_rgba=(56, 189, 248, 220),
        title_color="#FFFFFF",
        date_color="#7DD3FC",
    )
    _ensure_photostrip_template(
        t_dir / "photostrip_minimal_white",
        template_id="photostrip_minimal_white",
        name="Khung Dọc Trắng Tối Giản",
        bg_color="#FFFFFF",
        border_color="#E2E8F0",
        accent_rgba=(15, 23, 42, 220),
        title_color="#0F172A",
        date_color="#475569",
    )
    _ensure_photostrip_template(
        t_dir / "photostrip_pastel_pink",
        template_id="photostrip_pastel_pink",
        name="Khung Dọc Hồng Pastel",
        bg_color="#FDF2F8",
        border_color="#FBCFE8",
        accent_rgba=(236, 72, 153, 210),
        title_color="#831843",
        date_color="#BE185D",
    )
    _ensure_grid_2x2_template(t_dir / "grid_2x2_modern")


def _create_default_logo(path: Path) -> None:
    size = 320
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([12, 12, size - 12, size - 12], fill=(14, 165, 233, 255), outline=(255, 255, 255, 255), width=10)
    draw.ellipse([36, 36, size - 36, size - 36], fill=(11, 25, 44, 255))
    draw.rounded_rectangle([84, 108, 236, 214], radius=22, outline=(255, 255, 255, 255), width=10)
    draw.rounded_rectangle([128, 86, 192, 114], radius=8, fill=(255, 255, 255, 255))
    draw.ellipse([124, 125, 196, 197], outline=(56, 189, 248, 255), width=10)
    draw.ellipse([146, 147, 174, 175], fill=(255, 255, 255, 255))
    img.save(path, format="PNG")


def _ensure_photostrip_template(
    folder: Path,
    template_id: str,
    name: str,
    bg_color: str,
    border_color: str,
    accent_rgba: tuple[int, int, int, int],
    title_color: str,
    date_color: str,
) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    json_path = folder / "template.json"
    overlay_path = folder / "overlay.png"

    w, h = 900, 2700
    slots = [
        {"x": 70, "y": 140, "width": 760, "height": 500, "fit_mode": "cover"},
        {"x": 70, "y": 672, "width": 760, "height": 500, "fit_mode": "cover"},
        {"x": 70, "y": 1204, "width": 760, "height": 500, "fit_mode": "cover"},
        {"x": 70, "y": 1736, "width": 760, "height": 500, "fit_mode": "cover"},
    ]

    if not json_path.exists():
        data: dict[str, Any] = {
            "template_id": template_id,
            "name": name,
            "layout_type": "photostrip",
            "canvas_width": w,
            "canvas_height": h,
            "background_color": bg_color,
            "photo_count": 4,
            "spacing": 32,
            "photo_border_width": 8,
            "photo_border_color": border_color,
            "overlay_file": "overlay.png",
            "logo_box": [375, 2275, 150, 150],
            "title_pos": [450, 2465],
            "title_font_size": 42,
            "title_color": title_color,
            "date_pos": [450, 2540],
            "date_font_size": 26,
            "date_color": date_color,
            "slots": slots,
        }
        json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    if not overlay_path.exists():
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        draw.rectangle([20, 20, w - 20, h - 20], outline=accent_rgba, width=6)
        draw.rounded_rectangle([270, 56, 630, 88], radius=16, fill=accent_rgba)
        overlay.save(overlay_path, format="PNG")


def _ensure_grid_2x2_template(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    json_path = folder / "template.json"
    overlay_path = folder / "overlay.png"

    w, h = 1800, 1200
    slots = [
        {"x": 64, "y": 190, "width": 814, "height": 458, "fit_mode": "cover"},
        {"x": 922, "y": 190, "width": 814, "height": 458, "fit_mode": "cover"},
        {"x": 64, "y": 684, "width": 814, "height": 458, "fit_mode": "cover"},
        {"x": 922, "y": 684, "width": 814, "height": 458, "fit_mode": "cover"},
    ]

    if not json_path.exists():
        data: dict[str, Any] = {
            "template_id": "grid_2x2_modern",
            "name": "Lưới 2x2 Ngang (Modern Blue)",
            "layout_type": "grid_2x2",
            "canvas_width": w,
            "canvas_height": h,
            "background_color": "#F8FAFC",
            "photo_count": 4,
            "spacing": 36,
            "photo_border_width": 8,
            "photo_border_color": "#0EA5E9",
            "overlay_file": "overlay.png",
            "logo_box": [64, 30, 126, 126],
            "title_pos": [216, 46],
            "title_font_size": 46,
            "title_color": "#0B192C",
            "date_pos": [216, 108],
            "date_font_size": 26,
            "date_color": "#0284C7",
            "slots": slots,
        }
        json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    if not overlay_path.exists():
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        draw.rectangle([18, 18, w - 18, h - 18], outline=(11, 25, 44, 210), width=8)
        draw.line([(64, 168), (w - 64, 168)], fill=(14, 165, 233, 200), width=4)
        overlay.save(overlay_path, format="PNG")


def load_template(template_dir: Path) -> TemplateConfig:
    """Parse a template.json file from a template folder."""
    json_path = template_dir / "template.json"
    with json_path.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    slots = [
        PhotoSlot(
            x=int(s["x"]),
            y=int(s["y"]),
            width=int(s["width"]),
            height=int(s["height"]),
            border_width=int(s.get("border_width", raw.get("photo_border_width", 0))),
            border_color=str(s.get("border_color", raw.get("photo_border_color", "#FFFFFF"))),
            fit_mode=str(s.get("fit_mode", "cover")),
        )
        for s in raw.get("slots", [])
    ]

    overlay_file = raw.get("overlay_file")
    overlay_path = None
    if overlay_file:
        candidate = template_dir / str(overlay_file)
        if candidate.is_file():
            overlay_path = str(candidate)

    # Auto-detect slots if template.json omitted them and overlay.png has transparent windows
    if not slots and overlay_path:
        slots = detect_transparent_slots(Path(overlay_path))

    logo_raw = raw.get("logo_box")
    logo_box = tuple(int(v) for v in logo_raw) if logo_raw and len(logo_raw) == 4 else None
    title_raw = raw.get("title_pos")
    title_pos = (int(title_raw[0]), int(title_raw[1])) if title_raw and len(title_raw) == 2 else None
    date_raw = raw.get("date_pos")
    date_pos = (int(date_raw[0]), int(date_raw[1])) if date_raw and len(date_raw) == 2 else None

    return TemplateConfig(
        template_id=str(raw.get("template_id", template_dir.name)),
        name=str(raw.get("name", template_dir.name)),
        layout_type=str(raw.get("layout_type", "custom")),
        canvas_width=int(raw["canvas_width"]),
        canvas_height=int(raw["canvas_height"]),
        background_color=str(raw.get("background_color", "#FFFFFF")),
        photo_count=int(raw.get("photo_count", len(slots))),
        slots=slots,
        overlay_path=overlay_path,
        logo_box=logo_box,  # type: ignore[arg-type]
        title_pos=title_pos,
        title_font_size=int(raw.get("title_font_size", 40)),
        title_color=str(raw.get("title_color", "#0B192C")),
        date_pos=date_pos,
        date_font_size=int(raw.get("date_font_size", 24)),
        date_color=str(raw.get("date_color", "#334155")),
        spacing=int(raw.get("spacing", 24)),
        photo_border_width=int(raw.get("photo_border_width", 0)),
        photo_border_color=str(raw.get("photo_border_color", "#FFFFFF")),
        source_dir=str(template_dir),
    )


def discover_templates(templates_dir: Path | None = None) -> dict[str, TemplateConfig]:
    """Load all valid templates inside templates_dir keyed by template_id."""
    t_dir = templates_dir or (get_project_root() / "templates")
    ensure_default_assets(templates_dir=t_dir)
    found: dict[str, TemplateConfig] = {}
    for child in sorted(t_dir.iterdir()):
        if child.is_dir() and (child / "template.json").is_file():
            try:
                tpl = load_template(child)
                found[tpl.template_id] = tpl
            except Exception as exc:
                logger.warning("Skipping invalid template in %s: %s", child, exc)
    return found
