# Digital Photobooth – Phần Mềm Chụp Ảnh Tự Động & Nhận Ảnh Qua QR Code

Ứng dụng Desktop chạy trên **Windows 11**, thiết kế theo kiến trúc module hóa một phần mềm duy nhất hỗ trợ đa camera:
- **Giai đoạn 1 (Đã hoàn thành):** Sử dụng điện thoại Android (qua Camo / DroidCam) hoặc webcam thông qua `WebcamCameraProvider`, kèm `MockCameraProvider` phục vụ kiểm thử tự động.
- **Giai đoạn 2 (Sẽ mở rộng tiếp theo):** Bổ sung `Canon650DProvider` kết nối máy ảnh DSLR Canon EOS 650D qua USB.

---

## 1. Tính năng chính đã triển khai (Giai đoạn 1)
- **Giao diện PySide6 tách 2 cửa sổ độc lập trong cùng một ứng dụng (Tiếng Việt, hỗ trợ Fullscreen `F11`):**
  - **Cửa sổ Khách (`GuestWindow`):** Hiển thị thuần cho người tham gia (Logo, tên sự kiện, Live View, hướng dẫn tạo dáng, nút **START PHOTOBOOTH** lớn, màn hình chụp đếm ngược và màn hình kết quả QR). Tự động đẩy sang màn hình thứ 2 nếu cắm thêm TV/màn hình phụ.
  - **Cửa sổ Quản trị (`AdminWindow`):** Chạy song song cho ban tổ chức theo dõi trạng thái Cửa sổ Khách theo thời gian thực, chọn camera (`Webcam/Camo`, giao diện chờ `Canon EOS 650D`, `Mock Camera`), cấu hình sự kiện/template, theo dõi máy chủ LAN/QR và xem lại ảnh/QR trong lịch sử.
  - **Chụp tự động:** Đếm ngược ban đầu `3s`, chụp `4 ảnh` liên tiếp với khoảng cách `5s` (tùy chỉnh được trong Admin), hiển thị `PHOTO 1/4`..`4/4`, hiệu ứng nháy đèn + âm thanh, khóa bấm START trùng, bảo toàn ảnh đã chụp nếu camera mất kết nối.
  - **Ghép ảnh chất lượng cao (Pillow):** 2 template mẫu sẵn (`Photostrip Dọc 4 Ảnh` và `Lưới 2x2 Ngang`), hỗ trợ overlay PNG nền trong suốt, không méo tỷ lệ ảnh ngang/dọc, cho phép thêm/thay template trong thư mục `templates/` không cần sửa code.
  - **Chia sẻ QR qua LAN (Flask + Waitress):** Mỗi lượt chụp sinh một thư mục riêng (`session_001`, `session_002`...) với token ngẫu nhiên, IP LAN thực (không dùng `localhost`), trang web di động tải ảnh ghép và ảnh gốc, tắt directory listing.

---

## 2. Cấu trúc thư mục
```text
c:\ptb\
├── app/
│   ├── camera/          # CameraProvider, WebcamCameraProvider, Canon650DProvider (stub), MockCameraProvider
│   ├── core/            # AppConfig, Logger, SessionManager, CaptureEngine, SoundManager
│   ├── imaging/         # TemplateLoader, PhotoCompositor
│   ├── sharing/         # ShareProvider, LanShareProvider (Flask+Waitress), Network & QR
│   ├── ui/              # PhotoboothController, GuestWindow, AdminWindow, KioskView, CaptureView, ResultView, AdminView
│   └── main.py
├── assets/              # Logo mặc định và âm thanh WAV
├── docs/                # Hướng dẫn kết nối Redmi 12 và test QR LAN
├── templates/           # Mẫu template JSON + PNG overlay (photostrip_classic, grid_2x2_modern)
├── tests/               # Bộ kiểm thử tự động pytest (TEST 1 -> TEST 5 + UI smoke test)
├── config.json          # Cấu hình mặc định
├── main.py              # Điểm khởi chạy ứng dụng
├── pyproject.toml       # Cấu hình pytest
├── requirements.txt     # Danh sách thư viện Python miễn phí
└── run.bat              # Script khởi chạy nhanh trên Windows
```

---

## 3. Cài đặt & Chạy trên Windows 11

### Cách nhanh nhất (khuyên dùng)
Nháy đúp file **`run.bat`** trong thư mục `c:\ptb`. Script sẽ tự động tạo `.venv`, cài đặt `requirements.txt` (nếu chưa có) và mở ứng dụng.

### Chạy thủ công bằng dòng lệnh (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

---

## 4. Chạy bộ kiểm thử tự động (`pytest`)
```powershell
.\.venv\Scripts\pytest.exe -v
```
Bộ test bao gồm:
- `tests/test_camera.py`: Kiểm tra `CameraProvider`, Live View, chuyển nguồn camera, xử lý mất kết nối.
- `tests/test_capture_engine.py`: Kiểm tra khóa bấm START trùng, đếm ngược 3s, khoảng cách 5s, 4 ảnh không trùng, giữ nguyên ảnh khi lỗi.
- `tests/test_compositor.py`: Kiểm tra ghép 4 ảnh với cả ảnh ngang/dọc, 2 layout mẫu và thêm template mới không sửa code.
- `tests/test_sharing_qr.py`: Kiểm tra QR riêng biệt cho từng phiên, cô lập token, tắt directory listing, không dùng `localhost`.
- `tests/test_stability.py`: Chạy liên tiếp 25 phiên kết hợp máy chủ HTTP Waitress thực tế.
- `tests/test_ui_smoke.py`: Kiểm thử luồng giao diện PySide6 từ màn hình Kiosk đến màn hình QR.

---

## 5. Tài liệu hướng dẫn chi tiết
- Kết nối & test bằng Xiaomi Redmi 12: [docs/HUONG_DAN_REDMI12.md](docs/HUONG_DAN_REDMI12.md)
- Kiểm thử quét QR & Windows Firewall: [docs/HUONG_DAN_TEST_QR.md](docs/HUONG_DAN_TEST_QR.md)
