import json
from pathlib import Path

import pytest

from vnvoice.slideshow_engine import load_slideshow_manifest


def _fixture(tmp_path, images=None):
    paths = []
    for name in images or ('a.jpg', 'b.jpg'):
        path = tmp_path / name
        path.write_bytes(b'fixture')
        paths.append(path)
    return paths


def _write(tmp_path, payload):
    manifest = tmp_path / 'slides.json'
    manifest.write_text(json.dumps(payload), encoding='utf-8')
    return manifest


def test_timecode_manifest_accepts_contiguous_timeline(tmp_path):
    a, b = _fixture(tmp_path)
    manifest = _write(tmp_path, {'images': [
        {'image': a.name, 'start': 0, 'end': 2.5},
        {'image': b.name, 'start': 2.5, 'end': 5},
    ]})
    entries, _transition, _style = load_slideshow_manifest(manifest, 5)
    assert [duration for _path, duration in entries] == [2.5, 2.5]


@pytest.mark.parametrize('second_start', [2.01, 2.05, 1.95])
def test_timecode_manifest_rejects_gap_or_overlap(tmp_path, second_start):
    a, b = _fixture(tmp_path)
    manifest = _write(tmp_path, {'images': [
        {'image': a.name, 'start': 0, 'end': 2},
        {'image': b.name, 'start': second_start, 'end': 4},
    ]})
    with pytest.raises(ValueError, match='liên tục'):
        load_slideshow_manifest(manifest, 4)


def test_timecode_manifest_rejects_boolean_and_non_finite_values(tmp_path):
    a, b = _fixture(tmp_path)
    manifest = _write(tmp_path, {'images': [
        {'image': a.name, 'start': False, 'end': 2},
        {'image': b.name, 'start': 2, 'end': 4},
    ]})
    with pytest.raises(ValueError, match='hữu hạn'):
        load_slideshow_manifest(manifest, 4)
    manifest.write_text('{"images":[{"image":"a.jpg","start":0,"end":NaN},{"image":"b.jpg","start":2,"end":4}]}', encoding='utf-8')
    with pytest.raises(ValueError, match='không hữu hạn'):
        load_slideshow_manifest(manifest, 4)


def test_manifest_rejects_mixed_timing_schema_and_non_image_path(tmp_path):
    a, b = _fixture(tmp_path)
    manifest = _write(tmp_path, {'images': [
        {'image': a.name, 'start': 0, 'end': 2},
        {'image': b.name, 'duration': 2},
    ]})
    with pytest.raises(ValueError, match='thống nhất'):
        load_slideshow_manifest(manifest, 4)
    txt = tmp_path / 'not-image.txt'
    txt.write_text('x', encoding='utf-8')
    manifest = _write(tmp_path, {'images': [
        {'image': txt.name, 'duration': 2}, {'image': b.name, 'duration': 2},
    ]})
    with pytest.raises(ValueError, match='định dạng ảnh'):
        load_slideshow_manifest(manifest, 4)


def test_manifest_size_is_bounded(tmp_path):
    manifest = tmp_path / 'slides.json'
    manifest.write_bytes(b' ' * (2 * 1024 * 1024 + 1))
    with pytest.raises(ValueError, match='vượt giới hạn'):
        load_slideshow_manifest(manifest)


def test_visual_audit_reports_byte_identical_images(tmp_path):
    from vnvoice.slideshow_engine import analyze_slideshow_visuals
    a, b = _fixture(tmp_path)
    manifest = _write(tmp_path, {'images': [
        {'image': a.name, 'start': 0, 'end': 2},
        {'image': b.name, 'start': 2, 'end': 4},
    ]})
    report = analyze_slideshow_visuals(manifest)
    assert report['duplicate_groups'] == [[1, 2]]
    assert report['count'] == 2


def test_visual_audit_does_not_flag_different_images(tmp_path):
    from vnvoice.slideshow_engine import analyze_slideshow_visuals
    a, b = _fixture(tmp_path)
    b.write_bytes(b'different fixture')
    manifest = _write(tmp_path, {'images': [
        {'image': a.name, 'start': 0, 'end': 2},
        {'image': b.name, 'start': 2, 'end': 4},
    ]})
    report = analyze_slideshow_visuals(manifest)
    assert report['duplicate_groups'] == []


def _write_png(path, color, size=(96, 64)):
    from PIL import Image
    Image.new('RGB', size, color).save(path)
    return path

def test_visual_audit_detects_blank_image(tmp_path):
    from vnvoice.slideshow_engine import analyze_slideshow_visuals
    a = _write_png(tmp_path / 'blank.png', (255, 255, 255))
    b = _write_png(tmp_path / 'content.png', (20, 80, 140))
    manifest = _write(tmp_path, {'images': [
        {'image': a.name, 'start': 0, 'end': 2},
        {'image': b.name, 'start': 2, 'end': 4},
    ]})
    report = analyze_slideshow_visuals(manifest)
    assert report['blank_image_indices'] == [1]
    assert report['fingerprint_available'] is True

def test_visual_audit_detects_near_duplicate_images(tmp_path):
    from PIL import Image, ImageDraw
    from vnvoice.slideshow_engine import analyze_slideshow_visuals
    first = Image.new('RGB', (160, 100), 'white')
    draw = ImageDraw.Draw(first); draw.rectangle((20, 20, 100, 80), fill='black')
    first.save(tmp_path / 'first.png')
    second = first.copy(); ImageDraw.Draw(second).point((150, 90), fill='black')
    second.save(tmp_path / 'second.png')
    manifest = _write(tmp_path, {'images': [
        {'image': 'first.png', 'start': 0, 'end': 2},
        {'image': 'second.png', 'start': 2, 'end': 4},
    ]})
    report = analyze_slideshow_visuals(manifest)
    assert report['near_duplicate_groups'] == [[1, 2]]

def test_visual_audit_does_not_mark_normal_photo_as_blank(tmp_path):
    from PIL import Image, ImageDraw
    from vnvoice.slideshow_engine import analyze_slideshow_visuals
    image = Image.new('RGB', (96, 64), 'white')
    ImageDraw.Draw(image).rectangle((5, 5, 70, 55), fill='navy')
    image.save(tmp_path / 'photo.png')
    other = _write_png(tmp_path / 'other.png', (100, 120, 130))
    manifest = _write(tmp_path, {'images': [
        {'image': 'photo.png', 'start': 0, 'end': 2},
        {'image': other.name, 'start': 2, 'end': 4},
    ]})
    report = analyze_slideshow_visuals(manifest)
    assert report['blank_image_indices'] == []


def test_visual_audit_reports_corrupt_image_without_aborting(tmp_path):
    from vnvoice.slideshow_engine import analyze_slideshow_visuals
    (tmp_path / 'corrupt.png').write_bytes(b'not a real image')
    _write_png(tmp_path / 'valid.png', (20, 90, 150))
    manifest = _write(tmp_path, {'images': [
        {'image': 'corrupt.png', 'start': 0, 'end': 2},
        {'image': 'valid.png', 'start': 2, 'end': 4},
    ]})
    report = analyze_slideshow_visuals(manifest)
    assert any(item['index'] == 1 for item in report['unreadable_images'])
