# Hướng Dẫn Kiểm Thử Chia Sẻ Ảnh & Quét Mã QR Trên Điện Thoại (LAN Sharing)

Tài liệu này hướng dẫn kiểm tra tính năng **tạo mã QR riêng cho từng lượt chụp** và tải ảnh về điện thoại thứ hai qua mạng Wi-Fi nội bộ (LAN).

---

## 1. Nguyên tắc hoạt động
- Phần mềm chạy một máy chủ web nội bộ (**Flask + Waitress**) ngay trên laptop Windows 11 ở cổng mặc định **`8080`**.
- Mỗi lượt chụp tạo ra một URL duy nhất chứa token ngẫu nhiên (ví dụ: `http://192.168.1.25:8080/s/<token_riêng>`).
- **Quan trọng:** Chế độ **LAN Sharing** yêu cầu điện thoại khách phải kết nối **cùng mạng Wi-Fi** với laptop (không thể quét bằng mạng di động 4G/5G trừ khi triển khai cloud hosting ở giai đoạn mở rộng).

---

## 2. Kiểm tra mạng & Windows Firewall trên Laptop
1. Kết nối Laptop vào mạng Wi-Fi sự kiện (hoặc phát Hotspot từ laptop/router Wi-Fi riêng).
2. Mở **Admin Mode** (`⚙ Quản trị`, PIN `1234`) → tab **📲 Chia sẻ QR & Mạng LAN**:
   - Kiểm tra mục **Trạng thái máy chủ** báo **Đang chạy** và hiển thị địa chỉ **IP LAN hợp lệ** (dạng `192.168.x.x` hoặc `10.x.x.x`, **không phải** `127.0.0.1` hay `localhost`).
   - Nếu đổi mạng Wi-Fi giữa chừng, bấm **🔄 Kiểm tra lại IP LAN & Máy chủ** để cập nhật IP mới ngay.
   - Nhập tên Wi-Fi (và mật khẩu nếu muốn) vào ô cấu hình để màn hình kết quả nhắc khách kết nối đúng Wi-Fi.
3. **Nếu điện thoại quét QR nhưng trình duyệt báo không kết nối được (Timeout):**
   - Nguyên nhân phổ biến nhất trên Windows 11 là **Windows Defender Firewall** đang chặn cổng `8080` hoặc mạng đang ở chế độ *Public*.
   - Chuyển mạng Wi-Fi sang **Private** trong *Settings → Network & internet → Wi-Fi*, hoặc mở **PowerShell (Run as Administrator)** và chạy lệnh:
     ```powershell
     netsh advfirewall firewall add rule name="DigitalPhotobooth_8080" dir=in action=allow protocol=TCP localport=8080
     ```

---

## 3. Quy trình kiểm thử bằng điện thoại thứ hai
1. Kết nối **điện thoại thứ hai** vào **cùng mạng Wi-Fi** với laptop.
2. Thực hiện xong **Lượt chụp 1** trên Photobooth → màn hình kết quả hiển thị ảnh ghép và mã `QR_1`.
3. Mở camera (hoặc Zalo/trình quét QR) trên điện thoại thứ hai để quét `QR_1`:
   - Trình duyệt mở trang hiển thị đúng ảnh ghép của `session_001`.
   - Bấm **DOWNLOAD PHOTO (Tải ảnh ghép)** → kiểm tra ảnh lưu thành công về máy.
   - Bấm tải thêm từng ảnh gốc (`original_01.jpg`..`original_04.jpg`).
4. Thực hiện **Lượt chụp 2** → quét `QR_2`:
   - Đảm bảo `QR_2` khác hoàn toàn `QR_1` và mở đúng ảnh của `session_002`.
5. Thử truy cập trực tiếp `http://<IP_LAN>:8080/` trên trình duyệt điện thoại:
   - Hệ thống trả về thông báo từ chối (`403 Forbidden`) và **không** liệt kê danh sách thư mục hay ảnh của khách khác.
