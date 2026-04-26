from __future__ import annotations

import io
import uuid
from dataclasses import dataclass
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

from config import DEMO_OUTPUT_DIR
from services.audio_preprocess import GENERATED_REWRITE_SECONDS, TARGET_SR


@dataclass
class AudioRewriteResult:
    provider: str
    status: str
    output_path: str
    summary: str
    duration_seconds_estimate: float
    applied_changes: list[str]
    cache_hit: bool = False
    error: str | None = None


def generate_audio_rewrite_variants(
    source_file_bytes: bytes,
    target_emotion: str,
    target_atmosphere: str,
    source_stem: str,
) -> dict:
    samples, sample_rate = _load_audio_bytes(source_file_bytes)
    light = _render_variant(
        samples=samples,
        sample_rate=sample_rate,
        target_emotion=target_emotion,
        target_atmosphere=target_atmosphere,
        source_stem=source_stem,
        variant_name="light",
    )
    strong = _render_variant(
        samples=samples,
        sample_rate=sample_rate,
        target_emotion=target_emotion,
        target_atmosphere=target_atmosphere,
        source_stem=source_stem,
        variant_name="strong",
    )
    return {"light": light, "strong": strong}


def _load_audio_bytes(file_bytes: bytes) -> tuple[np.ndarray, int]:
    samples, sample_rate = sf.read(io.BytesIO(file_bytes), always_2d=False)
    if getattr(samples, "ndim", 1) > 1:
        samples = samples.mean(axis=1)
    samples = np.asarray(samples, dtype=np.float32)
    samples = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0)
    if len(samples) == 0:
        samples = np.zeros(TARGET_SR, dtype=np.float32)
        sample_rate = TARGET_SR
    if sample_rate != TARGET_SR:
        samples = librosa.resample(samples, orig_sr=sample_rate, target_sr=TARGET_SR)
        sample_rate = TARGET_SR
    return samples, sample_rate


def _render_variant(
    samples: np.ndarray,
    sample_rate: int,
    target_emotion: str,
    target_atmosphere: str,
    source_stem: str,
    variant_name: str,
) -> AudioRewriteResult:
    params = _rewrite_params(target_emotion, target_atmosphere, variant_name)
    transformed = _transform_audio(samples, sample_rate, params)
    transformed = _fit_duration(transformed, sample_rate, GENERATED_REWRITE_SECONDS)
    transformed = _normalize_with_fades(transformed, sample_rate)

    output_path = DEMO_OUTPUT_DIR / f"{source_stem}_{variant_name}_audio_rewrite_{uuid.uuid4().hex[:8]}.wav"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(output_path, transformed, sample_rate)

    label = "轻改写版" if variant_name == "light" else "强改写版"
    return AudioRewriteResult(
        provider="audio_rewrite",
        status="generated",
        output_path=str(output_path),
        summary=f"使用稳定音频级改写生成 {label}，输出时长固定为 {GENERATED_REWRITE_SECONDS:.0f} 秒。",
        duration_seconds_estimate=float(GENERATED_REWRITE_SECONDS),
        applied_changes=_describe_changes(params, variant_name),
    )


def _rewrite_params(target_emotion: str, target_atmosphere: str, variant_name: str) -> dict:
    params = {
        "pitch_steps": -1.0,
        "tempo": 0.92,
        "brightness": 0.92,
        "reverb": 0.16,
        "low_shelf": 0.08,
    }
    emotion_map = {
        "悲伤": {"pitch_steps": -2.0, "tempo": 0.86, "brightness": 0.72, "reverb": 0.30, "low_shelf": 0.12},
        "欢快": {"pitch_steps": 2.0, "tempo": 1.08, "brightness": 1.18, "reverb": 0.08, "low_shelf": 0.04},
        "平静": {"pitch_steps": -0.5, "tempo": 0.90, "brightness": 0.82, "reverb": 0.24, "low_shelf": 0.06},
        "紧张": {"pitch_steps": 1.0, "tempo": 1.05, "brightness": 1.20, "reverb": 0.08, "low_shelf": 0.14},
        "梦幻": {"pitch_steps": 0.0, "tempo": 0.88, "brightness": 0.78, "reverb": 0.36, "low_shelf": 0.04},
        "治愈": {"pitch_steps": 0.5, "tempo": 0.96, "brightness": 0.96, "reverb": 0.22, "low_shelf": 0.05},
        "史诗": {"pitch_steps": -3.0, "tempo": 0.94, "brightness": 1.05, "reverb": 0.18, "low_shelf": 0.18},
    }
    params.update(emotion_map.get(target_emotion, {}))

    if target_atmosphere == "雨夜感":
        params["brightness"] *= 0.82
        params["reverb"] += 0.08
    elif target_atmosphere == "回忆感":
        params["tempo"] *= 0.94
        params["brightness"] *= 0.86
        params["reverb"] += 0.10
    elif target_atmosphere == "电影感":
        params["low_shelf"] += 0.08
        params["reverb"] += 0.06
    elif target_atmosphere == "清晨感":
        params["brightness"] *= 1.12
        params["pitch_steps"] += 0.5
    elif target_atmosphere == "悬疑感":
        params["pitch_steps"] -= 1.0
        params["brightness"] *= 0.90
        params["low_shelf"] += 0.12

    if variant_name == "strong":
        params["pitch_steps"] *= 1.6
        params["tempo"] = 1.0 + (params["tempo"] - 1.0) * 1.55
        params["brightness"] = 1.0 + (params["brightness"] - 1.0) * 1.7
        params["reverb"] += 0.10
        params["low_shelf"] += 0.08

    return params


