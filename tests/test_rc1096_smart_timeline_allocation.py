import json

import pytest

from vnvoice.slideshow_engine import (
    allocate_weighted_scene_durations,
    build_weighted_slideshow_manifest,
    load_slideshow_manifest,
)


def test_equal_weights_allocate_evenly_and_exact_total():
    durations = allocate_weighted_scene_durations(12, [1, 1, 1, 1])
    assert durations == [3.0, 3.0, 3.0, 3.0]
    assert sum(durations) == 12


def test_higher_weight_receives_more_time():
    durations = allocate_weighted_scene_durations(20, [1, 2, 1])
    assert durations[1] > durations[0]
    assert durations[0] == durations[2]
    assert sum(durations) == 20


def test_minimum_and_maximum_duration_are_enforced():
    durations = allocate_weighted_scene_durations(
        12, [100, 1, 1], min_duration=2, max_duration=6
    )
    assert durations == [6, 3, 3]
    assert all(2 <= value <= 6 for value in durations)
    assert sum(durations) == 12


@pytest.mark.parametrize('weights', [[], [0, 1], [-1, 2], [float('nan'), 1], [True, 1]])
def test_invalid_weights_are_rejected(weights):
    with pytest.raises(ValueError):
        allocate_weighted_scene_durations(10, weights)


def test_budget_outside_scene_bounds_is_rejected():
    with pytest.raises(ValueError, match='ngoài khả năng'):
        allocate_weighted_scene_durations(2, [1, 1, 1], min_duration=1)


def test_weighted_manifest_round_trips_through_existing_loader(tmp_path):
    images = []
    for name in ('one.jpg', 'two.jpg', 'three.jpg'):
        path = tmp_path / name
        path.write_bytes(b'fixture')
        images.append(path)
    payload = build_weighted_slideshow_manifest(
        images, 18, [1, 3, 2], relative_to=tmp_path
    )
    manifest = tmp_path / 'weighted.json'
    manifest.write_text(json.dumps(payload), encoding='utf-8')
    entries, _transition, _style = load_slideshow_manifest(manifest, 18)
    assert [round(duration, 3) for _path, duration in entries] == [3, 9, 6]
    assert payload['timing_mode'] == 'weighted_scene_allocation'
    assert [item['timing_weight'] for item in payload['images']] == [1, 3, 2]
