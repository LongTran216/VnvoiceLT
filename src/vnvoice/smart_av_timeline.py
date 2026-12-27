"""RC1096 Smart Audio-Visual timeline planning primitives.

This module is deliberately additive: it does not alter the legacy manifest schema,
TTS pipeline, or renderer. Audio measurements are evidence, not speech recognition;
subtitle text is never silently rewritten. All times are seconds.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import math
import re
from pathlib import Path
from typing import Iterable, Sequence

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class TimedText:
    start: float
    end: float
    text: str
    index: int = 0

    def __post_init__(self):
        if not math.isfinite(self.start) or not math.isfinite(self.end) or self.start < 0 or self.end <= self.start:
            raise ValueError('Subtitle timecodes must be finite, non-negative, and increasing.')


def _timestamp(value: str) -> float:
    value = value.strip().replace(',', '.')
    parts = value.split(':')
    if len(parts) not in (2, 3):
        raise ValueError(f'Invalid subtitle timestamp: {value}')
    try:
        nums = [float(p) for p in parts]
    except ValueError as exc:
        raise ValueError(f'Invalid subtitle timestamp: {value}') from exc
    if any(not math.isfinite(x) or x < 0 for x in nums):
        raise ValueError(f'Invalid subtitle timestamp: {value}')
    if len(nums) == 2:
        hours, minutes, seconds = 0, nums[0], nums[1]
    else:
        hours, minutes, seconds = nums
    if minutes >= 60 or seconds >= 60:
        raise ValueError(f'Invalid subtitle timestamp: {value}')
    return hours * 3600 + minutes * 60 + seconds


def parse_subtitles(source: str | Path) -> list[TimedText]:
    """Parse SRT or WebVTT text/file. Keeps cue wording and source order intact."""
    if isinstance(source, Path):
        raw = source.read_text(encoding='utf-8-sig')
    elif '\n' not in source:
        try:
            candidate = Path(source)
            raw = candidate.read_text(encoding='utf-8-sig') if candidate.is_file() else str(source).lstrip('\ufeff')
        except OSError:
            raw = str(source).lstrip('\ufeff')
    else:
        raw = str(source).lstrip('\ufeff')
    raw = raw.replace('\r\n', '\n').replace('\r', '\n')
    cues: list[TimedText] = []
    blocks = re.split(r'\n\s*\n', raw.strip()) if raw.strip() else []
    for block in blocks:
        lines = [line.strip('\ufeff') for line in block.split('\n')]
        timing_idx = next((i for i, line in enumerate(lines) if '-->' in line), None)
        if timing_idx is None:
            continue
        left, right = [x.strip().split()[0] for x in lines[timing_idx].split('-->', 1)]
        start, end = _timestamp(left), _timestamp(right)
        text_lines = [re.sub(r'<[^>]+>', '', x).strip() for x in lines[timing_idx + 1:]]
        text = ' '.join(x for x in text_lines if x).strip()
        if text:
            cues.append(TimedText(start, end, text, len(cues)))
    cues.sort(key=lambda c: (c.start, c.end, c.index))
    for previous, current in zip(cues, cues[1:]):
        if current.start < previous.start:
            raise ValueError('Subtitle cues are not ordered.')
    return cues


def _read_audio_windows(path: str | Path, window_seconds: float, max_windows: int = 200_000):
    """Read audio in bounded blocks using soundfile; no whole-file PCM allocation."""
    try:
        import soundfile as sf
    except ImportError as exc:
        raise RuntimeError('Audio analysis requires the installed soundfile package.') from exc
    p = Path(path)
    info = sf.info(str(p))
    if info.frames <= 0 or info.samplerate <= 0 or info.channels <= 0:
        raise ValueError('Audio file has no decodable samples.')
    frame_size = max(1, int(info.samplerate * window_seconds))
    count = math.ceil(info.frames / frame_size)
    if count > max_windows:
        frame_size = math.ceil(info.frames / max_windows)
        count = math.ceil(info.frames / frame_size)
    rms_values: list[float] = []
    peak_values: list[float] = []
    with sf.SoundFile(str(p)) as f:
        while True:
            data = f.read(frame_size, dtype='float32', always_2d=True)
            if len(data) == 0:
                break
            # Average channels for level analysis; avoid retaining PCM.
            try:
                import numpy as np
                mono = data.mean(axis=1, dtype=np.float64)
                rms = float(np.sqrt(np.mean(mono * mono))) if len(mono) else 0.0
                peak = float(np.max(np.abs(mono))) if len(mono) else 0.0
            except ImportError:
                mono = [sum(map(float, row)) / len(row) for row in data]
                rms = math.sqrt(sum(x*x for x in mono) / len(mono)) if mono else 0.0
                peak = max((abs(x) for x in mono), default=0.0)
            rms_values.append(rms)
            peak_values.append(peak)
    return info, frame_size / info.samplerate, rms_values, peak_values


def analyze_audio(path: str | Path, *, window_seconds: float = 0.05,
                  silence_floor_db: float = -48.0, activity_margin_db: float = 9.0) -> dict:
    """Compute bounded RMS activity/silence and coarse onset candidates.

    Activity is explicitly not a speech transcript/VAD guarantee. Beat candidates
    are energy-onset hints, not music beat tracking.
    """
    if not math.isfinite(window_seconds) or not 0.01 <= window_seconds <= 1.0:
        raise ValueError('window_seconds must be between 0.01 and 1.0.')
    if not math.isfinite(silence_floor_db) or not -100 <= silence_floor_db <= 0:
        raise ValueError('silence_floor_db must be between -100 and 0 dB.')
    info, step, rms, peaks = _read_audio_windows(path, window_seconds)
    duration = info.frames / info.samplerate
    db = [20 * math.log10(max(v, 1e-8)) for v in rms]
    active_threshold = max(silence_floor_db, (sorted(db)[int((len(db)-1)*0.25)] + activity_margin_db))
    active = [v > active_threshold for v in db]
    def spans(mask, wanted):
        result, start = [], None
        for i, flag in enumerate(mask + [not wanted]):
            match = flag == wanted
            if match and start is None:
                start = i
            elif not match and start is not None:
                lo, hi = start * step, min(duration, i * step)
                if hi > lo:
                    result.append({'start': round(lo, 3), 'end': round(hi, 3), 'duration': round(hi-lo, 3)})
                start = None
        return result
    # Local positive energy changes, with a refractory period to avoid dense spikes.
    onsets = []
    for i in range(1, len(rms)-1):
        rise = db[i] - db[i-1]
        if active[i] and rise >= 5 and db[i] >= db[i+1] and (not onsets or i*step-onsets[-1] >= 0.20):
            onsets.append(round(i * step, 3))
    return {
        'schema_version': SCHEMA_VERSION, 'source': str(Path(path).resolve()),
        'duration': round(duration, 3), 'sample_rate': int(info.samplerate),
        'channels': int(info.channels), 'window_seconds': round(step, 6),
        'activity_threshold_db': round(active_threshold, 2),
        'activity_segments': spans(active, True), 'silence_segments': spans(active, False),
        'onset_hints': onsets, 'peak_dbfs': round(20*math.log10(max(max(peaks, default=0), 1e-8)), 2),
        'analysis_kind': 'rms_activity_and_energy_onset_hints',
        'speech_recognition_performed': False,
    }


def _overlap(a: float, b: float, c: float, d: float) -> float:
    return max(0.0, min(b, d) - max(a, c))


def build_narration_aware_plan(image_paths: Sequence[str | Path], total_duration: float,
                               subtitles: Sequence[TimedText] | str | Path | None = None,
                               audio_analysis: dict | None = None, *,
                               min_scene_duration: float = 1.0,
                               max_scene_duration: float = 3600.0,
                               transition_seconds: float = 0.35,
                               transition_style: str = 'auto') -> dict:
    """Build timeline and preview rows using subtitle density + audio activity.

    Image order is authoritative. Scene matching is temporal/structural only; it
    does not claim image semantic understanding or reorder user media.
    """
    from .slideshow_engine import allocate_weighted_scene_durations
    paths = list(image_paths)
    if not 2 <= len(paths) <= 40:
        raise ValueError('Select between 2 and 40 images.')
    if isinstance(total_duration, bool) or not math.isfinite(float(total_duration)) or total_duration <= 0:
        raise ValueError('total_duration must be positive and finite.')
    if isinstance(transition_seconds, bool) or not math.isfinite(float(transition_seconds)) or not 0 <= float(transition_seconds) <= 1:
        raise ValueError('transition_seconds must be finite and between 0 and 1.')
    if transition_style not in {'auto', 'xfade', 'fade_black'}:
        raise ValueError('Invalid transition style.')
    cues = parse_subtitles(subtitles) if isinstance(subtitles, (str, Path)) else list(subtitles or [])
    if any(not isinstance(c, TimedText) for c in cues):
        raise TypeError('subtitles must contain TimedText entries.')
    duration = float(total_duration)
    weights = []
    cue_map = []
    activity = (audio_analysis or {}).get('activity_segments', [])
    for index in range(len(paths)):
        lo, hi = duration * index / len(paths), duration * (index + 1) / len(paths)
        matched = [c for c in cues if _overlap(lo, hi, c.start, c.end) > 0]
        text_load = sum(len(c.text.strip()) for c in matched)
        cue_seconds = sum(_overlap(lo, hi, c.start, c.end) for c in matched)
        active_seconds = sum(_overlap(lo, hi, float(s['start']), float(s['end'])) for s in activity
                              if isinstance(s, dict) and 'start' in s and 'end' in s)
        # Bounded editorial weighting; avoids starving scenes with no subtitle cue.
        weight = 1.0 + min(1.5, text_load / 180.0) + min(0.75, cue_seconds / max(hi-lo, 0.001)) * 0.5
        if activity:
            weight += min(0.35, active_seconds / max(hi-lo, 0.001) * 0.35)
        weights.append(round(weight, 4))
        cue_map.append([c.index for c in matched])
    durations = allocate_weighted_scene_durations(duration, weights,
        min_duration=min_scene_duration, max_duration=max_scene_duration)
    # Re-anchor subtitles and activity to the planned scene intervals after allocation.
    rows, cursor = [], 0.0
    for i, (raw, seconds, weight) in enumerate(zip(paths, durations, weights)):
        end = duration if i == len(paths)-1 else round(cursor + seconds, 3)
        overlapping = [c for c in cues if _overlap(cursor, end, c.start, c.end) > 0]
        rows.append({'index': i+1, 'image': str(Path(raw)), 'start': round(cursor, 3),
                     'end': round(end, 3), 'duration': round(end-cursor, 3),
                     'weight': weight, 'subtitle_indices': [c.index for c in overlapping],
                     'subtitle_text': ' '.join(c.text for c in overlapping),
                     'activity_overlap': round(sum(_overlap(cursor, end, float(s['start']), float(s['end']))
                         for s in activity if isinstance(s, dict) and 'start' in s and 'end' in s), 3)})
        cursor = end
    return {'schema_version': SCHEMA_VERSION, 'timing_mode': 'narration_aware_weighted',
            'total_duration': round(duration, 3), 'transition_seconds': max(0.0, min(float(transition_seconds), 1.0)),
            'transition_style': transition_style, 'images': rows,
            'subtitle_cues': [asdict(c) for c in cues],
            'audio_analysis_kind': (audio_analysis or {}).get('analysis_kind'),
            'notes': ['Image order preserved.', 'Subtitle mapping is temporal, not semantic image recognition.',
                      'RMS activity is not a speech transcript or guaranteed VAD.']}


def build_scene_preview(plan: dict, *, current_time: float | None = None) -> dict:
    """Return lightweight scene cards and active scene for a preview UI."""
    items = plan.get('images')
    if not isinstance(items, list):
        raise ValueError('Invalid timeline plan: images must be a list.')
    active = None
    if current_time is not None:
        if not math.isfinite(float(current_time)) or current_time < 0:
            raise ValueError('current_time must be non-negative and finite.')
        for item in items:
            if float(item['start']) <= current_time < float(item['end']):
                active = item['index']; break
    cards = [{k: item.get(k) for k in ('index','image','start','end','duration','subtitle_text','weight')}
             for item in items]
    return {'current_time': current_time, 'active_scene_index': active, 'scene_count': len(cards), 'scenes': cards}


def validate_timeline_plan(plan: dict, *, media_root: str | Path | None = None,
                           tolerance: float = 0.002) -> dict:
    """Pre-render validation with critical/warning/info findings."""
    issues = []
    items = plan.get('images') if isinstance(plan, dict) else None
    if not isinstance(items, list) or not items:
        return {'status': 'blocked', 'issues': [{'severity':'critical','code':'NO_SCENES','message':'No scenes in timeline.'}]}
    cursor = 0.0
    root = Path(media_root).resolve() if media_root else None
    for i, item in enumerate(items, 1):
        try:
            start, end = float(item['start']), float(item['end'])
            if not math.isfinite(start) or not math.isfinite(end) or end <= start:
                raise ValueError
            if abs(start-cursor) > tolerance:
                issues.append({'severity':'critical','code':'TIMELINE_GAP_OR_OVERLAP','scene':i,
                               'message':f'Scene {i} starts at {start:.3f}s; expected {cursor:.3f}s.'})
            cursor = end
        except (KeyError, TypeError, ValueError):
            issues.append({'severity':'critical','code':'INVALID_TIMECODE','scene':i,'message':f'Scene {i} has invalid timecodes.'})
            continue
        raw = item.get('image')
        if raw:
            p = Path(raw)
            if not p.is_absolute() and root:
                p = root / p
            if not p.is_file():
                issues.append({'severity':'critical','code':'MISSING_IMAGE','scene':i,'message':f'Missing image: {raw}'})
    if cursor and abs(cursor-float(plan.get('total_duration', cursor))) > tolerance:
        issues.append({'severity':'warning','code':'DURATION_MISMATCH','message':'Last scene does not match declared total duration.'})
    severity = 'critical' if any(x['severity']=='critical' for x in issues) else ('warning' if issues else 'pass')
    return {'status': severity, 'scene_count': len(items), 'duration': round(cursor,3), 'issues': issues,
            'ready_to_render': severity != 'critical'}


def adaptive_render_profile(*, cpu_count: int | None = None, available_ram_bytes: int | None = None,
                             gpu_encoder_verified: bool = False, quality: str = 'balanced') -> dict:
    """Conservative resource profile; never assumes GPU encoder availability."""
    if quality not in {'quality','balanced','performance','low_resource'}:
        raise ValueError('Unknown render quality profile.')
    try:
        import psutil
        cpu_count = cpu_count or psutil.cpu_count(logical=True)
        available_ram_bytes = available_ram_bytes or psutil.virtual_memory().available
    except ImportError:
        cpu_count = cpu_count or 2
        available_ram_bytes = available_ram_bytes or 2 * 1024**3
    cpus = max(1, int(cpu_count or 2))
    ram_gib = max(0.25, int(available_ram_bytes or 0) / 1024**3)
    if quality == 'low_resource':
        threads = max(1, min(2, cpus // 2 or 1)); cache = min(256, int(ram_gib*128))
    elif quality == 'performance':
        threads = max(1, min(cpus, 8)); cache = min(2048, int(ram_gib*512))
    elif quality == 'quality':
        threads = max(1, min(cpus, 6)); cache = min(1536, int(ram_gib*384))
    else:
        threads = max(1, min(cpus-1 if cpus > 2 else cpus, 4)); cache = min(768, int(ram_gib*256))
    return {'quality': quality, 'threads': threads, 'cache_mb': max(64, cache),
            'encoder_preference': 'hardware_if_verified' if gpu_encoder_verified else 'libx264_or_configured_cpu',
            'gpu_verified': bool(gpu_encoder_verified), 'fallback': 'cpu', 'available_ram_gib': round(ram_gib,2),
            'policy': 'advisory_only_no_runtime_encoder_switch'}


def build_slideshow_manifest_from_plan(plan: dict, *, relative_to: str | Path | None = None) -> dict:
    """Convert a validated smart plan into the existing slideshow manifest shape."""
    from .slideshow_engine import TRANSITION_STYLES
    check = validate_timeline_plan(plan)
    if not check['ready_to_render']:
        raise ValueError('Timeline plan has critical errors and cannot be serialized.')
    style = str(plan.get('transition_style', 'auto'))
    if style not in TRANSITION_STYLES:
        raise ValueError('Invalid transition style.')
    root = Path(relative_to).resolve() if relative_to else None
    images = []
    for row in plan['images']:
        p = Path(row['image']).resolve()
        if root:
            try:
                image_ref = p.relative_to(root).as_posix()
            except ValueError:
                image_ref = str(p)
        else:
            image_ref = str(p)
        images.append({'image': image_ref, 'start': round(float(row['start']), 3),
                       'end': round(float(row['end']), 3),
                       'timing_weight': round(float(row.get('weight', 1.0)), 4),
                       'subtitle_indices': list(row.get('subtitle_indices', [])),
                       'subtitle_text': str(row.get('subtitle_text', '')),
                       'activity_overlap': round(float(row.get('activity_overlap', 0.0)), 3)})
    return {'timing_mode': plan.get('timing_mode', 'narration_aware_weighted'),
            'transition_seconds': float(plan.get('transition_seconds', 0.35)),
            'transition_style': style, 'images': images}
