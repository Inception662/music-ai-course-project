from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pretty_midi
import soundfile as sf
from scipy.signal import sawtooth

TARGET_SR = 32000
TARGET_DURATION_SECONDS = 20.0
DEMO_OUTPUT_DIR = Path(__file__).resolve().parents[2] / "data" / "demo_outputs"

SCALE_LIBRARY = {
    "major": {0, 2, 4, 5, 7, 9, 11},
    "minor": {0, 2, 3, 5, 7, 8, 10},
    "suspense": {0, 1, 3, 5, 6, 8, 10},
}


@dataclass
class SymbolicRewriteResult:
    provider: str
    status: str
    output_path: str
    summary: str
    duration_seconds_estimate: float
    applied_changes: list[str]
    cache_hit: bool = False
    error: str | None = None


def generate_symbolic_variants(
    midi_path: str,
    target_emotion: str,
    target_atmosphere: str,
    preserve_amount: float,
    rewrite_strength: float,
    source_stem: str,
) -> dict:
    midi = pretty_midi.PrettyMIDI(midi_path)
    notes = _extract_notes(midi)
    if not notes:
        raise ValueError("No notes found in MIDI transcription.")

    root_pitch_class = _estimate_root_pitch_class(notes)
    light_audio = _render_variant(
        notes=notes,
        target_emotion=target_emotion,
        target_atmosphere=target_atmosphere,
        root_pitch_class=root_pitch_class,
        preserve_amount=max(preserve_amount, 0.72),
        rewrite_strength=min(rewrite_strength, 0.45),
        variant_name="light",
        source_stem=source_stem,
    )
    strong_audio = _render_variant(
        notes=notes,
        target_emotion=target_emotion,
        target_atmosphere=target_atmosphere,
        root_pitch_class=root_pitch_class,
        preserve_amount=min(preserve_amount, 0.42),
        rewrite_strength=max(rewrite_strength, 0.82),
        variant_name="strong",
        source_stem=source_stem,
    )
    return {"light": light_audio, "strong": strong_audio}


def _render_variant(
    notes: list[dict],
    target_emotion: str,
    target_atmosphere: str,
    root_pitch_class: int,
    preserve_amount: float,
    rewrite_strength: float,
    variant_name: str,
    source_stem: str,
) -> SymbolicRewriteResult:
    params = _emotion_params(target_emotion, target_atmosphere, preserve_amount, rewrite_strength, variant_name)
    transformed_notes = _transform_notes(notes, params, root_pitch_class)
    transformed_notes = _fit_to_duration(transformed_notes, TARGET_DURATION_SECONDS)

    output_path = DEMO_OUTPUT_DIR / f"{source_stem}_{variant_name}_symbolic_{uuid.uuid4().hex[:8]}.wav"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    waveform = _render_waveform(
        melody_notes=transformed_notes,
        root_pitch_class=root_pitch_class,
        params=params,
        duration_seconds=TARGET_DURATION_SECONDS,
    )
    sf.write(output_path, waveform, TARGET_SR)

    summary = (
        f"使用基于 MIDI 的规则化情感改写生成 {('轻改写版' if variant_name == 'light' else '强改写版')}。"
        f" 该版本通过速度、调式映射、音区偏移、伴奏织体和空间感变化来强化目标情绪。"
    )
    applied_changes = _describe_applied_changes(params, variant_name)
    return SymbolicRewriteResult(
        provider="symbolic_rewrite",
        status="generated",
        output_path=str(output_path),
        summary=summary,
        duration_seconds_estimate=TARGET_DURATION_SECONDS,
        applied_changes=applied_changes,
    )


def _extract_notes(midi: pretty_midi.PrettyMIDI) -> list[dict]:
    notes = []
    for instrument in midi.instruments:
        for note in instrument.notes:
            notes.append(
                {
                    "pitch": int(note.pitch),
                    "start": float(note.start),
                    "end": float(note.end),
                    "velocity": int(note.velocity),
                }
            )
    notes.sort(key=lambda item: (item["start"], item["pitch"]))
    return notes


def _estimate_root_pitch_class(notes: list[dict]) -> int:
    histogram = np.zeros(12, dtype=np.float32)
    for note in notes:
        histogram[note["pitch"] % 12] += max(0.05, note["end"] - note["start"])
    return int(np.argmax(histogram))


