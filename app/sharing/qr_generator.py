"""Decorated Prom Night 'The Last Dance' QR code generator."""

from __future__ import annotations

import os
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    windir = Path(os.environ.get("WINDIR", "C:/Windows"))
    # Times New Roman & Segoe UI support full Vietnamese diacritics cleanly
    candidates = [
        windir / "Fonts" / ("timesbd.ttf" if bold else "times.ttf"),
        windir / "Fonts" / ("segoeuib.ttf" if bold else "segoeui.ttf"),
        windir / "Fonts" / ("arialbd.ttf" if bold else "arial.ttf"),
    ]
    for path in candidates:
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _draw_sparkle(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, fill: tuple[int, int, int]) -> None:
    ir = max(2, r // 3)
    pts = [
        (cx, cy - r),
        (cx + ir, cy - ir),
        (cx + r, cy),
        (cx + ir, cy + ir),
        (cx, cy + r),
        (cx - ir, cy + ir),
        (cx - r, cy),
        (cx - ir, cy - ir),
    ]
    draw.polygon(pts, fill=fill)


def generate_qr_code(url: str, output_path: Path, box_size: int = 12, border: int = 3) -> Path:
    """Generate a decorated 'The Last Dance' Prom Night QR card with high scan reliability."""
    # Use ERROR_CORRECT_H (30% recovery) so the central gold star badge never impairs scanning
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=box_size,
        border=border,
    )
    qr.add_data(url)
    qr.make(fit=True)

    # Deep velvet crimson QR modules on warm ivory cream for high contrast + brand match
    burgundy = (74, 7, 16)
    cream = (255, 249, 236)
    gold = (212, 162, 62)
    gold_light = (242, 206, 122)
    card_bg = (247, 237, 214)

    qr_img: Image.Image = qr.make_image(fill_color="#4A0710", back_color="#FFF9EC").convert("RGB")
    qr_size = 520
    qr_img = qr_img.resize((qr_size, qr_size), Image.Resampling.NEAREST)

    # Embed a small circular gold-and-burgundy star emblem in the exact center (~15% width)
    qr_draw = ImageDraw.Draw(qr_img)
    badge_r = 38
    cx = cy = qr_size // 2
    qr_draw.ellipse([cx - badge_r - 5, cy - badge_r - 5, cx + badge_r + 5, cy + badge_r + 5], fill=cream)
    qr_draw.ellipse(
        [cx - badge_r, cy - badge_r, cx + badge_r, cy + badge_r],
        fill=burgundy,
        outline=gold,
        width=4,
    )
    _draw_sparkle(qr_draw, cx, cy, 22, gold_light)

    # Build ornate Prom Night card framing the QR code cleanly
    card_w, card_h = 660, 790
    card = Image.new("RGB", (card_w, card_h), card_bg)
    draw = ImageDraw.Draw(card)

    # Double gold vintage border
    draw.rounded_rectangle([14, 14, card_w - 14, card_h - 14], radius=30, outline=gold, width=5)
    draw.rounded_rectangle([26, 26, card_w - 26, card_h - 26], radius=22, outline=burgundy, width=2)

    # Corner stars
    for sx, sy in [(52, 52), (card_w - 52, 52), (52, card_h - 52), (card_w - 52, card_h - 52)]:
        _draw_sparkle(draw, sx, sy, 14, gold)

    # Header: The Last Dance
    title_font = _load_font(34, bold=True)
    sub_font = _load_font(19, bold=False)
    draw.text((card_w // 2, 56), "THE LAST DANCE", font=title_font, fill=burgundy, anchor="mt")
    draw.text((card_w // 2, 102), "PROM NIGHT  •  NITC 2026", font=sub_font, fill=(140, 88, 22), anchor="mt")

    # Cream inner mat + QR code
    qr_x = (card_w - qr_size) // 2
    qr_y = 142
    draw.rounded_rectangle(
        [qr_x - 12, qr_y - 12, qr_x + qr_size + 12, qr_y + qr_size + 12],
        radius=20,
        fill=cream,
        outline=gold,
        width=3,
    )
    card.paste(qr_img, (qr_x, qr_y))

    # Footer scan call-to-action with vector gold sparkles
    cta_font = _load_font(26, bold=True)
    draw.text((card_w // 2, 706), "QUÉT MÃ ĐỂ LƯU ẢNH", font=cta_font, fill=burgundy, anchor="mt")
    _draw_sparkle(draw, 142, 720, 12, gold)
    _draw_sparkle(draw, card_w - 142, 720, 12, gold)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    card.save(output_path, format="PNG")
    return output_path
