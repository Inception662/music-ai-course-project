from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

import librosa
import numpy as np
import pretty_midi
import soundfile as sf
from scipy.signal import sawtooth


PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_DIR = PROJECT_ROOT / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from services.audio_preprocess import TARGET_SR, extract_representative_segment
from services.analysis_pipeline import run_analysis
from services.basic_pitch_service import transcribe_audio


DEFAULT_DURATION_SECONDS = 15.0
OFFLINE_SR = TARGET_SR


@dataclass
class RenderProfile:
    scale: str
    melody_wave: str
    accompaniment_wave: str
    brightness: float
    reverb: float
    melody_gain: float
    pad_gain: float
    arp_gain: float
    bass_gain: float
    drone_gain: float
    pulse_gain: float
    chord_seconds: float
    arp_seconds: float
    pulse_seconds: float


SCALE_INTERVALS = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "suspense": [0, 1, 3, 5, 6, 8, 10],
}

CHORD_PROGRESSIONS = {
    "major": [0, 4, 5, 3],
    "minor": [0, 5, 3, 6],
    "suspense": [0, 2, 4, 1],
}


def main() -> None:
    args = _parse_args()
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    file_bytes = Path(args.input).read_bytes()
    segment = extract_representative_segment(file_bytes, segment_duration_seconds=int(args.duration))
    source_path = output_dir / "source_15s.wav"
    source_path.write_bytes(segment["bytes"])
    analysis_result = _run_offline_analysis(source_path.name, segment["bytes"], output_dir)

    source_samples, sample_rate = sf.read(io.BytesIO(segment["bytes"]), always_2d=False)
    if getattr(source_samples, "ndim", 1) > 1:
        source_samples = source_samples.mean(axis=1)
    if sample_rate != OFFLINE_SR:
        source_samples = librosa.resample(source_samples.astype(np.float32), orig_sr=sample_rate, target_sr=OFFLINE_SR)
        sample_rate = OFFLINE_SR
    actual_duration = min(float(args.duration), float(len(source_samples) / sample_rate))

    if args.basic_pitch_timeout:
        os.environ["BASIC_PITCH_TIMEOUT_SECONDS"] = str(args.basic_pitch_timeout)

    transcription = transcribe_audio(source_path.name, segment["bytes"])
    midi_path = output_dir / "melody.mid"
    midi_source = transcription.midi_path if not transcription.used_fallback else None
    if midi_source and Path(midi_source).exists():
        shutil.copyfile(midi_source, midi_path)
        midi_provider = transcription.provider
    else:
        midi = _build_fallback_midi(source_samples, sample_rate, actual_duration)
        midi.write(str(midi_path))
        midi_provider = "librosa_pyin_fallback"

    midi = pretty_midi.PrettyMIDI(str(midi_path))
    melody_notes = _extract_locked_melody(midi, actual_duration)
    if not melody_notes:
        melody_notes = _single_note_fallback(source_samples, sample_rate, actual_duration)
        midi = _notes_to_midi(melody_notes)
        midi.write(str(midi_path))
        midi_provider = "single_note_fallback"

    root_pitch_class = _estimate_root_pitch_class(melody_notes)
    outputs = {}
    for variant in ("light", "strong"):
        profile = _profile_for(args.emotion, args.atmosphere, variant)
        background = None
        background_provider = "emotional_audio_remix"
        if args.engine == "musicgen-melody":
            background, background_provider = _try_musicgen_background(
                source_file_bytes=segment["bytes"],
                emotion=args.emotion,
                atmosphere=args.atmosphere,
                variant=variant,
                duration_seconds=actual_duration,
            )
            waveform, changes = _render_recomposition(
                source_samples=source_samples,
                melody_notes=melody_notes,
                root_pitch_class=root_pitch_class,
                duration_seconds=actual_duration,
                profile=profile,
                variant=variant,
                background=background,
            )
        else:
            waveform, changes = _render_emotional_remix(
                source_samples=source_samples,
                root_pitch_class=root_pitch_class,
                duration_seconds=actual_duration,
                profile=profile,
                variant=variant,
            )
        output_path = output_dir / f"rewrite_{variant}_15s.wav"
        sf.write(output_path, waveform, OFFLINE_SR)
        outputs[variant] = {
            "path": str(output_path),
            "duration_seconds": round(actual_duration, 3),
            "provider": background_provider,
            "applied_changes": changes,
        }

    report = {
        "input_path": str(Path(args.input).resolve()),
        "source_segment_path": str(source_path),
        "melody_midi_path": str(midi_path),
        "target_emotion": args.emotion,
        "target_atmosphere": args.atmosphere,
        "segment": {
            "start_seconds": segment["start_seconds"],
            "end_seconds": segment["end_seconds"],
            "duration_seconds": round(actual_duration, 3),
            "original_duration_seconds": segment["original_duration_seconds"],
        },
        "analysis_report_path": str(output_dir / "analysis_report.json"),
        "analysis_summary": {
            "emotion": analysis_result.get("emotion"),
            "atmosphere": analysis_result.get("atmosphere"),
            "style": analysis_result.get("style"),
            "confidence": analysis_result.get("confidence"),
            "clap_provider": analysis_result.get("clap_result", {}).get("provider"),
            "clap_used_fallback": analysis_result.get("clap_result", {}).get("used_fallback"),
        },
        "melody_lock": {
            "enabled": True,
            "note_count": len(melody_notes),
            "rule": "主旋律音高顺序、节奏位置和上下行轮廓不做改写；情绪变化由和声、伴奏、音色和空间感完成。",
            "midi_provider": midi_provider,
            "basic_pitch_error": transcription.error,
        },
        "outputs": outputs,
    }
    report_path = output_dir / "rewrite_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(report, ensure_ascii=False, indent=2))


