# Hướng Dẫn Cắm Máy Ảnh Canon EOS & Chạy Photobooth (FINAL)

Phần mềm đã cấu hình sẵn **chỉ dùng máy ảnh Canon**, chế độ **chụp 6 tấm → chọn 4 tấm → chọn khung (2 dọc + 2 ngang)** và **QR Public (4G/5G mọi mạng đều quét được)**.

---

## Bước 1: Cài đặt `digiCamControl` (chỉ làm 1 lần, miễn phí 100%)
Mở **PowerShell** và chạy:
```powershell
winget install dukus.digiCamControl
```
*(Nếu cài trên máy mới, chỉ cần nháy đúp `run.bat` để app tự tạo môi trường Python và tự tải `tools\cloudflared.exe` cho QR Public).*

---

## Bước 2: Cắm máy ảnh Canon & Gạt lấy nét tay (`MF`)
1. **Tắt hẳn Canon EOS Utility** (kiểm tra khay đồng hồ góc phải dưới màn hình và thoát nếu đang chạy để không chiếm cổng USB).
2. Gắn **thẻ nhớ SD** vào máy ảnh Canon, bật **ON**, xoay nút chế độ sang **`M`** (gợi ý: khẩu **`F4.0 – F5.6`**, tốc **`1/160`**, `ISO Auto`).
3. Trong menu Canon: tăng **Auto Power Off** lên lâu nhất hoặc **Disable** để máy không tự ngủ.
4. **Khóa nét tay `MF` (quan trọng — tránh xoay lens & lỗi `8D01`):**
   - Dán 1 vạch đứng dưới sàn cách máy ảnh tầm `1.5m – 1.8m`.
   - Nhờ 1 người đứng vào vạch, bật `AF` trên ống kính rồi nhấn **nửa cò** (hoặc chạm vào mặt trên màn hình cảm ứng máy ảnh) cho kêu *bíp*.
   - **Gạt công tắc trên thân ống kính từ `AF` → `MF`** và giữ nguyên từ đó về sau.
5. Cắm cáp **USB truyền dữ liệu** từ cổng **`DIGITAL`** của Canon vào laptop:
   - Canon `650D / 700D / 70D / 6D / 6D Mark II / 5D III`: cáp **USB-A sang Mini-B 5-pin**.
   - Canon `80D / 5D IV`: cáp **USB Micro-B**.
   - Canon `EOS RP / R / R6 / R8`: cáp **USB-C**.

---

## Bước 3: Bật Webserver trong `digiCamControl` (chỉ bật 1 lần đầu)
1. Mở **digiCamControl** (hoặc bấm **🚀 Mở digiCamControl** trong Cửa sổ Quản trị Photobooth).
2. Kiểm tra trên digiCamControl đã nhận tên máy ảnh Canon và `Transfer` đang là `Save to PC only`.
3. Vào **`File` → `Settings` → `Webserver`** → tick **`Use web server`** (cổng mặc định **`5513`**) → bấm **OK** → tắt mở lại digiCamControl 1 lần.

---

## Bước 4: Chạy Digital Photobooth & Test thực tế
1. Nháy đúp **`run.bat`**.
2. Ở **Cửa sổ Quản trị**:
   - Tab **📷 Máy ảnh Canon**: bấm **🔄 Kết nối máy ảnh Canon** (mặc định đã tắt AF mỗi tấm để bấm chụp nhanh tức thì).
   - Tab **🌐 Chia sẻ QR Public (4G/5G)**: đợi 3–5 giây thấy hiện link **`https://xxxx.trycloudflare.com`** màu xanh lá là QR Public đã sẵn sàng!
3. Trên **Cửa sổ Khách**:
   - Bấm nút chụp hình tròn → đếm ngược chụp **6 ảnh thật** từ Canon.
   - Chọn **4 ảnh ưng ý nhất** theo thứ tự `1 → 4` → bấm **`✦ CHỌN KHUNG ✦`**.
   - Chọn 1 trong 4 khung (**2 dọc** hoặc **2 ngang 2×2**) → bấm **`✦ TẠO MÃ QR ✦`**.
   - Màn hình hiện **ảnh ghép bên cạnh thẻ QR** → dùng điện thoại bật 4G/5G quét QR và bấm **`⬇ LƯU ẢNH`**!