def _emotion_params(
    target_emotion: str,
    target_atmosphere: str,
    preserve_amount: float,
    rewrite_strength: float,
    variant_name: str,
) -> dict:
    base = {
        "scale": "minor",
        "pitch_shift": 0,
        "time_stretch": 1.0,
        "waveform": "sine",
        "brightness": 0.5,
        "reverb": 0.15,
        "drone_gain": 0.10,
        "arp_gain": 0.08,
        "bass_gain": 0.10,
        "pulse_gain": 0.0,
        "pad_gain": 0.06,
        "melody_gain": 0.32,
        "melody_waveform": "sine",
        "arp_step_duration": 0.55,
        "bass_step_duration": 1.0,
        "pulse_interval": 0.75,
    }

    emotion_map = {
        "悲伤": {"scale": "minor", "pitch_shift": -2, "time_stretch": 1.24, "waveform": "sine", "melody_waveform": "sine", "brightness": 0.22, "reverb": 0.30, "drone_gain": 0.24, "bass_gain": 0.06, "pad_gain": 0.16, "melody_gain": 0.26, "arp_gain": 0.04, "pulse_gain": 0.0},
        "欢快": {"scale": "major", "pitch_shift": 3, "time_stretch": 0.88, "waveform": "saw", "melody_waveform": "saw", "brightness": 0.84, "reverb": 0.08, "arp_gain": 0.20, "bass_gain": 0.18, "pulse_gain": 0.12, "pad_gain": 0.04, "melody_gain": 0.34, "arp_step_duration": 0.34, "bass_step_duration": 0.5, "pulse_interval": 0.5},
        "平静": {"scale": "major", "pitch_shift": 0, "time_stretch": 1.10, "waveform": "sine", "melody_waveform": "triangle", "brightness": 0.36, "reverb": 0.20, "drone_gain": 0.16, "pad_gain": 0.10, "bass_gain": 0.05, "melody_gain": 0.24, "pulse_gain": 0.0},
        "紧张": {"scale": "suspense", "pitch_shift": 1, "time_stretch": 0.90, "waveform": "saw", "melody_waveform": "saw", "brightness": 0.76, "reverb": 0.06, "arp_gain": 0.24, "bass_gain": 0.20, "pulse_gain": 0.20, "pad_gain": 0.04, "drone_gain": 0.08, "melody_gain": 0.30, "arp_step_duration": 0.28, "bass_step_duration": 0.33, "pulse_interval": 0.25},
        "梦幻": {"scale": "minor", "pitch_shift": 0, "time_stretch": 1.06, "waveform": "triangle", "melody_waveform": "triangle", "brightness": 0.34, "reverb": 0.34, "drone_gain": 0.18, "pad_gain": 0.18, "bass_gain": 0.05, "melody_gain": 0.24, "arp_gain": 0.06},
        "治愈": {"scale": "major", "pitch_shift": 0, "time_stretch": 0.98, "waveform": "triangle", "melody_waveform": "triangle", "brightness": 0.52, "reverb": 0.22, "drone_gain": 0.12, "bass_gain": 0.08, "pad_gain": 0.12, "melody_gain": 0.28, "arp_gain": 0.08},
        "史诗": {"scale": "minor", "pitch_shift": -5, "time_stretch": 0.94, "waveform": "saw", "melody_waveform": "saw", "brightness": 0.62, "reverb": 0.16, "arp_gain": 0.22, "bass_gain": 0.22, "pulse_gain": 0.12, "pad_gain": 0.10, "drone_gain": 0.16, "melody_gain": 0.32, "arp_step_duration": 0.4, "bass_step_duration": 0.5, "pulse_interval": 0.5},
    }
    base.update(emotion_map.get(target_emotion, {}))

    if target_atmosphere == "雨夜感":
        base["reverb"] += 0.06
        base["brightness"] -= 0.08
        base["pad_gain"] += 0.05
        base["drone_gain"] += 0.03
        base["melody_gain"] -= 0.03
    elif target_atmosphere == "清晨感":
        base["brightness"] += 0.08
        base["scale"] = "major"
        base["arp_gain"] += 0.03
    elif target_atmosphere == "悬疑感":
        base["scale"] = "suspense"
        base["arp_gain"] += 0.06
        base["pulse_gain"] += 0.08
        base["drone_gain"] += 0.04
    elif target_atmosphere == "电影感":
        base["pad_gain"] += 0.04
        base["bass_gain"] += 0.03
        base["reverb"] += 0.03
    elif target_atmosphere == "回忆感":
        base["brightness"] -= 0.06
        base["reverb"] += 0.05
        base["time_stretch"] *= 1.05

    if variant_name == "strong":
        base["pitch_shift"] += -2 if target_emotion in {"悲伤", "史诗"} else 2 if target_emotion in {"欢快"} else 0
        base["time_stretch"] *= 1.15 if target_emotion in {"悲伤", "平静", "梦幻"} else 0.86
        base["reverb"] += 0.06
        base["brightness"] = max(0.12, min(0.9, base["brightness"] + (0.20 if target_emotion in {"欢快", "紧张"} else -0.14)))
        base["bass_gain"] += 0.06
        base["pulse_gain"] += 0.08
        base["pad_gain"] += 0.04
        base["drone_gain"] += 0.04
        base["arp_gain"] += 0.05
        base["melody_gain"] = max(0.22, base["melody_gain"] - 0.03 if target_emotion in {"悲伤", "梦幻", "平静"} else base["melody_gain"] + 0.02)

    base["preserve_amount"] = preserve_amount
    base["rewrite_strength"] = rewrite_strength
    return base


