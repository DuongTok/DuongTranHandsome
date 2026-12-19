"""Loads template definitions, auto-detects transparent PNG slots, and manages Prom frames."""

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
    """Detect rectangular/oval transparent photo windows inside an RGBA PNG frame overlay."""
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
        if area < min_area or (bw >= w - 4 and bh >= h - 4):
            continue
        raw_boxes.append((x, y, bw, bh))

    raw_boxes.sort(key=lambda b: (b[1] // 50, b[0]))
    return [
        PhotoSlot(x=x, y=y, width=bw, height=bh, border_width=0, fit_mode="cover")
        for x, y, bw, bh in raw_boxes
    ]


def ensure_default_assets(
    templates_dir: Path | None = None,
    assets_dir: Path | None = None,
) -> None:
    """Ensure default Prom emblem logo exists; only seed fallback frames if templates_dir is empty."""
    t_dir = templates_dir or (get_project_root() / "templates")
    a_dir = assets_dir or (get_project_root() / "assets")
    t_dir.mkdir(parents=True, exist_ok=True)
    a_dir.mkdir(parents=True, exist_ok=True)

    logo_path = a_dir / "logo_default.png"
    _create_prom_emblem_logo(logo_path)

    # Only generate minimal fallback frames when templates_dir has zero templates (e.g., isolated tmp_path tests)
    existing = [d for d in t_dir.iterdir() if d.is_dir() and (d / "template.json").is_file()]
    if not existing:
        _ensure_fallback_prom_template(
            t_dir / "prom_night_1",
            template_id="prom_night_1",
            name="Prom Night NITC 2026 (Dọc 1 - Oval)",
            bg_color="#FFFDF7",
            layout_type="photostrip",
        )
        _ensure_fallback_prom_template(
            t_dir / "prom_night_2",
            template_id="prom_night_2",
            name="Prom Night NITC 2026 (Dọc 2 - Disco)",
            bg_color="#2A050A",
            layout_type="photostrip",
        )
        _ensure_fallback_prom_template(
            t_dir / "prom_night_3",
            template_id="prom_night_3",
            name="Prom Night NITC 2026 (Ngang 1 - Vintage)",
            bg_color="#FFFDF7",
            layout_type="grid_2x2",
        )
        _ensure_fallback_prom_template(
            t_dir / "prom_night_4",
            template_id="prom_night_4",
            name="Prom Night NITC 2026 (Ngang 2 - Disco)",
            bg_color="#2A050A",
            layout_type="grid_2x2",
        )


def _create_prom_emblem_logo(path: Path) -> None:
    """Create a velvet-crimson & champagne-gold disco star emblem."""
    size = 320
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Outer champagne gold ring + deep burgundy velvet disc
    draw.ellipse([10, 10, size - 10, size - 10], fill=(74, 8, 18, 255), outline=(229, 179, 75, 255), width=10)
    draw.ellipse([28, 28, size - 28, size - 28], outline=(245, 224, 172, 190), width=3)
    # Four-point gold sparkle star in center
    cx, cy = size // 2, size // 2
    outer_r, inner_r = 92, 24
    star_pts = [
        (cx, cy - outer_r),
        (cx + inner_r, cy - inner_r),
        (cx + outer_r, cy),
        (cx + inner_r, cy + inner_r),
        (cx, cy + outer_r),
        (cx - inner_r, cy + inner_r),
        (cx - outer_r, cy),
        (cx - inner_r, cy - inner_r),
    ]
    draw.polygon(star_pts, fill=(242, 201, 107, 255), outline=(255, 245, 210, 255))
    # Small accent sparkles
    for sx, sy, sr in [(cx - 64, cy - 64, 14), (cx + 66, cy - 58, 12), (cx + 58, cy + 66, 14)]:
        draw.polygon(
            [(sx, sy - sr), (sx + sr // 3, sy - sr // 3), (sx + sr, sy), (sx + sr // 3, sy + sr // 3),
             (sx, sy + sr), (sx - sr // 3, sy + sr // 3), (sx - sr, sy), (sx - sr // 3, sy - sr // 3)],
            fill=(255, 240, 190, 230),
        )
    img.save(path, format="PNG")


def _ensure_fallback_prom_template(
    folder: Path,
    template_id: str,
    name: str,
    bg_color: str,
    layout_type: str = "photostrip",
) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    json_path = folder / "template.json"
    overlay_path = folder / "overlay.png"
    if layout_type == "grid_2x2":
        w, h = 1800, 1200
        slots = [
            {"x": 76, "y": 92, "width": 586, "height": 494, "fit_mode": "cover"},
            {"x": 688, "y": 92, "width": 586, "height": 494, "fit_mode": "cover"},
            {"x": 76, "y": 614, "width": 586, "height": 494, "fit_mode": "cover"},
            {"x": 688, "y": 614, "width": 586, "height": 494, "fit_mode": "cover"},
        ]
    else:
        w, h = 900, 2700
        slots = [
            {"x": 90, "y": 404, "width": 720, "height": 412, "fit_mode": "cover"},
            {"x": 90, "y": 856, "width": 720, "height": 412, "fit_mode": "cover"},
            {"x": 90, "y": 1308, "width": 720, "height": 412, "fit_mode": "cover"},
            {"x": 90, "y": 1760, "width": 720, "height": 412, "fit_mode": "cover"},
        ]
    if not json_path.exists():
        data: dict[str, Any] = {
            "template_id": template_id,
            "name": name,
            "layout_type": layout_type,
            "canvas_width": w,
            "canvas_height": h,
            "background_color": bg_color,
            "photo_count": 4,
            "spacing": 0,
            "photo_border_width": 0,
            "photo_border_color": "#E5B34B",
            "overlay_file": "overlay.png",
            "slots": slots,
        }
        json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if not overlay_path.exists():
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        draw.rectangle([18, 18, w - 18, h - 18], outline=(229, 179, 75, 230), width=8)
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
        title_color=str(raw.get("title_color", "#4A0912")),
        date_pos=date_pos,
        date_font_size=int(raw.get("date_font_size", 24)),
        date_color=str(raw.get("date_color", "#8B5E1A")),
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