def _run_offline_analysis(file_name: str, file_bytes: bytes, output_dir: Path) -> dict:
    try:
        result = run_analysis(file_name, file_bytes, analyze_mode="完整分析")
    except Exception as exc:
        result = {
            "file_name": file_name,
            "error": str(exc),
            "emotion": None,
            "atmosphere": None,
            "style": None,
            "confidence": None,
            "clap_result": {"provider": "error", "used_fallback": True, "error": str(exc)},
        }
    (output_dir / "analysis_report.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate offline 15s melody-locked music rewrites.")
    parser.add_argument("--input", required=True, help="Path to the source audio file.")
    parser.add_argument("--emotion", default="悲伤", help="Target emotion, e.g. 悲伤/欢快/平静/紧张/梦幻/治愈/史诗.")
    parser.add_argument("--atmosphere", default="回忆感", help="Target atmosphere, e.g. 回忆感/电影感/雨夜感/悬疑感.")
    parser.add_argument("--duration", type=float, default=DEFAULT_DURATION_SECONDS, help="Representative segment length.")
    parser.add_argument("--output-dir", default="offline_outputs", help="Directory for generated assets.")
    parser.add_argument("--basic-pitch-timeout", type=int, default=240, help="Basic Pitch timeout in seconds.")
    parser.add_argument(
        "--engine",
        choices=["stable", "musicgen-melody"],
        default="stable",
        help="stable is deterministic; musicgen-melody tries an optional MusicGen accompaniment layer and falls back to stable.",
    )
    return parser.parse_args()


def _build_fallback_midi(samples: np.ndarray, sample_rate: int, duration_seconds: float) -> pretty_midi.PrettyMIDI:
    f0, voiced_flag, _ = librosa.pyin(
        samples.astype(np.float32),
        fmin=librosa.note_to_hz("C2"),
        fmax=librosa.note_to_hz("C7"),
        sr=sample_rate,
        frame_length=2048,
        hop_length=512,
    )
    notes = []
    current_pitch = None
    start_time = 0.0
    last_time = 0.0
    for frame_idx, freq in enumerate(f0):
        time = frame_idx * 512 / sample_rate
        if time >= duration_seconds:
            break
        pitch = None
        if voiced_flag[frame_idx] and freq and not np.isnan(freq):
            pitch = int(round(pretty_midi.hz_to_note_number(float(freq))))
        if pitch != current_pitch:
            if current_pitch is not None and time - start_time >= 0.08:
                notes.append({"pitch": current_pitch, "start": start_time, "end": time, "velocity": 88})
            current_pitch = pitch
            start_time = time
        last_time = time
    if current_pitch is not None and last_time - start_time >= 0.08:
        notes.append({"pitch": current_pitch, "start": start_time, "end": min(duration_seconds, last_time), "velocity": 88})
    return _notes_to_midi(notes)


