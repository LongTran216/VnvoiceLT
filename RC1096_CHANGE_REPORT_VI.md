# VNVoice RC1096 — Change Report

## Tổng quan

RC1096 hợp nhất nền tảng phân bổ thời lượng RC1096.1 với audio activity analysis, subtitle-aware timeline planning, scene preview metadata, adaptive resource advisory và pre-render validation.

## Thay đổi chính

- `src/vnvoice/smart_av_timeline.py`: module mới cho audio analysis theo block, SRT/VTT, narration-aware plan, scene preview, validation, resource profile và legacy manifest export.
- `src/vnvoice/long_video_workspace.py`: thêm thao tác Smart Audio–Slideshow Sync; thêm thumbnail ảnh và cột narration/subtitle trong Timeline dialog; giữ metadata khi người dùng lưu chỉnh sửa.
- `src/vnvoice/video/__init__.py`: công khai API smart timeline.
- `tests/test_rc1096_smart_av_timeline.py`: regression cho audio, subtitle, planner, preview, validation, adaptive profile và manifest round-trip.
- `pyproject.toml`: cập nhật version `18.0.272rc1096`.

## Kiểm thử

- 69 targeted tests: PASS.
- Compileall: PASS.
- Full suite: chưa hoàn tất trong giới hạn thời gian chạy; không công bố PASS.
- Qt runtime: chưa xác minh do môi trường hiện tại thiếu PySide6.

## Không thay đổi

- Không thay đổi Adaptive TTS.
- Không thay đổi renderer FFmpeg hiện hành.
- Không bắt buộc dependency mới ngoài `soundfile`/`numpy`/`psutil` vốn đã có trong project.
- Không xóa hoặc đổi tên manifest fields cũ.