def _transform_notes(notes: list[dict], params: dict, root_pitch_class: int) -> list[dict]:
    transformed = []
    scale = SCALE_LIBRARY[params["scale"]]
    for note in notes:
        start = note["start"] * params["time_stretch"]
        duration = max(0.08, (note["end"] - note["start"]) * params["time_stretch"])
        pitch = note["pitch"]

        # Preserve some contour while moving toward the target tonal space.
        shifted_pitch = pitch + params["pitch_shift"]
        snapped_pitch = _snap_to_scale(shifted_pitch, root_pitch_class, scale)
        preserve_mix = params["preserve_amount"]
        final_pitch = int(round(pitch * preserve_mix + snapped_pitch * (1.0 - preserve_mix)))
        final_pitch = int(np.clip(final_pitch, 36, 92))

        velocity = int(np.clip(note["velocity"] * (0.8 + params["rewrite_strength"] * 0.4), 40, 120))
        transformed.append(
            {
                "pitch": final_pitch,
                "start": start,
                "end": start + duration,
                "velocity": velocity,
            }
        )
    return transformed


def _snap_to_scale(pitch: int, root_pitch_class: int, allowed_pitch_classes: set[int]) -> int:
    candidates = []
    for candidate in range(pitch - 4, pitch + 5):
        if (candidate - root_pitch_class) % 12 in allowed_pitch_classes:
            candidates.append(candidate)
    if not candidates:
        return pitch
    return min(candidates, key=lambda candidate: abs(candidate - pitch))


def _fit_to_duration(notes: list[dict], target_duration: float) -> list[dict]:
    if not notes:
        return notes
    total_duration = max(note["end"] for note in notes)
    if total_duration >= target_duration * 0.92:
        scale = target_duration / total_duration
        return [
            {
                **note,
                "start": note["start"] * scale,
                "end": note["end"] * scale,
            }
            for note in notes
        ]

    looped = []
    offset = 0.0
    source_duration = max(total_duration, 0.5)
    while offset < target_duration:
        for note in notes:
            start = note["start"] + offset
            end = note["end"] + offset
            if start >= target_duration:
                break
            looped.append(
                {
                    **note,
                    "start": start,
                    "end": min(end, target_duration),
                }
            )
        offset += source_duration
    return looped