def _notes_to_midi(notes: list[dict]) -> pretty_midi.PrettyMIDI:
    midi = pretty_midi.PrettyMIDI(initial_tempo=90)
    instrument = pretty_midi.Instrument(program=pretty_midi.instrument_name_to_program("Acoustic Grand Piano"))
    for note in notes:
        instrument.notes.append(
            pretty_midi.Note(
                velocity=int(note.get("velocity", 88)),
                pitch=int(np.clip(note["pitch"], 36, 96)),
                start=float(note["start"]),
                end=max(float(note["end"]), float(note["start"]) + 0.06),
            )
        )
    midi.instruments.append(instrument)
    return midi


def _extract_locked_melody(midi: pretty_midi.PrettyMIDI, duration_seconds: float) -> list[dict]:
    raw_notes = []
    for instrument in midi.instruments:
        if instrument.is_drum:
            continue
        for note in instrument.notes:
            if note.end <= 0 or note.start >= duration_seconds:
                continue
            if note.end - note.start < 0.05:
                continue
            raw_notes.append(
                {
                    "pitch": int(note.pitch),
                    "start": max(0.0, float(note.start)),
                    "end": min(duration_seconds, float(note.end)),
                    "velocity": int(note.velocity),
                }
            )
    raw_notes.sort(key=lambda item: (round(item["start"] / 0.08), -item["pitch"], item["end"] - item["start"]))
    buckets = {}
    for note in raw_notes:
        bucket = round(note["start"] / 0.08)
        if bucket not in buckets:
            buckets[bucket] = note
    notes = sorted(buckets.values(), key=lambda item: (item["start"], item["pitch"]))

    melody = []
    for note in notes:
        if melody and note["start"] < melody[-1]["end"]:
            melody[-1]["end"] = max(melody[-1]["start"] + 0.05, note["start"])
        if note["end"] - note["start"] >= 0.05:
            melody.append(note)
    return melody


def _single_note_fallback(samples: np.ndarray, sample_rate: int, duration_seconds: float) -> list[dict]:
    centroid = librosa.feature.spectral_centroid(y=samples.astype(np.float32), sr=sample_rate)[0]
    freq = float(np.nanmedian(centroid)) if len(centroid) else 440.0
    pitch = int(np.clip(round(pretty_midi.hz_to_note_number(max(110.0, min(freq, 880.0)))), 48, 76))
    return [{"pitch": pitch, "start": 0.0, "end": max(0.5, duration_seconds), "velocity": 80}]


def _estimate_root_pitch_class(notes: list[dict]) -> int:
    histogram = np.zeros(12, dtype=np.float32)
    for note in notes:
        histogram[note["pitch"] % 12] += max(0.05, note["end"] - note["start"])
    return int(np.argmax(histogram))


