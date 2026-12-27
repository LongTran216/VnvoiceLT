# VNVoice RC1096.1 — Smart Timeline Allocation Foundation

## Mục tiêu

Bổ sung lõi phân bổ thời lượng cảnh theo trọng số, làm nền tảng cho Smart Audio–Slideshow Synchronization và Narration-aware Timeline. Thay đổi này là bước nền tảng thuần Python, chưa tự phân tích waveform, chưa chạy ASR và chưa tự suy ra trọng số từ lời thoại.

## Thay đổi

- `src/vnvoice/slideshow_engine.py`
  - `allocate_weighted_scene_durations(...)`: phân bổ tổng thời lượng theo trọng số cảnh.
  - Có giới hạn thời lượng tối thiểu/tối đa cho từng cảnh.
  - Dùng water-filling để phân bổ lại phần thời gian sau khi một cảnh chạm giới hạn.
  - Kiểm tra số hữu hạn, trọng số dương, tổng thời lượng và giới hạn.
  - Làm tròn đến mili giây và hiệu chỉnh sai số ở cảnh phù hợp để giữ tổng thời lượng.
  - `build_weighted_slideshow_manifest(...)`: tạo manifest start/end tương thích với loader hiện hành, bổ sung `timing_mode` và `timing_weight` để truy vết quyết định phân bổ.
- `tests/test_rc1096_smart_timeline_allocation.py`
  - Kiểm tra phân bổ đều, ưu tiên trọng số, giới hạn min/max, input không hợp lệ và round-trip qua manifest loader hiện hành.

## Cách tích hợp dự kiến

Audio analysis / ASR / chapter segmentation sẽ tạo ra `scene_weights` theo chính sách sản phẩm. Timeline planner nhận các trọng số này và phân bổ thời lượng; không đặt logic nhận diện giọng nói hoặc xử lý audio vào slideshow engine. Cần giữ riêng dữ liệu nguồn và cho phép người dùng chỉnh sửa kết quả trước khi lưu.

## Giới hạn hiện tại

- Chưa có audio silence/speech/beat detection trong revision này.
- Chưa tự sinh trọng số từ subtitle hoặc ngữ nghĩa lời thoại.
- Chưa tích hợp nút UI mới vào Long Video Workspace.
- Chưa có thumbnail preview theo từng cảnh mới; giao diện hiện tại vẫn là bảng timeline.
- Chưa thay đổi renderer, Adaptive TTS, schema bắt buộc của manifest hoặc dependency.
- Weighted allocation là công cụ lập kế hoạch có thể kiểm thử độc lập, không được mô tả là AI/ASR synchronization hoàn chỉnh.

## Kiểm thử

Lệnh:

`PYTHONPATH=src pytest -q tests/test_rc1096_smart_timeline_allocation.py tests/test_rc1093_slideshow_manifest_integrity.py tests/test_rc905_source_timeline.py tests/test_rc908_timeline_viewport.py`

Kết quả: **44 passed**.

`python -m compileall -q src/vnvoice`: **PASS**.

Chưa chạy full test suite, GUI Qt/Windows, FFmpeg render benchmark hoặc kiểm thử phần cứng thực tế.

## RC1096.2–RC1096.7 — Hoàn thiện Smart Audio-Visual Timeline

### RC1096.2 — Audio Intelligence
- Thêm `smart_av_timeline.analyze_audio`: đọc audio theo block, tính RMS, phân đoạn hoạt động/khoảng lặng và gợi ý onset năng lượng.
- Không gọi các onset là beat chính xác; không coi RMS là VAD/ASR. Báo cáo ghi rõ `speech_recognition_performed=false`.
- Giới hạn số cửa sổ phân tích để bộ nhớ không tăng theo kích thước PCM toàn tệp.

### RC1096.3 — Narration-aware Planning
- Parse SRT/WebVTT, giữ nguyên nội dung cue.
- Sinh trọng số cảnh từ mật độ subtitle và bằng chứng hoạt động audio, sau đó dùng weighted allocator RC1096.1.
- Bảo toàn thứ tự ảnh; không tự suy diễn semantic image matching.

### RC1096.4 — Scene Preview & Manifest
- Sinh scene preview descriptor có active-scene theo playhead.
- Xuất manifest tương thích loader cũ, giữ `start/end`, bổ sung metadata không bắt buộc.
- Long Video Workspace có thao tác Smart Audio–Slideshow Sync; timeline hiện thumbnail ảnh trực tiếp trong bảng scene.

### RC1096.5 — Adaptive Rendering Policy
- Thêm profile tư vấn tài nguyên CPU/RAM theo quality mode.
- Không tự bật encoder GPU khi chưa xác minh; luôn công bố CPU fallback.
- Không thay đổi Adaptive TTS hoặc lựa chọn encoder thực thi hiện tại.

### RC1096.6 — Pre-render Validation
- Kiểm tra timecode, gap/overlap, media path và tổng thời lượng.
- Critical ngăn serialize smart manifest; warning không tự ý sửa dữ liệu.

### RC1096.7 — Regression & Release Candidate
- Bổ sung kiểm thử SRT/VTT, audio windows, weighted plan, preview, validation, manifest conversion và adaptive policy.
- Giữ schema bắt buộc của slideshow manifest cũ; không thay đổi renderer hoặc pipeline TTS.

### Giới hạn đã biết
- Audio activity là RMS energy heuristic; không phải ASR, speech VAD có mô hình, music beat tracking hay emotion recognition.
- Scene-to-subtitle mapping là theo thời gian và mật độ văn bản, không phải hiểu ngữ nghĩa hình ảnh.
- Preview được cung cấp qua scene descriptors và thumbnail trong Timeline dialog; chưa có video proxy playback riêng cho từng scene.
- Adaptive profile là khuyến nghị tài nguyên; encoder GPU chỉ được dùng khi các cơ chế xác minh hiện hữu cho phép.
- Chưa thể tuyên bố Windows hardware/FFmpeg acceptance hoàn tất trong môi trường Linux kiểm thử này.