def _transform_audio(samples: np.ndarray, sample_rate: int, params: dict) -> np.ndarray:
    stretched = librosa.effects.time_stretch(samples, rate=max(0.5, min(1.6, params["tempo"])))
    shifted = librosa.effects.pitch_shift(stretched, sr=sample_rate, n_steps=params["pitch_steps"])
    colored = _apply_tone_color(shifted, sample_rate, params["brightness"], params["low_shelf"])
    return _apply_reverb(colored, sample_rate, params["reverb"])


def _apply_tone_color(samples: np.ndarray, sample_rate: int, brightness: float, low_shelf: float) -> np.ndarray:
    spectrum = np.fft.rfft(samples)
    freqs = np.fft.rfftfreq(len(samples), 1.0 / sample_rate)
    bright_curve = np.interp(freqs, [0, 1200, 8000, sample_rate / 2], [1.0, 1.0, brightness, brightness])
    low_curve = np.interp(freqs, [0, 160, 500, sample_rate / 2], [1.0 + low_shelf, 1.0 + low_shelf, 1.0, 1.0])
    return np.fft.irfft(spectrum * bright_curve * low_curve, n=len(samples)).astype(np.float32)


def _apply_reverb(samples: np.ndarray, sample_rate: int, amount: float) -> np.ndarray:
    if amount <= 0:
        return samples
    out = samples.copy()
    for delay, gain in ((0.08, 0.45), (0.15, 0.28), (0.23, 0.16)):
        shift = int(delay * sample_rate)
        if shift < len(samples):
            out[shift:] += samples[:-shift] * gain * amount
    return out.astype(np.float32)


def _fit_duration(samples: np.ndarray, sample_rate: int, duration_seconds: float) -> np.ndarray:
    target_samples = int(duration_seconds * sample_rate)
    if len(samples) == 0:
        return np.zeros(target_samples, dtype=np.float32)
    if len(samples) < target_samples:
        repeats = int(np.ceil(target_samples / len(samples)))
        samples = np.tile(samples, repeats)
    return samples[:target_samples].astype(np.float32)


def _normalize_with_fades(samples: np.ndarray, sample_rate: int) -> np.ndarray:
    samples = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    fade_samples = min(int(0.12 * sample_rate), len(samples) // 2)
    if fade_samples > 0:
        samples[:fade_samples] *= np.linspace(0.0, 1.0, fade_samples, dtype=np.float32)
        samples[-fade_samples:] *= np.linspace(1.0, 0.0, fade_samples, dtype=np.float32)
    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
    if peak > 0:
        samples = samples / peak * 0.9
    return samples.astype(np.float32)


def _describe_changes(params: dict, variant_name: str) -> list[str]:
    changes = [
        f"速度缩放为 {params['tempo']:.2f}x",
        f"整体音高移动 {params['pitch_steps']:.1f} 半音",
        f"音色亮度系数 {params['brightness']:.2f}",
        f"空间残响强度 {params['reverb']:.2f}",
        "输出固定为 20 秒，不包含未处理的原始提示片段",
    ]
    if params["low_shelf"] >= 0.12:
        changes.append("增强低频厚度，突出电影感或张力")
    if variant_name == "strong":
        changes.append("强改写版放大速度、音高和空间感变化")
    else:
        changes.append("轻改写版保留更多原曲轮廓")
    return changes