def _profile_for(emotion: str, atmosphere: str, variant: str) -> RenderProfile:
    profiles = {
        "悲伤": RenderProfile("minor", "sine", "triangle", 0.24, 0.34, 0.42, 0.20, 0.05, 0.12, 0.18, 0.00, 3.75, 0.70, 0.75),
        "欢快": RenderProfile("major", "triangle", "saw", 0.78, 0.10, 0.44, 0.06, 0.22, 0.18, 0.04, 0.12, 3.00, 0.32, 0.50),
        "平静": RenderProfile("major", "sine", "triangle", 0.36, 0.25, 0.38, 0.14, 0.07, 0.08, 0.12, 0.00, 5.00, 0.80, 0.75),
        "紧张": RenderProfile("suspense", "triangle", "saw", 0.68, 0.12, 0.40, 0.08, 0.20, 0.22, 0.12, 0.20, 2.50, 0.28, 0.25),
        "梦幻": RenderProfile("minor", "triangle", "triangle", 0.32, 0.42, 0.36, 0.24, 0.08, 0.06, 0.16, 0.00, 5.00, 0.90, 0.75),
        "治愈": RenderProfile("major", "triangle", "triangle", 0.50, 0.28, 0.40, 0.18, 0.08, 0.08, 0.10, 0.00, 4.00, 0.65, 0.75),
        "史诗": RenderProfile("minor", "saw", "saw", 0.58, 0.20, 0.42, 0.16, 0.18, 0.22, 0.20, 0.12, 3.00, 0.40, 0.50),
    }
    profile = profiles.get(emotion, profiles["悲伤"])
    values = profile.__dict__.copy()
    if atmosphere == "雨夜感":
        values["brightness"] *= 0.82
        values["reverb"] += 0.08
        values["pad_gain"] += 0.04
    elif atmosphere == "回忆感":
        values["brightness"] *= 0.88
        values["reverb"] += 0.08
        values["pad_gain"] += 0.03
    elif atmosphere == "电影感":
        values["bass_gain"] += 0.05
        values["pad_gain"] += 0.05
        values["reverb"] += 0.05
    elif atmosphere == "悬疑感":
        values["scale"] = "suspense"
        values["pulse_gain"] += 0.08
        values["drone_gain"] += 0.04
    elif atmosphere == "清晨感":
        values["scale"] = "major"
        values["brightness"] *= 1.15
        values["arp_gain"] += 0.04

    if variant == "strong":
        values["reverb"] += 0.08
        values["pad_gain"] *= 1.35
        values["bass_gain"] *= 1.35
        values["drone_gain"] *= 1.35
        values["arp_gain"] *= 1.25
        values["pulse_gain"] *= 1.25
        if emotion in {"悲伤", "梦幻", "平静"}:
            values["brightness"] *= 0.82
        elif emotion in {"欢快", "紧张"}:
            values["brightness"] *= 1.15
    return RenderProfile(**values)


def _render_recomposition(
    source_samples: np.ndarray,
    melody_notes: list[dict],
    root_pitch_class: int,
    duration_seconds: float,
    profile: RenderProfile,
    variant: str,
    background: np.ndarray | None = None,
) -> tuple[np.ndarray, list[str]]:
    source_shadow_gain = 0.22 if variant == "light" else 0.14
    melody_gain = 0.52 if variant == "light" else 0.48
    accompaniment_gain = 0.50 if variant == "light" else 0.68

    source_shadow = _style_source_shadow(_fit_samples(source_samples, duration_seconds), profile, variant)
    melody_layer = np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    accompaniment = np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    if background is not None:
        accompaniment += _fit_samples(background, duration_seconds) * (0.20 if variant == "light" else 0.30)
    for note in melody_notes:
        melody_layer += _synth_note(
            note,
            profile.melody_wave,
            min(0.72, profile.brightness + 0.18),
            melody_gain,
            duration_seconds,
        )
    melody_layer = _apply_reverb(melody_layer, profile.reverb * (0.18 if variant == "light" else 0.24))
    accompaniment += _render_pad(root_pitch_class, duration_seconds, profile)
    accompaniment += _render_bass(root_pitch_class, duration_seconds, profile)
    accompaniment += _render_arpeggio(root_pitch_class, duration_seconds, profile)
    accompaniment += _render_drone(root_pitch_class, duration_seconds, profile)
    accompaniment += _render_pulse(duration_seconds, profile)
    accompaniment = _apply_reverb(accompaniment, profile.reverb * (0.55 if variant == "light" else 0.75))
    accompaniment = np.tanh(accompaniment * 1.2).astype(np.float32)

    waveform = melody_layer + accompaniment * accompaniment_gain + source_shadow * source_shadow_gain
    waveform = _peak_limit_with_fades(waveform.astype(np.float32))
    changes = [
        "主旋律由提取到的 MIDI 清晰重放，音高顺序和上下行轮廓保持不变",
        f"重新编配 {profile.scale} 色彩和声、低音、分解和弦和空间感",
        f"原曲音频只作为低音量氛围影子保留，混合占比约 {int(source_shadow_gain * 100)}%",
        "输出为真实 15 秒代表片段，不循环补齐",
    ]
    if variant == "strong":
        changes.append("强改写版增强伴奏与空间感，但旋律身份仍由 MIDI 主旋律保持")
    else:
        changes.append("轻改写版保留更清晰的原曲旋律，同时能听出新编配")
    return waveform, changes


