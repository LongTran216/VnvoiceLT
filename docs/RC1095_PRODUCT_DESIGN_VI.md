# Thiết kế sản phẩm RC1095

## PO/BA
- Mục tiêu: giúp người dựng phát hiện nhanh ảnh lặp, ảnh gần giống và cảnh trắng/đen gần như trống trước khi render.
- Nguyên tắc: cảnh báo không tự xóa ảnh, không tự thay đổi thứ tự, không chặn xuất chỉ dựa trên heuristic.
- Tiêu chí: báo rõ số nhóm, chỉ số cảnh, trạng thái thiếu thư viện; không làm thay đổi timeline hoặc nguồn gốc file.

## UX/UI
- Kết quả được hiển thị ngay trong phần tổng kết Timeline đang có, tránh thêm tab hoặc hộp thoại rời.
- Phân biệt nhóm trùng byte, nhóm gần giống và cảnh trắng/đen nghi trống.
- Các cảnh báo cần được xem là gợi ý kiểm tra, không phải lỗi chắc chắn.

## Architecture
- `analyze_slideshow_visuals()` là điểm tổng hợp chất lượng.
- SHA-256 phục vụ trùng byte; dHash 64-bit phục vụ ảnh gần giống; grayscale mean/stddev phục vụ cảnh trắng/đen đồng nhất.
- Ảnh được thu nhỏ trước khi tính fingerprint để giới hạn bộ nhớ.
- Pillow là optional dependency; thiếu Pillow không làm hỏng luồng tạo slideshow.

## QA / Edge cases
- PNG/JPEG có kích thước lớn; file ảnh hỏng; thiếu Pillow; ảnh đơn sắc màu không phải trắng/đen; ảnh trắng/đen có chủ đích; nhóm trùng byte đồng thời gần giống.
- Ngưỡng dHash có thể tạo false positive/negative; người dùng xác nhận bằng preview.
