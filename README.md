# Digital Photobooth • The Last Dance (Prom Night NITC 2026)

Ứng dụng Photobooth Desktop trên **Windows 11**, tối ưu cho máy ảnh **Canon EOS (DSLR / Mirrorless)** với 2 cửa sổ tách biệt (**Khách** & **Quản trị**), chụp **6 tấm → chọn 4 tấm → chọn 1 trong 4 khung (2 dọc + 2 ngang 2×2)** và tạo mã **QR Public HTTPS** (quét được bằng 4G/5G mọi mạng).

---

## 1. Luồng hoạt động chính
1. **Màn hình Chờ (`GuestWindow`):** Live View Canon ở giữa + nút chụp hình tròn tối giản (hỗ trợ `F11` Fullscreen và đẩy sang Màn hình 2).
2. **Chụp tự động 6 ảnh:** Đếm ngược ban đầu `3s`, chụp `6 ảnh thật` độ phân giải cao từ Canon (chế độ `capturenoaf` không xoay lens tìm nét, cách nhau `5s`, lưu toàn bộ 6 ảnh gốc).
3. **Chọn 4 ảnh ưng ý (`PhotoSelectView`):** Hiện cả 6 ảnh vừa chụp theo lưới 3×2 để khách chọn đúng 4 tấm đẹp nhất theo thứ tự `1 → 4`.
4. **Chọn 1 trong 4 khung (`FrameSelectView`):**
   - `prom_night_1`: **Dọc 1 – Vintage Ticket (4 ô Oval)** (`900×2700`)
   - `prom_night_2`: **Dọc 2 – Disco Curtain (4 ô chữ nhật)** (`900×2700`)
   - `prom_night_3`: **Ngang 1 – Vintage Ticket 2×2** (`1800×1200`)
   - `prom_night_4`: **Ngang 2 – Disco Curtain 2×2** (`1800×1200`)
5. **Ảnh hoàn chỉnh + Mã QR Public (`ResultView`):** Hiện ảnh ghép bên cạnh thẻ QR. Khách quét QR bằng 4G/5G xem đúng 1 ảnh hoàn chỉnh + bấm **⬇ LƯU ẢNH**.

---

## 2. Cài đặt từ đầu trên máy mới (Windows 10/11)
1. Cài **Python 3.11 hoặc 3.12** (nhớ tick *Add Python to PATH*).
2. Cài **digiCamControl** (chỉ làm 1 lần):
   ```powershell
   winget install dukus.digiCamControl
   ```
3. Kéo code về và chạy **`run.bat`** (lần đầu `run.bat` sẽ tự tạo `.venv`, cài thư viện trong `requirements.txt` và tự tải `tools\cloudflared.exe`):
   ```powershell
   git clone https://github.com/DuongTok/DuongTranHandsome.git
   cd DuongTranHandsome
   run.bat
   ```
4. Xem hướng dẫn cắm máy ảnh Canon chi tiết tại [docs/HUONG_DAN_CANON.md](docs/HUONG_DAN_CANON.md).

---

## 3. Chạy kiểm thử
```powershell
.\.venv\Scripts\pytest.exe -v
```