def _render_emotional_remix(
    source_samples: np.ndarray,
    root_pitch_class: int,
    duration_seconds: float,
    profile: RenderProfile,
    variant: str,
) -> tuple[np.ndarray, list[str]]:
    target_len = int(duration_seconds * OFFLINE_SR)
    source = _fit_samples(source_samples, duration_seconds)
    params = _remix_params(profile, variant)

    stretched = librosa.effects.time_stretch(source.astype(np.float32), rate=params["tempo"])
    pitched = librosa.effects.pitch_shift(stretched, sr=OFFLINE_SR, n_steps=params["pitch_steps"])
    bed = _fit_samples(pitched, duration_seconds)
    bed = _apply_remix_tone(bed, brightness=params["brightness"], low_shelf=params["low_shelf"])
    wet = _apply_reverb(bed, params["reverb"])
    bed = bed * params["dry"] + wet * (1.0 - params["dry"])

    pad = _render_remix_pad(root_pitch_class, duration_seconds, profile, gain=params["pad_gain"])
    drone = _render_drone(root_pitch_class, duration_seconds, profile) * params["drone_mix"]
    pulse = _render_pulse(duration_seconds, profile) * params["pulse_mix"]
    shimmer = _render_high_shimmer(root_pitch_class, duration_seconds, profile, gain=params["shimmer_gain"])

    waveform = bed * params["source_gain"] + pad + drone + pulse + shimmer
    waveform = _peak_limit_with_fades(waveform[:target_len].astype(np.float32))
    changes = [
        f"原曲演奏作为主体保留，主体混合占比约 {int(params['source_gain'] * 100)}%",
        f"整体速度轻微调整为 {params['tempo']:.2f}x，旋律轮廓保持不变",
        f"整体音高移动 {params['pitch_steps']:.1f} 半音，只改变色彩不重写旋律",
        "加入柔和 pad、低频氛围和空间混响，避免廉价 MIDI 噪音感",
        "输出为真实 15 秒代表片段，不循环补齐",
    ]
    if variant == "strong":
        changes.append("强改写版的空间感和低频氛围更明显")
    else:
        changes.append("轻改写版保持原曲辨识度，同时能听出氛围变化")
    return waveform, changes


def _remix_params(profile: RenderProfile, variant: str) -> dict:
    darker = profile.scale in {"minor", "suspense"} or profile.brightness < 0.45
    if variant == "light":
        return {
            "tempo": 0.96 if darker else 1.02,
            "pitch_steps": -0.6 if darker else 0.3,
            "brightness": 0.78 if darker else 1.08,
            "low_shelf": 0.10 if darker else 0.04,
            "reverb": min(0.34, profile.reverb + 0.08),
            "dry": 0.72,
            "source_gain": 0.86,
            "pad_gain": 0.055,
            "drone_mix": 0.28,
            "pulse_mix": 0.22,
            "shimmer_gain": 0.025,
        }
    return {
        "tempo": 0.92 if darker else 1.05,
        "pitch_steps": -1.2 if darker else 0.7,
        "brightness": 0.64 if darker else 1.16,
        "low_shelf": 0.16 if darker else 0.06,
        "reverb": min(0.48, profile.reverb + 0.14),
        "dry": 0.62,
        "source_gain": 0.78,
        "pad_gain": 0.085,
        "drone_mix": 0.45,
        "pulse_mix": 0.38,
        "shimmer_gain": 0.04,
    }


def _apply_remix_tone(samples: np.ndarray, brightness: float, low_shelf: float) -> np.ndarray:
    if len(samples) == 0:
        return samples
    spectrum = np.fft.rfft(samples)
    freqs = np.fft.rfftfreq(len(samples), 1.0 / OFFLINE_SR)
    bright_curve = np.interp(freqs, [0, 900, 5000, OFFLINE_SR / 2], [1.0, 1.0, brightness, brightness])
    low_curve = np.interp(freqs, [0, 160, 520, OFFLINE_SR / 2], [1.0 + low_shelf, 1.0 + low_shelf, 1.0, 1.0])
    return np.fft.irfft(spectrum * bright_curve * low_curve, n=len(samples)).astype(np.float32)


