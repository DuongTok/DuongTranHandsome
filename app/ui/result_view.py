"""Final composite preview, unique Public QR code screen, and auto-return timer."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.config import AppConfig
from app.core.models import SessionMetadata


class ResultView(QWidget):
    """Displays final composite photo, session Public/LAN QR code, and return/retake controls."""

    done_requested = Signal()
    retake_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._seconds_left = 45
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_tick)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 24)
        root.setSpacing(16)

        header = QHBoxLayout()
        self.title_label = QLabel("🎉 ẢNH CỦA BẠN ĐÃ HOÀN TẤT!")
        self.title_label.setStyleSheet("font-size: 26px; font-weight: 900; color: #FFFFFF;")
        header.addWidget(self.title_label, 1)

        self.auto_return_label = QLabel("Tự quay về sau 45s")
        self.auto_return_label.setStyleSheet(
            "background-color: rgba(14, 165, 233, 0.2); color: #7DD3FC; "
            "padding: 8px 16px; border-radius: 12px; font-weight: 700; font-size: 14px;"
        )
        header.addWidget(self.auto_return_label)
        root.addLayout(header)

        content = QHBoxLayout()
        content.setSpacing(24)

        photo_card = QFrame()
        photo_card.setObjectName("Card")
        pl = QVBoxLayout(photo_card)
        pl.setContentsMargins(16, 16, 16, 16)
        self.final_photo_label = QLabel("Đang tải ảnh...")
        self.final_photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.final_photo_label.setMinimumSize(500, 440)
        pl.addWidget(self.final_photo_label, 1)
        content.addWidget(photo_card, 3)

        qr_card = QFrame()
        qr_card.setObjectName("WhiteCard")
        qr_card.setMaximumWidth(460)
        ql = QVBoxLayout(qr_card)
        ql.setContentsMargins(24, 24, 24, 24)
        ql.setSpacing(12)

        qr_heading = QLabel("QUÉT MÃ QR ĐỂ LƯU ẢNH")
        qr_heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_heading.setStyleSheet("font-size: 20px; font-weight: 900; color: #0B192C;")
        ql.addWidget(qr_heading)

        self.qr_image_label = QLabel()
        self.qr_image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_image_label.setMinimumSize(260, 260)
        ql.addWidget(self.qr_image_label)

        self.url_label = QLabel("")
        self.url_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.url_label.setWordWrap(True)
        self.url_label.setStyleSheet("color: #0284C7; font-size: 12px; font-weight: 600;")
        ql.addWidget(self.url_label)

        self.network_info_label = QLabel()
        self.network_info_label.setWordWrap(True)
        ql.addWidget(self.network_info_label)

        ql.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.retake_btn = QPushButton("↺ Chụp lại")
        self.retake_btn.setObjectName("DangerButton")
        self.retake_btn.clicked.connect(self._handle_retake)
        btn_row.addWidget(self.retake_btn)

        self.done_btn = QPushButton("✓ Hoàn tất && Quay về")
        self.done_btn.setObjectName("PrimaryButton")
        self.done_btn.clicked.connect(self._handle_done)
        btn_row.addWidget(self.done_btn, 1)
        ql.addLayout(btn_row)

        content.addWidget(qr_card, 2)
        root.addLayout(content, 1)

    def show_session_result(
        self,
        metadata: SessionMetadata,
        session_dir: Path,
        config: AppConfig,
        is_public_url: bool = True,
    ) -> None:
        final_file = session_dir / metadata.final_photo
        if final_file.is_file():
            pm = QPixmap(str(final_file))
            self.final_photo_label.setPixmap(
                pm.scaled(580, 560, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )
        else:
            self.final_photo_label.setText("Không tìm thấy file ảnh ghép.")

        qr_file = session_dir / metadata.qr_code_path
        if qr_file.is_file():
            qpm = QPixmap(str(qr_file))
            self.qr_image_label.setPixmap(
                qpm.scaled(260, 260, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )

        self.url_label.setText(f"Phiên {metadata.session_id} • {metadata.share_url}")

        if is_public_url or metadata.share_url.startswith("https://"):
            self.network_info_label.setStyleSheet(
                "background-color: #DCFCE7; color: #166534; padding: 10px; "
                "border-radius: 10px; font-size: 13px; font-weight: 700;"
            )
            self.network_info_label.setText(
                "🌐 Quét bằng camera điện thoại (hỗ trợ 4G/5G và mọi mạng Wi-Fi), "
                "sau đó bấm nút LƯU ẢNH VỀ MÁY ngay nhé!"
            )
        else:
            wifi_extra = ""
            if config.sharing.wifi_ssid.strip():
                wifi_extra = f"\nWi-Fi: {config.sharing.wifi_ssid.strip()}"
                if config.sharing.wifi_password.strip():
                    wifi_extra += f" (Mật khẩu: {config.sharing.wifi_password.strip()})"
            self.network_info_label.setStyleSheet(
                "background-color: #FEF3C7; color: #92400E; padding: 10px; "
                "border-radius: 10px; font-size: 13px; font-weight: 600;"
            )
            self.network_info_label.setText(
                "📶 Đang dùng chế độ dự phòng LAN: kết nối cùng Wi-Fi với laptop rồi quét mã QR."
                + wifi_extra
            )

        self.retake_btn.setVisible(config.capture.allow_retake)
        self._seconds_left = config.capture.auto_return_sec
        self.auto_return_label.setText(f"Tự quay về sau {self._seconds_left}s")
        self._timer.start()

    def stop_timer(self) -> None:
        self._timer.stop()

    def _on_tick(self) -> None:
        self._seconds_left -= 1
        if self._seconds_left <= 0:
            self._handle_done()
            return
        self.auto_return_label.setText(f"Tự quay về sau {self._seconds_left}s")

    def _handle_done(self) -> None:
        self._timer.stop()
        self.done_requested.emit()

    def _handle_retake(self) -> None:
        self._timer.stop()
        self.retake_requested.emit()