def _render_waveform(melody_notes: list[dict], root_pitch_class: int, params: dict, duration_seconds: float) -> np.ndarray:
    num_samples = int(duration_seconds * TARGET_SR)
    t = np.arange(num_samples) / TARGET_SR
    waveform = np.zeros(num_samples, dtype=np.float32)

    for note in melody_notes:
        waveform += _synthesize_note(
            note,
            params["melody_waveform"],
            params["brightness"],
            gain=params["melody_gain"],
            duration_seconds=duration_seconds,
        )

    waveform += _render_drone(root_pitch_class, duration_seconds, params)
    waveform += _render_arpeggio(root_pitch_class, duration_seconds, params)
    waveform += _render_bass(root_pitch_class, duration_seconds, params)
    waveform += _render_pad(root_pitch_class, duration_seconds, params)
    waveform += _render_pulse(duration_seconds, params)
    waveform = _apply_reverb(waveform, params["reverb"])
    waveform = np.tanh(waveform * 1.8).astype(np.float32)
    peak = np.max(np.abs(waveform)) or 1.0
    return (waveform / peak * 0.9).astype(np.float32)


def _synthesize_note(
    note: dict,
    waveform_name: str,
    brightness: float,
    gain: float,
    duration_seconds: float,
) -> np.ndarray:
    start_idx = int(note["start"] * TARGET_SR)
    end_idx = int(note["end"] * TARGET_SR)
    length = max(1, end_idx - start_idx)
    local_t = np.arange(length) / TARGET_SR
    freq = pretty_midi.note_number_to_hz(note["pitch"])

    base = np.sin(2 * np.pi * freq * local_t)
    if waveform_name == "saw":
        harmonic = sawtooth(2 * np.pi * freq * local_t)
    elif waveform_name == "triangle":
        harmonic = sawtooth(2 * np.pi * freq * local_t, width=0.5)
    else:
        harmonic = np.sin(2 * np.pi * freq * local_t * 0.5)

    attack = int(0.01 * TARGET_SR)
    release = int(0.08 * TARGET_SR)
    envelope = np.ones(length, dtype=np.float32)
    if attack > 0:
        envelope[: min(attack, length)] = np.linspace(0.0, 1.0, min(attack, length))
    if release > 0:
        tail = min(release, length)
        envelope[-tail:] *= np.linspace(1.0, 0.0, tail)

    signal = ((1.0 - brightness) * base + brightness * harmonic) * envelope
    signal *= gain * (note["velocity"] / 127.0)

    output = np.zeros(int(duration_seconds * TARGET_SR), dtype=np.float32)
    output[start_idx : min(end_idx, len(output))] += signal[: max(0, min(end_idx, len(output)) - start_idx)]
    return output


def _render_drone(root_pitch_class: int, duration_seconds: float, params: dict) -> np.ndarray:
    root_pitch = 36 + root_pitch_class
    t = np.arange(int(duration_seconds * TARGET_SR)) / TARGET_SR
    freq = pretty_midi.note_number_to_hz(root_pitch)
    drone = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2 * t)
    return drone.astype(np.float32) * params["drone_gain"]


def _render_arpeggio(root_pitch_class: int, duration_seconds: float, params: dict) -> np.ndarray:
    if params["arp_gain"] <= 0:
        return np.zeros(int(duration_seconds * TARGET_SR), dtype=np.float32)

    intervals = {
        "major": [0, 4, 7, 12],
        "minor": [0, 3, 7, 12],
        "suspense": [0, 1, 6, 10],
    }[params["scale"]]
    root_note = 48 + root_pitch_class
    arp = np.zeros(int(duration_seconds * TARGET_SR), dtype=np.float32)
    step_duration = params["arp_step_duration"]

    current = 0.0
    step_idx = 0
    while current < duration_seconds:
        note_pitch = root_note + intervals[step_idx % len(intervals)]
        note = {
            "pitch": note_pitch,
            "start": current,
            "end": min(current + step_duration * 0.85, duration_seconds),
            "velocity": 75,
        }
        arp += _synthesize_note(
            note,
            "triangle",
            min(0.65, params["brightness"]),
            gain=params["arp_gain"],
            duration_seconds=duration_seconds,
        )
        current += step_duration
        step_idx += 1
    return arp


