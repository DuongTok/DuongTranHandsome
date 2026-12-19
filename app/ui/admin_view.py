"""Admin Mode configuration: Canon-only DSLR controls, Frame management, Public QR & History."""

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
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.config import AppConfig
from app.core.models import TemplateConfig
from app.core.session_manager import SessionManager
from app.sharing.lan_server import LanShareProvider


class AdminView(QWidget):
    """Organizer dashboard dedicated to Canon DSLR, multi-frame templates, and Public QR."""

    config_saved = Signal(object)  # AppConfig
    camera_reconnect_requested = Signal(object)  # AppConfig
    launch_digicam_requested = Signal()
    restart_tunnel_requested = Signal()
    reload_templates_requested = Signal()
    show_guest_requested = Signal()
    toggle_guest_fullscreen_requested = Signal()
    move_guest_screen2_requested = Signal()
    reset_guest_kiosk_requested = Signal()

    def __init__(
        self,
        config: AppConfig,
        templates: dict[str, TemplateConfig],
        session_manager: SessionManager,
        share_provider: LanShareProvider,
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

        top = QHBoxLayout()
        top.setSpacing(10)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("✦ QUẢN TRỊ PHOTOBOOTH • THE LAST DANCE ✦")
        title.setStyleSheet("font-family: Georgia, serif; font-size: 20px; font-weight: 900; color: #F6D582;")
        self.guest_state_label = QLabel("Trạng thái Cửa sổ Khách: Đang chờ ở màn hình START")
        self.guest_state_label.setStyleSheet("font-size: 13px; font-weight: 600; color: #EBD6B0;")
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

        self._build_canon_camera_tab()
        self._build_capture_event_tab()
        self._build_sharing_tab()
        self._build_history_tab()

    def _build_canon_camera_tab(self) -> None:
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setSpacing(18)

        left = QFrame()
        left.setObjectName("Card")
        lv = QVBoxLayout(left)
        lv.setContentsMargins(18, 18, 18, 18)
        lv.setSpacing(12)

        hdr = QLabel("📷 MÁY ẢNH CANON EOS (USB + digiCamControl)")
        hdr.setStyleSheet("font-size: 16px; font-weight: 800; color: #F6D582;")
        lv.addWidget(hdr)

        form = QFormLayout()
        form.setSpacing(10)

        self.digicam_url_edit = QLineEdit()
        self.digicam_url_edit.setPlaceholderText("http://127.0.0.1:5513")

        self.digicam_dir_edit = QLineEdit()
        self.digicam_dir_edit.setPlaceholderText("Để trống để tự tìm thư mục digiCamControl")
        browse_dcc = QPushButton("Chọn thư mục digiCamControl...")
        browse_dcc.setObjectName("SecondaryButton")
        browse_dcc.clicked.connect(self._browse_digicam_dir)

        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(5, 60)
        self.live_view_check = QCheckBox("Bật Live View từ máy ảnh Canon (qua Webserver 5513)")
        self.autofocus_check = QCheckBox("Tự động lấy nét (AF) mỗi ảnh — nên TẮT và gạt lens sang MF")
        self.mirror_check = QCheckBox("Lật gương Live View (Mirror)")

        form.addRow("URL Webserver digiCamControl:", self.digicam_url_edit)
        form.addRow("Thư mục cài digiCamControl:", self.digicam_dir_edit)
        form.addRow("", browse_dcc)
        form.addRow("Timeout chụp / tải ảnh (giây):", self.timeout_spin)
        form.addRow("", self.live_view_check)
        form.addRow("", self.autofocus_check)
        form.addRow("", self.mirror_check)
        lv.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.launch_dcc_btn = QPushButton("🚀 Mở digiCamControl")
        self.launch_dcc_btn.setObjectName("SecondaryButton")
        self.launch_dcc_btn.clicked.connect(self.launch_digicam_requested.emit)
        btn_row.addWidget(self.launch_dcc_btn)

        self.connect_cam_btn = QPushButton("🔄 Kết nối máy ảnh Canon")
        self.connect_cam_btn.setObjectName("PrimaryButton")
        self.connect_cam_btn.clicked.connect(self._apply_camera)
        btn_row.addWidget(self.connect_cam_btn, 1)
        lv.addLayout(btn_row)

        self.cam_info_label = QLabel("Trạng thái: chưa kiểm tra máy ảnh Canon")
        self.cam_info_label.setWordWrap(True)
        self.cam_info_label.setStyleSheet(
            "background-color: rgba(42, 6, 12, 0.78); color: #F5D37D; "
            "border: 1px solid rgba(229, 179, 75, 0.45); border-radius: 10px; "
            "padding: 10px; font-weight: 600; font-size: 13px;"
        )
        lv.addWidget(self.cam_info_label)

        quick_tip = QLabel(
            "💡 Mẹo setup Canon Photobooth không lỗi AF:\n"
            "1. Bật chế độ M, khẩu độ F4.0–F5.6, tốc 1/160, ISO Auto.\n"
            "2. Nhờ 1 người đứng vào vạch chụp (~1.5m), lấy nét 1 lần rồi gạt công tắc trên lens sang MF.\n"
            "3. Để TẮT ô 'Tự động lấy nét (AF) mỗi ảnh' để bấm là chụp ngay, không xoay lens.\n"
            "4. Mở digiCamControl (Webserver cổng 5513, Transfer: Save to PC only)."
        )
        quick_tip.setWordWrap(True)
        quick_tip.setStyleSheet("color: #CBD5E1; font-size: 12px; line-height: 1.45;")
        lv.addWidget(quick_tip)
        lv.addStretch(1)
        layout.addWidget(left, 2)

        right = QFrame()
        right.setObjectName("Card")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(16, 16, 16, 16)
        rl.setSpacing(10)
        preview_hdr = QLabel("Live View từ máy ảnh Canon (đồng bộ với Cửa sổ Khách):")
        preview_hdr.setStyleSheet("font-weight: 700; color: #F5D37D;")
        rl.addWidget(preview_hdr)
        self.admin_live_label = QLabel("Chưa có tín hiệu từ máy ảnh Canon")
        self.admin_live_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.admin_live_label.setMinimumSize(460, 340)
        self.admin_live_label.setStyleSheet(
            "background-color: #140204; border-radius: 12px; color: #C9A97C;"
        )
        rl.addWidget(self.admin_live_label, 1)
        layout.addWidget(right, 3)

        self.tabs.addTab(tab, "📷 Máy ảnh Canon")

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
        self.select_frame_check = QCheckBox("Cho khách tự chọn khung ảnh sau khi chụp rồi mới tạo QR")
        self.allow_retake_check = QCheckBox("Cho phép khách bấm 'Chụp lại'")
        self.sound_check = QCheckBox("Bật âm thanh đếm ngược và chụp")
        self.fullscreen_check = QCheckBox("Mở Cửa sổ Khách toàn màn hình khi khởi động")

        f1.addRow("Số ảnh mỗi lượt:", self.photo_count_spin)
        f1.addRow("Đếm ngược ban đầu (giây):", self.init_cd_spin)
        f1.addRow("Khoảng cách giữa 2 ảnh (giây):", self.interval_spin)
        f1.addRow("Tự quay về sau (giây):", self.auto_return_spin)
        f1.addRow("", self.select_frame_check)
        f1.addRow("", self.allow_retake_check)
        f1.addRow("", self.sound_check)
        f1.addRow("", self.fullscreen_check)
        layout.addWidget(left, 1)

        right = QFrame()
        right.setObjectName("Card")
        f2 = QFormLayout(right)
        f2.setContentsMargins(18, 18, 18, 18)
        f2.setSpacing(12)

        self.event_name_edit = QLineEdit()
        self.event_folder_edit = QLineEdit()
        self.event_date_edit = QLineEdit()
        self.event_date_edit.setPlaceholderText("Để trống = tự in ngày hôm nay")
        self.template_combo = QComboBox()
        self.template_combo.currentIndexChanged.connect(self._update_template_info)
        self.template_info_label = QLabel()
        self.template_info_label.setWordWrap(True)
        self.template_info_label.setStyleSheet("color: #F5D37D; font-size: 13px;")

        tpl_btns = QHBoxLayout()
        reload_tpl_btn = QPushButton("🔄 Tải lại danh sách khung")
        reload_tpl_btn.setObjectName("SecondaryButton")
        reload_tpl_btn.clicked.connect(self.reload_templates_requested.emit)
        open_tpl_btn = QPushButton("📂 Mở thư mục templates")
        open_tpl_btn.setObjectName("SecondaryButton")
        open_tpl_btn.clicked.connect(self._open_templates_folder)
        tpl_btns.addWidget(reload_tpl_btn)
        tpl_btns.addWidget(open_tpl_btn)

        self.storage_edit = QLineEdit()
        browse_storage = QPushButton("Chọn thư mục lưu ảnh...")
        browse_storage.setObjectName("SecondaryButton")
        browse_storage.clicked.connect(self._browse_storage)

        self.logo_edit = QLineEdit()
        browse_logo = QPushButton("Chọn logo PNG...")
        browse_logo.setObjectName("SecondaryButton")
        browse_logo.clicked.connect(self._browse_logo)

        f2.addRow("Tên sự kiện:", self.event_name_edit)
        f2.addRow("Tên thư mục sự kiện:", self.event_folder_edit)
        f2.addRow("Ngày tổ chức:", self.event_date_edit)
        f2.addRow("Khung mặc định:", self.template_combo)
        f2.addRow("Chi tiết khung:", self.template_info_label)
        f2.addRow("", tpl_btns)
        f2.addRow("Thư mục gốc lưu ảnh:", self.storage_edit)
        f2.addRow("", browse_storage)
        f2.addRow("File logo câu lạc bộ:", self.logo_edit)
        f2.addRow("", browse_logo)
        layout.addWidget(right, 1)

        self.tabs.addTab(tab, "🎨 Sự kiện, Chụp và Khung ảnh")

    def _build_sharing_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(12)

        self.share_mode_combo = QComboBox()
        self.share_mode_combo.addItem("🌐 Public Internet (Cloudflare Tunnel - Quét được bằng 4G/5G mọi mạng)", "public")
        self.share_mode_combo.addItem("📶 Chỉ mạng LAN nội bộ (Cùng Wi-Fi)", "lan")

        self.fallback_lan_check = QCheckBox("Tự chuyển về LAN nếu laptop tạm mất Internet")
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.manual_ip_edit = QLineEdit()
        self.manual_ip_edit.setPlaceholderText("Chỉ dùng khi dự phòng LAN (để trống để tự nhận IP)")

        self.server_status_label = QLabel()
        self.server_status_label.setWordWrap(True)
        self.server_status_label.setStyleSheet("color: #86EFAC; font-weight: 700; font-size: 14px;")

        self.tunnel_error_label = QLabel()
        self.tunnel_error_label.setWordWrap(True)
        self.tunnel_error_label.setStyleSheet("color: #FDE68A; font-size: 13px;")

        btn_row = QHBoxLayout()
        refresh_btn = QPushButton("🔄 Kiểm tra trạng thái QR Public")
        refresh_btn.setObjectName("SecondaryButton")
        refresh_btn.clicked.connect(self.refresh_server_status)
        restart_tunnel_btn = QPushButton("🌐 Khởi động lại Public Tunnel")
        restart_tunnel_btn.setObjectName("PrimaryButton")
        restart_tunnel_btn.clicked.connect(self.restart_tunnel_requested.emit)
        btn_row.addWidget(refresh_btn)
        btn_row.addWidget(restart_tunnel_btn)

        form.addRow("Chế độ chia sẻ QR:", self.share_mode_combo)
        form.addRow("", self.fallback_lan_check)
        form.addRow("Cổng máy chủ nội bộ:", self.port_spin)
        form.addRow("IP LAN dự phòng (tùy chọn):", self.manual_ip_edit)
        form.addRow("Trạng thái hiện tại:", self.server_status_label)
        form.addRow("Ghi chú / Cảnh báo:", self.tunnel_error_label)
        form.addRow("", btn_row)

        layout.addWidget(card)
        layout.addStretch(1)
        self.tabs.addTab(tab, "🌐 Chia sẻ QR Public (4G/5G)")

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

        self.history_table = QTableWidget(0, 6)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history_table.setHorizontalHeaderLabels(
            ["Session ID", "Thời gian", "Khung đã chọn", "Trạng thái", "Số ảnh", "URL QR"]
        )
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.doubleClicked.connect(lambda _idx: self._preview_selected_session())
        layout.addWidget(self.history_table, 1)

        self.tabs.addTab(tab, "🗂 Lịch sử lượt chụp")

    def _update_template_info(self) -> None:
        tid = self.template_combo.currentData()
        if tid and str(tid) in self.templates:
            tpl = self.templates[str(tid)]
            self.template_info_label.setText(
                f"Kích thước xuất: {tpl.canvas_width}×{tpl.canvas_height} px • "
                f"Số ô ảnh: {len(tpl.slots)} • Tổng số khung hiện có: {len(self.templates)}"
            )

    def load_from_config(self, cfg: AppConfig, templates: dict[str, TemplateConfig]) -> None:
        self.config = cfg
        self.templates = templates

        self.digicam_url_edit.setText(cfg.camera.digicam_url)
        self.digicam_dir_edit.setText(cfg.camera.digicam_exe_dir)
        self.timeout_spin.setValue(cfg.camera.capture_timeout_sec)
        self.live_view_check.setChecked(cfg.camera.live_view_enabled)
        self.autofocus_check.setChecked(cfg.camera.use_autofocus)
        self.mirror_check.setChecked(cfg.camera.mirror_preview)

        self.photo_count_spin.setValue(cfg.capture.photo_count)
        self.init_cd_spin.setValue(cfg.capture.initial_countdown_sec)
        self.interval_spin.setValue(cfg.capture.interval_sec)
        self.auto_return_spin.setValue(cfg.capture.auto_return_sec)
        self.select_frame_check.setChecked(cfg.capture.select_frame_after_capture)
        self.allow_retake_check.setChecked(cfg.capture.allow_retake)
        self.sound_check.setChecked(cfg.capture.sound_enabled)
        self.fullscreen_check.setChecked(cfg.ui.fullscreen)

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

        m_idx = self.share_mode_combo.findData(cfg.sharing.mode)
        if m_idx >= 0:
            self.share_mode_combo.setCurrentIndex(m_idx)
        self.fallback_lan_check.setChecked(cfg.sharing.fallback_to_lan)
        self.port_spin.setValue(cfg.sharing.port if cfg.sharing.port >= 1024 else 8080)
        self.manual_ip_edit.setText(cfg.sharing.manual_ip)

        self.refresh_server_status()
        self.refresh_history()

    def _collect_config(self) -> AppConfig:
        cfg = AppConfig.from_dict(self.config.to_dict())
        cfg.camera.provider_type = "canon" if self.config.camera.provider_type != "mock" else "mock"
        cfg.camera.digicam_url = self.digicam_url_edit.text().strip() or "http://127.0.0.1:5513"
        cfg.camera.digicam_exe_dir = self.digicam_dir_edit.text().strip()
        cfg.camera.capture_timeout_sec = self.timeout_spin.value()
        cfg.camera.live_view_enabled = self.live_view_check.isChecked()
        cfg.camera.use_autofocus = self.autofocus_check.isChecked()
        cfg.camera.mirror_preview = self.mirror_check.isChecked()

        cfg.capture.photo_count = self.photo_count_spin.value()
        cfg.capture.initial_countdown_sec = self.init_cd_spin.value()
        cfg.capture.interval_sec = self.interval_spin.value()
        cfg.capture.auto_return_sec = self.auto_return_spin.value()
        cfg.capture.select_frame_after_capture = self.select_frame_check.isChecked()
        cfg.capture.allow_retake = self.allow_retake_check.isChecked()
        cfg.capture.sound_enabled = self.sound_check.isChecked()
        cfg.ui.fullscreen = self.fullscreen_check.isChecked()

        cfg.event_name = self.event_name_edit.text().strip() or "DIGITAL PHOTOBOOTH"
        cfg.event_folder = self.event_folder_edit.text().strip() or cfg.event_name
        cfg.event_date = self.event_date_edit.text().strip()
        cfg.storage_root = self.storage_edit.text().strip() or "Photobooth"
        cfg.logo_path = self.logo_edit.text().strip()
        if self.template_combo.currentData():
            cfg.active_template_id = str(self.template_combo.currentData())

        cfg.sharing.mode = str(self.share_mode_combo.currentData())
        cfg.sharing.fallback_to_lan = self.fallback_lan_check.isChecked()
        cfg.sharing.port = self.port_spin.value()
        cfg.sharing.manual_ip = self.manual_ip_edit.text().strip()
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
        self.cam_info_label.setText("Đang tìm và kết nối máy ảnh Canon...")
        self.camera_reconnect_requested.emit(cfg)

    def _browse_digicam_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Chọn thư mục cài đặt digiCamControl")
        if chosen:
            self.digicam_dir_edit.setText(chosen)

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

    def _open_templates_folder(self) -> None:
        folder = self.config.resolve_path(self.config.templates_dir)
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(str(folder))
        else:
            subprocess.Popen(["xdg-open", str(folder)])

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

    def clear_live_preview(self, message: str = "Chưa có tín hiệu từ máy ảnh Canon") -> None:
        self.admin_live_label.setPixmap(QPixmap())
        self.admin_live_label.setText(message)

    def refresh_server_status(self) -> None:
        status = self.share_provider.get_status()
        if not status.get("running"):
            self.server_status_label.setText("Máy chủ chia sẻ chưa chạy.")
            self.tunnel_error_label.setText("")
            return

        active_mode = status.get("active_mode")
        if active_mode == "public":
            self.server_status_label.setStyleSheet("color: #86EFAC; font-weight: 700; font-size: 14px;")
            self.server_status_label.setText(
                f"🌐 PUBLIC HTTPS ĐANG HOẠT ĐỘNG (4G/5G mọi mạng đều quét được)\n"
                f"Link công khai: {status.get('public_url')}"
            )
            self.tunnel_error_label.setText(
                "Giữ ứng dụng Photobooth mở và laptop có Internet trong suốt sự kiện để khách tải ảnh."
            )
        elif status.get("mode") == "public" and status.get("tunnel_running"):
            self.server_status_label.setStyleSheet("color: #FCD34D; font-weight: 700; font-size: 14px;")
            self.server_status_label.setText(
                f"⏳ Đang khởi tạo Cloudflare Public Tunnel (cổng nội bộ {status.get('port')})..."
            )
            self.tunnel_error_label.setText("Đợi 2–5 giây rồi bấm 'Kiểm tra trạng thái QR Public'.")
        else:
            self.server_status_label.setStyleSheet("color: #FDE68A; font-weight: 700; font-size: 14px;")
            self.server_status_label.setText(
                f"📶 Đang chạy LAN nội bộ • Cổng {status.get('port')} • Base URL: {status.get('base_url') or '(chưa có)'}"
            )
            err = status.get("tunnel_error") or status.get("firewall", {}).get("hint", "")
            self.tunnel_error_label.setText(err)

    def refresh_history(self) -> None:
        sessions = list(self.session_manager.iter_all_sessions())
        self.history_table.setRowCount(len(sessions))
        for row, (meta, sdir) in enumerate(sessions):
            id_item = QTableWidgetItem(meta.session_id)
            id_item.setData(Qt.ItemDataRole.UserRole, str(sdir))
            self.history_table.setItem(row, 0, id_item)
            self.history_table.setItem(row, 1, QTableWidgetItem(meta.created_at))
            self.history_table.setItem(row, 2, QTableWidgetItem(meta.template_name))
            self.history_table.setItem(row, 3, QTableWidgetItem(meta.status))
            self.history_table.setItem(row, 4, QTableWidgetItem(str(len(meta.original_photos))))
            self.history_table.setItem(row, 5, QTableWidgetItem(meta.share_url))


class AdminWindow(QMainWindow):
    """Dedicated Organizer Control Window running alongside GuestWindow."""

    closing = Signal()

    def __init__(self, admin_view: AdminView, parent=None) -> None:
        super().__init__(parent)
        self.admin_view = admin_view
        self.admin_view.setObjectName("RootWidget")
        self.setCentralWidget(self.admin_view)
        self.setWindowTitle("Digital Photobooth - Bảng điều khiển Quản trị (Canon)")
        self.resize(1220, 760)
        self.setMinimumSize(960, 640)

    def closeEvent(self, event) -> None:
        self.closing.emit()
        super().closeEvent(event)