def _render_remix_pad(root_pitch_class: int, duration_seconds: float, profile: RenderProfile, gain: float) -> np.ndarray:
    if gain <= 0:
        return np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    old_gain = profile.pad_gain
    profile.pad_gain = gain
    try:
        return _render_pad(root_pitch_class, duration_seconds, profile)
    finally:
        profile.pad_gain = old_gain


def _render_high_shimmer(root_pitch_class: int, duration_seconds: float, profile: RenderProfile, gain: float) -> np.ndarray:
    if gain <= 0:
        return np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    out = np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    intervals = [0, 7, 12, 14]
    current = 0.0
    idx = 0
    while current < duration_seconds:
        pitch = 72 + root_pitch_class + intervals[idx % len(intervals)]
        out += _synth_note(
            {"pitch": pitch, "start": current, "end": min(duration_seconds, current + 1.2), "velocity": 46},
            "triangle",
            0.28,
            gain,
            duration_seconds,
        )
        current += 1.5
        idx += 1
    return _apply_reverb(out, profile.reverb * 0.8)


def _style_source_shadow(samples: np.ndarray, profile: RenderProfile, variant: str) -> np.ndarray:
    dry_gain = 0.45 if variant == "light" else 0.30
    styled = samples.copy().astype(np.float32)
    tone_amount = 0.45 if variant == "light" else 0.58
    styled = _apply_subtle_tone(styled, profile.brightness, tone_amount)
    wet = _apply_reverb(styled, profile.reverb * (0.65 if variant == "light" else 0.85))
    shadow = samples * dry_gain + wet * (1.0 - dry_gain)
    return _lowpass_shadow(shadow.astype(np.float32), cutoff_hz=3600 if variant == "light" else 2800)


def _lowpass_shadow(samples: np.ndarray, cutoff_hz: float) -> np.ndarray:
    if len(samples) == 0:
        return samples
    spectrum = np.fft.rfft(samples)
    freqs = np.fft.rfftfreq(len(samples), 1.0 / OFFLINE_SR)
    curve = np.interp(freqs, [0, cutoff_hz, cutoff_hz * 1.7, OFFLINE_SR / 2], [1.0, 1.0, 0.15, 0.05])
    return np.fft.irfft(spectrum * curve, n=len(samples)).astype(np.float32)


def _apply_subtle_tone(samples: np.ndarray, brightness: float, amount: float) -> np.ndarray:
    if len(samples) == 0 or amount <= 0:
        return samples
    spectrum = np.fft.rfft(samples)
    freqs = np.fft.rfftfreq(len(samples), 1.0 / OFFLINE_SR)
    brightness = max(0.2, min(1.25, brightness))
    bright_curve = np.interp(freqs, [0, 1200, 8000, OFFLINE_SR / 2], [1.0, 1.0, brightness, brightness])
    low_curve = np.interp(freqs, [0, 180, 500, OFFLINE_SR / 2], [1.05, 1.05, 1.0, 1.0])
    toned = np.fft.irfft(spectrum * bright_curve * low_curve, n=len(samples)).astype(np.float32)
    return (samples * (1.0 - amount) + toned * amount).astype(np.float32)


