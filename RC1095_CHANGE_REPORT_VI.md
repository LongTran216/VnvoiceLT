# VNVoice RC1095 — Visual Quality Intelligence & Preflight

## Mục tiêu
Tiếp nối RC1094, nâng kiểm tra chất lượng slideshow từ trùng byte sang kiểm tra hình ảnh gần giống và cảnh trắng/đen gần như trống. Không thay đổi chính sách Adaptive TTS khi chưa có benchmark phần cứng thực tế.

## Thay đổi
- `src/vnvoice/slideshow_engine.py`
  - Tạo perceptual fingerprint 64-bit (difference hash) trên ảnh grayscale thu nhỏ, giới hạn xử lý ở thumbnail 256×256.
  - Gom nhóm ảnh gần giống theo Hamming distance <= 6.
  - Phát hiện cảnh gần trắng/đen đồng nhất (độ lệch chuẩn <= 2 và trung bình <= 8 hoặc >= 247).
  - Giữ phát hiện trùng byte SHA-256 hiện có.
  - Trả thêm `near_duplicate_groups`, `blank_image_indices`, `fingerprint_available`, `unreadable_images`.
  - Nếu thiếu Pillow, vẫn hoạt động với kiểm tra trùng byte và trả trạng thái rõ ràng.
- `src/vnvoice/long_video_workspace.py`
  - Timeline summary hiển thị nhóm ảnh gần giống và cảnh trắng/đen nghi trống.
- `tests/test_rc1093_slideshow_manifest_integrity.py`
  - Bổ sung fixture ảnh PNG thật: cảnh trắng, ảnh màu đồng nhất, ảnh gần giống và ảnh thông thường.

## Ngưỡng và giới hạn
- Nhóm gần giống sử dụng dHash 64-bit, ngưỡng Hamming <= 6. Đây là cảnh báo sàng lọc, không phải xác nhận ảnh trùng nội dung.
- Cảnh trắng/đen đồng nhất là heuristic. Ảnh nghệ thuật trắng/đen hoặc cảnh chủ ý tối/sáng có thể bị cảnh báo; người dùng cần xác nhận bằng preview.
- Phân tích dùng Pillow nếu có. Không thêm Pillow vào nhóm dependency bắt buộc vì Pillow hiện thuộc optional extra OCR trong cấu hình dự án.
- Không có phân tích semantic, OCR nội dung, hoặc phát hiện cảnh sai chủ đề trong RC1095.
- Adaptive TTS không được thay đổi.

## Kiểm thử trong môi trường hiện tại
- `python -m compileall -q src/vnvoice`: PASS.
- `pytest tests/test_rc1093_slideshow_manifest_integrity.py tests/test_rc765_long_video_composer.py tests/test_rc908_timeline_viewport.py tests/test_rc905_source_timeline.py`: 51 PASS.
- Full pytest suite được khởi chạy nhưng vượt giới hạn thời gian 120 giây của môi trường; chưa có kết quả tổng thể.
- PySide6 không có trong môi trường đóng gói hiện tại, nên chưa thể import/chạy GUI Qt.
- Cần tiếp tục kiểm tra GUI trên Windows 11 / Python 3.11 và FFmpeg render thực tế; chưa thể tuyên bố nghiệm thu production nếu chưa chạy.

## RC1096.1 — Smart Timeline Allocation Foundation
- `src/vnvoice/slideshow_engine.py`: thêm weighted scene duration allocator có min/max bounds, kiểm tra input hữu hạn và hiệu chỉnh tổng thời lượng theo mili giây; thêm weighted manifest builder tương thích loader hiện hành.
- `tests/test_rc1096_smart_timeline_allocation.py`: kiểm thử phân bổ đều, phân bổ theo trọng số, giới hạn, dữ liệu không hợp lệ và round-trip manifest.
- `docs/RC1096_1_SMART_TIMELINE_FOUNDATION_VI.md`: mô tả phạm vi, tích hợp dự kiến và giới hạn.
- Regression chọn lọc: 44 passed; compileall PASS.
- Chưa có ASR/audio feature extraction, UI integration, Qt/Windows validation hoặc render benchmark. Không tuyên bố hoàn tất Smart Audio Synchronization.
