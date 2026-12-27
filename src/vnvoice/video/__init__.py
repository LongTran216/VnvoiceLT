"""Video composition, slideshow, and framing facade for VNVoice."""
from .. import output_frame, slideshow_engine
from ..smart_av_timeline import (
    analyze_audio, parse_subtitles, build_narration_aware_plan,
    build_scene_preview, validate_timeline_plan, adaptive_render_profile,
    build_slideshow_manifest_from_plan,
)
from ..slideshow_engine import (
    build_auto_chapter_manifest,
    build_slideshow_manifest_payload,
    build_youtube_chapters,
    describe_slideshow_timeline,
    export_youtube_pack,
    load_slideshow_manifest,
    render_slideshow_video,
    render_still_image_video,
    suggest_smart_fit,
)
__all__ = [
    'output_frame',
    'analyze_audio',
    'parse_subtitles',
    'build_narration_aware_plan',
    'build_scene_preview',
    'validate_timeline_plan',
    'adaptive_render_profile',
    'build_slideshow_manifest_from_plan',
    'slideshow_engine',
    'build_auto_chapter_manifest',
    'build_slideshow_manifest_payload',
    'build_youtube_chapters',
    'describe_slideshow_timeline',
    'export_youtube_pack',
    'load_slideshow_manifest',
    'render_slideshow_video',
    'render_still_image_video',
    'suggest_smart_fit',
]
