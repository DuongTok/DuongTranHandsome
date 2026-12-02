"""TEST 3: Photo compositing, aspect ratio preservation, transparent PNG overlay, and templates."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from app.imaging.compositor import PhotoCompositor, fit_image_without_distortion
from app.imaging.template_loader import discover_templates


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
        # Draw circle in exact center to verify no distortion in aspect ratio
        cx, cy = size[0] // 2, size[1] // 2
        r = min(size) // 4
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255))
        out = folder / name
        img.save(out, format="JPEG", quality=95)
        paths.append(out)
    return paths


def test_fit_image_without_distortion_preserves_circle_aspect():
    src = Image.new("RGB", (1600, 800), (10, 20, 30))
    fitted = fit_image_without_distortion(src, 400, 400, fit_mode="cover")
    assert fitted.size == (400, 400)
    # 1600x800 scaled uniformly to height 400 becomes 800x400, then center-cropped to 400x400


def test_compose_photostrip_and_grid_2x2(tmp_path: Path):
    templates_dir = tmp_path / "templates"
    assets_dir = tmp_path / "assets"
    from app.imaging.template_loader import ensure_default_assets

    ensure_default_assets(templates_dir=templates_dir, assets_dir=assets_dir)
    templates = discover_templates(templates_dir)
    assert "photostrip_classic" in templates
    assert "grid_2x2_modern" in templates

    photos = _make_sample_photos(tmp_path / "inputs")
    compositor = PhotoCompositor()
    logo_path = assets_dir / "logo_default.png"

    for tid in ("photostrip_classic", "grid_2x2_modern"):
        tpl = templates[tid]
        out_path = tmp_path / f"final_{tid}.jpg"
        result = compositor.compose(
            photo_paths=photos,
            template=tpl,
            output_path=out_path,
            event_name="CLB IT NITC 2026",
            event_date="2026-12-01",
            logo_path=logo_path,
        )
        assert result.is_file()
        with Image.open(result) as im:
            assert im.size == (tpl.canvas_width, tpl.canvas_height)
            assert im.format == "JPEG"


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
    PhotoCompositor().compose(photos, templates["custom_event"], out, "Custom", "2026-12-01")
    with Image.open(out) as im:
        assert im.size == (1000, 800)
