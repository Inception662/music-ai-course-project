from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from basic_pitch import ICASSP_2022_MODEL_PATH
from basic_pitch.constants import ANNOT_N_FRAMES, AUDIO_N_SAMPLES, AUDIO_SAMPLE_RATE, FFT_HOP
from basic_pitch.inference import Model, unwrap_output, window_audio_file
import basic_pitch.note_creation as note_creation


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--midi-out", required=True)
    args = parser.parse_args()

    model_output, midi_data, note_events = predict_without_librosa(args.audio)
    midi_out = Path(args.midi_out)
    midi_out.parent.mkdir(parents=True, exist_ok=True)
    midi_data.write(str(midi_out))

    pitches = [event[2] for event in note_events]
    durations = [max(0.0, event[1] - event[0]) for event in note_events]

    payload = {
        "midi_path": str(midi_out),
        "note_count": int(len(note_events)),
        "avg_pitch": round(sum(pitches) / len(pitches), 2) if pitches else None,
        "pitch_min": int(min(pitches)) if pitches else None,
        "pitch_max": int(max(pitches)) if pitches else None,
        "avg_note_duration": round(sum(durations) / len(durations), 3) if durations else None,
        "frame_shape": {k: [int(dim) for dim in v.shape] for k, v in model_output.items()},
    }
    print(json.dumps(payload, ensure_ascii=False))


def predict_without_librosa(audio_path: str):
    model = Model(ICASSP_2022_MODEL_PATH)
    note_creation.model_frames_to_time = _model_frames_to_time_without_librosa
    model_output = run_inference_without_librosa(audio_path, model)
    min_note_len = int(np.round(127.70 / 1000 * (AUDIO_SAMPLE_RATE / FFT_HOP)))
    midi_data, note_events = note_creation.model_output_to_notes(
        model_output,
        onset_thresh=0.5,
        frame_thresh=0.3,
        min_note_len=min_note_len,
        min_freq=None,
        max_freq=None,
        include_pitch_bends=False,
        multiple_pitch_bends=False,
        melodia_trick=True,
        midi_tempo=120,
    )
    return model_output, midi_data, note_events


def run_inference_without_librosa(audio_path: str, model: Model) -> dict:
    n_overlapping_frames = 30
    overlap_len = n_overlapping_frames * FFT_HOP
    hop_size = AUDIO_N_SAMPLES - overlap_len

    audio = load_audio_mono(audio_path, AUDIO_SAMPLE_RATE)
    audio_original_length = audio.shape[0]
    padded_audio = np.concatenate([np.zeros((int(overlap_len / 2),), dtype=np.float32), audio])

    output = {"note": [], "onset": [], "contour": []}
    for audio_windowed, _ in window_audio_file(padded_audio, hop_size):
        batched_window = np.expand_dims(audio_windowed, axis=0)
        for key, value in model.predict(batched_window).items():
            output[key].append(value)

    return {
        key: unwrap_output(np.concatenate(output[key]), audio_original_length, n_overlapping_frames)
        for key in output
    }


def load_audio_mono(audio_path: str, target_sr: int) -> np.ndarray:
    audio, sample_rate = sf.read(audio_path, always_2d=False)
    if getattr(audio, "ndim", 1) > 1:
        audio = audio.mean(axis=1)
    audio = audio.astype(np.float32)
    if sample_rate != target_sr:
        audio = resample_poly(audio, target_sr, sample_rate).astype(np.float32)
    return audio


def _model_frames_to_time_without_librosa(n_frames: int) -> np.ndarray:
    original_times = np.arange(n_frames) * (FFT_HOP / AUDIO_SAMPLE_RATE)
    window_numbers = np.floor(np.arange(n_frames) / ANNOT_N_FRAMES)
    window_offset = (FFT_HOP / AUDIO_SAMPLE_RATE) * (
        ANNOT_N_FRAMES - (AUDIO_N_SAMPLES / FFT_HOP)
    ) + 0.0018
    return original_times - (window_offset * window_numbers)


if __name__ == "__main__":
    main()
