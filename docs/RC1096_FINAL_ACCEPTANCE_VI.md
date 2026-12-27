# VNVoice RC1096 — Final Integration & Acceptance Notes

## Phạm vi hoàn thiện RC1096.2–RC1096.7

| Revision | Nội dung | Trạng thái mã nguồn |
|---|---|---|
| RC1096.2 | RMS audio activity, silence spans, energy onset hints | Implemented |
| RC1096.3 | SRT/VTT parsing, narration-weighted scene planning | Implemented |
| RC1096.4 | Scene preview descriptor, thumbnail Timeline table, smart manifest | Implemented |
| RC1096.5 | CPU/RAM adaptive render advisory profile | Implemented; advisory only |
| RC1096.6 | Timeline/media pre-render validation | Implemented |
| RC1096.7 | Regression, documentation, verification entry point | Implemented |

## User workflow

1. Add 2–40 still images to the Long Video Workspace in the intended order.
2. Add narration audio files.
3. Run **Slideshow → Smart Audio–Slideshow Sync**.
4. Optionally select SRT/VTT subtitles.
5. Save the generated JSON manifest.
6. Review scene thumbnails, timecodes and narration/subtitle text in Timeline; adjust durations/order as needed.
7. Save and run the existing preflight/render workflow.

The original image order is preserved during automatic planning. Reordering remains an explicit user edit. The generated manifest retains the legacy required `images`, `image`, `start`, `end`, and transition fields; new metadata is optional and ignored by older readers.

## Important technical boundaries

- RMS activity/silence segmentation is an acoustic level heuristic. It is not ASR, neural VAD, music beat tracking, or emotion recognition.
- Subtitle-aware weights use cue overlap and text density. They do not semantically understand image contents.
- The scene preview currently uses real image thumbnails and per-scene subtitle metadata in the existing Timeline dialog. It is not a full-resolution realtime video playback engine.
- Adaptive render profile reports conservative CPU/RAM recommendations. It does not bypass the existing encoder capability checks or force GPU use.
- Renderer and Adaptive TTS code paths are intentionally unchanged.

## Verification performed

- `python -m compileall -q src/vnvoice`: PASS.
- Targeted RC1096 and related legacy timeline/manifest regression set: **69 passed** (see verification script).
- Import of `vnvoice.long_video_workspace` could not be runtime-verified in this Linux environment because PySide6 is not installed; source compiles successfully.
- Full repository test suite did not finish within the execution time budget. It is not marked PASS.
- Windows GUI, actual FFmpeg render, GPU encoder, and hardware stress acceptance remain to be run on the target Windows machine.

## Release policy

RC1096 is a consolidated source-level release candidate, not a claim of completed Windows production certification. Run `VERIFY_RC1096.bat` on the target Windows environment before promoting it beyond RC.
