"""Tests for photo compositing, multiple templates, aspect ratio safety, and PNG slot detection."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from app.imaging.compositor import PhotoCompositor, fit_image_without_distortion
from app.imaging.template_loader import (
    detect_transparent_slots,
    discover_templates,
    ensure_default_assets,
)


def _make_sample_photos(folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    specs = [
        ("p1_landscape.jpg", (1600, 900), (220, 50, 50)),
        ("p2_portrait.jpg", (900, 1600), (50, 180, 70)),
        ("p3_square.jpg", (1000, 1000), (50, 90, 220)),
        ("p4_43.jpg", (1200, 900), (230, 170, 30)),
    ]
    paths: list[Path] = []
    for name, size, color in specs:
        img = Image.new("RGB", size, color)
        draw = ImageDraw.Draw(img)
        cx, cy = size[0] // 2, size[1] // 2
        r = min(size) // 4
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255))
        out = folder / name
        img.save(out, format="JPEG", quality=95)
        paths.append(out)
    return paths


def test_fit_image_without_distortion_preserves_aspect():
    src = Image.new("RGB", (1600, 800), (10, 20, 30))
    fitted = fit_image_without_distortion(src, 400, 400, fit_mode="cover")
    assert fitted.size == (400, 400)


def test_compose_prom_frames(tmp_path: Path):
    templates_dir = tmp_path / "templates"
    assets_dir = tmp_path / "assets"
    ensure_default_assets(templates_dir=templates_dir, assets_dir=assets_dir)
    templates = discover_templates(templates_dir)
    assert list(templates.keys()) == ["prom_night_1", "prom_night_2", "prom_night_3", "prom_night_4"]

    photos = _make_sample_photos(tmp_path / "inputs")
    compositor = PhotoCompositor()
    logo_path = assets_dir / "logo_default.png"

    for tid, tpl in templates.items():
        out_path = tmp_path / f"final_{tid}.jpg"
        result = compositor.compose(
            photo_paths=photos,
            template=tpl,
            output_path=out_path,
            event_name="THE LAST DANCE • PROM NIGHT NITC 2026",
            event_date="2026-12-19",
            logo_path=logo_path,
        )
        assert result.is_file()
        with Image.open(result) as im:
            assert im.size == (tpl.canvas_width, tpl.canvas_height)
            assert im.format == "JPEG"


def test_auto_detect_transparent_png_slots(tmp_path: Path):
    # Create an opaque PNG frame with 4 transparent rectangular windows
    png_path = tmp_path / "custom_frame.png"
    frame = Image.new("RGBA", (900, 2700), (20, 40, 80, 255))
    draw = ImageDraw.Draw(frame)
    expected = [(70, 120, 760, 500), (70, 660, 760, 500), (70, 1200, 760, 500), (70, 1740, 760, 500)]
    for x, y, w, h in expected:
        draw.rectangle([x, y, x + w - 1, y + h - 1], fill=(0, 0, 0, 0))
    frame.save(png_path, format="PNG")

    slots = detect_transparent_slots(png_path)
    assert len(slots) == 4
    for slot, (ex, ey, ew, eh) in zip(slots, expected):
        assert abs(slot.x - ex) <= 2
        assert abs(slot.y - ey) <= 2
        assert abs(slot.width - ew) <= 2
        assert abs(slot.height - eh) <= 2


def test_custom_template_without_code_changes(tmp_path: Path):
    templates_dir = tmp_path / "templates"
    custom_dir = templates_dir / "custom_event"
    custom_dir.mkdir(parents=True)
    custom_json = {
        "template_id": "custom_event",
        "name": "Custom Template",
        "layout_type": "grid_2x2",
        "canvas_width": 1000,
        "canvas_height": 800,
        "background_color": "#111827",
        "photo_count": 4,
        "slots": [
            {"x": 40, "y": 40, "width": 440, "height": 340},
            {"x": 520, "y": 40, "width": 440, "height": 340},
            {"x": 40, "y": 420, "width": 440, "height": 340},
            {"x": 520, "y": 420, "width": 440, "height": 340},
        ],
    }
    (custom_dir / "template.json").write_text(json.dumps(custom_json), encoding="utf-8")

    templates = discover_templates(templates_dir)
    assert "custom_event" in templates
    photos = _make_sample_photos(tmp_path / "inputs")
    out = tmp_path / "custom_out.jpg"
    PhotoCompositor().compose(photos, templates["custom_event"], out, "Custom", "2026-12-18")
    with Image.open(out) as im:
        assert im.size == (1000, 800)


def test_prom_night_templates_are_distinct_and_valid():
    templates = discover_templates()
    assert list(templates.keys()) == ["prom_night_1", "prom_night_2", "prom_night_3", "prom_night_4"]
    names = {t.name for t in templates.values()}
    assert len(names) == 4
    for tid, tpl in templates.items():
        assert len(tpl.slots) == 4, f"{tid} should have 4 slots"
    # 2 vertical photostrips (900x2700) + 2 horizontal 2x2 rectangular cards (1800x1200)
    vertical = [t for t in templates.values() if t.canvas_height > t.canvas_width]
    horizontal = [t for t in templates.values() if t.canvas_width > t.canvas_height]
    assert len(vertical) == 2
    assert len(horizontal) == 2