def _try_musicgen_background(
    source_file_bytes: bytes,
    emotion: str,
    atmosphere: str,
    variant: str,
    duration_seconds: float,
) -> tuple[np.ndarray | None, str]:
    try:
        from services.musicgen_service import MusicGenService
    except Exception as exc:
        return None, f"stable_accompaniment_musicgen_import_failed:{exc}"

    os.environ.setdefault("MUSICGEN_MODEL", "facebook/musicgen-melody")
    service = MusicGenService()
    prompt = (
        "Instrumental accompaniment bed only, no lead melody, no vocals. "
        f"Target emotion: {emotion}. Target atmosphere: {atmosphere}. "
        "Create harmony, texture, bass and ambience that can sit under an existing locked melody. "
        f"Variant: {variant}."
    )
    result = service.generate(
        generation_prompt=prompt,
        source_file_name=f"offline_{variant}_musicgen.wav",
        source_file_bytes=source_file_bytes,
        audio_prompt_seconds=min(8.0, max(1.0, duration_seconds / 2.0)),
        max_new_tokens=1300,
        output_duration_seconds=duration_seconds,
    )
    if not result.output_path or not result.output_path.endswith(".wav"):
        return None, f"stable_accompaniment_musicgen_unavailable:{result.provider}"
    try:
        samples, sample_rate = sf.read(result.output_path, always_2d=False)
        if getattr(samples, "ndim", 1) > 1:
            samples = samples.mean(axis=1)
        samples = samples.astype(np.float32)
        if sample_rate != OFFLINE_SR:
            samples = librosa.resample(samples, orig_sr=sample_rate, target_sr=OFFLINE_SR)
        return _normalize_with_fades(samples) * 0.8, "musicgen_melody_background"
    except Exception as exc:
        return None, f"stable_accompaniment_musicgen_read_failed:{exc}"


def _fit_samples(samples: np.ndarray, duration_seconds: float) -> np.ndarray:
    target = int(duration_seconds * OFFLINE_SR)
    samples = np.asarray(samples, dtype=np.float32)
    if len(samples) >= target:
        return samples[:target]
    out = np.zeros(target, dtype=np.float32)
    out[: len(samples)] = samples
    return out


def _synth_note(note: dict, wave: str, brightness: float, gain: float, duration_seconds: float) -> np.ndarray:
    start_idx = int(max(0.0, note["start"]) * OFFLINE_SR)
    end_idx = int(min(duration_seconds, note["end"]) * OFFLINE_SR)
    if end_idx <= start_idx:
        return np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    length = end_idx - start_idx
    local_t = np.arange(length) / OFFLINE_SR
    freq = pretty_midi.note_number_to_hz(int(note["pitch"]))
    sine = np.sin(2 * np.pi * freq * local_t)
    triangle = sawtooth(2 * np.pi * freq * local_t, width=0.5)
    saw = sawtooth(2 * np.pi * freq * local_t)
    harmonic = {"sine": sine, "triangle": triangle, "saw": saw}.get(wave, triangle)
    signal = ((1.0 - brightness) * sine + brightness * harmonic).astype(np.float32)
    signal += 0.18 * np.sin(2 * np.pi * freq * 2 * local_t).astype(np.float32)
    signal *= _envelope(length, attack=0.018, release=0.11)
    signal *= gain * (float(note.get("velocity", 88)) / 127.0)
    out = np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    out[start_idx:end_idx] += signal
    return out


def _envelope(length: int, attack: float, release: float) -> np.ndarray:
    envelope = np.ones(length, dtype=np.float32)
    attack_samples = min(int(attack * OFFLINE_SR), length)
    release_samples = min(int(release * OFFLINE_SR), length)
    if attack_samples > 0:
        envelope[:attack_samples] *= np.linspace(0.0, 1.0, attack_samples, dtype=np.float32)
    if release_samples > 0:
        envelope[-release_samples:] *= np.linspace(1.0, 0.0, release_samples, dtype=np.float32)
    return envelope


def _degree_pitch(root_pitch_class: int, scale_name: str, degree: int, octave_base: int) -> int:
    intervals = SCALE_INTERVALS[scale_name]
    return octave_base + root_pitch_class + intervals[degree % len(intervals)]


def _chord(root_pitch_class: int, scale_name: str, degree: int, octave_base: int) -> list[int]:
    return [
        _degree_pitch(root_pitch_class, scale_name, degree, octave_base),
        _degree_pitch(root_pitch_class, scale_name, degree + 2, octave_base),
        _degree_pitch(root_pitch_class, scale_name, degree + 4, octave_base),
    ]