def _render_bass(root_pitch_class: int, duration_seconds: float, params: dict) -> np.ndarray:
    if params["bass_gain"] <= 0:
        return np.zeros(int(duration_seconds * TARGET_SR), dtype=np.float32)

    intervals = {
        "major": [0, 7, 5, 7],
        "minor": [0, 7, 3, 7],
        "suspense": [0, 6, 1, 6],
    }[params["scale"]]
    root_note = 32 + root_pitch_class
    bass = np.zeros(int(duration_seconds * TARGET_SR), dtype=np.float32)
    step_duration = params["bass_step_duration"]
    current = 0.0
    idx = 0
    while current < duration_seconds:
        note = {
            "pitch": root_note + intervals[idx % len(intervals)],
            "start": current,
            "end": min(current + step_duration * 0.9, duration_seconds),
            "velocity": 88,
        }
        bass += _synthesize_note(note, "sine", 0.15, gain=params["bass_gain"], duration_seconds=duration_seconds)
        current += step_duration
        idx += 1
    return bass


def _render_pad(root_pitch_class: int, duration_seconds: float, params: dict) -> np.ndarray:
    if params["pad_gain"] <= 0:
        return np.zeros(int(duration_seconds * TARGET_SR), dtype=np.float32)

    scale_intervals = {
        "major": [0, 4, 7],
        "minor": [0, 3, 7],
        "suspense": [0, 1, 6],
    }[params["scale"]]
    pad = np.zeros(int(duration_seconds * TARGET_SR), dtype=np.float32)
    chord_root = 48 + root_pitch_class
    for offset in scale_intervals:
        note = {
            "pitch": chord_root + offset,
            "start": 0.0,
            "end": duration_seconds,
            "velocity": 60,
        }
        pad += _synthesize_note(
            note,
            "triangle",
            0.22,
            gain=params["pad_gain"] / len(scale_intervals),
            duration_seconds=duration_seconds,
        )
    return pad


def _render_pulse(duration_seconds: float, params: dict) -> np.ndarray:
    if params["pulse_gain"] <= 0:
        return np.zeros(int(duration_seconds * TARGET_SR), dtype=np.float32)

    num_samples = int(duration_seconds * TARGET_SR)
    pulse = np.zeros(num_samples, dtype=np.float32)
    beat_interval = params["pulse_interval"]
    click_len = int(0.035 * TARGET_SR)
    t = np.arange(click_len) / TARGET_SR
    click = np.sin(2 * np.pi * 110 * t) * np.exp(-28 * t)
    current = 0.0
    while current < duration_seconds:
        idx = int(current * TARGET_SR)
        end = min(num_samples, idx + click_len)
        pulse[idx:end] += click[: end - idx] * params["pulse_gain"]
        current += beat_interval
    return pulse


def _apply_reverb(signal: np.ndarray, amount: float) -> np.ndarray:
    if amount <= 0:
        return signal
    delays = [0.07, 0.11, 0.17]
    gains = [0.45, 0.30, 0.18]
    out = signal.copy()
    for delay, gain in zip(delays, gains):
        shift = int(delay * TARGET_SR)
        if shift < len(signal):
            out[shift:] += signal[:-shift] * gain * amount
    return out


def _describe_applied_changes(params: dict, variant_name: str) -> list[str]:
    scale_map = {
        "major": "调式映射到大调色彩",
        "minor": "调式映射到小调色彩",
        "suspense": "调式映射到悬疑音阶",
    }
    waveform_map = {
        "sine": "主旋律改为更柔和的正弦音色",
        "triangle": "主旋律改为更朦胧的三角波音色",
        "saw": "主旋律改为更尖锐明亮的锯齿波音色",
    }
    changes = [
        f"整段速度缩放为 {params['time_stretch']:.2f}x",
        scale_map.get(params["scale"], "调式重新映射"),
        f"整体音高偏移 {params['pitch_shift']} 半音",
        waveform_map.get(params["melody_waveform"], "主旋律音色发生变化"),
    ]
    if params["drone_gain"] >= 0.18:
        changes.append("增强低频持续音，强化氛围底色")
    if params["pad_gain"] >= 0.12:
        changes.append("加入更明显的和声铺底")
    if params["arp_gain"] >= 0.16:
        changes.append("加入高频分解和弦织体")
    if params["bass_gain"] >= 0.16:
        changes.append("强化低音律动线条")
    if params["pulse_gain"] >= 0.12:
        changes.append("加入更明显的节奏脉冲")
    if params["reverb"] >= 0.24:
        changes.append("扩大空间感和残响尾部")
    if variant_name == "strong":
        changes.append("强改写版进一步放大情绪偏移和编配对比")
    else:
        changes.append("轻改写版优先保留原曲旋律身份")
    return changes
