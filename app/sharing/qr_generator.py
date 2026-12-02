"""QR code generation helper."""

from __future__ import annotations

from pathlib import Path

import qrcode
from PIL import Image


def generate_qr_code(url: str, output_path: Path, box_size: int = 12, border: int = 3) -> Path:
    """Generate a high-contrast QR code PNG pointing to the session's unique URL."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img: Image.Image = qr.make_image(fill_color="#0B192C", back_color="#FFFFFF").convert("RGB")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG")
    return output_path
