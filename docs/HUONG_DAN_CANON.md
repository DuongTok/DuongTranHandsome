# Hướng Dẫn Cắm Máy Ảnh Canon EOS & Chạy Photobooth (FINAL)

Phần mềm đã cấu hình sẵn **chỉ dùng máy ảnh Canon** và **QR Public (4G/5G mọi mạng đều quét được)**. Ngày mai khi bạn mang máy ảnh Canon về, làm đúng 4 bước dưới đây là chạy luôn.

---

## Bước 1: Cài đặt `digiCamControl` (chỉ làm 1 lần, miễn phí 100%)
Mở **PowerShell** và chạy đúng 1 lệnh:
```powershell
winget install dukus.digiCamControl
```
*(Nếu thích tải thủ công thì vào trang chủ digiCamControl cài bản mới nhất cho Windows).*

---

## Bước 2: Cắm máy ảnh Canon vào Laptop
1. **Tắt hẳn Canon EOS Utility** (nếu máy tính có cài, kiểm tra khay đồng hồ góc phải dưới màn hình và thoát nó để không chiếm cổng USB).
2. Gắn **thẻ nhớ SD** vào máy ảnh Canon, gạt nguồn sang **ON**, xoay nút chế độ sang **`M`** hoặc **`Av`**.
3. Trong menu máy ảnh Canon: tăng thời gian **Auto Power Off** lên lâu nhất (hoặc **Disable**) để máy ảnh không tự ngủ giữa chừng.
4. Cắm cáp **USB truyền dữ liệu** nối từ cổng **`DIGITAL`** của Canon vào cổng USB laptop:
   - Canon `650D / 700D / 70D / 6D / 6D Mark II / 5D III`: cáp **USB-A sang Mini-B 5-pin**.
   - Canon `80D / 5D IV`: cáp **USB Micro-B**.
   - Canon `EOS RP / R / R6 / R8`: cáp **USB-C**.

---

## Bước 3: Bật Webserver trong `digiCamControl` (chỉ bật 1 lần đầu)
1. Mở **digiCamControl** (hoặc bấm nút **🚀 Mở digiCamControl** ngay trong Cửa sổ Quản trị Photobooth).
2. Kiểm tra trên giao diện digiCamControl đã nhận tên máy ảnh Canon của bạn.
3. Vào **`File` → `Settings` → `Webserver`** → tick **`Use web server`** (cổng mặc định **`5513`**) → bấm **OK** → tắt mở lại digiCamControl 1 lần.

---

## Bước 4: Chạy Digital Photobooth & Test thực tế
1. Chạy **`run.bat`** trong `c:\ptb`.
2. Ở **Cửa sổ Quản trị**:
   - Tab **📷 Máy ảnh Canon**: bấm **🔄 Kết nối máy ảnh Canon** → thấy tên máy Canon và hình Live View hiện lên cả ở Admin lẫn Cửa sổ Khách.
   - Tab **🌐 Chia sẻ QR Public (4G/5G)**: đợi 3–5 giây thấy hiện link **`https://xxxx.trycloudflare.com`** màu xanh lá là QR đã Public toàn cầu!
3. Trên **Cửa sổ Khách**:
   - Bấm nút chụp hình tròn → đếm ngược `3 → 2 → 1 → CHỤP!` (4 ảnh thật từ Canon).
   - Chọn khung ảnh ưng ý ở màn hình **CHỌN KHUNG ẢNH** → bấm **✨ XÁC NHẬN & TẠO MÃ QR**.
   - Dùng **điện thoại bật 4G/5G** quét mã QR → hiện ảnh ghép → bấm nút **⬇ LƯU ẢNH VỀ MÁY**!
