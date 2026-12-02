"""Admin Mode configuration, camera switcher (with Canon 650D Stage-2 UI), and monitoring."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.camera.webcam_provider import WebcamCameraProvider
from app.core.config import AppConfig
from app.core.models import TemplateConfig
from app.core.session_manager import SessionManager
from app.sharing.base import ShareProvider


class AdminView(QWidget):
    """Organizer dashboard widget with real-time Guest Window controls and settings."""

    config_saved = Signal(object)  # AppConfig
    camera_reconnect_requested = Signal(object)  # AppConfig
    show_guest_requested = Signal()
    toggle_guest_fullscreen_requested = Signal()
    move_guest_screen2_requested = Signal()
    reset_guest_kiosk_requested = Signal()

    def __init__(
        self,
        config: AppConfig,
        templates: dict[str, TemplateConfig],
        session_manager: SessionManager,
        share_provider: ShareProvider,
        config_path: Path | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.templates = templates
        self.session_manager = session_manager
        self.share_provider = share_provider
        self.config_path = config_path
        self._build_ui()
        self.load_from_config(config, templates)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 18)
        root.setSpacing(12)

        # Header bar
        top = QHBoxLayout()
        top.setSpacing(10)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("⚙ BẢNG ĐIỀU KHIỂN QUẢN TRỊ (ADMIN)")
        title.setStyleSheet("font-size: 20px; font-weight: 900; color: #FFFFFF;")
        self.guest_state_label = QLabel("Trạng thái Cửa sổ Khách: Đang chờ ở màn hình START")
        self.guest_state_label.setStyleSheet("font-size: 13px; font-weight: 600; color: #7DD3FC;")
        title_col.addWidget(title)
        title_col.addWidget(self.guest_state_label)
        top.addLayout(title_col, 1)

        self.show_guest_btn = QPushButton("📺 Mở cửa sổ Khách")
        self.show_guest_btn.setObjectName("SecondaryButton")
        self.show_guest_btn.clicked.connect(self.show_guest_requested.emit)
        top.addWidget(self.show_guest_btn)

        self.fs_guest_btn = QPushButton("⛶ Fullscreen Khách")
        self.fs_guest_btn.setObjectName("SecondaryButton")
        self.fs_guest_btn.clicked.connect(self.toggle_guest_fullscreen_requested.emit)
        top.addWidget(self.fs_guest_btn)

        self.screen2_btn = QPushButton("🖥 Đẩy sang Màn hình 2")
        self.screen2_btn.setObjectName("SecondaryButton")
        self.screen2_btn.clicked.connect(self.move_guest_screen2_requested.emit)
        top.addWidget(self.screen2_btn)

        self.reset_guest_btn = QPushButton("🏠 Về START")
        self.reset_guest_btn.setObjectName("SecondaryButton")
        self.reset_guest_btn.clicked.connect(self.reset_guest_kiosk_requested.emit)
        top.addWidget(self.reset_guest_btn)

        save_btn = QPushButton("💾 Lưu cấu hình")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._save_config)
        top.addWidget(save_btn)
        root.addLayout(top)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self._build_camera_tab()
        self._build_capture_event_tab()
        self._build_sharing_tab()
        self._build_history_tab()

    def _build_camera_tab(self) -> None:
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setSpacing(18)

        left = QFrame()
        left.setObjectName("Card")
        left_v = QVBoxLayout(left)
        left_v.setContentsMargins(18, 18, 18, 18)
        left_v.setSpacing(12)

        top_form = QFormLayout()
        top_form.setSpacing(10)
        self.provider_combo = QComboBox()
        self.provider_combo.addItem("Điện thoại / Webcam (Camo, DroidCam, USB)", "webcam")
        self.provider_combo.addItem("Máy ảnh DSLR Canon EOS 650D (Giai đoạn 2)", "canon650d")
        self.provider_combo.addItem("Mock Camera (Kiểm thử không cần phần cứng)", "mock")
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        top_form.addRow("Loại Camera:", self.provider_combo)
        left_v.addLayout(top_form)

        # Provider-specific settings stack
        self.cam_detail_stack = QStackedWidget()

        # Page 0: Webcam / Camo / DroidCam
        webcam_page = QWidget()
        wf = QFormLayout(webcam_page)
        wf.setContentsMargins(0, 4, 0, 4)
        wf.setSpacing(10)
        self.device_combo = QComboBox()
        self.device_combo.activated.connect(lambda _idx: self._apply_camera())
        self.scan_cam_btn = QPushButton("🔍 Quét lại camera")
        self.scan_cam_btn.setObjectName("SecondaryButton")
        self.scan_cam_btn.clicked.connect(self._on_scan_clicked)

        self.width_spin = QSpinBox()
        self.width_spin.setRange(320, 3840)
        self.height_spin = QSpinBox()
        self.height_spin.setRange(240, 2160)
        self.mirror_check = QCheckBox("Lật gương Live View và ảnh (Mirror)")

        wf.addRow("Thiết bị Webcam:", self.device_combo)
        wf.addRow("", self.scan_cam_btn)
        wf.addRow("Chiều rộng (px):", self.width_spin)
        wf.addRow("Chiều cao (px):", self.height_spin)
        wf.addRow("", self.mirror_check)
        self.cam_detail_stack.addWidget(webcam_page)

        # Page 1: Canon EOS 650D Stage-2 UI placeholder (no fake DSLR capture)
        canon_page = QFrame()
        canon_page.setObjectName("SoftPanel")
        cf = QFormLayout(canon_page)
        cf.setContentsMargins(14, 14, 14, 14)
        cf.setSpacing(10)

        canon_model = QLineEdit("Canon EOS 650D")
        canon_model.setReadOnly(True)
        canon_conn = QLineEdit("Cổng USB Mini-B (Lens khuyến nghị 18-55mm)")
        canon_conn.setReadOnly(True)
        self.canon_sdk_combo = QComboBox()
        self.canon_sdk_combo.addItem("Canon EDSDK (Ưu tiên - Giai đoạn 2)")
        self.canon_sdk_combo.addItem("digiCamControl CLI / API (Dự phòng)")
        self.canon_sdk_combo.setEnabled(False)

        canon_notice = QLabel(
            "⏳ GIAO DIỆN CHỜ GIAI ĐOẠN 2\n"
            "Phần điều khiển chụp ảnh thật và tải file gốc từ Canon EOS 650D đang được để trống "
            "để hoàn thiện Giai đoạn 1 (điện thoại) trước theo đúng kế hoạch."
        )
        canon_notice.setWordWrap(True)
        canon_notice.setStyleSheet(
            "background-color: rgba(245, 158, 11, 0.16); color: #FDE68A; "
            "border: 1px solid rgba(251, 191, 36, 0.4); border-radius: 10px; "
            "padding: 10px; font-size: 13px; font-weight: 600;"
        )

        canon_test_btn = QPushButton("📷 Kiểm tra kết nối Canon 650D (Chờ Giai đoạn 2)")
        canon_test_btn.setObjectName("SecondaryButton")
        canon_test_btn.setEnabled(False)

        cf.addRow("Model máy ảnh:", canon_model)
        cf.addRow("Giao tiếp phần cứng:", canon_conn)
        cf.addRow("Phương thức điều khiển:", self.canon_sdk_combo)
        cf.addRow(canon_notice)
        cf.addRow(canon_test_btn)
        self.cam_detail_stack.addWidget(canon_page)

        # Page 2: Mock Camera
        mock_page = QFrame()
        mock_page.setObjectName("SoftPanel")
        mf = QFormLayout(mock_page)
        mf.setContentsMargins(14, 14, 14, 14)
        mf.setSpacing(10)
        self.mock_width_spin = QSpinBox()
        self.mock_width_spin.setRange(320, 3840)
        self.mock_height_spin = QSpinBox()
        self.mock_height_spin.setRange(240, 2160)
        mock_note = QLabel(
            "🧪 Mock Camera tạo khung hình giả lập để kiểm thử quy trình đếm ngược, "
            "ghép ảnh và tạo mã QR khi chưa cắm camera thật."
        )
        mock_note.setWordWrap(True)
        mock_note.setStyleSheet("color: #BAE6FD; font-size: 13px;")
        mf.addRow("Chiều rộng (px):", self.mock_width_spin)
        mf.addRow("Chiều cao (px):", self.mock_height_spin)
        mf.addRow(mock_note)
        self.cam_detail_stack.addWidget(mock_page)

        left_v.addWidget(self.cam_detail_stack)

        self.connect_cam_btn = QPushButton("🔄 Áp dụng && Kết nối Camera")
        self.connect_cam_btn.setObjectName("PrimaryButton")
        self.connect_cam_btn.clicked.connect(self._apply_camera)
        left_v.addWidget(self.connect_cam_btn)

        self.cam_info_label = QLabel("Trạng thái: chưa kiểm tra")
        self.cam_info_label.setWordWrap(True)
        self.cam_info_label.setStyleSheet("color: #7DD3FC; font-weight: 600; font-size: 13px;")
        left_v.addWidget(self.cam_info_label)
        left_v.addStretch(1)
        layout.addWidget(left, 2)

        right = QFrame()
        right.setObjectName("Card")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(16, 16, 16, 16)
        rl.setSpacing(10)
        preview_hdr = QLabel("Live View kiểm tra trong Admin (đồng bộ với Cửa sổ Khách):")
        preview_hdr.setStyleSheet("font-weight: 700; color: #E0F2FE;")
        rl.addWidget(preview_hdr)
        self.admin_live_label = QLabel("Chưa có hình ảnh")
        self.admin_live_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.admin_live_label.setMinimumSize(460, 340)
        self.admin_live_label.setStyleSheet(
            "background-color: #050B14; border-radius: 12px; color: #94A3B8;"
        )
        rl.addWidget(self.admin_live_label, 1)
        layout.addWidget(right, 3)

        self.tabs.addTab(tab, "📷 Camera và Live View")

    def _build_capture_event_tab(self) -> None:
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setSpacing(18)

        left = QFrame()
        left.setObjectName("Card")
        f1 = QFormLayout(left)
        f1.setContentsMargins(18, 18, 18, 18)
        f1.setSpacing(12)

        self.photo_count_spin = QSpinBox()
        self.photo_count_spin.setRange(1, 10)
        self.init_cd_spin = QSpinBox()
        self.init_cd_spin.setRange(1, 30)
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(1, 30)
        self.auto_return_spin = QSpinBox()
        self.auto_return_spin.setRange(5, 300)
        self.allow_retake_check = QCheckBox("Cho phép khách bấm 'Chụp lại'")
        self.sound_check = QCheckBox("Bật âm thanh đếm ngược và chụp")
        self.fullscreen_check = QCheckBox("Mở Cửa sổ Khách toàn màn hình khi khởi động")
        self.pin_edit = QLineEdit()
        self.pin_edit.setEchoMode(QLineEdit.EchoMode.Password)

        f1.addRow("Số ảnh mỗi lượt:", self.photo_count_spin)
        f1.addRow("Đếm ngược ban đầu (giây):", self.init_cd_spin)
        f1.addRow("Khoảng cách giữa 2 ảnh (giây):", self.interval_spin)
        f1.addRow("Tự quay về sau (giây):", self.auto_return_spin)
        f1.addRow("", self.allow_retake_check)
        f1.addRow("", self.sound_check)
        f1.addRow("", self.fullscreen_check)
        f1.addRow("Mã PIN bảo vệ:", self.pin_edit)
        layout.addWidget(left, 1)

        right = QFrame()
        right.setObjectName("Card")
        f2 = QFormLayout(right)
        f2.setContentsMargins(18, 18, 18, 18)
        f2.setSpacing(12)

        self.event_name_edit = QLineEdit()
        self.event_folder_edit = QLineEdit()
        self.event_date_edit = QLineEdit()
        self.template_combo = QComboBox()
        self.template_combo.currentIndexChanged.connect(self._update_template_info)
        self.template_info_label = QLabel()
        self.template_info_label.setWordWrap(True)
        self.template_info_label.setStyleSheet("color: #7DD3FC; font-size: 13px;")

        self.storage_edit = QLineEdit()
        browse_storage = QPushButton("Chọn thư mục...")
        browse_storage.setObjectName("SecondaryButton")
        browse_storage.clicked.connect(self._browse_storage)

        self.logo_edit = QLineEdit()
        browse_logo = QPushButton("Chọn logo PNG...")
        browse_logo.setObjectName("SecondaryButton")
        browse_logo.clicked.connect(self._browse_logo)

        f2.addRow("Tên sự kiện:", self.event_name_edit)
        f2.addRow("Tên thư mục sự kiện:", self.event_folder_edit)
        f2.addRow("Ngày tổ chức:", self.event_date_edit)
        f2.addRow("Template ghép ảnh:", self.template_combo)
        f2.addRow("Chi tiết template:", self.template_info_label)
        f2.addRow("Thư mục gốc lưu ảnh:", self.storage_edit)
        f2.addRow("", browse_storage)
        f2.addRow("File logo câu lạc bộ:", self.logo_edit)
        f2.addRow("", browse_logo)
        layout.addWidget(right, 1)

        self.tabs.addTab(tab, "🎨 Sự kiện, Chụp và Template")

    def _build_sharing_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(12)

        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.manual_ip_edit = QLineEdit()
        self.manual_ip_edit.setPlaceholderText("Để trống để tự động nhận IP LAN Wi-Fi")
        self.wifi_ssid_edit = QLineEdit()
        self.wifi_pass_edit = QLineEdit()

        self.server_status_label = QLabel()
        self.server_status_label.setWordWrap(True)
        self.server_status_label.setStyleSheet("color: #86EFAC; font-weight: 600;")

        self.firewall_hint_label = QLabel()
        self.firewall_hint_label.setWordWrap(True)
        self.firewall_hint_label.setStyleSheet("color: #FDE68A; font-size: 13px;")

        refresh_btn = QPushButton("🔄 Kiểm tra lại IP LAN và Máy chủ")
        refresh_btn.setObjectName("SecondaryButton")
        refresh_btn.clicked.connect(self.refresh_server_status)

        form.addRow("Chế độ chia sẻ:", QLabel("LAN Sharing (Máy chủ web nội bộ Flask + Waitress)"))
        form.addRow("Cổng (Port):", self.port_spin)
        form.addRow("IP LAN thủ công (tùy chọn):", self.manual_ip_edit)
        form.addRow("Tên Wi-Fi sự kiện (hiển thị cho khách):", self.wifi_ssid_edit)
        form.addRow("Mật khẩu Wi-Fi (tùy chọn):", self.wifi_pass_edit)
        form.addRow("Trạng thái máy chủ:", self.server_status_label)
        form.addRow("Windows Firewall:", self.firewall_hint_label)
        form.addRow("", refresh_btn)

        layout.addWidget(card)
        layout.addStretch(1)
        self.tabs.addTab(tab, "📲 Chia sẻ QR và Mạng LAN")

    def _build_history_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(10)

        bar = QHBoxLayout()
        refresh_hist_btn = QPushButton("🔄 Tải lại lịch sử")
        refresh_hist_btn.setObjectName("SecondaryButton")
        refresh_hist_btn.clicked.connect(self.refresh_history)
        bar.addWidget(refresh_hist_btn)

        view_session_btn = QPushButton("🖼 Xem ảnh ghép và QR")
        view_session_btn.setObjectName("PrimaryButton")
        view_session_btn.clicked.connect(self._preview_selected_session)
        bar.addWidget(view_session_btn)

        open_event_btn = QPushButton("📂 Mở thư mục sự kiện")
        open_event_btn.setObjectName("SecondaryButton")
        open_event_btn.clicked.connect(self._open_event_folder)
        bar.addWidget(open_event_btn)
        bar.addStretch(1)
        layout.addLayout(bar)

        self.history_table = QTableWidget(0, 5)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history_table.setHorizontalHeaderLabels(
            ["Session ID", "Thời gian", "Trạng thái", "Số ảnh gốc", "URL chia sẻ"]
        )
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.doubleClicked.connect(lambda _idx: self._preview_selected_session())
        layout.addWidget(self.history_table, 1)

        self.tabs.addTab(tab, "🗂 Lịch sử lượt chụp")

    def _on_provider_changed(self) -> None:
        ptype = str(self.provider_combo.currentData())
        if ptype == "webcam":
            self.cam_detail_stack.setCurrentIndex(0)
        elif ptype == "canon650d":
            self.cam_detail_stack.setCurrentIndex(1)
        else:
            self.cam_detail_stack.setCurrentIndex(2)

    def _update_template_info(self) -> None:
        tid = self.template_combo.currentData()
        if tid and str(tid) in self.templates:
            tpl = self.templates[str(tid)]
            self.template_info_label.setText(
                f"Kích thước xuất: {tpl.canvas_width}x{tpl.canvas_height} px • "
                f"Số khung ảnh: {len(tpl.slots)} • Kiểu: {tpl.layout_type}"
            )

    def load_from_config(self, cfg: AppConfig, templates: dict[str, TemplateConfig]) -> None:
        self.config = cfg
        self.templates = templates

        p_idx = self.provider_combo.findData(cfg.camera.provider_type)
        if p_idx >= 0:
            self.provider_combo.setCurrentIndex(p_idx)
        self._on_provider_changed()

        active_idx = cfg.camera.device_index if cfg.camera.provider_type == "webcam" else None
        self._scan_webcams(active_index=active_idx)
        d_idx = self.device_combo.findData(cfg.camera.device_index)
        if d_idx >= 0:
            self.device_combo.setCurrentIndex(d_idx)
        elif cfg.camera.device_index > 0:
            self.device_combo.addItem(f"Camera #{cfg.camera.device_index}", cfg.camera.device_index)
            self.device_combo.setCurrentIndex(self.device_combo.count() - 1)

        self.width_spin.setValue(cfg.camera.frame_width)
        self.height_spin.setValue(cfg.camera.frame_height)
        self.mock_width_spin.setValue(cfg.camera.frame_width)
        self.mock_height_spin.setValue(cfg.camera.frame_height)
        self.mirror_check.setChecked(cfg.camera.mirror_preview)

        self.photo_count_spin.setValue(cfg.capture.photo_count)
        self.init_cd_spin.setValue(cfg.capture.initial_countdown_sec)
        self.interval_spin.setValue(cfg.capture.interval_sec)
        self.auto_return_spin.setValue(cfg.capture.auto_return_sec)
        self.allow_retake_check.setChecked(cfg.capture.allow_retake)
        self.sound_check.setChecked(cfg.capture.sound_enabled)
        self.fullscreen_check.setChecked(cfg.ui.fullscreen)
        self.pin_edit.setText(cfg.ui.admin_pin)

        self.event_name_edit.setText(cfg.event_name)
        self.event_folder_edit.setText(cfg.event_folder)
        self.event_date_edit.setText(cfg.event_date)
        self.storage_edit.setText(cfg.storage_root)
        self.logo_edit.setText(cfg.logo_path)

        self.template_combo.clear()
        for tid, tpl in templates.items():
            self.template_combo.addItem(f"{tpl.name} ({tpl.layout_type})", tid)
        t_idx = self.template_combo.findData(cfg.active_template_id)
        if t_idx >= 0:
            self.template_combo.setCurrentIndex(t_idx)
        self._update_template_info()

        self.port_spin.setValue(cfg.sharing.port)
        self.manual_ip_edit.setText(cfg.sharing.manual_ip)
        self.wifi_ssid_edit.setText(cfg.sharing.wifi_ssid)
        self.wifi_pass_edit.setText(cfg.sharing.wifi_password)

        self.refresh_server_status()
        self.refresh_history()

    def _collect_config(self) -> AppConfig:
        cfg = AppConfig.from_dict(self.config.to_dict())
        ptype = str(self.provider_combo.currentData())
        cfg.camera.provider_type = ptype
        dev_data = self.device_combo.currentData()
        cfg.camera.device_index = int(dev_data) if dev_data is not None else 0
        if ptype == "mock":
            cfg.camera.frame_width = self.mock_width_spin.value()
            cfg.camera.frame_height = self.mock_height_spin.value()
        else:
            cfg.camera.frame_width = self.width_spin.value()
            cfg.camera.frame_height = self.height_spin.value()
        cfg.camera.mirror_preview = self.mirror_check.isChecked()

        cfg.capture.photo_count = self.photo_count_spin.value()
        cfg.capture.initial_countdown_sec = self.init_cd_spin.value()
        cfg.capture.interval_sec = self.interval_spin.value()
        cfg.capture.auto_return_sec = self.auto_return_spin.value()
        cfg.capture.allow_retake = self.allow_retake_check.isChecked()
        cfg.capture.sound_enabled = self.sound_check.isChecked()
        cfg.ui.fullscreen = self.fullscreen_check.isChecked()
        cfg.ui.admin_pin = self.pin_edit.text().strip() or "1234"

        cfg.event_name = self.event_name_edit.text().strip() or "DIGITAL PHOTOBOOTH"
        cfg.event_folder = self.event_folder_edit.text().strip() or cfg.event_name
        cfg.event_date = self.event_date_edit.text().strip()
        cfg.storage_root = self.storage_edit.text().strip() or "Photobooth"
        cfg.logo_path = self.logo_edit.text().strip()
        if self.template_combo.currentData():
            cfg.active_template_id = str(self.template_combo.currentData())

        cfg.sharing.port = self.port_spin.value()
        cfg.sharing.manual_ip = self.manual_ip_edit.text().strip()
        cfg.sharing.wifi_ssid = self.wifi_ssid_edit.text().strip()
        cfg.sharing.wifi_password = self.wifi_pass_edit.text().strip()
        cfg.validate()
        return cfg

    def _save_config(self) -> None:
        cfg = self._collect_config()
        cfg.save(self.config_path)
        self.config = cfg
        self.config_saved.emit(cfg)
        self.refresh_server_status()
        QMessageBox.information(self, "Đã lưu", "Đã lưu cấu hình thành công.")

    def _apply_camera(self) -> None:
        cfg = self._collect_config()
        cfg.save(self.config_path)
        self.config = cfg
        if cfg.camera.provider_type == "canon650d":
            self.cam_info_label.setText(
                "Canon EOS 650D đang ở chế độ giao diện chờ (Giai đoạn 2)."
            )
        else:
            self.cam_info_label.setText(
                f"Đang kết nối {cfg.camera.provider_type} (Camera #{cfg.camera.device_index})..."
            )
        self.camera_reconnect_requested.emit(cfg)

    def _on_scan_clicked(self) -> None:
        selected = self.device_combo.currentData()
        active_idx = (
            self.config.camera.device_index
            if self.config.camera.provider_type == "webcam"
            else None
        )
        self._scan_webcams(active_index=active_idx)
        if selected is not None:
            idx = self.device_combo.findData(selected)
            if idx >= 0:
                self.device_combo.setCurrentIndex(idx)

    def _scan_webcams(self, active_index: int | None = None) -> None:
        self.device_combo.blockSignals(True)
        try:
            self.device_combo.clear()
            found = WebcamCameraProvider.list_available_devices(
                max_index=5, active_index=active_index
            )
            if not found:
                self.device_combo.addItem("Camera #0 (Mặc định)", 0)
            else:
                for item in found:
                    self.device_combo.addItem(item["label"], item["index"])
        finally:
            self.device_combo.blockSignals(False)

    def _browse_storage(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Chọn thư mục lưu ảnh")
        if chosen:
            self.storage_edit.setText(chosen)

    def _browse_logo(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, "Chọn file logo PNG/JPG", "", "Images (*.png *.jpg *.jpeg)"
        )
        if chosen:
            self.logo_edit.setText(chosen)

    def _open_event_folder(self) -> None:
        folder = self.session_manager.current_event_dir
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(str(folder))
        else:
            subprocess.Popen(["xdg-open", str(folder)])

    def _preview_selected_session(self) -> None:
        row = self.history_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Chọn lượt chụp", "Hãy chọn một dòng trong bảng lịch sử.")
            return
        item = self.history_table.item(row, 0)
        if item is None:
            return
        session_dir_str = item.data(Qt.ItemDataRole.UserRole)
        if not session_dir_str:
            return
        sdir = Path(session_dir_str)
        meta = self.session_manager.load_metadata(sdir)
        if meta is None:
            return

        dlg = QDialog(self)
        dlg.setWindowTitle(f"Chi tiết {meta.session_id}")
        dlg.resize(760, 520)
        hl = QHBoxLayout(dlg)

        final_lbl = QLabel("Chưa có ảnh ghép")
        final_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        final_file = sdir / meta.final_photo if meta.final_photo else None
        if final_file and final_file.is_file():
            pm = QPixmap(str(final_file))
            final_lbl.setPixmap(
                pm.scaled(420, 480, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )
        hl.addWidget(final_lbl, 2)

        right_col = QVBoxLayout()
        qr_lbl = QLabel("Chưa có QR")
        qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_file = sdir / meta.qr_code_path if meta.qr_code_path else None
        if qr_file and qr_file.is_file():
            qpm = QPixmap(str(qr_file))
            qr_lbl.setPixmap(
                qpm.scaled(220, 220, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )
        right_col.addWidget(qr_lbl)
        url_lbl = QLabel(meta.share_url or "(Chưa tạo URL)")
        url_lbl.setWordWrap(True)
        url_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right_col.addWidget(url_lbl)
        hl.addLayout(right_col, 1)
        dlg.exec()

    def set_guest_status(self, status_text: str) -> None:
        self.guest_state_label.setText(f"Trạng thái Cửa sổ Khách: {status_text}")

    def update_camera_status(self, info_text: str) -> None:
        self.cam_info_label.setText(info_text)

    def update_frame(self, qimg: QImage) -> None:
        if qimg.isNull():
            return
        pm = QPixmap.fromImage(qimg).scaled(
            self.admin_live_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.admin_live_label.setPixmap(pm)

    def clear_live_preview(self, message: str = "Chưa có hình ảnh") -> None:
        self.admin_live_label.setPixmap(QPixmap())
        self.admin_live_label.setText(message)

    def refresh_server_status(self) -> None:
        status = self.share_provider.get_status()
        if status.get("running"):
            ip_txt = status.get("lan_ip") or "Chưa phát hiện IP LAN"
            valid_txt = (
                "Hợp lệ (Wi-Fi/LAN)"
                if status.get("lan_ip_valid")
                else "Cảnh báo: Chưa có mạng LAN!"
            )
            self.server_status_label.setText(
                f"Đang chạy • Cổng {status.get('port')} • IP: {ip_txt} ({valid_txt})\n"
                f"Base URL: {status.get('base_url') or '(chưa có)'}"
            )
        else:
            self.server_status_label.setText("Máy chủ chia sẻ chưa chạy.")
        fw = status.get("firewall", {})
        self.firewall_hint_label.setText(fw.get("hint", ""))

    def refresh_history(self) -> None:
        sessions = list(self.session_manager.iter_all_sessions())
        self.history_table.setRowCount(len(sessions))
        for row, (meta, sdir) in enumerate(sessions):
            id_item = QTableWidgetItem(meta.session_id)
            id_item.setData(Qt.ItemDataRole.UserRole, str(sdir))
            self.history_table.setItem(row, 0, id_item)
            self.history_table.setItem(row, 1, QTableWidgetItem(meta.created_at))
            self.history_table.setItem(row, 2, QTableWidgetItem(meta.status))
            self.history_table.setItem(row, 3, QTableWidgetItem(str(len(meta.original_photos))))
            self.history_table.setItem(row, 4, QTableWidgetItem(meta.share_url))


class AdminWindow(QMainWindow):
    """Dedicated Organizer Control Window running alongside GuestWindow."""

    closing = Signal()

    def __init__(self, admin_view: AdminView, parent=None) -> None:
        super().__init__(parent)
        self.admin_view = admin_view
        self.admin_view.setObjectName("RootWidget")
        self.setCentralWidget(self.admin_view)
        self.setWindowTitle("Digital Photobooth - Bảng điều khiển Quản trị (Admin)")
        self.resize(1200, 740)
        self.setMinimumSize(960, 640)

    def closeEvent(self, event) -> None:
        self.closing.emit()
        super().closeEvent(event)