def _render_pad(root_pitch_class: int, duration_seconds: float, profile: RenderProfile) -> np.ndarray:
    out = np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    if profile.pad_gain <= 0:
        return out
    progression = CHORD_PROGRESSIONS[profile.scale]
    current = 0.0
    idx = 0
    while current < duration_seconds:
        end = min(duration_seconds, current + profile.chord_seconds)
        for pitch in _chord(root_pitch_class, profile.scale, progression[idx % len(progression)], 48):
            out += _synth_note({"pitch": pitch, "start": current, "end": end, "velocity": 62}, "triangle", 0.25, profile.pad_gain / 3, duration_seconds)
        current = end
        idx += 1
    return out


def _render_bass(root_pitch_class: int, duration_seconds: float, profile: RenderProfile) -> np.ndarray:
    out = np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    if profile.bass_gain <= 0:
        return out
    progression = CHORD_PROGRESSIONS[profile.scale]
    current = 0.0
    idx = 0
    while current < duration_seconds:
        end = min(duration_seconds, current + profile.chord_seconds * 0.92)
        pitch = _degree_pitch(root_pitch_class, profile.scale, progression[idx % len(progression)], 36)
        out += _synth_note({"pitch": pitch, "start": current, "end": end, "velocity": 84}, "sine", 0.12, profile.bass_gain, duration_seconds)
        current += profile.chord_seconds
        idx += 1
    return out


def _render_arpeggio(root_pitch_class: int, duration_seconds: float, profile: RenderProfile) -> np.ndarray:
    out = np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    if profile.arp_gain <= 0:
        return out
    progression = CHORD_PROGRESSIONS[profile.scale]
    current = 0.0
    step = 0
    while current < duration_seconds:
        chord = _chord(root_pitch_class, profile.scale, progression[int(current / profile.chord_seconds) % len(progression)], 60)
        pitch = chord[step % len(chord)]
        out += _synth_note({"pitch": pitch, "start": current, "end": min(duration_seconds, current + profile.arp_seconds * 0.82), "velocity": 70}, profile.accompaniment_wave, profile.brightness, profile.arp_gain, duration_seconds)
        current += profile.arp_seconds
        step += 1
    return out


def _render_drone(root_pitch_class: int, duration_seconds: float, profile: RenderProfile) -> np.ndarray:
    if profile.drone_gain <= 0:
        return np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    pitch = 36 + root_pitch_class
    t = np.arange(int(duration_seconds * OFFLINE_SR)) / OFFLINE_SR
    freq = pretty_midi.note_number_to_hz(pitch)
    return ((np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * freq * 2 * t)) * profile.drone_gain).astype(np.float32)


def _render_pulse(duration_seconds: float, profile: RenderProfile) -> np.ndarray:
    out = np.zeros(int(duration_seconds * OFFLINE_SR), dtype=np.float32)
    if profile.pulse_gain <= 0:
        return out
    click_len = int(0.04 * OFFLINE_SR)
    t = np.arange(click_len) / OFFLINE_SR
    click = (np.sin(2 * np.pi * 92 * t) * np.exp(-30 * t)).astype(np.float32)
    current = 0.0
    while current < duration_seconds:
        start = int(current * OFFLINE_SR)
        end = min(len(out), start + click_len)
        out[start:end] += click[: end - start] * profile.pulse_gain
        current += profile.pulse_seconds
    return out


def _apply_reverb(samples: np.ndarray, amount: float) -> np.ndarray:
    out = samples.copy()
    for delay, gain in ((0.07, 0.42), (0.13, 0.28), (0.21, 0.18), (0.34, 0.10)):
        shift = int(delay * OFFLINE_SR)
        if shift < len(samples):
            out[shift:] += samples[:-shift] * gain * amount
    return out.astype(np.float32)


def _normalize_with_fades(samples: np.ndarray) -> np.ndarray:
    samples = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    fade = min(int(0.12 * OFFLINE_SR), len(samples) // 2)
    if fade > 0:
        samples[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
        samples[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
    if peak > 0:
        samples = samples / peak * 0.92
    return samples.astype(np.float32)


def _peak_limit_with_fades(samples: np.ndarray) -> np.ndarray:
    samples = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    fade = min(int(0.06 * OFFLINE_SR), len(samples) // 2)
    if fade > 0:
        samples[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
        samples[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
    if peak > 0.96:
        samples = samples / peak * 0.94
    return samples.astype(np.float32)


if __name__ == "__main__":
    main()
