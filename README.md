# Món quà bí mật 💗 — Love App

Website riêng tư dành cho hai người, xây dựng bằng **Python Flask + SQLite**, giao diện hồng pastel và tương thích điện thoại.

## Tính năng
- **Cổng mật mã riêng tư:** mọi trang, dữ liệu và ảnh đều yêu cầu đăng nhập; có nút khoá phiên.
- **Hộp quà bí mật:** mở quà bằng hiệu ứng, nội dung lời nhắn có thể tuỳ chỉnh.
- **Đếm ngày yêu:** tổng số ngày, thời gian bên nhau, kỷ niệm năm và cột mốc.
- **Album ảnh:** tải nhiều ảnh, xem phóng to, xoá ảnh.
- **Lịch hẹn hò:** ngày, giờ, địa điểm, ghi chú và liên kết Google Maps.
- **Hộp thư yêu thương:** viết và lưu thư.
- **Chiếc hộp ước mơ:** thêm, đánh dấu hoàn thành và xoá ước mơ.
- **Nhật ký cảm xúc:** lưu tâm trạng của hai người.
- **Trò chơi:** câu hỏi kết nối, vòng quay hẹn hò và thử thách ngọt ngào.
- **Thiết kế responsive:** dùng tốt trên máy tính và điện thoại; có hỗ trợ giảm chuyển động.

## Chạy trên Windows / VS Code

1. Giải nén thư mục, mở thư mục `love_app` bằng VS Code.
2. Mở Terminal trong VS Code và chạy:

```bash
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

3. Mở `http://127.0.0.1:5000`.
4. Lần chạy đầu, ứng dụng tự tạo mã truy cập tại `data/access_code.txt`. Mở file này để lấy mật mã rồi gửi riêng cho người yêu.
5. Nhập mật mã để vào website, sau đó điền tên hai người và ngày bắt đầu yêu.

Nếu PowerShell chặn kích hoạt môi trường ảo, có thể chạy trực tiếp:

```bash
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```

## Đưa website lên Render

1. Đẩy toàn bộ nội dung thư mục `love_app` lên một GitHub repository.
2. Trên Render chọn **New → Blueprint** và kết nối repository có file `render.yaml`.
3. Trước khi deploy, nhập các giá trị bí mật được yêu cầu:
   - `LOVE_PASSWORD`: mật mã riêng bạn tự chọn, nên dài và khó đoán.
   - Có thể thêm `GIFT_MESSAGE` nếu muốn thay lời nhắn mặc định.
4. Deploy. Render dùng Persistent Disk tại `/var/data` để lưu SQLite, ảnh và mã khoá.
5. Chia sẻ URL Render và mật mã `LOVE_PASSWORD` riêng cho người yêu, không đăng mật mã công khai.

Blueprint có Persistent Disk nên cần gói Render hỗ trợ disk (gói Starter trở lên). Nếu dùng gói miễn phí, ứng dụng có thể chạy nhưng dữ liệu SQLite/ảnh trên ổ tạm không được bảo đảm giữ lại sau khi khởi động lại.

Có thể tạo Web Service thủ công thay vì Blueprint:
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`
- Environment: `DATA_DIR=/var/data`, `SECRET_KEY` (chuỗi ngẫu nhiên dài), `LOVE_PASSWORD` (mật mã riêng), `COOKIE_SECURE=1`
- Gắn Persistent Disk và mount tại `/var/data`.

## Lưu ý bảo mật quan trọng
- Chỉ gửi URL và mật mã cho người yêu. Mật mã là lớp kiểm soát truy cập của website; không có hệ thống tài khoản riêng cho từng người.
- Dùng mật mã mạnh, không dùng ngày sinh hoặc số điện thoại dễ đoán. Không đặt mật mã trong mã nguồn hay GitHub.
- Đặt `SECRET_KEY` khác với mật mã truy cập. Khi chạy local, `SECRET_KEY` tự sinh và lưu trong `data/secret.key`.
- Nên bật xác thực hai lớp cho tài khoản GitHub/Render và sao lưu thư mục dữ liệu định kỳ.
- Không lưu thông tin quá nhạy cảm. Nếu mất Persistent Disk hoặc xoá dữ liệu, ảnh và kỷ niệm có thể mất.
