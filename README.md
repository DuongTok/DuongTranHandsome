# Digital Photobooth (Canon EOS Edition) – Chọn Khung Sau Chụp & QR Public 4G/5G

Ứng dụng Desktop chạy trên **Windows 11**, thiết kế chuyên biệt cho máy ảnh **Canon EOS (DSLR / Mirrorless)** với 2 cửa sổ độc lập (Khách & Quản trị), chọn khung ảnh trực tiếp sau khi chụp và tạo mã **QR Public HTTPS** (quét được bằng 4G/5G hoặc mọi mạng Wi-Fi).

---

## 1. Luồng hoạt động chính
1. **Màn hình Chờ (`GuestWindow`):** Live View máy ảnh Canon chính giữa + nút chụp hình tròn tối giản (hỗ trợ `F11` Fullscreen và đẩy sang Màn hình 2).
2. **Chụp tự động:** Đếm ngược ban đầu `3s`, chụp `4 ảnh thật` từ cảm biến Canon (mặc định cách nhau `5s`, tùy chỉnh trong Admin) và lưu toàn bộ ảnh gốc độ phân giải cao.
3. **Chọn Khung Ảnh (`FrameSelectView`):** Khách xem trước trực tiếp 4 ảnh vừa chụp trên tất cả các khung có sẵn trong thư mục `templates/`, chọn khung ưng ý rồi bấm **✨ XÁC NHẬN & TẠO MÃ QR**.
4. **Nhận ảnh qua QR Public (4G/5G):** Hệ thống tự mở đường hầm **Cloudflare Tunnel HTTPS** (`tools/cloudflared.exe`) cho máy chủ web **Flask + Waitress**, tạo mã QR riêng biệt theo token từng lượt chụp. Khách dùng điện thoại bất kỳ (4G/5G/Wi-Fi khác) quét QR, xem ảnh và bấm **⬇ LƯU ẢNH VỀ MÁY** (hỗ trợ cả Web Share API lưu thẳng vào thư viện ảnh trên di động).

---

## 2. Cấu trúc thư mục
```text
c:\ptb\
├── app/
│   ├── camera/          # CameraProvider, CanonDSLRProvider (digiCamControl), MockCameraProvider (test)
│   ├── core/            # AppConfig, Logger, SessionManager, CaptureEngine, SoundManager
│   ├── imaging/         # TemplateLoader (hỗ trợ tự dò ô trong suốt PNG), PhotoCompositor
│   ├── sharing/         # LanShareProvider, CloudflareTunnelManager, QR Generator
│   ├── ui/              # PhotoboothController, GuestWindow, AdminWindow, KioskView, CaptureView, FrameSelectView, ResultView
│   └── main.py
├── assets/              # Logo mặc định và âm thanh WAV
├── docs/                # HUONG_DAN_CANON.md & HUONG_DAN_TEST_QR.md
├── templates/           # Thư mục chứa các khung ảnh (thêm khung mới không cần sửa code)
├── tests/               # Bộ kiểm thử tự động pytest
├── tools/               # cloudflared.exe (Public HTTPS Tunnel)
├── config.json          # Cấu hình mặc định (Canon + Public QR + Frame Picker)
├── main.py
├── requirements.txt
└── run.bat              # Khởi chạy nhanh trên Windows 11
```

---

## 3. Hướng dẫn chạy & kiểm thử
- **Chạy ứng dụng:** Nháy đúp **`run.bat`**.
- **Cắm máy ảnh Canon:** Xem chi tiết trong [docs/HUONG_DAN_CANON.md](docs/HUONG_DAN_CANON.md).
- **Chạy bộ test tự động:**
  ```powershell
  .\.venv\Scripts\pytest.exe -v
  ```
