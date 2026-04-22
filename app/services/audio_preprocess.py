from __future__ import annotations

import io
from dataclasses import dataclass

import librosa
import numpy as np
import soundfile as sf


TARGET_SR = 32000
MAX_DURATION_SECONDS = 30


@dataclass
class AudioArtifact:
    samples: np.ndarray
    sample_rate: int
    duration: float


def load_uploaded_audio(file_bytes: bytes, target_sr: int = TARGET_SR) -> AudioArtifact:
    audio_buffer = io.BytesIO(file_bytes)
    samples, sample_rate = sf.read(audio_buffer, always_2d=False)

    if samples.ndim > 1:
        samples = np.mean(samples, axis=1)

    samples = samples.astype(np.float32)
    if sample_rate != target_sr:
        samples = librosa.resample(samples, orig_sr=sample_rate, target_sr=target_sr)
        sample_rate = target_sr

    max_samples = sample_rate * MAX_DURATION_SECONDS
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


def _profile_score(chroma_mean: np.ndarray, profile: np.ndarray, root: int) -> float:
    rotated_profile = np.roll(profile, root)
    numerator = float(np.dot(chroma_mean, rotated_profile))
    denominator = float(np.linalg.norm(chroma_mean) * np.linalg.norm(rotated_profile))
    if denominator == 0:
        return 0.0
    return numerator / denominator
