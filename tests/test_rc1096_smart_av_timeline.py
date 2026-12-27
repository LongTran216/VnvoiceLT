import json
import math
import wave
from pathlib import Path

import pytest

from vnvoice.smart_av_timeline import (
    TimedText, adaptive_render_profile, analyze_audio, build_narration_aware_plan,
    build_scene_preview, build_slideshow_manifest_from_plan, parse_subtitles,
    validate_timeline_plan,
)


def _wav(path: Path, segments, rate=16000):
    import struct
    frames = bytearray()
    for seconds, amplitude in segments:
        count = int(seconds * rate)
        for i in range(count):
            value = int(32767 * amplitude * math.sin(2 * math.pi * 220 * i / rate))
            frames.extend(struct.pack('<h', value))
    with wave.open(str(path), 'wb') as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(rate); out.writeframes(frames)


def test_parse_srt_and_keep_text():
    cues = parse_subtitles('''1\n00:00:00,000 --> 00:00:01,500\nXin chào <i>mọi người</i>!\n\n2\n00:00:02.000 --> 00:00:03.000\nBắt đầu.\n''')
    assert len(cues) == 2
    assert cues[0].text == 'Xin chào mọi người!'
    assert cues[1].start == 2


def test_parse_webvtt_header_and_metadata():
    cues = parse_subtitles('WEBVTT\n\nNOTE test\nignored\n\n00:00.000 --> 00:01.250 align:start\nHello')
    assert len(cues) == 1 and cues[0].end == 1.25


@pytest.mark.parametrize('stamp', ['00:60:00', '-1:00', 'abc', '00:00:99'])
def test_invalid_subtitle_timestamp_rejected(stamp):
    with pytest.raises(ValueError):
        parse_subtitles(f'1\n{stamp} --> 00:00:02\ntext')


def test_audio_analysis_detects_activity_and_silence(tmp_path):
    p = tmp_path / 'speech.wav'
    _wav(p, [(0.5, 0.0), (0.7, 0.5), (0.4, 0.0)])
    report = analyze_audio(p, window_seconds=0.05)
    assert report['duration'] == pytest.approx(1.6, abs=0.01)
    assert report['speech_recognition_performed'] is False
    assert report['activity_segments']
    assert report['silence_segments']
    assert report['analysis_kind'] == 'rms_activity_and_energy_onset_hints'


def test_audio_analysis_rejects_invalid_window(tmp_path):
    p = tmp_path / 'x.wav'; _wav(p, [(0.2, 0.1)])
    with pytest.raises(ValueError):
        analyze_audio(p, window_seconds=0)


def test_narration_plan_preserves_image_order_and_total(tmp_path):
    images = [tmp_path / f'{i}.jpg' for i in range(3)]
    cues = [TimedText(0, 3, 'Intro'), TimedText(3, 8, 'Long explanation with details')]
    plan = build_narration_aware_plan(images, 12, cues)
    assert [Path(x['image']).name for x in plan['images']] == ['0.jpg', '1.jpg', '2.jpg']
    assert plan['images'][-1]['end'] == 12
    assert sum(x['duration'] for x in plan['images']) == pytest.approx(12)
    assert plan['timing_mode'] == 'narration_aware_weighted'


def test_activity_evidence_changes_weights(tmp_path):
    images = [tmp_path / 'a.jpg', tmp_path / 'b.jpg']
    base = build_narration_aware_plan(images, 10)
    active = build_narration_aware_plan(images, 10, audio_analysis={'activity_segments':[{'start':0,'end':5}]})
    assert active['images'][0]['weight'] > base['images'][0]['weight']


def test_preview_selects_active_scene(tmp_path):
    plan = build_narration_aware_plan([tmp_path/'a.jpg', tmp_path/'b.jpg'], 10)
    preview = build_scene_preview(plan, current_time=7)
    assert preview['active_scene_index'] == 2
    assert preview['scene_count'] == 2


