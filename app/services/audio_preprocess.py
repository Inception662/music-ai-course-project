from __future__ import annotations

import io
import os
from dataclasses import dataclass

os.environ.setdefault("NUMBA_CACHE_DIR", "/tmp/numba_cache")

import librosa
import numpy as np
import soundfile as sf


TARGET_SR = 32000
MAX_DURATION_SECONDS = 30
REPRESENTATIVE_SEGMENT_SECONDS = 15
GENERATED_REWRITE_SECONDS = 15


@dataclass
class AudioArtifact:
    samples: np.ndarray
    sample_rate: int
    duration: float


def load_uploaded_audio(
    file_bytes: bytes,
    target_sr: int = TARGET_SR,
    max_duration_seconds: int | None = MAX_DURATION_SECONDS,
) -> AudioArtifact:
    audio_buffer = io.BytesIO(file_bytes)
    samples, sample_rate = sf.read(audio_buffer, always_2d=False)

    if samples.ndim > 1:
        samples = np.mean(samples, axis=1)

    samples = samples.astype(np.float32)
    samples = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0)
    if len(samples) == 0:
        samples = np.zeros(target_sr, dtype=np.float32)

    if sample_rate != target_sr:
        samples = librosa.resample(samples, orig_sr=sample_rate, target_sr=target_sr)
        sample_rate = target_sr

    if max_duration_seconds is not None:
        max_samples = sample_rate * max_duration_seconds
        if len(samples) > max_samples:
            samples = samples[:max_samples]

    return AudioArtifact(
        samples=samples,
        sample_rate=sample_rate,
        duration=float(len(samples) / sample_rate),
    )


def extract_audio_features(audio: AudioArtifact) -> dict:
    samples = audio.samples
    sr = audio.sample_rate
    if len(samples) < 2048:
        samples = np.pad(samples, (0, 2048 - len(samples)))

    tempo, _ = librosa.beat.beat_track(y=samples, sr=sr)
    rms = librosa.feature.rms(y=samples)[0]
    centroid = librosa.feature.spectral_centroid(y=samples, sr=sr)[0]
    bandwidth = librosa.feature.spectral_bandwidth(y=samples, sr=sr)[0]
    zcr = librosa.feature.zero_crossing_rate(y=samples)[0]
    chroma = librosa.feature.chroma_stft(y=samples, sr=sr)

    chroma_mean = chroma.mean(axis=1)
    pitch_center = int(np.argmax(chroma_mean))
    major_profile = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
    minor_profile = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
    major_score = _profile_score(chroma_mean, major_profile, pitch_center)
    minor_score = _profile_score(chroma_mean, minor_profile, pitch_center)

    return {
        "duration_seconds": round(audio.duration, 2),
        "tempo_bpm": round(float(tempo), 2),
        "rms_energy": round(float(np.mean(rms)), 4),
        "dynamic_range": round(float(np.percentile(rms, 95) - np.percentile(rms, 5)), 4),
        "spectral_centroid": round(float(np.mean(centroid)), 2),
        "spectral_bandwidth": round(float(np.mean(bandwidth)), 2),
        "zero_crossing_rate": round(float(np.mean(zcr)), 4),
        "pitch_center": pitch_center,
        "major_score": round(float(major_score), 4),
        "minor_score": round(float(minor_score), 4),
        "mode": "major" if major_score >= minor_score else "minor",
    }


def extract_representative_segment(
    file_bytes: bytes,
    target_sr: int = TARGET_SR,
    segment_duration_seconds: int = REPRESENTATIVE_SEGMENT_SECONDS,
) -> dict:
    audio = load_uploaded_audio(file_bytes, target_sr=target_sr, max_duration_seconds=MAX_DURATION_SECONDS)
    samples = audio.samples
    sr = audio.sample_rate

    segment_samples = int(segment_duration_seconds * sr)
    if len(samples) <= segment_samples:
        start_sample = 0
    else:
        start_sample = _find_representative_start(samples, sr, segment_samples)

    end_sample = min(len(samples), start_sample + segment_samples)
    segment = samples[start_sample:end_sample]

    return {
        "bytes": audio_to_wav_bytes(segment, sr),
        "sample_rate": sr,
        "start_seconds": round(start_sample / sr, 2),
        "end_seconds": round(end_sample / sr, 2),
        "duration_seconds": round((end_sample - start_sample) / sr, 2),
        "original_duration_seconds": round(audio.duration, 2),
    }


def audio_to_wav_bytes(samples: np.ndarray, sample_rate: int) -> bytes:
    buffer = io.BytesIO()
    sf.write(buffer, samples, sample_rate, format="WAV")
    return buffer.getvalue()


def _find_representative_start(samples: np.ndarray, sample_rate: int, segment_samples: int) -> int:
    if len(samples) < 2048:
        return 0

    hop_length = 512
    frame_length = 2048
    rms = librosa.feature.rms(y=samples, frame_length=frame_length, hop_length=hop_length)[0]
    onset = librosa.onset.onset_strength(y=samples, sr=sample_rate, hop_length=hop_length)

    segment_frames = max(1, int(segment_samples / hop_length))
    best_score = -1.0
    best_frame = 0

    for frame_idx in range(0, max(1, len(rms) - segment_frames + 1)):
        rms_window = rms[frame_idx : frame_idx + segment_frames]
        onset_window = onset[frame_idx : frame_idx + segment_frames]
        score = float(np.mean(rms_window) * 0.65 + np.mean(onset_window) * 0.35)
        if score > best_score:
            best_score = score
            best_frame = frame_idx

    return best_frame * hop_length


def _profile_score(chroma_mean: np.ndarray, profile: np.ndarray, root: int) -> float:
    rotated_profile = np.roll(profile, root)
    numerator = float(np.dot(chroma_mean, rotated_profile))
    denominator = float(np.linalg.norm(chroma_mean) * np.linalg.norm(rotated_profile))
    if denominator == 0:
        return 0.0
    return numerator / denominator
