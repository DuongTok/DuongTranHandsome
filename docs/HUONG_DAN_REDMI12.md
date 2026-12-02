# Hướng Dẫn Kết Nối & Kiểm Thử Bằng Điện Thoại Xiaomi Redmi 12 (Giai Đoạn 1)

Tài liệu này hướng dẫn dùng **Xiaomi Redmi 12** làm camera cho phần mềm **Digital Photobooth** trên Windows 11 thông qua ứng dụng webcam (**Camo Studio** hoặc **DroidCam**).

---

## 1. Chuẩn bị thiết bị
- **Điện thoại:** Xiaomi Redmi 12 (Android).
- **Máy tính:** Laptop chạy Windows 11.
- **Kết nối:** Cáp USB Type-C truyền dữ liệu (khuyên dùng để ổn định nhất) hoặc chung một mạng Wi-Fi mạnh.
- **Phần mềm miễn phí:**
  - *Phương án A (Khuyên dùng):* **Camo** (cài App Camo trên Redmi 12 + Camo Studio trên Windows).
  - *Phương án B:* **DroidCam** (cài DroidCam trên Redmi 12 + DroidCam Client trên Windows).

---

## 2. Thiết lập kết nối Redmi 12 -> Laptop

### Cách 1: Kết nối qua USB (Ổn định nhất cho sự kiện)
1. Trên **Redmi 12**:
   - Vào **Cài đặt → Giới thiệu điện thoại → Nhấn 7 lần vào Phiên bản MIUI/HyperOS** để bật *Tùy chọn nhà phát triển*.
   - Vào **Cài đặt → Cài đặt bổ sung → Tùy chọn nhà phát triển → Bật Gỡ lỗi USB (USB Debugging)**.
2. Mở **Camo** (hoặc **DroidCam**) trên Redmi 12 và trên Windows 11.
3. Cắm dây USB nối Redmi 12 với laptop; trên điện thoại chọn **Cho phép gỡ lỗi USB** nếu được hỏi.
4. Kiểm tra trên ứng dụng Camo Studio / DroidCam Client đã thấy hình ảnh từ camera sau của Redmi 12 (khuyên dùng độ phân giải `1280x720` hoặc `1920x1080`).

### Cách 2: Kết nối qua Wi-Fi
1. Kết nối Redmi 12 và Laptop vào **cùng một Wi-Fi**.
2. Mở DroidCam / Camo trên cả hai thiết bị và nhập địa chỉ IP hiển thị trên điện thoại vào ứng dụng Client trên Windows rồi bấm **Start**.

---

## 3. Cấu hình trong phần mềm Digital Photobooth
1. Chạy file `run.bat` để mở phần mềm.
2. Bấm nút **⚙ Quản trị** ở góc trên bên phải (hoặc nhấn `Ctrl + Shift + A`).
3. Nhập mã PIN mặc định: **`1234`**.
4. Tại tab **📷 Camera & Live View**:
   - **Loại Camera:** Chọn `Điện thoại / Webcam (Camo, DroidCam, USB)`.
   - Bấm **🔍 Quét lại camera**.
   - Chọn đúng chỉ số `Camera #...` tương ứng với Camo / DroidCam (nếu laptop có webcam tích hợp ở `#0`, điện thoại thường ở `#1` hoặc `#2`).
   - Chọn độ phân giải `1280 x 720` (hoặc phù hợp với nguồn).
   - Bấm **🔄 Áp dụng & Kết nối Camera**.
5. Quan sát khung **Live View kiểm tra trong Admin** thấy hình ảnh mượt từ Redmi 12.
6. Bấm **💾 Lưu cấu hình** → **← Quay lại Kiosk**.

---

## 4. Checklist Kiểm Thử Giai Đoạn 1 Trên Redmi 12

- [ ] **TEST 1 – Camera:** Live View hiển thị mượt; thử đổi qua lại giữa webcam laptop / Redmi 12 / Mock Camera; rút cáp USB khi đang mở để kiểm tra thông báo mất kết nối.
- [ ] **TEST 2 – Chụp ảnh tự động:**
  - Bấm **START PHOTOBOOTH** một lần → giao diện chuyển sang màn hình chụp, không cho bấm lại.
  - Đếm ngược `3 → 2 → 1 → CHỤP!`.
  - Chụp đủ 4 ảnh, khoảng cách giữa các ảnh đúng `5 giây`, hiện `PHOTO 1/4` đến `PHOTO 4/4`.
  - Kiểm tra 4 file `original_01.jpg`..`original_04.jpg` trong `Photobooth/events/<Ten_Su_Kien>/session_001/` là 4 khoảnh khắc khác nhau.
- [ ] **TEST 3 – Ghép ảnh:**
  - Kiểm tra ảnh `final_photo.jpg` đủ 4 ảnh, không bị méo mặt/tỷ lệ, logo và tên sự kiện đúng vị trí.
  - Thử đổi giữa `Photostrip Dọc 4 Ảnh` và `Lưới 2x2 Ngang` trong Admin.
- [ ] **TEST 4 – QR:** Xem chi tiết trong [HUONG_DAN_TEST_QR.md](HUONG_DAN_TEST_QR.md).
- [ ] **TEST 5 – Độ ổn định:** Chụp thử liên tiếp nhiều lượt, kiểm tra từng lượt có thư mục `session_001`, `session_002`... riêng biệt, không ghi đè ảnh.