def test_preview_rejects_bad_time(tmp_path):
    plan = build_narration_aware_plan([tmp_path/'a.jpg', tmp_path/'b.jpg'], 10)
    with pytest.raises(ValueError):
        build_scene_preview(plan, current_time=float('nan'))


def test_validation_reports_missing_media_as_critical(tmp_path):
    plan = build_narration_aware_plan([tmp_path/'missing1.jpg', tmp_path/'missing2.jpg'], 10)
    report = validate_timeline_plan(plan)
    assert report['status'] == 'critical' and not report['ready_to_render']
    assert sum(x['code']=='MISSING_IMAGE' for x in report['issues']) == 2


def test_validation_accepts_existing_media(tmp_path):
    images=[]
    for n in range(2):
        p=tmp_path/f'{n}.jpg'; p.write_bytes(b'not decoding here'); images.append(p)
    plan=build_narration_aware_plan(images, 10)
    report=validate_timeline_plan(plan)
    assert report['status']=='pass'


def test_manifest_conversion_uses_legacy_start_end_fields(tmp_path):
    images=[]
    for n in range(2):
        p=tmp_path/f'{n}.jpg'; p.write_bytes(b'x'); images.append(p)
    plan=build_narration_aware_plan(images, 10)
    payload=build_slideshow_manifest_from_plan(plan, relative_to=tmp_path)
    assert payload['images'][0]['image']=='0.jpg'
    assert payload['images'][-1]['end']==10
    assert payload['timing_mode']=='narration_aware_weighted'
    assert 'subtitle_text' in payload['images'][0]


def test_manifest_conversion_blocks_critical_plan(tmp_path):
    plan=build_narration_aware_plan([tmp_path/'a.jpg',tmp_path/'b.jpg'],10)
    with pytest.raises(ValueError):
        build_slideshow_manifest_from_plan(plan)


@pytest.mark.parametrize('quality', ['quality','balanced','performance','low_resource'])
def test_adaptive_profile_is_bounded(quality):
    profile=adaptive_render_profile(cpu_count=8, available_ram_bytes=8*1024**3, quality=quality)
    assert 1 <= profile['threads'] <= 8
    assert profile['cache_mb'] >= 64
    assert profile['fallback']=='cpu'


def test_adaptive_profile_rejects_unknown_quality():
    with pytest.raises(ValueError):
        adaptive_render_profile(quality='turbo')


def test_timed_text_rejects_invalid_interval():
    with pytest.raises(ValueError):
        TimedText(2, 1, 'bad')


def test_plan_rejects_scene_count_and_too_short_duration(tmp_path):
    with pytest.raises(ValueError):
        build_narration_aware_plan([tmp_path/'a.jpg'], 10)
    with pytest.raises(ValueError):
        build_narration_aware_plan([tmp_path/'a.jpg',tmp_path/'b.jpg'], 1)


def test_smart_manifest_round_trips_through_legacy_loader(tmp_path):
    import json
    from vnvoice.slideshow_engine import load_slideshow_manifest
    images=[]
    for n in range(3):
        p=tmp_path/f'{n}.jpg'; p.write_bytes(b'fixture'); images.append(p)
    plan=build_narration_aware_plan(images, 15, [TimedText(0, 5, 'One'), TimedText(5, 15, 'Two')])
    payload=build_slideshow_manifest_from_plan(plan, relative_to=tmp_path)
    manifest=tmp_path/'smart.json'
    manifest.write_text(json.dumps(payload), encoding='utf-8')
    entries, transition, style=load_slideshow_manifest(manifest, 15)
    assert len(entries)==3
    assert sum(duration for _,duration in entries)==pytest.approx(15)
    assert style=='auto'


def test_plan_rejects_invalid_transition(tmp_path):
    with pytest.raises(ValueError):
        build_narration_aware_plan([tmp_path/'a.jpg', tmp_path/'b.jpg'], 10, transition_seconds=2)
