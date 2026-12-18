"""High-quality photo compositing and fast in-memory preview rendering."""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps

from app.core.logger import get_logger
from app.core.models import PhotoSlot, TemplateConfig

logger = get_logger("imaging.compositor")


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Locate a Unicode-capable system font (Vietnamese safe) with clean fallback."""
    windir = Path(os.environ.get("WINDIR", "C:/Windows"))
    candidates = [
        windir / "Fonts" / ("segoeuib.ttf" if bold else "segoeui.ttf"),
        windir / "Fonts" / ("arialbd.ttf" if bold else "arial.ttf"),
        Path(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            if bold
            else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        ),
    ]
    for path in candidates:
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def fit_image_without_distortion(
    src: Image.Image,
    target_w: int,
    target_h: int,
    fit_mode: str = "cover",
    bg_color: tuple[int, int, int, int] = (0, 0, 0, 255),
) -> Image.Image:
    """Resize and crop/pad src to (target_w, target_h) preserving exact aspect ratio."""
    img = ImageOps.exif_transpose(src).convert("RGBA")
    src_w, src_h = img.size
    if src_w <= 0 or src_h <= 0:
        raise ValueError("Invalid source image dimensions.")

    if fit_mode == "contain":
        scale = min(target_w / src_w, target_h / src_h)
        new_w = max(1, round(src_w * scale))
        new_h = max(1, round(src_h * scale))
        resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (target_w, target_h), bg_color)
        offset_x = (target_w - new_w) // 2
        offset_y = (target_h - new_h) // 2
        canvas.paste(resized, (offset_x, offset_y), resized)
        return canvas

    scale = max(target_w / src_w, target_h / src_h)
    new_w = max(target_w, round(src_w * scale))
    new_h = max(target_h, round(src_h * scale))
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def _resolve_slots_for_count(template: TemplateConfig, count: int) -> list[PhotoSlot]:
    """Use template slots when count matches, or adapt cleanly for custom counts."""
    if count <= len(template.slots):
        return template.slots[:count]

    cols = 1 if template.layout_type == "photostrip" else 2
    rows = (count + cols - 1) // cols
    margin = 60
    spacing = max(16, template.spacing)
    top_pad = 180
    bottom_pad = 220
    avail_w = template.canvas_width - 2 * margin - (cols - 1) * spacing
    avail_h = template.canvas_height - top_pad - bottom_pad - (rows - 1) * spacing
    slot_w = max(80, avail_w // cols)
    slot_h = max(80, avail_h // rows)
    slots: list[PhotoSlot] = []
    for i in range(count):
        r, c = divmod(i, cols)
        slots.append(
            PhotoSlot(
                x=margin + c * (slot_w + spacing),
                y=top_pad + r * (slot_h + spacing),
                width=slot_w,
                height=slot_h,
                border_width=template.photo_border_width,
                border_color=template.photo_border_color,
                fit_mode="cover",
            )
        )
    return slots


def _pair_photos_with_slots(
    photo_paths: list[Path], template: TemplateConfig
) -> list[tuple[Path, PhotoSlot]]:
    """Ghép ảnh vào ô khi khách chọn khung SAU khi chụp (số ảnh có thể khác số ô).

    - Khung có ô: lấp kín MỌI ô. Ít ảnh hơn ô -> lặp lại ảnh (không để lộ lỗ trong suốt);
      nhiều ảnh hơn ô -> chỉ dùng số ảnh đầu vừa đủ ô (không đặt ảnh ra ngoài ô, bị khung che).
    - Khung không khai báo ô: dựng lưới tự động như trước.
    """
    if not template.slots:
        return list(zip(photo_paths, _resolve_slots_for_count(template, len(photo_paths))))
    return [(photo_paths[i % len(photo_paths)], slot) for i, slot in enumerate(template.slots)]


class PhotoCompositor:
    """Renders captured photos, template overlay, club logo, event name, and date."""

    def render_image(
        self,
        photo_paths: list[Path],
        template: TemplateConfig,
        event_name: str,
        event_date: str,
        logo_path: Path | None = None,
        background_color_override: str | None = None,
        preview_max_dim: int | None = None,
    ) -> Image.Image:
        """Render the composite PIL RGB image (optionally downscaled for instant Frame Picker preview)."""
        if not photo_paths:
            raise ValueError("Không có ảnh đầu vào để ghép.")

        bg_hex = background_color_override or template.background_color
        bg_rgba = ImageColor.getcolor(bg_hex, "RGBA")
        canvas = Image.new("RGBA", (template.canvas_width, template.canvas_height), bg_rgba)

        for photo_path, slot in _pair_photos_with_slots(photo_paths, template):
            with Image.open(photo_path) as raw_img:
                fitted = fit_image_without_distortion(
                    raw_img,
                    slot.width,
                    slot.height,
                    fit_mode=slot.fit_mode,
                    bg_color=bg_rgba,
                )

            if slot.border_width > 0:
                bw = slot.border_width
                border_rgba = ImageColor.getcolor(slot.border_color, "RGBA")
                framed = Image.new(
                    "RGBA",
                    (slot.width + 2 * bw, slot.height + 2 * bw),
                    border_rgba,
                )
                framed.paste(fitted, (bw, bw), fitted)
                canvas.paste(framed, (slot.x - bw, slot.y - bw), framed)
            else:
                canvas.paste(fitted, (slot.x, slot.y), fitted)

        if template.overlay_path:
            ov_path = Path(template.overlay_path)
            if ov_path.is_file():
                with Image.open(ov_path) as ov_raw:
                    ov = ov_raw.convert("RGBA")
                    if ov.size != canvas.size:
                        ov = ov.resize(canvas.size, Image.Resampling.LANCZOS)
                    canvas = Image.alpha_composite(canvas, ov)

        if template.logo_box and logo_path and logo_path.is_file():
            lx, ly, lw, lh = template.logo_box
            with Image.open(logo_path) as raw_logo:
                fitted_logo = fit_image_without_distortion(
                    raw_logo, lw, lh, fit_mode="contain", bg_color=(0, 0, 0, 0)
                )
            canvas.paste(fitted_logo, (lx, ly), fitted_logo)

        draw = ImageDraw.Draw(canvas)
        centered = template.layout_type == "photostrip"

        if template.title_pos and event_name.strip():
            tx, ty = template.title_pos
            title_font = _load_font(template.title_font_size, bold=True)
            anchor = "mt" if centered else "lt"
            draw.text(
                (tx, ty),
                event_name.strip(),
                font=title_font,
                fill=ImageColor.getcolor(template.title_color, "RGBA"),
                anchor=anchor,
            )

        if template.date_pos and event_date.strip():
            dx, dy = template.date_pos
            date_font = _load_font(template.date_font_size, bold=False)
            anchor = "mt" if centered else "lt"
            draw.text(
                (dx, dy),
                event_date.strip(),
                font=date_font,
                fill=ImageColor.getcolor(template.date_color, "RGBA"),
                anchor=anchor,
            )

        rgb = canvas.convert("RGB")
        if preview_max_dim and max(rgb.width, rgb.height) > preview_max_dim:
            rgb.thumbnail((preview_max_dim, preview_max_dim), Image.Resampling.BILINEAR)
        return rgb

    def compose(
        self,
        photo_paths: list[Path],
        template: TemplateConfig,
        output_path: Path,
        event_name: str,
        event_date: str,
        logo_path: Path | None = None,
        background_color_override: str | None = None,
    ) -> Path:
        final_rgb = self.render_image(
            photo_paths=photo_paths,
            template=template,
            event_name=event_name,
            event_date=event_date,
            logo_path=logo_path,
            background_color_override=background_color_override,
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_rgb.save(output_path, format="JPEG", quality=95, subsampling=0)
        logger.info("Composed final photo: %s (%dx%d)", output_path, final_rgb.width, final_rgb.height)
        return output_path
